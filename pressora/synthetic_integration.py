"""Executable, isolated cross-service acceptance ledger. No application database access."""
from dataclasses import asdict, replace
from datetime import timedelta
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from pypdf import PdfReader
from sqlalchemy import event, select

from pressora.agent.data_models import MeasurementInput
from pressora.agent.health_reports import Kind, Request
from pressora.agent.measurement_scheduler import Event, ManualClock
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.safety import evaluate
from pressora.database import initialize_database
from pressora.database.base import utc_now
from pressora.database.models import SafetyRecord, ScheduleRevisionRecord
from pressora.services.authentication import AuthenticationService
from pressora.services.dialogue import DialogueService
from pressora.services.measurements import MeasurementService, MeasurementValidationError
from pressora.services.patterns import PatternService
from pressora.services.proactive import ProactiveService
from pressora.services.reports import ReportService
from pressora.synthetic_anomalies import fixture
from pressora.synthetic_patterns import synthetic
from pressora.synthetic_performance import account, AT
from pressora.synthetic_safety import fixture as release, NOW, DATA
from pressora.ui.reports import preview_expression
from pressora.ui.expressions import ExpressionController, Interaction

SAVE = "perceive evaluate_measurement analyze detect infer assess"
CASES = (
    ("First registration", 1, "saved", "limited", SAVE),
    ("Returning patient", 2, "saved", "comparable", SAVE),
    ("Missing targets", 3, "saved", "target_gap", SAVE),
    ("Partial target", 1, "saved", "partial", SAVE),
    ("All targets", 3, "saved", "within", SAVE),
    ("Inclusive boundaries", 3, "saved", "within", SAVE),
    ("Invalid number", 0, "rejected", "", "validate_measurement_input"),
    ("Inconsistent pressure", 0, "rejected", "", "validate_measurement_input"),
    ("Historical exclusion", 2, "reviewed", "", "review analyze detect"),
    ("Short moving average", 0, "reviewed", "", "review moving_average"),
    ("Increasing", "INCREASING", "reviewed", "", "review trend"),
    ("Decreasing", "DECREASING", "reviewed", "", "review trend"),
    ("Stable", "APPROXIMATELY_STABLE", "reviewed", "", "review trend"),
    ("Weak fit", "WEAK_LINEAR_FIT", "reviewed", "", "review trend"),
    ("Population spread", 30, "reviewed", "", "review variability"),
    ("Paired times", 10, "reviewed", "", "review temporal"),
    ("Repeated deviation", 3, "saved", "review_run", SAVE),
    ("Short forest", None, "reviewed", "", "analyze detect"),
    ("Central holdout", 1, "reviewed", "", "analyze detect"),
    ("Distant holdout", -1, "reviewed", "", "analyze detect"),
    ("Strict holdout", [64, False], "reviewed", "", "detect build_dataset"),
    ("Future excluded", 1, "reviewed", "", "review analyze"),
    ("Multi-step inference", True, "saved", "combined_history", SAVE),
    ("Compatible findings", True, "saved", "deviation limited", SAVE),
    ("Rest branch", "movement", "WAITING_FOR_ANSWER", "deviation", "offer accept select"),
    ("Medication permission", "med_today", "WAITING_FOR_ANSWER", "repeated", "offer accept select"),
    ("Decline", 0, "SKIPPED", "", "offer accept"),
    ("Resume interrupted question", "rest", "WAITING_FOR_ANSWER", "", "offer resume"),
    ("Scheduled reminder", 1, "presented", "", "resolve dispatch"),
    ("Deferred reminder", 2, "presented", "", "dispatch move"),
    ("Duplicate reminder", 1, "presented", "", "resolve dispatch"),
    ("Entry blocks reminder", 0, "due", "", "dispatch evaluate_triggers"),
    ("Production rule disabled", 0, "saved", "", SAVE),
    ("Test-only safety priority", "SERIOUS", "synthetic", "", "assess evaluate choose"),
    ("Patient report", 1, "preview", "", "generate build analyze"),
    ("Professional PDF", True, "exported", "", "generate render"),
    ("Frozen preview", [1, 2], "unchanged", "", "generate render"),
    ("Foreign report refused", 0, "denied", "", "generate pdf"),
    ("Database reopen", 1, "recovered", "", "login get_dynamic_memory"),
    ("Audit write failure and retry", [0, 1], "recovered", "", "assess record_with_reasoning"),
    ("Within targets and flagged", "C02", "saved", "within_flagged", SAVE),
    ("Schedule-backed question", "routine", "WAITING_FOR_ANSWER", "schedule", "offer select"),
    ("Report includes self-report", 1, "preview", "deviation", "answer generate circumstances"),
    ("Closed window after dismissal", [0, 1], "expired", "", "dispatch adherence"),
)


def run(index):
    title, expected, final, required, modules = CASES[index-1]
    observed, steps, inputs, facts = [], [], [], []
    actual = state = pose = action = failure = None
    bounds = (100, 120, None, None, None, None)
    if index == 3:
        bounds = (None,)*6
    if index == 4:
        bounds = (100, None, None, None, None, None)
    if index in (5, 6, 41):
        bounds = (100, 200, 60, 105, 60, 140)
    counts = {}
    started = utc_now()
    def profile(frame, event_type, arg):
        module = frame.f_globals.get("__name__", "")
        if event_type == "call" and module.startswith("pressora."):
            key = module + "." + frame.f_code.co_name
            if key not in observed and not frame.f_code.co_name.startswith(("_", "<")):
                observed.append(key)

    prior = sys.getprofile()
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "integration.db"
        db = initialize_database(path)
        try:
            sys.setprofile(profile)
            uid, pid, secret = account(db, bounds=bounds, medication=index == 26)
            auth = AuthenticationService(db)
            assert auth.login("research", secret).user_id == uid
            service = MeasurementService(db, uid)
            reports = ReportService(db, uid)
            dialogue = DialogueService(db, uid)

            def memory():
                with db.session_scope() as tx:
                    return PatientMemory(tx, uid).get_dynamic_memory(pid, include_patterns=False)

            def save(values=(118, 80, 75), at=None):
                nonlocal facts, pose, action
                result = service.record_with_reasoning(MeasurementInput(*values), measured_at=at)
                inputs.append([values, result.reasoning.timestamp])
                facts = [f.conclusion.key for f in result.reasoning.trace]
                action = result.reasoning.decision.primary
                pose = ExpressionController.choose(Interaction.COMPLETE, result.reasoning,
                                                   result.evaluation, result.safety).state
                steps.append([result.evaluation.measurement_id, action, pose])
                return result

            def seed(rows):
                with db.session_scope() as tx:
                    owned = PatientMemory(tx, uid)
                    for r in rows:
                        inputs.append([[r.systolic, r.diastolic, r.heart_rate], r.measured_at.isoformat()])
                        owned.record_measurement(pid, systolic=r.systolic, diastolic=r.diastolic,
                                                 heart_rate=r.heart_rate, measured_at=r.measured_at)

            if index in (29, 30, 31, 32, 42, 44):
                with db.session_scope() as tx:
                    tx.scalar(select(ScheduleRevisionRecord)).effective_at = (
                        started-timedelta(days=2) if index == 42 else AT-timedelta(hours=1))
            if 9 <= index <= 16 or 18 <= index <= 22:
                names = ("insufficient", "increasing", "decreasing", "constant", "high_variability",
                         "high_variability", "morning_evening")
                if 10 <= index <= 16:
                    rows = synthetic(names[index-10]).measurements
                elif index == 22:
                    row = synthetic("insufficient").measurements[0]
                    rows = (row, replace(row, measured_at=started+timedelta(days=1)))
                else:
                    rows = fixture(count=29 if index == 18 else 64, contaminated=index == 9,
                                   query=(200,105,140) if index == 20 else (118,76,72)).measurements
                seed(rows)
                report = PatternService(db, uid).review()
                a = report.anomaly
                actual = {9: len(report.excluded_history), 10: len(report.averages[0].points),
                          15: report.variability[0].statistics.get("standard_deviation"),
                          18: a.score, 19: a.prediction, 20: a.prediction,
                          21: [len(a.training_ids), a.candidate_id in a.training_ids],
                          22: len(report.history)}.get(index, report.trends[0].direction)
                if index == 16:
                    actual = report.temporal[0].differences[0]["mean_delta"]
                pose, action, state = ExpressionController.trends(report).state, "review trends", "reviewed"
            elif index in (7, 8):
                values = ("bad",80,75) if index == 7 else (25,88,75)
                inputs.append([values, started.isoformat()])
                try:
                    save(values)
                except MeasurementValidationError:
                    actual, state, action = len(memory().measurements), "rejected", "correct"
                    pose = ExpressionController.choose(Interaction.CORRECT).state
            elif index in (29,30,31,32,44):
                clock = ManualClock(AT)
                scheduler = ProactiveService(db, uid, clock)
                def send(e, key=""):
                    inputs.append([e, clock.now().isoformat()])
                    return scheduler.send(e, ready=index != 32, key=key)
                choice, _ = send(Event.LOGIN)
                if index == 30:
                    send(Event.DEFER, choice.key)
                    clock.advance(minutes=15)
                    choice, _ = send(Event.TICK)
                if index == 31:
                    assert send(Event.LOGIN)[0] is None
                if index == 44:
                    send(Event.DISMISS, choice.key)
                    clock.advance(minutes=31)
                    send(Event.TICK)
                with db.session_scope() as tx:
                    row = next(iter(PatientMemory(tx, uid).proactive(pid)["reminders"].values()))
                actual, state, steps = row["count"], row["state"], row["transitions"]
                if index == 44:
                    routine = PatternService(db, uid).review(start=AT-timedelta(hours=1), end=clock.now()).adherence
                    actual = [routine.completed, routine.missed]
                action = choice.action if choice else None
                pose = ExpressionController.choose(Interaction.FOLLOW_UP).state if choice else None
                if index == 44:
                    action, pose = "dismiss", ExpressionController.choose(Interaction.SKIP).state
            else:
                if index == 2:
                    save()
                    auth.login("research", secret)
                if index in (17,23,26):
                    save((125,80,75), started-timedelta(days=2))
                    save((130,80,75), started-timedelta(days=1))
                if index == 41:
                    seed(fixture().measurements[:-1])
                if index == 40:
                    def fail(*args):
                        raise RuntimeError("synthetic write")
                    event.listen(SafetyRecord, "before_insert", fail)
                    try:
                        save()
                    except RuntimeError:
                        before = len(memory().measurements)
                    finally:
                        event.remove(SafetyRecord, "before_insert", fail)
                values = (100,60,140) if index == 6 else (200,105,140) if index == 41 else (
                    (135,80,75) if index in (17,23,24,25,26,28,43) else (118,80,75))
                result = save(values)
                mid = result.evaluation.measurement_id
                state = "saved"
                actual = len(memory().measurements)
                if 3 <= index <= 6:
                    status = {3:"TARGET_NOT_SPECIFIED",4:"WITHIN_SPECIFIED_BOUND"}.get(index,"WITHIN_TARGET")
                    actual = sum(getattr(result.evaluation, k).status.value == status
                                 for k in ("systolic","diastolic","heart_rate"))
                if index == 17:
                    actual = PatternService(db, uid).review().targets[0].runs[0]["count"]
                if index == 23:
                    actual = facts.index("comparable") < facts.index("review_run") < facts.index("combined_history")
                if index == 24:
                    actual = bool(result.reasoning.decision.secondary)
                if index in (25,26,27,28,42,43):
                    item = dialogue.offer(mid)
                    for option in {25:["yes","no"],26:["yes","yes"],27:["later"],43:["yes","yes"]}.get(index, ["yes"]):
                        inputs.append([item.current, option])
                        item = dialogue.answer(item.request(option))
                    if index == 28:
                        item = DialogueService(db,uid).resume(item.id)
                    state, steps = item.state, item.transitions
                    actual = item.current if item.active else len(item.facts)
                    action = item.current or item.reason
                    pose = ExpressionController.choose(Interaction(item.question.expression)
                            if item.active else Interaction.SKIP if index == 27 else Interaction.HISTORY).state
                if index == 33:
                    actual = len(result.safety.messages)
                if index == 34:
                    safety = evaluate(release(), DATA, NOW)
                    pose = ExpressionController.choose(Interaction.COMPLETE, safety=safety).state
                    actual, action, state = pose, safety.lead.message, "synthetic"
                if index in (35,36,37,38,43):
                    from pressora.agent.health_reports import Consent
                    snapshot = reports.generate(Request(Kind.DOCTOR if index == 36 else Kind.PATIENT,
                                                        consent=Consent(answers=index==43)))
                    data = snapshot.read(pid)
                    state, actual = "preview", len(data["answers"]) if index == 43 else data["eligible"]
                    action, pose = "preview", preview_expression(data)
                    if index == 36:
                        pdf = reports.pdf(snapshot)
                        actual = data["title"] in PdfReader(BytesIO(pdf)).pages[0].extract_text()
                        state, action, pose = "exported", "PDF created in memory", preview_expression(data)
                    if index == 37:
                        content = reports.pdf(snapshot)
                        save()
                        actual = [snapshot.read(pid)["eligible"],len(memory().measurements)]
                        state = "unchanged" if reports.pdf(snapshot)==content else "changed"
                    if index == 38:
                        other, _, _ = account(db, name="second")
                        try:
                            ReportService(db,other).pdf(snapshot)
                        except PermissionError:
                            actual, state, action, pose = 0, "denied", "deny", None
                if index == 39:
                    db.close()
                    db = initialize_database(path)
                    AuthenticationService(db).login("research",secret)
                    actual, state = len(memory().measurements), "recovered"
                if index == 40:
                    actual, state = [before, len(memory().measurements)], "recovered"
                if index == 41:
                    actual = result.reasoning.decision.selected_rule
            mem = memory()
            counts = dict(readings=len(mem.measurements), evaluations=len(mem.measurement_evaluations),
                          reasoning=len(mem.reasoning_results), safety=len(mem.safety_audits),
                          dialogues=len(mem.dialogues))
        except Exception as exc:
            failure = type(exc).__name__
        finally:
            sys.setprofile(prior)
            db.close()
    missing = sorted(set(modules.split()) - {s.split(".")[-1] for s in observed})
    absent = sorted(set(required.split())-set(facts))
    if not failure and (missing or absent or actual != expected or state != final):
        failure = f"Missing calls {missing}, missing facts {absent}, outcome {actual} / {state}"
    return dict(id=index, scenario=title, started=started.isoformat(),
                initial=dict(patient=1, bounds=bounds, medication=index==26, scheduled="08:00 Asia/Amman"),
                inputs=inputs, expected_calls=modules.split(), observed_calls=observed,
                expected=expected, actual=actual, required_facts=required.split(), derived_facts=facts,
                steps=steps, selected_action=action, expression=pose, persistence=counts,
                expected_state=final, actual_state=state, passed=not failure, failure=failure)


if __name__ == "__main__":
    results = [run(i) for i in range(1,len(CASES)+1)]
    print(json.dumps(results, indent=2, default=str))
    raise SystemExit(0 if all(r["passed"] for r in results) else 1)

