"""Deterministic, foreground-only scheduling policy. All instants are aware."""
import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from pressora.agent.health_knowledge_base import Tier
from pressora.agent.pattern_models import HistoricalAnalysisContext, Settings
from pressora.agent.pattern_recognition import adherence
from pressora.agent.safety import prioritize


class Clock:
    def now(self):
        return datetime.now(UTC)


@dataclass
class ManualClock(Clock):
    instant: datetime

    def now(self):
        if self.instant.utcoffset() is None:
            raise ValueError("An aware time is required.")
        return self.instant.astimezone(UTC)

    def advance(self, **delta):
        self.instant = self.now() + timedelta(**delta)


class Event(StrEnum):
    LOGIN = "USER_LOGGED_IN"
    RESUME = "APPLICATION_RESUMED"
    UPDATE = "SCHEDULE_UPDATED"
    TICK = "CLOCK_TICK"
    SAVE = "MEASUREMENT_SAVED"
    ACCEPT = "REMINDER_ACCEPTED"
    DEFER = "REMINDER_DEFERRED"
    DISMISS = "REMINDER_DISMISSED"
    COMPLETE = "DIALOGUE_COMPLETED"
    DECLINE = "DIALOGUE_DECLINED"
    LOGOUT = "USER_LOGGED_OUT"


class Trigger(StrEnum):
    DEFERRED = "deferred"
    DUE = "scheduled"
    FOLLOW = "follow_up"
    CLOSED = "closed"
    LIMITED = "limited"
    EDUCATION = "education"


PRIORITY = {t: i for i, t in enumerate(Trigger)}
ACTIONS = {Trigger.DUE: "offer reading", Trigger.DEFERRED: "offer reading",
           Trigger.FOLLOW: "offer check-in", Trigger.CLOSED: "show schedule note",
           Trigger.LIMITED: "explain history", Trigger.EDUCATION: "show education"}


@dataclass(frozen=True)
class Policy:
    interval: float = 30
    cooldown: timedelta = timedelta(minutes=5)
    session_limit: int = 3
    max_presentations: int = 2
    recent: timedelta = timedelta(minutes=15)

    def __post_init__(self):
        if (self.interval <= 0 or self.cooldown < timedelta() or self.session_limit < 1
                or self.max_presentations not in (1, 2) or self.recent < timedelta()):
            raise ValueError("Invalid reminder policy.")


@dataclass(frozen=True)
class Slot:
    revision: str
    due: datetime
    close: datetime
    measurement: int | None
    current_revision: bool

    @property
    def key(self):
        return self.revision + "/" + self.due.isoformat()


def resolve(patient, now, revisions, readings, settings=Settings()):
    """Project windows with the existing one-use matcher, without future observations."""
    versions = sorted((v for v in revisions if v.effective_at <= now), key=lambda v: v.effective_at)
    if not versions:
        return []
    tolerance = timedelta(minutes=settings.tolerance_minutes)
    horizon = now + timedelta(days=1) + tolerance + timedelta(microseconds=1)
    ctx = HistoricalAnalysisContext(patient, versions[0].effective_at, horizon, horizon, settings)
    matches = adherence(ctx, [r for r in readings if r.measured_at <= now], versions)
    slots, index = [], 0
    for item in matches.opportunities:
        due = datetime.fromisoformat(item["due"])
        while index + 1 < len(versions) and versions[index + 1].effective_at <= due:
            index += 1
        slots.append(Slot(versions[index].effective_at.isoformat(), due, due + tolerance,
                          item["measurement_id"], index == len(versions) - 1))
    return slots


class State(StrEnum):
    PENDING = "pending"
    DUE = "due"
    PRESENTED = "presented"
    DEFERRED = "deferred"
    ACCEPTED = "accepted"
    DISMISSED = "dismissed"
    COMPLETED = "completed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


S = State
END = {S.COMPLETED, S.EXPIRED, S.CANCELLED}
EDGES = {S.PENDING: {S.DUE}, S.DUE: {S.PRESENTED},
         S.PRESENTED: {S.ACCEPTED, S.DEFERRED, S.DISMISSED},
         S.DEFERRED: {S.DUE}, S.ACCEPTED: set(), S.DISMISSED: set()}
RESPONSES = {Event.ACCEPT: S.ACCEPTED, Event.DISMISS: S.DISMISSED, Event.DEFER: S.DEFERRED}


def move(row, target, at, reason):
    before = State(row["state"])
    if before not in EDGES or target not in EDGES[before] | END:
        raise ValueError("Invalid reminder transition.")
    if target == S.COMPLETED and not row.get("measurement"):
        raise ValueError("Completion requires a match.")
    row["transitions"].append(dict(before=before, after=target, at=at, reason=reason))
    row["state"] = target
    if target in END:
        row["termination"] = reason


@dataclass(frozen=True)
class Context:
    active: bool = True
    ready: bool = True
    resting: bool = False
    follow: str = ""
    limited: bool = False
    education: str = ""
    measurement: int | None = None
    safety: tuple = ()
    reminders: bool = True


@dataclass(frozen=True)
class Candidate:
    trigger: Trigger
    key: str
    reason: str
    message: str = ""

    @property
    def action(self):
        return ACTIONS[self.trigger]


def select_action(candidates):
    return min(candidates, key=lambda c: (PRIORITY[c.trigger], c.key), default=None)


def audit(ledger, event, stamp, details):
    # Collapse consecutive identical polling decisions.
    log = ledger.setdefault("audit", [])
    if event == Event.TICK and log and log[-1]["event"] == event and log[-1]["details"] == details:
        return
    log.append(dict(event=event, at=stamp, details=details))


def dispatch(ledger, slots, now, event, session, ctx=Context(), key="", policy=Policy()):
    if now.utcoffset() is None:
        raise ValueError("An aware time is required.")
    now = now.astimezone(UTC)
    stamp = now.isoformat()
    if not isinstance(event, Event) or not session:
        raise ValueError("A typed session event is required.")
    if ledger.get("latest", "") > stamp:
        return None
    token = [session, stamp, event, key]
    if token in ledger.get("events", []):
        return None
    if not ctx.active and event != Event.LOGOUT:
        return None
    if stamp != ledger.get("latest"):
        ledger["events"] = []
    ledger["latest"] = stamp
    ledger["events"].append(token)
    rows = ledger.setdefault("reminders", {})
    current = {s.key: s for s in slots}
    for identity, row in rows.items():
        if identity != row["revision"] + "/" + row["due"]:
            raise ValueError("Reminder reference mismatch.")
        if row["state"] in END:
            continue
        slot = current.get(identity)
        if slot and slot.measurement is not None:
            row["measurement"] = slot.measurement
            move(row, S.COMPLETED, stamp, "matched observation")
        elif not slot or not slot.current_revision:
            move(row, S.CANCELLED, stamp, "schedule replaced")
        elif now > slot.close:
            move(row, S.EXPIRED, stamp, "window closed")
    if event in RESPONSES:
        row = rows.get(key)
        if (not row or row["state"] != S.PRESENTED or row["session"] != session
                or not ctx.ready or ctx.safety):
            return None
        if event == Event.DEFER:
            if row["count"] >= policy.max_presentations:
                return None
            row["deferred_until"] = (now + timedelta(minutes=15)).isoformat()
        move(row, RESPONSES[event], stamp, event)
        row["response"] = event
        audit(ledger, event, stamp, dict(key=key, response=event, state=row["state"]))
        return row["state"]

    candidates, excluded = evaluate_triggers(rows, slots, now, ctx, policy)
    return choose_and_record(ledger, candidates, excluded, now, event, session, ctx, policy)


def evaluate_triggers(rows, slots, now, ctx, policy):
    stamp = now.isoformat()
    candidates, excluded = [], {}
    day = now.astimezone(ZoneInfo(Settings().zone)).date().isoformat()
    for slot in slots:
        if not slot.current_revision or slot.measurement is not None or now < slot.due:
            continue
        if now > slot.close:
            if now - slot.close <= policy.recent and slot.key not in rows:
                candidates.append(Candidate(Trigger.CLOSED, slot.key, "recent unmatched closed slot"))
            continue
        row = rows.setdefault(slot.key, dict(state=S.PENDING, created=stamp, due=slot.due.isoformat(),
                                             revision=slot.revision, transitions=[], count=0))
        if row["state"] == S.PENDING:
            move(row, S.DUE, stamp, "schedule reached")
        if row["state"] == S.DEFERRED and row["deferred_until"] <= stamp:
            move(row, S.DUE, stamp, "requested time reached")
        if row["state"] == S.DUE and row["count"] < policy.max_presentations:
            trigger = Trigger.DEFERRED if row["count"] else Trigger.DUE
            candidates.append(Candidate(trigger, slot.key, row["transitions"][-1]["reason"]))
        else:
            excluded[slot.key] = row["state"]
    if ctx.follow:
        candidates.append(Candidate(Trigger.FOLLOW, ctx.follow, "validated pending invitation"))
    if ctx.limited:
        candidates.append(Candidate(Trigger.LIMITED, day, "insufficient history"))
    if ctx.education:
        candidates.append(Candidate(Trigger.EDUCATION, day, "released education", ctx.education))

    return candidates, excluded


def choose_and_record(ledger, candidates, excluded, now, event, session, ctx, policy):
    rows = ledger["reminders"]
    stamp = now.isoformat()
    seen = ledger.setdefault("seen", [])
    last = ledger.get("last")
    allowed = []
    for candidate in candidates:
        t = candidate.trigger
        reason = ""
        if not ctx.reminders and t in (Trigger.DUE, Trigger.DEFERRED, Trigger.CLOSED):
            reason = "reminders disabled"
        elif not ctx.ready or event in (Event.SAVE, Event.LOGOUT, Event.DECLINE, Event.COMPLETE):
            reason = "protected interaction"
        elif prioritize((*ctx.safety, Tier.ROUTINE))[0] != Tier.ROUTINE:
            reason = "safety priority"
        elif t not in (Trigger.DUE, Trigger.DEFERRED) and not ctx.resting:
            reason = "resting home only"
        elif [t, candidate.key] in seen:
            reason = "already offered"
        elif t != Trigger.DEFERRED and ledger.get("counts", {}).get(session, 0) >= policy.session_limit:
            reason = "session limit"
        elif t != Trigger.DEFERRED and last and now - datetime.fromisoformat(last) < policy.cooldown:
            reason = "cooldown"
        if reason:
            excluded[t] = reason
        else:
            allowed.append(candidate)
    chosen = select_action(allowed)
    for t in Trigger:
        if not any(c.trigger == t for c in candidates):
            excluded[t] = "no eligible evidence"
    details = dict(version="10.0", safety=list(ctx.safety), ready=ctx.ready, resting=ctx.resting, candidates=[[c.trigger, c.key, PRIORITY[c.trigger], c.reason]
                   for c in candidates], excluded=excluded, measurement=ctx.measurement,
                   selected=chosen.trigger if chosen else None, action=chosen.action if chosen else None)
    audit(ledger, event, stamp, details)
    if chosen:
        seen.append([chosen.trigger, chosen.key])
        ledger["last"] = stamp
        counts = ledger.setdefault("counts", {})
        counts[session] = counts.get(session, 0) + 1
        if chosen.trigger in (Trigger.DUE, Trigger.DEFERRED):
            row = rows[chosen.key]
            move(row, S.PRESENTED, stamp, chosen.reason)
            row.update(session=session, presented=stamp, trigger=chosen.trigger,
                       version="10.0", action=chosen.action, count=row["count"] + 1)
    return chosen


async def monitor(tick, interval):
    while True:
        await asyncio.sleep(interval)
        await asyncio.to_thread(tick)

