"""Phase 08 policy, transaction and ownership regressions."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError

from pressora.agent.adaptive_interaction import S, Session, Context, day_of
from pressora.agent.data_models import MeasurementInput
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.question_bank import BANK, OPTIONS
from pressora.agent.reasoning import Action
from pressora.database import initialize_database
from pressora.database.models import DialogueRecord, ReasoningRecord
from pressora.database.repositories import UserRepository, HealthTargetsRepository
from pressora.services.dialogue import DialogueService
from pressora.services.measurements import MeasurementService
from pressora.synthetic_dialogue import CASES, NOW, evaluate


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_scenarios(case):
    assert evaluate(case)["passed"]


def test_bank_and_expired_request():
    assert all(len(q.allowed) == len(set(q.allowed)) and set(q.allowed) <= OPTIONS.keys()
               for q in BANK.values())
    ctx = Context(1, 1, day_of(NOW), Action.COMPARE, ("within",))
    item = Session.begin("example", ctx, NOW)
    for when in (NOW-timedelta(seconds=1), NOW+timedelta(days=1)):
        with pytest.raises(ValueError):
            item.accept(item.request("yes"), when)
    assert not item.answers


def account(db, name):
    with db.session_scope() as tx:
        user = UserRepository(tx).create(name, "synthetic test passphrase")
        patient = PatientMemory(tx, user.id).create_profile(age=41, sex="Female")
        HealthTargetsRepository(tx, user.id).set_for_patient(patient, systolic_max=120)
        return user.id, patient


@pytest.fixture
def example(tmp_path):
    db = initialize_database(tmp_path / "isolated.db")
    try:
        uid, pid = account(db, "case1")
        reading = MeasurementService(db, uid).record_with_reasoning(MeasurementInput(130, 80, 75))
        service = DialogueService(db, uid)
        item = service.offer(reading.evaluation.measurement_id)
        assert item.state == S.INVITING
        yield db, uid, pid, service, item
    finally:
        db.close()


def test_branches_and_self_report_memory(example):
    db, uid, pid, service, item = example
    assert service.offer(item.context.measurement).id == item.id
    first = service.answer(item.request("yes"))
    assert first.current == "rest"
    second = service.answer(first.request("no"))
    assert second.current == "movement"
    assert DialogueService(db, uid).resume(item.id).current == "movement"
    last = service.answer(second.request("skip"))
    assert last.state == S.SKIPPED and service.pending() is None
    with db.session_scope() as tx:
        memory = PatientMemory(tx, uid).get_dynamic_memory(pid)
        saved, = memory.dialogues
        assert saved.answers[-1].kind == "skipped"
        assert saved.facts == last.facts and len(last.facts) == 1
        assert last.facts[0]["source"] == "self_report"
        assert len(memory.measurements) == len(memory.reasoning_results) == 1
        assert saved.context.evidence["evaluation_id"] == memory.measurement_evaluations[0].evaluation_id
    with pytest.raises(ValueError):
        service.answer(second.request("skip"))


def test_invalid_requests_and_cross_patient(example):
    db, uid, pid, service, item = example
    other, _ = account(db, "case2")
    req = item.request("yes")
    for change in (dict(question="med_today"), dict(version="old"), dict(measurement=0),
                   dict(session="no"), dict(option="something else"), dict(patient=0)):
        with pytest.raises((ValueError, PermissionError)):
            service.answer(replace(req, **change))
    with pytest.raises(ValueError):
        DialogueService(db, other).answer(req)
    assert not service.resume(item.id).answers
    with db.session_scope() as tx:
        with pytest.raises(PermissionError):
            PatientMemory(tx, other).dialogues(pid)


def test_sql_failure_retries_same_question(example):
    db, uid, pid, service, item = example
    def fail(conn, cursor, statement, params, ctx, multi):
        if statement.startswith("UPDATE dialogue_sessions"):
            raise OperationalError(statement, params, RuntimeError("synthetic failure"))
    event.listen(db.engine, "before_cursor_execute", fail)
    try:
        with pytest.raises(OperationalError):
            service.answer(item.request("yes"))
    finally:
        event.remove(db.engine, "before_cursor_execute", fail)
    assert service.resume(item.id).state == S.INVITING
    assert len(service.answer(item.request("yes")).answers) == 1


def test_racing_answers_only_one_commits(example):
    _, _, _, service, item = example
    def send(_):
        try:
            return service.answer(item.request("yes")).current
        except ValueError:
            return "rejected"
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(send, range(2))) == ["rejected", "rest"]
    assert len(service.resume(item.id).answers) == 1


def test_new_reading_supersedes_and_cascade(example):
    db, uid, pid, service, item = example
    measurements = MeasurementService(db, uid)
    newer = measurements.record_measurement(MeasurementInput(135, 82, 74))
    with pytest.raises(ValueError):
        service.resume(item.id)
    service.offer(newer.measurement_id)
    with db.session_scope() as tx:
        assert tx.get(DialogueRecord, item.id).payload["state"] == S.CANCELLED
        row = PatientMemory(tx, uid).measurement_by_id(pid, item.context.measurement)
    measurements.delete_reading(pid, row.measurement_id, row.measured_at)
    with db.session_scope() as tx:
        assert tx.get(DialogueRecord, item.id) is None


def test_stale_profile_and_corrupt_evidence(example):
    db, uid, pid, service, item = example
    with db.session_scope() as tx:
        HealthTargetsRepository(tx, uid).set_for_patient(pid, systolic_max=160)
    assert service.pending() is None
    with pytest.raises(ValueError):
        service.answer(item.request("yes"))
    with db.session_scope() as tx:
        row = tx.scalar(select(ReasoningRecord))
        row.payload = {"damaged": True}
    with pytest.raises(ValueError):
        service.resume(item.id)


def test_decline_suppresses_further_invitations(example):
    db, uid, pid, service, item = example
    assert service.answer(item.request("later")).state == S.SKIPPED
    saved = MeasurementService(db, uid).record_measurement(MeasurementInput(135, 81, 70))
    next_item = service.offer(saved.measurement_id)
    assert next_item.context.declined and not next_item.active and not next_item.answers

