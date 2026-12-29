"""Isolated routing tests. All approvals and tokens below are fictitious."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import event, select

from pressora.agent.adaptive_interaction import Context, select as choose_question
from pressora.agent.health_knowledge_base import Approval, Catalog, Entry, Rule, Source, Status, Tier, Topic
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.reasoning import Action, Scope
from pressora.agent.safety import Evidence, Observation, evaluate
from pressora.agent.data_models import MeasurementInput
from pressora.database import initialize_database
from pressora.database.models import Measurement, SafetyRecord
from pressora.database.repositories import UserRepository
from pressora.services.measurements import MeasurementService
from pressora.ui.expressions import ExpressionController, Interaction

NOW = datetime(2026, 1, 10, tzinfo=UTC)
DAY = NOW.date()
BEFORE, AFTER = DAY - timedelta(days=1), DAY + timedelta(days=1)
SCOPE = Scope(1, 2)
ROW = Observation(SCOPE, NOW, (118, 80, 75))
DATA = Evidence(SCOPE, ROW, ("token",), references=("test-token",))
SOURCE = Source("TEST", "Synthetic lab", "Routing fixture", "fixture/test", None, BEFORE)
ENTRY = Entry("TEST-K", "1", Topic.EDUCATION, "Test only", "Token match", SOURCE,
              "Synthetic records", "No clinical meaning", Status.VERIFIED, "test reviewer", BEFORE, AFTER)
RULE = Rule("TEST-R", "1", ("token",), ("stop",), ((ENTRY.id, ENTRY.version),),
            Status.VERIFIED, Tier.URGENT, "Synthetic routing test", "A test token matched.")


def fixture(*rules):
    rules = rules or (RULE,)
    return Catalog((ENTRY,), rules, tuple(Approval(r, (ENTRY,), ENTRY.reviewer, DAY, AFTER) for r in rules),
                   tuple((r.id, r.version) for r in rules), (ENTRY.reviewer,))


def rollback():
    with TemporaryDirectory() as folder:
        db = initialize_database(Path(folder) / "fixture.db")
        try:
            with db.session_scope() as tx:
                uid = UserRepository(tx).create("testcase", "synthetic test passphrase").id
                PatientMemory(tx, uid).create_profile(age=41, sex="Female")

            def fail(*args):
                raise RuntimeError("audit injection")

            event.listen(SafetyRecord, "before_insert", fail)
            try:
                MeasurementService(db, uid).record_with_reasoning(MeasurementInput(118, 80, 75))
            except RuntimeError as error:
                if str(error) != "audit injection":
                    raise
            else:
                return "unexpected commit"
            finally:
                event.remove(SafetyRecord, "before_insert", fail)
            with db.session_scope() as tx:
                if tx.scalar(select(Measurement)) is None and tx.scalar(select(SafetyRecord)) is None:
                    return "rolled back"
                return "partial write"
        finally:
            db.close()


def scenarios():
    catalog = fixture()
    pending = replace(RULE, status=Status.PENDING)
    previous = Observation(Scope(1, 1), NOW - timedelta(hours=1), (25, 88, 75))
    reports = []

    def run(name, expected, release=catalog, data=DATA, ordinary=(), extract=None):
        report = evaluate(release, data, NOW, ordinary)
        actual = extract(report) if extract else report.outcomes[0].reason or "executed"
        reports.append(dict(scenario=name, expected=expected, actual=actual, passed=expected == actual,
                            audit=report.payload()))

    run("Approved activation", "executed")
    run("Pending rejection", "unapproved rule", replace(catalog, rules=(pending,)))
    run("Expired source", "expired source", replace(catalog, entries=(replace(ENTRY, review_due=DAY),)))
    run("Missing source", "missing source", replace(catalog, entries=()))
    run("Invalid measurement", "invalid measurement", data=replace(DATA, reading=replace(ROW, values=(118, 80, 0))))
    run("Inconsistent pressure", "invalid measurement", data=replace(DATA, reading=replace(ROW, values=(25, 88, 75))))
    run("Insufficient evidence", "insufficient", data=replace(DATA, insufficient=("token",)))
    run("Patient isolation", "ownership mismatch", data=replace(DATA, owner=Scope(3, 2)))
    run("Historical exclusion", "insufficient", fixture(replace(RULE, min_history=1)),
        replace(DATA, history=(previous,)))
    run("Statistical anomaly alone", "missing", data=replace(DATA, facts=("outlier",)), ordinary=(Tier.STATISTICS,))
    run("Physician comparison", [Tier.TARGET], data=replace(DATA, facts=("within",)),
        ordinary=(Tier.TARGET,), extract=lambda r: list(r.order))
    info = replace(RULE, id="TEST-I", priority=Tier.INFORMATION)
    run("Compatible messages", ["TEST-R", "TEST-I"], fixture(info, RULE),
        extract=lambda r: [m.rule for m in r.messages])
    run("Safety priority", list(Tier), fixture(info, RULE), ordinary=tuple(Tier)[2:][::-1],
        extract=lambda r: list(r.order))
    run("Contradictory evidence", "contradictory", data=replace(DATA, facts=("token", "outlier", "unflagged")))
    run("Stale context", "stale", data=replace(DATA, valid_until=NOW))
    offline = replace(ENTRY, source=replace(SOURCE, available=False))
    run("Unavailable source", "unavailable source", replace(catalog, entries=(offline,)))
    run("Disabled rule", "disabled", replace(catalog, enabled=()))
    run("Changed revision", "no current approval", replace(catalog, rules=(replace(RULE, version="2"),)))
    actual = rollback()
    reports.append(dict(scenario="Transaction failure", expected="rolled back", actual=actual,
                        passed=actual == "rolled back"))

    def question(report):
        flags = ("within", "safety_hold") if report.urgent else ("within",)
        return choose_question(Context(1, 2, DAY.isoformat(), Action.COMPARE, flags), [])[0] is None

    run("Dialogue hold", True, extract=question)
    run("Robot precedence", "serious", extract=lambda r: ExpressionController.choose(
        Interaction.COMPLETE, safety=r).state.value.lower())
    run("No eligible rule", 0, data=replace(DATA, facts=("token", "stop")), extract=lambda r: len(r.messages))
    return reports


if __name__ == "__main__":
    results = scenarios()
    print(json.dumps(results, indent=2))
    raise SystemExit(0 if all(r["passed"] for r in results) else 1)

