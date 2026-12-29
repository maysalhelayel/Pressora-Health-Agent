"""Deterministic in-memory examples. No database connection or account writes."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from pressora.agent.data_models import (
    PatientContext, PatientTargetRanges, TargetRange, ValidatedMeasurement,
)
from pressora.agent.measurement_evaluation import evaluate_measurement
from pressora.agent.pattern_models import HistoricalAnalysisContext, Settings
from pressora.agent.pattern_recognition import analyze
from pressora.agent.patient_memory import DynamicMemory, MeasurementEvaluationMemory, MeasurementMemory

BASE = datetime(2025, 1, 1, tzinfo=UTC)
DATA = {
    "constant": [110] * 7,
    "increasing": list(range(100, 114, 2)),
    "decreasing": list(range(112, 98, -2)),
    "high_variability": [80, 140] * 4,
    "low_variability": [109, 111] * 4,
    "morning_evening": [115, 105] * 4,
    "irregular": [100, 101, 104, 114],
    "missing": [],
    "insufficient": [107],
    "deviations": [125, 126, 127, 120, 95, 96],
}


def synthetic(name, patient_id=1):
    rows, evaluations = [], []
    # Keep both alternating systolic levels above the paired value.
    diastolic = 70 if name == "high_variability" else 80
    context = PatientContext(patient_id, 42, "Female", (), (),
                             PatientTargetRanges(systolic=TargetRange(100, 120)))
    for i, value in enumerate(DATA[name]):
        hours = i * 24 + 8
        if name == "morning_evening":
            hours = i * 12 + 8
        if name == "irregular":
            hours = [0, 12, 48, 168][i]
        stamp = BASE + timedelta(hours=hours)
        rows.append(MeasurementMemory(i + 1, value, diastolic, 75, stamp, stamp))
        result = evaluate_measurement(ValidatedMeasurement(value, diastolic, 75), context,
                                      evaluated_at=stamp)
        result = replace(result, measurement_id=i + 1)
        evaluations.append(MeasurementEvaluationMemory(i + 1, i + 1, stamp, result.rule_version, result))
    return DynamicMemory(tuple(rows), (), tuple(evaluations), patient_id=patient_id)


def example(name, settings=Settings(zone="UTC"), patient_id=1):
    end = BASE + timedelta(days=10)
    return analyze(HistoricalAnalysisContext(patient_id, BASE, end, end, settings),
                   synthetic(name, patient_id))


if __name__ == "__main__":
    for patient_id, name in enumerate(DATA, 1):
        result = example(name, patient_id=patient_id)
        print(name, result.observation_count, result.trends[0].direction,
              result.trends[0].slope, result.variability[0].statistics.get("standard_deviation"),
              result.temporal[0].differences, [r["count"] for r in result.targets[0].runs])
