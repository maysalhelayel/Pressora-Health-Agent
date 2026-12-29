"""Phase 05 persistence, account isolation and Flet navigation."""

from datetime import time, timedelta
from types import SimpleNamespace

import flet as ft
import pytest

from pressora.agent.data_models import MeasurementInput
from pressora.agent.patient_memory import PatientMemory
from pressora.database import initialize_database
from pressora.database.repositories import (
    HealthTargetsRepository, MeasurementScheduleRepository, PatternRepository,
)
from pressora.services.authentication import AuthenticationService
from pressora.services.measurements import MeasurementService
from pressora.services.onboarding import OnboardingService
from pressora.services.patterns import PatternService
from pressora.synthetic_patterns import BASE
from pressora.ui.application import PressoraApplication


@pytest.fixture
def database(tmp_path):
    db = initialize_database(tmp_path / "patterns.db")
    try:
        yield db
    finally:
        db.close()


def account(db, name="history"):
    user = AuthenticationService(db).register(name, "temporary example password")
    setup = OnboardingService(db, user.user_id)
    setup.save_personal_information(age=42, sex="Female")
    setup.save_medical_history(conditions=[], medications=[])
    setup.save_health_targets(systolic_min=100, systolic_max=120, diastolic_min=None,
                              diastolic_max=None, heart_rate_min=60, heart_rate_max=None)
    setup.complete_onboarding(required_daily_frequency=1, scheduled_times=[time(8)])
    return user


def record(db, user_id, day, value):
    return MeasurementService(db, user_id).record_measurement(
        MeasurementInput(value, 80, 75), measured_at=BASE + timedelta(days=day)
    )


def test_historical_bounds_and_half_open_range(database):
    user = account(database).user_id
    first = record(database, user, 0, 130)
    with database.session_scope() as session:
        HealthTargetsRepository(session, user).set_for_patient(first.patient_id, systolic_max=140)
    record(database, user, 1, 130)
    record(database, user, 2, 150)
    service = PatternService(database, user)
    result = service.review(start=BASE, end=BASE + timedelta(days=2))
    a, b, c = result.targets
    assert a.counts["ABOVE_TARGET"] == a.counts["WITHIN_SPECIFIED_BOUND"] == 1
    assert a.partial_count == c.partial_count == 1
    assert b.counts["TARGET_NOT_SPECIFIED"] == 2
    assert result.history[0]["evaluations"]["systolic"]["maximum"] == 120
    assert len(service.review(start=BASE + timedelta(days=2)).history) == 1
    with pytest.raises(ValueError):
        service.review(start=BASE.replace(tzinfo=None))


def test_isolation_trace_and_rollback(database):
    user, other = account(database).user_id, account(database, "separate").user_id
    result = record(database, user, 0, 130)
    pid = result.patient_id
    record(database, other, 1, 111)
    service = PatternService(database, user)
    first = service.review()
    assert service.review() == first
    assert [r["systolic"] for r in first.history] == [130]
    assert PatternService(database, other).review().history[0]["systolic"] == 111
    with database.session_scope() as session:
        assert len(PatternRepository(session, user).history(pid)) == 1
        assert not PatternRepository(session, other).history(pid)
        assert PatientMemory(session, other).get_dynamic_memory(pid) is None
        stored, = PatientMemory(session, user).get_dynamic_memory(pid).detected_patterns
        assert stored == first
        with pytest.raises(PermissionError):
            PatientMemory(session, other).save_patterns(pid, "forbidden", first)
    with pytest.raises(RuntimeError):
        with database.session_scope() as session:
            PatientMemory(session, user).save_patterns(pid, "rollback", first)
            raise RuntimeError("Abort this transaction")
    record(database, user, 1, 112)
    assert service.review().observation_count == 2
    with database.session_scope() as session:
        assert len(PatternRepository(session, user).history(pid)) == 2
    with pytest.raises(PermissionError):
        PatternService(database, -1).review()


def test_schedule_changes_and_drafts(database):
    user = account(database).user_id
    pid = record(database, user, 0, 123).patient_id
    with database.session_scope() as session:
        schedules = MeasurementScheduleRepository(session, user)
        slot, = schedules.list_for_patient(pid)
        schedules.update(pid, slot.id, scheduled_time=time(10))
        schedules.delete(pid, slot.id)
    setup = OnboardingService(database, user)
    setup.save_schedule_draft(required_daily_frequency=1, scheduled_times=[time(14)])
    setup.complete_onboarding(required_daily_frequency=1, scheduled_times=[time(14)])
    with database.session_scope() as session:
        revisions = PatientMemory(session, user).schedule_history(pid)
        assert [r.times for r in revisions] == [("08:00:00",), ("10:00:00",), (), ("14:00:00",)]


def walk(control):
    yield control
    for child in getattr(control, "controls", ()):
        yield from walk(child)
    if isinstance(getattr(control, "content", None), ft.Control):
        yield from walk(control.content)


def test_protected_preview_and_charts(database):
    store, roots = {}, []
    page = SimpleNamespace(add=roots.append, update=lambda: None, session=SimpleNamespace(
        set=store.__setitem__, get=store.get, clear=store.clear))
    app = PressoraApplication(page, database)

    def click(label):
        next(c for c in walk(roots[0]) if label in (getattr(c, "text", None), getattr(c, "tooltip", None))).on_click(None)

    app.show_patterns()
    assert any(getattr(c, "text", None) == "Sign in" for c in walk(roots[0]))
    user = account(database)
    app.authenticated_session.authenticate(user)
    app.show_home()
    click("Health patterns")
    assert any(isinstance(c, ft.Text) and "No eligible readings" in c.value for c in walk(roots[0]))
    click("Back to home")
    for day in range(7):
        record(database, user.user_id, day, 100 + day)
    click("Health patterns")
    assert sum(isinstance(c, ft.LineChart) for c in walk(roots[0])) == 3
    click("Back to home")
    app.logout()
    app.show_patterns()
    assert not any(isinstance(c, ft.LineChart) for c in walk(roots[0]))


def test_upgrade_tracks_existing_schedule_only_from_upgrade(database):
    user = account(database).user_id
    pid = record(database, user, 0, 110).patient_id
    # Reconstruct a v2 database in this isolated temporary fixture.
    with database.engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM schema_migrations WHERE version=3")
        connection.exec_driver_sql("DROP TABLE pattern_results")
        connection.exec_driver_sql("DROP TABLE schedule_revisions")
    database.initialize()
    database.initialize()
    with database.session_scope() as session:
        memory = PatientMemory(session, user)
        revision, = memory.schedule_history(pid)
        assert revision.times == ("08:00:00",)
        assert revision.effective_at > BASE
        assert len(memory.get_dynamic_memory(pid).measurement_evaluations) == 1
    result = PatternService(database, user).review(start=BASE, end=BASE + timedelta(days=10))
    assert result.adherence.percentage is None
    assert result.adherence.expected == 0


def test_phase06_supersedes_legacy_and_rejects_damaged_snapshots(database):
    from pressora.database.models import PatternRecord
    from pressora.agent.pattern_models import VERSION

    user = account(database).user_id
    pid = record(database, user, 0, 120).patient_id
    with database.session_scope() as session:
        session.add(PatternRecord(
            patient_id=pid, signature="legacy", generated_at=BASE,
            payload={"algorithm_version": "5.0", "history": [{"systolic": 25, "diastolic": 88}]},
        ))
    with database.session_scope() as session:
        assert not PatientMemory(session, user).get_dynamic_memory(pid).detected_patterns
    service = PatternService(database, user)
    fresh = service.review()
    assert fresh.algorithm_version == VERSION
    assert fresh.anomaly.status == "INSUFFICIENT_DATA"
    with database.session_scope() as session:
        memory = PatientMemory(session, user).get_dynamic_memory(pid)
        assert memory.anomalies == (fresh.anomaly,)
        legacy, current = PatternRepository(session, user).history(pid)
        assert legacy.payload["history"][0]["systolic"] == 25
        damaged = fresh.payload()
        damaged["history"][0]["systolic"] = 25
        current.payload = damaged
    with database.session_scope() as session:
        assert not PatientMemory(session, user).get_dynamic_memory(pid).detected_patterns
    assert service.review().history[0]["systolic"] == 120


def test_phase06_score_persists_and_expires_on_new_input(database):
    user = account(database).user_id
    other = account(database, "isolated").user_id
    for day in range(31):
        pid = record(database, user, day, 110 + day % 6).patient_id
    record(database, other, 0, 111)
    service = PatternService(database, user)
    saved = service.review()
    assert saved.anomaly.status == "AVAILABLE"
    assert saved.anomaly.observation_count == 30
    assert saved.anomaly.score is not None
    assert service.review() == saved
    with database.session_scope() as session:
        assert PatientMemory(session, user).get_dynamic_memory(pid).anomalies == (saved.anomaly,)
        assert PatientMemory(session, other).get_dynamic_memory(pid) is None
    assert PatternService(database, other).review().anomaly.observation_count == 0
    record(database, user, 32, 117)
    with database.session_scope() as session:
        assert not PatientMemory(session, user).get_dynamic_memory(pid).detected_patterns
    assert service.review().anomaly.observation_count == 31
