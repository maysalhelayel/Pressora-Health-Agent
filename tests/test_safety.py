"""Synthetic approval boundaries and integration tests."""
from dataclasses import replace
from datetime import timedelta

import pytest

from pressora.agent.health_knowledge_base import RELEASE, Status, Tier
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.reasoning import Scope
from pressora.agent.safety import evaluate, prioritize
from pressora.database import initialize_database
from pressora.database.repositories import UserRepository
from pressora.services.measurements import MeasurementService
from pressora.agent.data_models import MeasurementInput
from pressora.synthetic_safety import DATA, DAY, ENTRY, NOW, ROW, RULE, fixture, scenarios
from pressora.ui.expressions import Expression, ExpressionController, Interaction


@pytest.fixture(scope="module")
def cases():
    return scenarios()


@pytest.mark.parametrize("index", range(22))
def test_synthetic(cases, index):
    assert cases[index]["actual"] == cases[index]["expected"], cases[index]


def test_production_locked():
    assert RELEASE.enabled == RELEASE.approvals == RELEASE.reviewers == ()
    assert all(r.status == Status.PENDING for r in RELEASE.rules)
    assert not evaluate(RELEASE, replace(DATA, facts=("reading",)), NOW).messages


@pytest.mark.parametrize("change", [
    {"reviewers": ()}, {"approvals": ()},
    {"rules": (replace(RULE, message="different"),)},
    {"rules": (replace(RULE, engine="10"),)},
    {"entries": (replace(ENTRY, status=Status.REJECTED),)},
    {"entries": (replace(ENTRY, source=replace(ENTRY.source, reference="")),)},
    {"entries": (replace(ENTRY, source=replace(ENTRY.source, title="new title")),)},
    {"entries": (replace(ENTRY, effective=DAY + timedelta(days=1)),)},
])
def test_governance_fails_closed(change):
    assert not evaluate(replace(fixture(), **change), DATA, NOW).messages


def test_duplicate_release_and_unsafe_order():
    with pytest.raises(ValueError):
        fixture(RULE, RULE)
    with pytest.raises(ValueError):
        prioritize([Tier.URGENT], tuple(reversed(tuple(Tier))))
    with pytest.raises(ValueError):
        evaluate(fixture(), DATA, NOW, (Tier.INFORMATION,))


@pytest.mark.parametrize("change", [
    {"owner": Scope(1, 3)}, {"reading": replace(ROW, at=NOW.replace(tzinfo=None))},
    {"reading": replace(ROW, at=NOW + timedelta(seconds=1))},
    {"reading": replace(ROW, values=(80, 80, 75))}, {"invalid": ("token",)},
    {"stale": ("token",)}, {"facts": ("stop", "token")},
])
def test_evidence_guards(change):
    assert not evaluate(fixture(), replace(DATA, **change), NOW).messages


def test_history_cutoff_and_isolation():
    old = replace(ROW, scope=Scope(1, 1), at=NOW - timedelta(hours=1))
    history = (old, old, ROW, replace(old, scope=Scope(2, 1)), replace(old, scope=Scope(1, 9), at=NOW))
    report = evaluate(fixture(replace(RULE, min_history=1)), replace(DATA, history=history), NOW)
    assert report.included == (1,) and len(report.excluded) == 4 and report.messages


def test_pose_precedence():
    info = evaluate(fixture(replace(RULE, priority=Tier.INFORMATION)), DATA, NOW)
    urgent = evaluate(fixture(), DATA, NOW)
    for event, expected in [(Interaction.ANSWER, Expression.LISTENING),
                            (Interaction.COMPLETE, Expression.INFORMATIVE),
                            (Interaction.CLARIFY, Expression.CONCERNED)]:
        assert ExpressionController.choose(event, safety=info).state == expected
        assert ExpressionController.choose(event, safety=urgent).state == Expression.SERIOUS


def test_owned_audit_and_delete(tmp_path):
    db = initialize_database(tmp_path / "fixture.db")
    try:
        with db.session_scope() as tx:
            ids = []
            for name in ("first", "second"):
                uid = UserRepository(tx).create(name, "synthetic test passphrase").id
                ids.append((uid, PatientMemory(tx, uid).create_profile(age=41, sex="Female")))
        (uid, pid), (other, other_pid) = ids
        service = MeasurementService(db, uid)
        submission = service.record_with_reasoning(MeasurementInput(118, 80, 75))
        with db.session_scope() as tx:
            memory = PatientMemory(tx, uid)
            dynamic = memory.get_dynamic_memory(pid)
            audit, = dynamic.safety_audits
            assert audit["scope"]["measurement_id"] == submission.evaluation.measurement_id
            assert audit["outcomes"][0]["reason"] == "unreviewed knowledge"
            assert audit["outcomes"][0]["message"] == ""
            assert audit["references"]
            with pytest.raises(PermissionError):
                PatientMemory(tx, other).safety_history(pid)
            assert not PatientMemory(tx, other).safety_history(other_pid)
        row, = dynamic.measurements
        assert service.delete_reading(pid, row.measurement_id, row.measured_at)
        with db.session_scope() as tx:
            assert not PatientMemory(tx, uid).safety_history(pid)
    finally:
        db.close()



def test_education_remains_secondary_and_expiry_is_rule_specific():
    catalog = fixture(replace(RULE, priority=Tier.EDUCATION, max_age_seconds=60))
    result = evaluate(catalog, DATA, NOW, (Tier.TARGET, Tier.ROUTINE))
    assert result.messages and result.lead is None
    assert result.order == (Tier.TARGET, Tier.EDUCATION, Tier.ROUTINE)
    assert evaluate(catalog, DATA, NOW + timedelta(minutes=1)).outcomes[0].reason == "stale"
