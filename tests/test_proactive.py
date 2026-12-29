"""Synthetic, clock-controlled reminder regressions."""
from datetime import timedelta
from types import SimpleNamespace

import pytest

from pressora.agent.measurement_scheduler import (
    Context, Event, ManualClock, Policy, S, Trigger, dispatch, move, resolve,
)
from pressora.agent.pattern_models import ScheduleRevision
from pressora.agent.patient_memory import PatientMemory
from pressora.database import initialize_database
from pressora.database.models import ScheduleRevisionRecord
from pressora.database.repositories import UserRepository
from pressora.services.proactive import ProactiveService
from pressora.synthetic_proactive import CASES, NOW, run


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_experiment(case):
    assert run(case)["passed"]


def slots(now=NOW, observations=()):
    revisions = [ScheduleRevision(NOW - timedelta(hours=2), ("08:00", "08:02"))]
    return resolve(1, now, revisions, observations)


def test_overlap_and_one_use():
    readings = [SimpleNamespace(measured_at=NOW - timedelta(minutes=28), measurement_id=9)]
    first, second = slots(observations=readings)[:2]
    assert first.measurement == 9 and second.measurement is None
    assert second.due - first.due == timedelta(minutes=2)
    assert first.close == NOW + timedelta(minutes=30)


def test_guards_and_clock():
    with pytest.raises(ValueError):
        ManualClock(NOW.replace(tzinfo=None)).now()
    with pytest.raises(ValueError):
        Policy(max_presentations=3)
    for before, after in ((S.PENDING, S.ACCEPTED), (S.ACCEPTED, S.COMPLETED),
                          (S.EXPIRED, S.PRESENTED), (S.DISMISSED, S.DEFERRED)):
        with pytest.raises(ValueError):
            move(dict(state=before), after, NOW.isoformat(), "invalid")


def test_session_limits_and_cooldown():
    ledger = {}
    policy = Policy(session_limit=1)
    first = dispatch(ledger, slots(), NOW, Event.LOGIN, "one", policy=policy)
    assert first.trigger == Trigger.DUE
    assert dispatch(ledger, slots(), NOW, Event.DISMISS, "one", key=first.key) == S.DISMISSED
    later = NOW + timedelta(minutes=2)
    assert not dispatch(ledger, slots(later), later, Event.TICK, "two", policy=policy)
    later += timedelta(minutes=5)
    assert not dispatch(ledger, slots(later), later, Event.TICK, "one", policy=policy)
    assert dispatch(ledger, slots(later), later, Event.TICK, "two", policy=policy).key != first.key


def test_persistent_deferral_and_stale_response(tmp_path):
    db = initialize_database(tmp_path / "sample.db")
    try:
        with db.session_scope() as tx:
            uid = UserRepository(tx).create("person", "synthetic only password").id
            pid = PatientMemory(tx, uid).create_profile(age=32, sex="Female")
            tx.add(ScheduleRevisionRecord(patient_id=pid, times=["08:00"], effective_at=NOW - timedelta(hours=1)))
        clock = ManualClock(NOW)
        service = ProactiveService(db, uid, clock)
        choice, _ = service.send(Event.LOGIN, ready=True)
        state, _ = service.send(Event.DEFER, ready=True, key=choice.key)
        assert state == S.DEFERRED
        service.send(Event.LOGOUT)
        new = ProactiveService(db, uid, clock)
        clock.advance(minutes=14)
        assert new.send(Event.LOGIN, ready=True)[0] is None
        clock.advance(minutes=1)
        assert new.send(Event.RESUME, ready=True)[0].trigger == Trigger.DEFERRED
        assert not service.send(Event.DISMISS, ready=True, key=choice.key)[0]
        assert not new.send(Event.DEFER, ready=True, key=choice.key)[0]
        assert new.send(Event.DISMISS, ready=True, key=choice.key)[0] == S.DISMISSED
        clock.advance(minutes=1)
        assert not new.send(Event.TICK, ready=True)[0]
        with db.session_scope() as tx:
            row = PatientMemory(tx, uid).proactive(pid)["reminders"][choice.key]
            assert row["count"] == 2 and row["state"] == S.DISMISSED
    finally:
        db.close()


def test_protected_boundary_rechecks_before_showing():
    ledger = {}
    assert not dispatch(ledger, slots(), NOW, Event.LOGIN, "one", Context(ready=False))
    reading = SimpleNamespace(measured_at=NOW, measurement_id=9)
    assert not dispatch(ledger, slots(observations=[reading]), NOW, Event.RESUME, "one")
    assert next(iter(ledger["reminders"].values()))["state"] == S.COMPLETED



def test_monitor_single_task_and_stale_callback():
    from pressora.ui.proactive import Foreground

    callbacks, cancelled, signals = [], [], []

    def schedule(fn, tick, interval):
        assert interval == 30
        callbacks.append(tick)
        return SimpleNamespace(cancel=lambda: cancelled.append(True))

    page = SimpleNamespace(run_task=schedule)
    bridge = Foreground(SimpleNamespace(page=page))
    bridge.service = SimpleNamespace(send=lambda e: signals.append(e))
    bridge.send = lambda e: signals.append(e)
    bridge.watch()
    bridge.watch()
    assert len(callbacks) == 1
    bridge.activate(False)
    bridge.activate(True)
    assert len(callbacks) == 2 and cancelled == [True]
    callbacks[0]()
    callbacks[1]()
    bridge.stop()
    callbacks[1]()
    assert signals == [Event.RESUME, Event.TICK, Event.LOGOUT]
    assert len(cancelled) == 2


def test_revision_and_time_boundary():
    earlier = ScheduleRevision(NOW - timedelta(days=1), ("08:00",))
    newer = ScheduleRevision(NOW, ("08:05",))
    values = resolve(1, NOW, [earlier, newer], [])
    assert all(s.due != NOW for s in values)
    assert any(s.due == NOW + timedelta(minutes=5) and s.current_revision for s in values)


def test_recent_closed_only_once():
    ledger = {}
    now = NOW + timedelta(minutes=31)
    context = Context(resting=True)
    item = dispatch(ledger, slots(now), now, Event.LOGIN, "a", context)
    assert item.trigger == Trigger.DUE
    later = NOW + timedelta(hours=3)
    assert dispatch(ledger, slots(later), later, Event.RESUME, "a", context) is None
