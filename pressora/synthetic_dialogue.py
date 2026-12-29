"""Isolated Phase 08 acceptance cases. No application accounts are accessed."""
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
import json
from types import SimpleNamespace
import sqlite3

from pressora.agent.adaptive_interaction import Context, Session, State as S, day_of, select
from pressora.agent.question_bank import BANK
from pressora.agent.reasoning import Action
from pressora.services.dialogue import previous_context
from pressora.ui.expressions import ExpressionController, Interaction

NOW = datetime(2025, 6, 15, 12, tzinfo=UTC)


@dataclass(frozen=True)
class Case:
    name: str
    findings: str
    answers: str
    questions: str
    end: S = S.COMPLETED
    probe: str = ""


CASES = (
    Case("Relevant question", "within", "yes yes", "experience"),
    Case("No eligible question", "", "", ""),
    Case("Rest confirmed", "flag", "yes yes", "rest"),
    Case("Different branch after no", "flag", "yes no no", "rest movement"),
    Case("Documented medication", "medications repeated", "yes yes yes no", "med_permission med_today med_time"),
    Case("No documented medication", "repeated", "yes yes", "pattern"),
    Case("Missing targets", "target_gap", "yes no yes", "experience difficulty"),
    Case("Insufficient history", "limited", "", ""),
    Case("Statistical flag", "flag", "yes no yes yes", "rest movement steady"),
    Case("Multiple findings", "within flag rise", "yes yes", "rest"),
    Case("Check the device", "verification", "yes check yes", "verify device"),
    Case("Keep the reading", "verification", "yes keep", "verify"),
    Case("Decline invitation", "within", "later", "", S.SKIPPED),
    Case("Skip question", "within", "yes skip", "experience", S.SKIPPED),
    Case("Unknown answer", "within", "yes unknown", "experience"),
    Case("Invalid answer identifier", "within", "yes", "experience", S.WAITING, "invalid"),
    Case("Duplicate submission", "within", "yes", "experience", S.WAITING, "duplicate"),
    Case("Repetition prevention", "medications repeated", "yes yes", "pattern", probe="repeat"),
    Case("Maximum length", "flag", "yes no", "rest", probe="limit"),
    Case("Expired previous answer", "medications repeated", "yes yes na", "med_permission med_today", probe="expired"),
    Case("Interrupted session", "flag", "yes no no", "rest movement", probe="resume"),
    Case("Cross-patient rejection", "within", "yes", "experience", S.WAITING, "foreign"),
    Case("Invalid transition", "within", "yes", "experience", S.WAITING, "transition"),
    Case("Persistence rollback", "within", "yes", "experience", S.WAITING, "rollback"),
    Case("Priority tie", "within flag", "yes yes", "rest", probe="tie"),
    Case("Finish interaction", "within", "yes finish", "experience", S.CANCELLED),
    Case("Medication permission declined", "repeated medications", "yes later", "med_permission", S.SKIPPED),
    Case("Schedule routine", "schedule schedule_result", "yes no yes", "routine difficulty"),
    Case("Private response", "within", "yes private", "experience", S.SKIPPED),
)


def expected_path(case):
    # Independent oracle for the state sequence including invitations.
    path = [S.IDLE, S.SELECTING]
    if not case.answers:
        return path + [S.COMPLETED]
    path.append(S.INVITING)
    questions = case.questions.split()
    for i, option in enumerate(case.answers.split()):
        path += [S.VALIDATING, S.PROCESSING]
        if option in ("later", "private", "skip", "finish") or (case.probe == "limit" and i) or (i == 3 and "med_permission" not in questions):
            path.append(case.end)
            break
        path.append(S.SELECTING if i == 0 else S.FOLLOW)
        if i < len(questions):
            path.extend([S.ASKING, S.WAITING])
        else:
            path.append(case.end)
    return path


def rollback_probe(session):
    with sqlite3.connect(":memory:") as conn:
        conn.execute("create table fixture (id integer primary key, payload text)")
        conn.execute("insert into fixture values (1, ?)", (json.dumps(session.payload()),))
        conn.commit()
        trial = Session.restore(json.loads(json.dumps(session.payload())))
        trial.accept(trial.request("yes"), NOW)
        try:
            with conn:
                conn.execute("update fixture set payload=?", (json.dumps(trial.payload()),))
                conn.execute("insert into fixture values (1, 'duplicate')")
        except sqlite3.IntegrityError:
            return conn.execute("select payload from fixture").fetchone()[0] == json.dumps(session.payload())
        return False


def evaluate(case):
    action = Action.VERIFY if "verification" in case.findings else (
        Action.ANOMALY if "flag" in case.findings else Action.COMPARE)
    ctx = Context(1, 3, day_of(NOW), action.value, tuple(case.findings.split()))
    if case.probe in ("repeat", "expired"):
        then = NOW - timedelta(hours=25 if case.probe == "expired" else 1)
        prior = Session.begin("prior", replace(ctx, day=day_of(then), measurement=2), then)
        for option in ("yes", "yes", "no"):
            prior.accept(prior.request(option), then)
        previous, declined, _ = previous_context([prior], SimpleNamespace(
            measurement_id=3, measured_at=NOW), NOW)
        ctx = replace(ctx, previous=previous, declined=declined)
    session = Session.begin("sample", ctx, NOW, 1 if case.probe == "limit" else 3)
    expressions = []
    verified = True
    for option in case.answers.split():
        req = session.request(option)
        if session.current != "invite":
            expressions.append(Interaction.PROCESS)
        session.accept(req, NOW)
        if case.probe == "resume" and session.current == "movement":
            session = Session.restore(json.loads(json.dumps(session.payload())))
            session.validate(session.request("finish"), NOW)
        if session.active:
            expressions.append(Interaction(session.question.expression))
    if case.probe in ("foreign", "invalid", "duplicate", "transition"):
        before = session.payload()
        try:
            if case.probe == "transition":
                session.move(S.COMPLETED, "illegal")
            else:
                invalid = {"foreign": replace(session.request("yes"), patient=99),
                           "invalid": session.request("arbitrary"), "duplicate": req}
                session.accept(invalid[case.probe], NOW)
            verified = False
        except (PermissionError, ValueError):
            verified = before == session.payload()
    if case.probe == "rollback":
        verified = rollback_probe(session)
    if case.probe == "tie":
        candidates = [replace(BANK[q], priority=50) for q in ("rest", "experience")]
        compatible = replace(ctx, findings=("within", "deviation"))
        verified = all(select(compatible, [], order)[0].id == "experience"
                       for order in (candidates, candidates[::-1]))
    if expressions and not session.active:
        expressions.append(Interaction.HISTORY if session.state == S.COMPLETED else Interaction.SKIP)
    actual = [e["event"] for e in session.transitions if e["after"] == S.ASKING]
    states = [S.IDLE]+[e["after"] for e in session.transitions]
    expected = expected_path(case)
    return dict(scenario=case.name, initial_context=asdict(ctx), expected_questions=case.questions.split(),
                actual_questions=actual, answers=[asdict(a) for a in session.answers],
                expected_transitions=expected, actual_transitions=states,
                expressions=[ExpressionController.choose(e).state for e in expressions],
                selections=session.selections, facts=session.facts, probe=case.probe,
                final_status=session.state, expected_status=case.end, reason=session.reason,
                passed=verified and states == expected and actual == case.questions.split() and session.state == case.end)


if __name__ == "__main__":
    reports = list(map(evaluate, CASES))
    print(json.dumps(reports, indent=2))
    raise SystemExit(0 if all(r["passed"] for r in reports) else 1)

