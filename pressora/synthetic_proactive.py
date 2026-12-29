"""Repeatable scheduling experiments. No access to the installed patient database."""
import asyncio
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from sqlalchemy import event, select

from pressora.agent.health_knowledge_base import RELEASE
from pressora.agent.measurement_scheduler import (
    Context, Event, ManualClock, dispatch, monitor, resolve,
)
from pressora.agent.pattern_models import ScheduleRevision
from pressora.agent.patient_memory import PatientMemory
from pressora.database import initialize_database
from pressora.database.models import ProactiveRecord
from pressora.database.repositories import UserRepository
from pressora.services.proactive import ProactiveService
from pressora.synthetic_safety import DATA, NOW as SAFETY_TIME, fixture
from pressora.agent.safety import evaluate

NOW = datetime(2030, 1, 10, 5, tzinfo=UTC)


@dataclass(frozen=True)
class Case:
    name: str
    trigger: str = ""
    action: str = ""
    final: str = ""
    minutes: int = 0


CASES = (
    Case("Scheduled due", "scheduled", "offer reading", "presented"),
    Case("Upcoming", minutes=-1),
    Case("Completed suppression"),
    Case("Multiple times", "scheduled", "offer reading", "presented", 120),
    Case("Accept", "scheduled", "offer reading", "accepted"),
    Case("Defer", "scheduled", "offer reading", "deferred"),
    Case("Deferred due", "deferred", "offer reading", "presented", 15),
    Case("Dismiss", "scheduled", "offer reading", "dismissed"),
    Case("Duplicate suppression", final="presented", minutes=1),
    Case("Closed", "closed", "show schedule note", minutes=31),
    Case("No schedule"),
    Case("Revision", final="cancelled", minutes=1),
    Case("Midnight", "scheduled", "offer reading", "presented", 16*60),
    Case("Resume", "scheduled", "offer reading", "presented", 5),
    Case("Expired", final="expired", minutes=31),
    Case("Measurement protection", final="due"),
    Case("Dialogue protection", final="due"),
    Case("Follow-up", "follow_up", "offer check-in"),
    Case("Declined follow-up"),
    Case("Competing triggers", "scheduled", "offer reading", "presented"),
    Case("Safety takes priority", final="due"),
    Case("Pending rule disabled", "scheduled", "offer reading", "presented"),
    Case("Patient isolation", final="isolated"),
    Case("Logout cleanup", final="stopped"),
    Case("Scheduler cancellation", final="cancelled task"),
    Case("Database failure", final="rolled back"),
    Case("Clock reversal", final="presented", minutes=-1),
    Case("Deferral beyond close", final="expired", minutes=40),
    Case("Repeated event", final="presented"),
    Case("No eligible action", minutes=-60),
    Case("Limited history", "limited", "explain history"),
    Case("Synthetic education", "education", "show education"),
    Case("Matched after acceptance", final="completed", minutes=1),
    Case("Exact closing instant", "scheduled", "offer reading", "presented", 30),
)


async def cancellation():
    ticks = []
    task = asyncio.create_task(monitor(lambda: ticks.append(1), 60))
    await asyncio.sleep(0)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    return "cancelled task" if task.cancelled() and not ticks else "unexpected tick"


def integration(name):
    if name == "Scheduler cancellation":
        return asyncio.run(cancellation())
    with TemporaryDirectory() as folder:
        db = initialize_database(Path(folder) / "synthetic.db")
        try:
            with db.session_scope() as tx:
                uid = UserRepository(tx).create("sample", "synthetic only password").id
                pid = PatientMemory(tx, uid).create_profile(age=35, sex="Female")
            service = ProactiveService(db, uid, ManualClock(NOW))
            if name == "Database failure":
                def fail(*args):
                    raise RuntimeError("injected")
                event.listen(ProactiveRecord, "before_insert", fail)
                try:
                    service.send(Event.LOGIN)
                except RuntimeError as exc:
                    if str(exc) != "injected":
                        raise
                finally:
                    event.remove(ProactiveRecord, "before_insert", fail)
                with db.session_scope() as tx:
                    if tx.scalar(select(ProactiveRecord)) is None:
                        return "rolled back"
            elif name == "Patient isolation":
                service.send(Event.LOGIN)
                with db.session_scope() as tx:
                    other = UserRepository(tx).create("second", "synthetic only password").id
                    try:
                        PatientMemory(tx, other).proactive(pid)
                    except PermissionError:
                        return "isolated"
            else:
                from pressora.ui.proactive import Foreground
                bridge = Foreground(SimpleNamespace(page=SimpleNamespace()))
                bridge.service = service
                cancelled = []
                bridge.task = SimpleNamespace(cancel=lambda: cancelled.append(True))
                bridge.stop()
                if cancelled and not bridge.task and not bridge.service:
                    return "stopped"
            return "unexpected outcome"
        finally:
            db.close()


def run(case):
    name = case.name
    clock = ManualClock(NOW)
    times = ("08:00",)
    if name == "Multiple times":
        times += ("10:00",)
    if name == "Midnight":
        times = ("00:00",)
    versions = [ScheduleRevision(NOW - timedelta(hours=1), times)]
    if name in ("No schedule", "Follow-up", "Declined follow-up", "Limited history", "Synthetic education"):
        versions = []
    readings, events = [], []
    ledger = {"patient": 1}
    context = Context(resting=True)
    selected = None

    def send(event, ctx=context, key=""):
        slots = resolve(1, clock.now(), versions, readings)
        decision = dispatch(ledger, slots, clock.now(), event, "sample", ctx, key)
        events.append(dict(at=clock.now().isoformat(), event=event, context=asdict(ctx),
                           opportunities=[asdict(s) for s in slots], response=key))
        return decision

    if name in ("Patient isolation", "Logout cleanup", "Scheduler cancellation", "Database failure"):
        final = integration(name)
    else:
        if name in ("Accept", "Defer", "Deferred due", "Dismiss", "Duplicate suppression",
                    "Revision", "Expired", "Clock reversal", "Deferral beyond close",
                    "Repeated event", "Matched after acceptance"):
            if name == "Deferral beyond close":
                clock.advance(minutes=25)
            selected = send(Event.TICK)
            if name in ("Defer", "Deferred due", "Deferral beyond close"):
                send(Event.DEFER, key=selected.key)
            elif name in ("Accept", "Matched after acceptance"):
                send(Event.ACCEPT, key=selected.key)
            elif name == "Dismiss":
                send(Event.DISMISS, key=selected.key)
        if name == "Resume":
            send(Event.TICK, Context(active=False))
        if name == "Revision":
            versions.append(ScheduleRevision(NOW + timedelta(seconds=10), ("14:00",)))
        if name in ("Completed suppression", "Matched after acceptance"):
            readings.append(SimpleNamespace(measured_at=NOW, measurement_id=17))
        if name in ("Measurement protection", "Dialogue protection"):
            context = Context(ready=False)
        if name in ("Follow-up", "Competing triggers"):
            context = Context(resting=True, follow="invitation", limited=True)
        if name == "Limited history":
            context = Context(resting=True, limited=True)
        if name == "Synthetic education":
            context = Context(resting=True, education="Synthetic text")
        if name in ("Safety takes priority", "Pending rule disabled"):
            catalog = fixture() if name == "Safety takes priority" else RELEASE
            report = evaluate(catalog, DATA, SAFETY_TIME)
            context = Context(safety=tuple(m.priority for m in report.messages))
        if name == "Declined follow-up":
            send(Event.DECLINE, Context(follow="declined"))
        clock.instant = NOW + timedelta(minutes=case.minutes)
        if name not in ("Accept", "Defer", "Dismiss"):
            selected = send({"Resume": Event.RESUME, "Revision": Event.UPDATE,
                             "Matched after acceptance": Event.SAVE}.get(name, Event.TICK), context)
        rows = list(ledger.get("reminders", {}).values())
        final = rows[-1]["state"] if rows else ""
    actual = [selected.trigger if selected else "", selected.action if selected else "", final]
    expected = [case.trigger, case.action, case.final]
    return dict(scenario=name, initial=dict(patient=1, clock=NOW.isoformat(), times=versions[0].times if versions else ()),
                events=events, expected_trigger=case.trigger, actual_trigger=actual[0],
                expected_action=case.action, actual_action=actual[1], expected_outcome=case.final,
                outcome=final, trace=ledger, passed=actual == expected)


if __name__ == "__main__":
    results = list(map(run, CASES))
    print(json.dumps(results, indent=2, default=str))
    raise SystemExit(0 if all(r["passed"] for r in results) else 1)

