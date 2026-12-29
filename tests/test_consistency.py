"""Pressure ordering, historical audit and account-scoped baseline checks."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import flet as ft
import pytest
from sqlalchemy import select

from pressora.agent.data_models import (
    MeasurementInput, PatientContext, PatientTargetRanges, TargetRange,
    ValidatedMeasurement, ValidationIssueCode,
)
from pressora.agent.measurement_evaluation import evaluate_measurement
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.perception import Perception, validate_measurement_input
from pressora.database import initialize_database
from pressora.database.models import Measurement, MeasurementEvaluation, PatternRecord
from pressora.database.repositories import HealthTargetsRepository, UserRepository
from pressora.services.measurements import MeasurementService, MeasurementValidationError
from pressora.services.patterns import PatternService
from pressora.ui.pattern_screen import build_pattern_screen


@pytest.fixture
def database(tmp_path):
    db = initialize_database(tmp_path / "consistency.db")
    try:
        yield db
    finally:
        db.close()


def patient(db, name):
    with db.session_scope() as session:
        uid = UserRepository(session).create(name, "synthetic regression test password").id
        pid = PatientMemory(session, uid).create_profile(age=37, sex="Female")
        HealthTargetsRepository(session, uid).set_for_patient(pid, systolic_max=100)
        return uid, pid


@pytest.mark.parametrize("pair", [(25, 88), ("88.0", "88"), (1, 2)])
def test_service_rejects_pair_before_any_write(database, pair):
    uid, _ = patient(database, "reject")
    with pytest.raises(MeasurementValidationError) as exc:
        MeasurementService(database, uid).record_measurement(MeasurementInput(*pair, 75))
    assert exc.value.result.issues[0].code == ValidationIssueCode.INCONSISTENT_PRESSURE
    with database.session_scope() as session:
        assert session.scalar(select(Measurement)) is None
        assert session.scalar(select(MeasurementEvaluation)) is None


@pytest.mark.parametrize("pair", [(118, 80), (25, 24), (999999, 1)])
def test_consistent_pairs_remain_eligible(database, pair):
    uid, _ = patient(database, "consistent")
    MeasurementService(database, uid).record_measurement(MeasurementInput(*pair, 75))
    result = PatternService(database, uid).review()
    assert result.history[0]["systolic"] == pair[0]
    assert not result.excluded_history


def test_invalid_field_does_not_cause_spurious_order_error():
    result = validate_measurement_input(MeasurementInput("invalid", 88, 75))
    assert [i.code for i in result.issues] == [ValidationIssueCode.NON_NUMERIC]


def test_archived_inconsistency_and_pattern_isolation(database):
    uid, pid = patient(database, "archived")
    other, _ = patient(database, "other")
    start = datetime(2025, 1, 1, tzinfo=UTC)
    service = MeasurementService(database, uid)
    service.record_measurement(MeasurementInput(110, 80, 70), measured_at=start)
    service.record_measurement(MeasurementInput(112, 80, 72), measured_at=start + timedelta(days=2))
    with database.session_scope() as session:
        memory = PatientMemory(session, uid)
        for i, pair in enumerate([(25, 88), (88, 88)], 1):
            archived = memory.record_measurement(
                pid, systolic=pair[0], diastolic=pair[1], heart_rate=999,
                measured_at=start + timedelta(hours=i),
            )
            # Reproduce the old comparison path without invoking today's intake gate.
            targets = PatientTargetRanges(systolic=TargetRange(maximum=100))
            comparison = evaluate_measurement(
                ValidatedMeasurement(*pair, 999), PatientContext(pid, 37, "Female", (), (), targets)
            )
            memory.record_measurement_evaluation(
                pid, replace(comparison, measurement_id=archived.measurement_id)
            )
        session.add(PatternRecord(patient_id=pid, signature="old", generated_at=start,
                                  payload={"algorithm_version": "5.0"}))
    with database.session_scope() as session:
        memory = PatientMemory(session, uid)
        raw = memory.get_dynamic_memory(pid)
        assert len(raw.measurements) == 4 and not raw.detected_patterns
        assert len(raw.baseline_measurements) == 2
        assert PatientMemory(session, other).get_dynamic_memory(pid) is None
        context = Perception(memory).perceive(pid, MeasurementInput(120, 80, 75),
                                             include_history=True).patient_context
        assert len(context.historical_measurements) == 2
    assert not PatternService(database, other).review().excluded_history
    result = PatternService(database, uid).review()
    assert len(result.history) == result.observation_count == 2
    assert len(result.excluded_history) == 2
    assert all(r["consistency_flag"] == "INCONSISTENT_PRESSURE" for r in result.excluded_history)
    assert result.variability[2].statistics["mean"] == 71
    assert result.variability[0].statistics["mean"] == 111
    assert result.targets[0].counts["WITHIN_SPECIFIED_BOUND"] == 0
    assert result.targets[0].observation_count == 2
    assert not result.targets[0].runs
    assert all(t.slope is None for t in result.trends)
    assert all(g.observation_count == 2 for g in result.temporal)
    screen = build_pattern_screen(result, lambda: None, history=True)
    controls = [screen]
    flagged_labels = []
    while controls:
        control = controls.pop()
        controls.extend(getattr(control, "controls", ()))
        if isinstance(getattr(control, "content", None), ft.Control):
            controls.append(control.content)
        if isinstance(control, ft.Text) and "Inconsistent pressure" in control.value:
            flagged_labels.append(control.value)
    assert len(flagged_labels) == 2
    assert all(any(pair in label for label in flagged_labels) for pair in ("25/88", "88/88"))
    with database.session_scope() as session:
        after = PatientMemory(session, uid).get_dynamic_memory(pid)
        assert after.measurements == raw.measurements
        assert after.detected_patterns == (result,)
        assert after.measurement_evaluations == raw.measurement_evaluations
    flagged = PatternService(database, uid).review(
        start=start + timedelta(minutes=1), end=start + timedelta(days=1)
    )
    assert not flagged.history and len(flagged.excluded_history) == 2
    assert all(not v.statistics for v in flagged.variability)
    assert all(not t.frequencies for t in flagged.targets)


def test_excluded_session_does_not_fill_window_or_change_fit(database):
    uid, pid = patient(database, "window")
    start = datetime(2025, 1, 1, tzinfo=UTC)
    service = MeasurementService(database, uid)
    for day in range(4):
        service.record_measurement(MeasurementInput(100 + day, 80, 70),
                                   measured_at=start + timedelta(days=day))
    with database.session_scope() as session:
        PatientMemory(session, uid).record_measurement(
            pid, systolic=25, diastolic=88, heart_rate=999,
            measured_at=start + timedelta(hours=12),
        )
    review = PatternService(database, uid)
    result = review.review()
    assert not result.averages[0].points
    assert result.trends[0].slope == pytest.approx(1)
    assert result.trends[2].slope == pytest.approx(0)
    service.record_measurement(MeasurementInput(104, 80, 70),
                               measured_at=start + timedelta(days=4))
    updated = review.review()
    assert [[p["value"] for p in avg.points] for avg in updated.averages] == [[102], [80], [70]]
