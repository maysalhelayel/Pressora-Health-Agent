"""Measurement-specific reasoning with synthetic in-memory evidence and temporary SQLite."""

from dataclasses import replace
from datetime import timedelta
import json

import pytest
from sqlalchemy import select

from pressora.agent import reasoning_evidence as adapter
from pressora.agent.data_models import MeasurementInput
from pressora.agent.patient_memory import PatientMemory, StaticMemory, PatientProfileMemory
from pressora.agent.reasoning import Scope, Action
from pressora.database import initialize_database
from pressora.database.models import Measurement, MeasurementEvaluation, ReasoningRecord, PatternRecord
from pressora.database.repositories import UserRepository, HealthTargetsRepository, ReasoningRepository
from pressora.services.measurements import MeasurementService
from pressora.services.reasoning import ReasoningService
from pressora.synthetic_patterns import BASE, synthetic
from pressora.synthetic_anomalies import fixture


def static():
    return StaticMemory(PatientProfileMemory(1, 44, "Female", None, BASE, BASE), (), (), None, ())


def review(data, mid=7):
    return adapter.reason(Scope(1, mid), static(), data, [], BASE + timedelta(days=20))


def rules(result):
    return [step.rule for step in result.trace]


def initial(result):
    return {fact.key: fact.value for fact in result.initial}


@pytest.fixture
def db(tmp_path):
    database = initialize_database(tmp_path / "reason.db")
    try:
        yield database
    finally:
        database.close()


def patient(db, name):
    with db.session_scope() as session:
        user = UserRepository(session).create(name, "synthetic regression password")
        pid = PatientMemory(session, user.id).create_profile(age=36, sex="Female")
        HealthTargetsRepository(session, user.id).set_for_patient(
            pid, systolic_min=100, systolic_max=210, diastolic_min=60,
            diastolic_max=115, heart_rate_min=50, heart_rate_max=150,
        )
        return user.id, pid


def test_no_pattern_page_required_and_exact_anomaly(db):
    user, pid = patient(db, "chain")
    with db.session_scope() as session:
        memory = PatientMemory(session, user)
        for row in fixture(contaminated=True).measurements:
            memory.record_measurement(pid, systolic=row.systolic, diastolic=row.diastolic,
                                      heart_rate=row.heart_rate, measured_at=row.measured_at)
        session.add(PatternRecord(patient_id=pid, signature="broken", generated_at=BASE,
                                  payload={"algorithm_version": "6.0", "anomaly": "damaged"}))
    at = BASE + timedelta(days=70)
    result = MeasurementService(db, user).record_with_reasoning(
        MeasurementInput(200, 105, 140), measured_at=at)
    trace = result.reasoning
    assert trace.decision.selected_rule == "C02"
    assert trace.decision.primary == Action.MULTIPLE
    facts = initial(trace)
    assert facts["excluded_count"] == "2"
    assert facts["age"] == "36" and facts["sex"] == "Female"
    model = json.loads(facts["forest_evidence"])
    assert model["candidate"] == result.evaluation.measurement_id
    assert len(model["training"]) == 65 and model["prediction"] == -1
    assert model["candidate"] not in model["training"]
    assert "G02" in rules(trace) and "A01" in rules(trace)
    # Neither later observations nor tied timestamps affect reasoning for the earlier ID.
    for offset in (0, 1):
        MeasurementService(db, user).record_measurement(
            MeasurementInput(9999, 1, 2), measured_at=at + timedelta(days=offset))
    assert ReasoningService(db, user).review(model["candidate"]) == trace
    with db.session_scope() as session:
        stored = PatientMemory(session, user).get_dynamic_memory(pid, include_patterns=False)
        assert stored.reasoning_results[0] == trace
        assert len(stored.reasoning_results) == 3
        assert len(session.scalars(select(PatternRecord)).all()) == 1


def test_scoped_persistence_and_rollback(db, monkeypatch):
    user, pid = patient(db, "owner")
    other, _ = patient(db, "other")
    service = MeasurementService(db, user)
    first = service.record_with_reasoning(MeasurementInput(110, 80, 70))
    mid = first.evaluation.measurement_id
    assert ReasoningService(db, user).review(mid) == first.reasoning
    with pytest.raises(LookupError):
        ReasoningService(db, other).review(mid)
    with db.session_scope() as session:
        assert not ReasoningRepository(session, other).history(pid, [mid])
        with pytest.raises(PermissionError):
            PatientMemory(session, other).save_reasoning(first.reasoning)
    original = PatientMemory.save_reasoning

    def fail(self, result):
        original(self, result)
        raise RuntimeError("Injected storage failure")

    monkeypatch.setattr(PatientMemory, "save_reasoning", fail)
    with pytest.raises(RuntimeError):
        service.record_measurement(MeasurementInput(120, 80, 75))
    with db.session_scope() as session:
        for model in (Measurement, MeasurementEvaluation, ReasoningRecord):
            assert len(session.scalars(select(model)).all()) == 1


@pytest.mark.parametrize("change,expected", [
    ("old", "I04"), ("wrong_id", "I03"), ("future_training", "I03"),
    ("damaged", "I03"), ("missing", "I05"), ("unavailable", "A04"),
    ("failure", "I03"), ("future_period", "I04"),
])
def test_invalid_evidence_gates(monkeypatch, change, expected):
    original = adapter.analyze

    def substitute(*args):
        result = original(*args)
        if change == "old":
            return replace(result, algorithm_version="5.0")
        if change == "missing":
            return None
        if change == "unavailable":
            return replace(result, anomaly=None)
        if change == "failure":
            raise RuntimeError("Model unavailable")
        if change == "damaged":
            result.history[-1]["systolic"] = 25
            return result
        if change == "future_period":
            return replace(result, end=(BASE + timedelta(days=90)).isoformat())
        if change == "wrong_id":
            return replace(result, anomaly=replace(result.anomaly, candidate_id=6))
        return replace(result, anomaly=replace(result.anomaly, training_ids=[1, 2, 7, 99]))

    monkeypatch.setattr(adapter, "analyze", substitute)
    trace = review(synthetic("increasing"))
    assert expected in rules(trace)
    assert not {"A01", "A02"}.intersection(rules(trace))
    if change != "unavailable":
        assert "G02" not in rules(trace) and "H02" not in rules(trace)


def test_other_patient_and_mismatched_evaluations():
    data = synthetic("increasing")
    with pytest.raises(PermissionError):
        review(replace(data, patient_id=2))
    with pytest.raises(PermissionError):
        review(replace(data, measurement_evaluations=synthetic("constant", 2).measurement_evaluations))
    old = data.measurement_evaluations[-1]
    for bad in (replace(old.result, measurement_id=3),
                replace(old.result, systolic=replace(old.result.systolic, value=333))):
        edited = (*data.measurement_evaluations[:-1], replace(old, result=bad))
        trace = review(replace(data, measurement_evaluations=edited))
        assert rules(trace) == ["I06", "S01"]
    assert rules(review(replace(data, measurement_evaluations=()))) == ["I07", "S01"]


def test_source_to_fact_mapping_and_quality():
    assert "H02" in rules(review(synthetic("increasing")))
    assert "H03" in rules(review(synthetic("decreasing")))
    assert "H04" in rules(review(synthetic("morning_evening"), 8))
    assert "C01" in rules(review(synthetic("deviations"), 6))
    data = synthetic("constant")
    bad = replace(data.measurements[-1], systolic=25)
    trace = review(replace(data, measurements=(*data.measurements[:-1], bad)))
    assert trace.decision.primary == Action.CORRECT
    assert "G01" not in rules(trace)


def test_foreign_anomaly_rejected(monkeypatch):
    original = adapter.analyze

    def foreign(*args):
        result = original(*args)
        return replace(result, anomaly=replace(result.anomaly, patient_id=77))

    monkeypatch.setattr(adapter, "analyze", foreign)
    with pytest.raises(PermissionError):
        review(synthetic("constant"))


def test_future_submission_cannot_commit(db):
    from pressora.database.base import utc_now

    user, _ = patient(db, "time")
    with pytest.raises(ValueError):
        MeasurementService(db, user).record_measurement(
            MeasurementInput(115, 70, 71), measured_at=utc_now() + timedelta(days=1))
    with db.session_scope() as session:
        assert session.scalar(select(Measurement)) is None
