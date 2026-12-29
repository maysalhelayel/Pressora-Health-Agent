"""Per-patient, out-of-sample Isolation Forest review of the latest eligible session."""

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pressora.agent.data_models import SQLITE_INTEGER_MAX, needs_entry_check
from pressora.agent.pattern_models import VERSION, AnomalyResult, HistoricalAnalysisContext, Status

if TYPE_CHECKING:
    from pressora.agent.patient_memory import DynamicMemory, MeasurementMemory


FEATURES = ("systolic_mmHg", "diastolic_mmHg", "heart_rate_bpm")


@dataclass(frozen=True)
class ForestDataset:
    training_ids: tuple[int, ...]
    features: tuple[tuple[int, int, int], ...]
    candidate: "MeasurementMemory | None"
    exclusions: dict[str, int]


def _values(row):
    return row.systolic, row.diastolic, row.heart_rate


def build_dataset(ctx: HistoricalAnalysisContext, memory: "DynamicMemory") -> ForestDataset:
    if memory.patient_id != ctx.patient_id:
        raise PermissionError("Patient memory ownership mismatch.")

    def in_period(row):
        return ctx.start <= row.measured_at < ctx.end and row.measured_at <= ctx.generated_at

    # Raw rows supply exclusion counts only. Never derive model inputs from them.
    excluded = Counter(row.consistency_flag for row in memory.measurements
                       if in_period(row) and row.consistency_flag)
    eligible = []
    for row in memory.baseline_measurements:
        if not in_period(row):
            continue
        if any(type(v) is not int or not 0 < v <= SQLITE_INTEGER_MAX for v in _values(row)):
            excluded["INVALID_OR_MISSING_NUMBER"] += 1
            continue
        eligible.append(row)
    eligible.sort(key=lambda r: (r.measured_at, r.measurement_id))
    candidate = eligible.pop() if eligible else None
    # Sessions without a strictly earlier timestamp cannot be prior evidence.
    while eligible and eligible[-1].measured_at == candidate.measured_at:
        eligible.pop()
        excluded["SAME_TIME_AS_CANDIDATE"] += 1
    return ForestDataset(tuple(r.measurement_id for r in eligible),
                         tuple(_values(r) for r in eligible), candidate, dict(excluded))


def detect(ctx: HistoricalAnalysisContext, memory: "DynamicMemory") -> AnomalyResult:
    from importlib.metadata import version

    data = build_dataset(ctx, memory)
    candidate = data.candidate
    cfg = ctx.settings
    n = len(data.features)
    flags = []
    if candidate:
        flags = [f"Verify {name} against the device display."
                 for name, v in zip(FEATURES, _values(candidate)) if needs_entry_check(v)]
    score = decision = prediction = None
    status = Status.INSUFFICIENT_DATA
    explanation = (f"Insufficient data. Need {cfg.forest_min} earlier eligible sessions "
                   f"and a separate reading to score. Found {n} earlier sessions.")
    if n >= cfg.forest_min and candidate:
        import numpy as np
        from sklearn.ensemble import IsolationForest

        matrix = np.asarray(data.features, dtype=np.float32)
        if np.any(matrix != matrix[0]):
            model = IsolationForest(
                n_estimators=cfg.forest_trees, max_samples="auto", contamination="auto",
                max_features=1.0, bootstrap=False, random_state=cfg.forest_seed, n_jobs=1,
            ).fit(matrix)
            query = np.asarray([_values(candidate)], dtype=np.float32)
            score = -float(model.score_samples(query)[0])
            decision = -score - float(model.offset_)
            prediction = -1 if decision < 0 else 1
            status = Status.AVAILABLE
            label = "Statistical outlier" if prediction == -1 else "No statistical flag"
            explanation = (f"{label} for the latest eligible session. "
                           f"Isolation score {score:.4f} from {n} earlier sessions.")
        else:
            explanation = "Insufficient data. Earlier sessions have no variation at model precision."
    return AnomalyResult(
        patient_id=ctx.patient_id, analysis_type="isolation_forest", metric="session",
        start=ctx.start.isoformat(), end=ctx.end.isoformat(), generated_at=ctx.generated_at.isoformat(),
        algorithm_version=VERSION, status=status, observation_count=n,
        parameters=dict(features=list(FEATURES), minimum=cfg.forest_min, trees=cfg.forest_trees,
                        seed=cfg.forest_seed, max_samples="auto", contamination="auto",
                        max_features=1.0, bootstrap=False, n_jobs=1, sklearn=version("scikit-learn")),
        candidate_id=candidate.measurement_id if candidate else None,
        candidate_time=candidate.measured_at.isoformat() if candidate else None,
        training_ids=list(data.training_ids), exclusions=data.exclusions, prediction=prediction,
        score=score, decision=decision, quality_flags=flags, explanation=explanation,
        limitations=["Relative to this patient's recorded history only.",
                     "Device accuracy, measurement technique and clinical safety are unknown."],
    )
