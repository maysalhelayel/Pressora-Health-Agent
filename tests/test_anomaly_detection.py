"""Phase 06 invariants for filtered, patient-local novelty scoring."""

from dataclasses import replace
from datetime import timedelta

import numpy as np
import pytest
from sklearn.ensemble import IsolationForest

from pressora.agent.anomaly_detection import build_dataset, detect
from pressora.agent.data_models import SQLITE_INTEGER_MAX, MeasurementInput, ValidationIssueCode
from pressora.agent.pattern_models import Settings, Status
from pressora.agent.perception import validate_measurement_input
from pressora.synthetic_anomalies import CONTEXT, START, fixture


@pytest.mark.parametrize("query,prediction", [((118, 76, 72), 1), ((200, 105, 140), -1)])
def test_clean_and_contaminated_fit_identical_matrices(monkeypatch, query, prediction):
    captured = []
    original = IsolationForest.fit

    def observe_fit(self, x, *args, **kwargs):
        captured.append(x.copy())
        return original(self, x, *args, **kwargs)

    monkeypatch.setattr(IsolationForest, "fit", observe_fit)
    clean = fixture(query=query)
    dirty = fixture(query=query, contaminated=True)
    first, second = (build_dataset(CONTEXT, memory) for memory in (clean, dirty))
    assert first.features == second.features
    assert first.candidate == second.candidate
    assert first.training_ids == second.training_ids == tuple(range(1, 65))
    a, b = detect(CONTEXT, clean), detect(CONTEXT, dirty)
    assert len(captured) == 2
    np.testing.assert_array_equal(captured[0], captured[1])
    assert captured[0].shape == (64, 3)
    assert a.observation_count == b.observation_count == 64
    assert a.prediction == b.prediction == prediction
    assert a.score == b.score and a.decision == b.decision
    assert a.decision == pytest.approx(.5 - a.score)
    assert b.exclusions == {"INCONSISTENT_PRESSURE": 2}


@pytest.mark.parametrize("count", [0, 2, 29])
def test_inconsistent_records_cannot_satisfy_minimum(count, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("No fit is allowed below the minimum.")

    monkeypatch.setattr(IsolationForest, "fit", forbidden)
    result = detect(CONTEXT, fixture(count=count, contaminated=True))
    assert result.observation_count == count
    assert result.status == Status.INSUFFICIENT_DATA
    assert result.prediction is result.decision is result.score is None


def test_empty_and_constant_histories():
    history = fixture(constant=True)
    for data in (history, replace(history, measurements=())):
        result = detect(CONTEXT, data)
        assert result.status == Status.INSUFFICIENT_DATA
        assert result.score is None


def test_strictly_earlier_and_in_period_only():
    history = fixture(count=31)
    rows = history.measurements
    tied = replace(rows[-2], measured_at=rows[-1].measured_at)
    future = replace(rows[0], measured_at=CONTEXT.end, measurement_id=123)
    history = replace(history, measurements=(*rows[:-2], tied, rows[-1], future))
    result = detect(CONTEXT, history)
    assert result.candidate_id == 32
    assert result.exclusions == {"SAME_TIME_AS_CANDIDATE": 1}
    assert result.observation_count == 30 and result.status == Status.AVAILABLE
    limited = detect(replace(CONTEXT, start=START + timedelta(days=1)), history)
    assert limited.observation_count == 29 and limited.status == Status.INSUFFICIENT_DATA


def test_unusual_consistent_training_sample_retained():
    history = fixture()
    unusual = replace(history.measurements[0], systolic=999999)
    history = replace(history, measurements=(unusual, *history.measurements[1:]))
    data = build_dataset(CONTEXT, history)
    assert data.features[0][0] == 999999 and not data.exclusions


def test_missing_and_zero_input_are_not_model_features():
    history = fixture(count=31)
    rows = history.measurements
    changed = (replace(rows[0], heart_rate=None), replace(rows[1], systolic=123, diastolic=0))
    result = detect(CONTEXT, replace(history, measurements=(*changed, *rows[2:])))
    assert result.exclusions == {"INVALID_OR_MISSING_NUMBER": 2}
    assert result.observation_count == 29 and result.score is None


def test_patient_scope_and_config():
    with pytest.raises(PermissionError):
        detect(CONTEXT, replace(fixture(), patient_id=2))
    for kwargs in (dict(forest_min=1), dict(forest_trees=0), dict(forest_seed=2**32)):
        with pytest.raises(ValueError):
            Settings(**kwargs)
    strict = replace(CONTEXT, settings=Settings(forest_min=65))
    assert detect(strict, fixture()).status == Status.INSUFFICIENT_DATA


def test_extreme_entry_limits_and_quality_are_separate():
    assert validate_measurement_input(MeasurementInput(SQLITE_INTEGER_MAX, 1, 2)).is_valid
    for invalid in (SQLITE_INTEGER_MAX + 1, "1e100000"):
        result = validate_measurement_input(MeasurementInput(invalid, 1, 2))
        assert result.issues[0].code == ValidationIssueCode.OUT_OF_STORAGE_RANGE
    result = detect(CONTEXT, fixture(query=(999999, 76, 72)))
    assert result.status == Status.AVAILABLE and result.quality_flags
    assert result.candidate_id == 65
