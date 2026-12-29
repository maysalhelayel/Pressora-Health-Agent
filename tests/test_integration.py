"""Phase 12 controlled integration and recovery tests."""
import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import select

from pressora.agent.adaptive_interaction import Session
from pressora.agent.data_models import MeasurementInput
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.production_rules import RULES
from pressora.agent.reasoning import Fact, Scope, infer
from pressora.database import initialize_database
from pressora.database.models import Measurement, ReasoningRecord
from pressora.services.dialogue import DialogueService
from pressora.services.measurements import MeasurementService
from pressora.services.patterns import PatternService
from pressora.synthetic_integration import CASES, run
from pressora.synthetic_performance import AT, account
from pressora.ui.companion import Companion

INPUT = MeasurementInput(118, 80, 75)


@pytest.mark.parametrize("index", range(1, len(CASES)+1), ids=[c[0] for c in CASES])
def test_pipeline(index):
    record = run(index)
    assert record["passed"], record["failure"]


@pytest.mark.parametrize("rule", RULES, ids=lambda r:r.identifier)
def test_every_rule_with_required_evidence(rule):
    scope = Scope(1, 1)
    facts = [Fact(scope, c.key, c.expected, "test", c.status) for c in rule.conditions]
    result = infer(scope, facts, [rule], AT)
    assert result.trace[0].conclusion.key == rule.conclusion.key
    for i in range(len(facts)):
        assert not infer(scope, facts[:i]+facts[i+1:], [rule], AT).trace


@pytest.fixture
def patient(tmp_path):
    db = initialize_database(tmp_path/"test.db")
    try:
        uid, pid, _ = account(db)
        yield db, uid, pid
    finally:
        db.close()


def fail(*args, **kwargs):
    raise RuntimeError("synthetic internal detail")


def test_optional_fit_failure(patient, monkeypatch):
    from sklearn.ensemble import IsolationForest
    db, uid, pid = patient
    with db.session_scope() as tx:
        memory = PatientMemory(tx, uid)
        for i in range(31):
            memory.record_measurement(pid, systolic=110+i, diastolic=80, heart_rate=75,
                                      measured_at=AT+timedelta(hours=i))
    monkeypatch.setattr(IsolationForest, "fit", fail)
    result = MeasurementService(db, uid).record_with_reasoning(INPUT)
    assert result.reasoning.decision.selected_rule == "I03"
    assert not result.safety.messages
    assert not any(step.rule.startswith("A") for step in result.reasoning.trace)
    assert "synthetic internal" not in str(result.reasoning.payload())
    assert not DialogueService(db, uid).offer(result.evaluation.measurement_id).active


def test_rollback_reasoning_and_recovery(patient, monkeypatch):
    db, uid, pid = patient
    with monkeypatch.context() as patch:
        patch.setattr("pressora.agent.reasoning_evidence.infer", fail)
        with pytest.raises(RuntimeError):
            MeasurementService(db, uid).record_measurement(INPUT)
    with db.session_scope() as tx:
        assert tx.scalar(select(Measurement)) is None
    assert MeasurementService(db, uid).record_measurement(INPUT).patient_id == pid


def test_stored_clock_damage(patient):
    db, uid, pid = patient
    mid = MeasurementService(db, uid).record_measurement(INPUT).measurement_id
    with db.session_scope() as tx:
        row = tx.scalar(select(ReasoningRecord))
        row.payload = dict(row.payload, timestamp=AT.isoformat())
    with pytest.raises(ValueError):
        DialogueService(db, uid).offer(mid)
    with db.session_scope() as tx, pytest.raises(ValueError):
        PatientMemory(tx, uid).get_dynamic_memory(pid)


def test_dialogue_replay(patient):
    db, uid, _ = patient
    service = DialogueService(db, uid)
    item = service.offer(MeasurementService(db, uid).record_measurement(INPUT).measurement_id)
    next_item = service.answer(item.request("yes"))
    payload = next_item.payload()
    payload["answers"][0]["option"] = "later"
    with pytest.raises(ValueError):
        Session.restore(payload)


def test_changed_measurement_cannot_keep_previous_target_status(patient):
    db, uid, pid = patient
    mid = MeasurementService(db, uid).record_measurement(INPUT).measurement_id
    with db.session_scope() as tx:
        tx.get(Measurement, mid).systolic = 145
    assert not PatternService(db, uid).review().targets[0].observation_count
    with pytest.raises(ValueError):
        DialogueService(db, uid).offer(mid)


def test_legacy_zero_excluded(patient):
    db, uid, pid = patient
    with db.session_scope() as tx:
        PatientMemory(tx, uid).record_measurement(pid, systolic=113, diastolic=0,
                                                  heart_rate=71, measured_at=AT)
    result = PatternService(db, uid).review()
    assert not result.history and result.excluded_history[0]["diastolic"] == 0


def test_disposed_robot_task(monkeypatch):
    robot = Companion()
    calls = []
    monkeypatch.setattr(robot, "active", lambda generation: generation == robot.generation)
    monkeypatch.setattr(robot, "update", lambda: calls.append(robot.generation))
    async def dispose(*args):
        robot.will_unmount()
    monkeypatch.setattr(asyncio, "sleep", dispose)
    gen = robot.generation
    asyncio.run(robot._idle(gen))
    assert robot.generation > gen and all(g == gen for g in calls)



def test_perception_omits_future_and_later_records(patient):
    from pressora.agent.perception import Perception
    from pressora.database.base import utc_now
    db, uid, pid = patient
    with db.session_scope() as tx:
        memory = PatientMemory(tx,uid)
        for at in (AT, AT+timedelta(days=1), utc_now()+timedelta(days=1)):
            memory.record_measurement(pid, systolic=110, diastolic=80, heart_rate=75, measured_at=at)
        result = Perception(memory).perceive(pid, INPUT, include_history=True, before=AT+timedelta(hours=1))
        assert len(result.patient_context.historical_measurements) == 1


def test_numerical_references():
    from pressora.synthetic_verification import reference_checks
    assert all(item["passed"] for item in reference_checks())


def test_invalid_reminder_identity():
    from pressora.agent.measurement_scheduler import dispatch, Event
    ledger = {"reminders": {"invalid": {"due": "a", "revision": "b"}}}
    with pytest.raises(ValueError, match="reference mismatch"):
        dispatch(ledger, [], AT, Event.TICK, "session")


def test_report_while_submission_is_uncommitted(patient):
    from sqlalchemy import event
    from pressora.services.reports import ReportService
    from pressora.agent.health_reports import Request
    from pressora.database.models import SafetyRecord
    db, uid, pid = patient
    observed = []
    def read(*args):
        observed.append(ReportService(db,uid).generate(Request()).read(pid)["eligible"])
    event.listen(SafetyRecord, "before_insert", read)
    try:
        MeasurementService(db,uid).record_measurement(INPUT)
    finally:
        event.remove(SafetyRecord, "before_insert", read)
    assert observed == [0]
    assert ReportService(db,uid).generate(Request()).read(pid)["eligible"] == 1
