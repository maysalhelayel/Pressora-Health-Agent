"""Map patient-scoped source observations to symbolic, measurement-bound facts."""

from collections import Counter
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
import json
from math import isfinite

from pressora.agent.anomaly_detection import build_dataset
from pressora.agent.data_models import (
    EvaluationStatus, MeasurementInput, MeasurementMetric, PatientContext, PatientTargetRanges,
    needs_entry_check,
)
from pressora.agent.measurement_evaluation import evaluate_measurement
from pressora.agent.pattern_models import VERSION, HistoricalAnalysisContext, Status
from pressora.agent.pattern_recognition import analyze
from pressora.agent.patient_memory import DynamicMemory, StaticMemory
from pressora.agent.perception import validate_measurement_input
from pressora.agent.production_rules import RULES
from pressora.agent.reasoning import Evidence, Fact, Scope, infer


def matches_evaluation(row, evaluation, static):
    if evaluation.patient_id != static.profile.patient_id:
        raise PermissionError("Comparison belongs to another patient.")
    if evaluation.measurement_id != row.measurement_id:
        return False
    reading = validate_measurement_input(MeasurementInput(row.systolic, row.diastolic, row.heart_rate))
    if not reading.is_valid:
        return False
    targets = PatientTargetRanges(*(evaluation.evaluation_for(m).target for m in MeasurementMetric))
    context = PatientContext(evaluation.patient_id, static.profile.age, static.profile.sex,
                             (), (), targets)
    expected = evaluate_measurement(reading.measurement, context, evaluated_at=evaluation.evaluated_at)
    return replace(expected, measurement_id=row.measurement_id) == evaluation


def verified_comparisons(static, rows, evaluations, at):
    by_id = {r.measurement_id: r for r in rows}
    counts = Counter(e.measurement_id for e in evaluations)
    for saved in evaluations:
        row = by_id.get(saved.measurement_id)
        if not row:
            continue
        if saved.result.patient_id != static.profile.patient_id:
            raise PermissionError("Comparison ownership mismatch.")
        if (counts[saved.measurement_id] == 1 and saved.rule_version == saved.result.rule_version
                and row.measured_at <= saved.evaluated_at <= at
                and saved.evaluated_at == saved.result.evaluated_at
                and matches_evaluation(row, saved.result, static)):
            yield saved


def analysis_state(report, context, history, current):
    """Check the fresh computation before exposing any historical predicates."""
    if report is None:
        return Evidence.MISSING
    groups = (report.trends, report.targets, report.temporal, report.variability, report.averages)
    parts = [report, report.adherence, *(item for group in groups for item in group)]
    if report.anomaly:
        parts.append(report.anomaly)
    if any(item.patient_id != context.patient_id for item in parts):
        raise PermissionError("Analysis belongs to another patient.")
    if any(item.algorithm_version != VERSION for item in parts):
        return Evidence.OUTDATED
    if any(item.start != context.start.isoformat() or item.end != context.end.isoformat()
           or item.generated_at != context.generated_at.isoformat() for item in parts):
        return Evidence.OUTDATED
    if any([item.metric for item in group] != [m.value for m in MeasurementMetric]
           for group in groups):
        return Evidence.INVALID
    expected = sorted(history.baseline_measurements, key=lambda r: (r.measured_at, r.measurement_id))
    values = [(r.measurement_id, r.measured_at.astimezone(UTC).isoformat(),
               r.systolic, r.diastolic, r.heart_rate) for r in expected]
    observed = [(r["id"], r["at"], r["systolic"], r["diastolic"], r["heart_rate"])
                for r in report.history]
    if observed != values or any(r["consistency_flag"] for r in report.history):
        return Evidence.INVALID
    model = report.anomaly
    if model is not None:
        dataset = build_dataset(context, history)
        if (model.candidate_id != current.measurement_id or
                model.candidate_time != current.measured_at.isoformat() or
                model.training_ids != list(dataset.training_ids) or
                model.observation_count != len(dataset.training_ids)):
            return Evidence.INVALID
        if model.status == Status.AVAILABLE:
            if (model.observation_count < context.settings.forest_min or
                    model.score is None or not isfinite(model.score) or
                    not 0 <= model.score <= 1 or model.decision != .5 - model.score or
                    model.prediction != (-1 if model.decision < 0 else 1)):
                return Evidence.INVALID
        elif (model.status != Status.INSUFFICIENT_DATA or
              any(v is not None for v in (model.score, model.prediction, model.decision))):
            return Evidence.INVALID
    return Evidence.AVAILABLE


def reason(scope: Scope, static: StaticMemory, dynamic: DynamicMemory, revisions, at: datetime, *, revision=None):
    if scope.patient_id != static.profile.patient_id or scope.patient_id != dynamic.patient_id:
        raise PermissionError("Patient evidence mismatch.")
    by_id = {r.measurement_id: r for r in dynamic.measurements}
    current = by_id.get(scope.measurement_id)
    if current is None or len(by_id) != len(dynamic.measurements):
        raise LookupError("Missing or ambiguous measurement.")
    if current.consistency_flag == "EXCLUDED_BY_PATIENT":
        raise LookupError("Reading excluded from analysis.")
    if current.measured_at > at:
        raise ValueError("Future readings cannot be evaluated as current evidence.")
    facts = []

    def add(key, value, source, status=Evidence.AVAILABLE):
        encoded = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
        facts.append(Fact(scope, key, encoded, source, status))

    def finish():
        return infer(scope, facts, RULES, at)

    add("recorded", "yes", "measurement")
    if revision is not None:
        add("revision_reference", revision, "filtered_memory")
    add("reading", asdict(current), "measurement")
    add("age", static.profile.age, "profile")
    add("sex", static.profile.sex, "profile")
    for key, items in (("conditions", [c.condition_name for c in static.conditions]),
                       ("medications", [m.medication_name for m in static.medications]),
                       ("profile_schedule", [asdict(s) for s in static.schedules])):
        add(key, items, "current_profile", Evidence.AVAILABLE if items else Evidence.UNKNOWN)
    add("profile_targets", asdict(static.health_targets) if static.health_targets else None,
        "current_profile", Evidence.AVAILABLE if static.health_targets else Evidence.UNKNOWN)
    add("device_accuracy", "unknown", "manual_entry", Evidence.UNKNOWN)
    if current.consistency_flag == "INCONSISTENT_PRESSURE":
        add("pressure_pair", "inconsistent", "pressure_order", Evidence.INVALID)
        add("inconsistent", "yes", "pressure_order")
        return finish()
    numerical = validate_measurement_input(
        MeasurementInput(current.systolic, current.diastolic, current.heart_rate)
    )
    if not numerical.is_valid:
        add("check_digits", "yes", "numeric_validation")
        add("numeric", numerical.message, "numeric_validation", Evidence.INVALID)
        return finish()
    add("numeric", "valid", "numeric_validation")
    add("consistent", "yes", "pressure_order")
    if any(needs_entry_check(getattr(current, m.value)) for m in MeasurementMetric):
        add("check_digits", "yes", "entry_format")

    # The evaluated ID is the only observation admitted at the cutoff instant.
    selected = tuple(r for r in dynamic.measurements if r.measured_at < current.measured_at
                     or r.measurement_id == current.measurement_id)
    selected_ids = {r.measurement_id for r in selected}
    evaluations = list(verified_comparisons(static, selected, dynamic.measurement_evaluations, at))
    valid_ids = {e.measurement_id for e in evaluations}
    for saved in dynamic.measurement_evaluations:
        if saved.measurement_id in selected_ids and saved.measurement_id not in valid_ids:
            add(f"invalid_comparison.{saved.measurement_id}", "ignored", "comparison", Evidence.INVALID)
    valid = [e for e in evaluations if e.measurement_id == current.measurement_id]
    if len(valid) != 1:
        present = any(e.measurement_id == current.measurement_id for e in dynamic.measurement_evaluations)
        add("comparison", "invalid" if present else "missing", "evaluation",
            Evidence.INVALID if present else Evidence.MISSING)
        return finish()
    evaluation = valid[0].result
    add("comparison", "yes", f"evaluation:{valid[0].evaluation_id}")
    add("comparison_version", evaluation.rule_version, "evaluation")
    statuses = []
    for m in MeasurementMetric:
        item = evaluation.evaluation_for(m)
        statuses.append(item.status)
        add(f"target.{m.value}", asdict(item), "saved_target_snapshot",
            Evidence.AVAILABLE if item.target.is_specified else Evidence.MISSING)
    predicates = {
        "outside": any(s in (EvaluationStatus.ABOVE_TARGET, EvaluationStatus.BELOW_TARGET)
                       for s in statuses),
        "all_within": all(s == EvaluationStatus.WITHIN_TARGET for s in statuses),
        "partial_target": any(evaluation.evaluation_for(m).target.is_specified
                              and not evaluation.evaluation_for(m).target.is_complete
                              for m in MeasurementMetric),
        "missing_target": EvaluationStatus.TARGET_NOT_SPECIFIED in statuses,
    }
    for key, condition in predicates.items():
        add(key, "yes" if condition else "no", "evaluation")

    history = DynamicMemory(selected, (), tuple(evaluations), patient_id=scope.patient_id)
    end = current.measured_at + timedelta(microseconds=1)
    revisions = [v for v in revisions if v.effective_at < end]
    start = min([r.measured_at for r in selected] + [v.effective_at for v in revisions])
    context = HistoricalAnalysisContext(scope.patient_id, start, end, at)
    add("eligible_history", [asdict(r) for r in history.baseline_measurements
                             if r.measured_at < current.measured_at], "filtered_memory")
    add("excluded_count", len(selected) - len(history.baseline_measurements), "pressure_order")
    add("schedule_revisions", [asdict(v) for v in revisions], "schedule_history",
        Evidence.AVAILABLE if revisions else Evidence.MISSING)
    add("analysis_version", VERSION, "analysis")
    try:
        report = analyze(context, history, revisions)
        state = analysis_state(report, context, history, current)
    except (ArithmeticError, ValueError, RuntimeError, KeyError, TypeError, AttributeError):
        state = Evidence.INVALID
    if state != Evidence.AVAILABLE:
        add("analysis", {Evidence.OUTDATED: "old", Evidence.MISSING: "missing",
                         Evidence.INVALID: "invalid"}[state], "analysis", state)
        return finish()
    add("analysis", "yes", "fresh_analysis")
    add("analysis_parameters", report.parameters, "fresh_analysis")
    add("analysis_period", [report.start, report.end], "fresh_analysis")
    add("historical_comparisons", [
        [row["id"], row["evaluations"], row["rule_version"]] for row in report.history
    ], "saved_target_snapshots")
    add("target_runs", {r.metric: r.runs for r in report.targets}, "fresh_analysis")
    add("time_differences", {r.metric: r.differences for r in report.temporal}, "fresh_analysis")
    for group in (report.targets, report.temporal, report.trends, report.averages,
                  report.variability, [report.adherence]):
        for result in group:
            key = f"{result.analysis_type}.{result.metric}"
            status = {Status.AVAILABLE: Evidence.AVAILABLE,
                      Status.INSUFFICIENT_DATA: Evidence.INSUFFICIENT,
                      Status.NOT_APPLICABLE: Evidence.MISSING}[result.status]
            add(key, result.explanation, "fresh_analysis", status)
    for key, matched in (
        ("run", [t.metric for t in report.targets if t.status == Status.AVAILABLE and t.runs]),
        ("increasing", [t.metric for t in report.trends if t.status == Status.AVAILABLE
                        and t.direction == "INCREASING"]),
        ("decreasing", [t.metric for t in report.trends if t.status == Status.AVAILABLE
                        and t.direction == "DECREASING"]),
        ("recurring", [t.metric for t in report.temporal if t.status == Status.AVAILABLE
                       and any(d["recurring"] for d in t.differences)]),
    ):
        if matched:
            add(key, "yes", "fresh_analysis")
            add(key + "_metrics", matched, "fresh_analysis")
    if report.adherence.status == Status.AVAILABLE:
        add("adherence_available", "yes", "schedule")
        add("adherence_percentage", report.adherence.percentage, "schedule")
    model = report.anomaly
    if not model:
        add("forest", "missing", "isolation_forest", Evidence.MISSING)
    else:
        add("forest_evidence", dict(candidate=model.candidate_id, training=model.training_ids,
                                    score=model.score, prediction=model.prediction,
                                    parameters=model.parameters, exclusions=model.exclusions),
            "isolation_forest")
        if model.status == Status.INSUFFICIENT_DATA:
            add("forest", "limited", "isolation_forest", Evidence.INSUFFICIENT)
        else:
            add("forest", "available", "isolation_forest")
            add("outlier" if model.prediction == -1 else "unflagged", "yes", "isolation_forest")
    return finish()
