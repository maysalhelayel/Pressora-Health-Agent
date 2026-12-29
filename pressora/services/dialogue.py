"""Authenticated, transaction-scoped dialogue commands."""
from dataclasses import asdict
from datetime import datetime
from hashlib import sha256
import json
from uuid import uuid4

from sqlalchemy import select, text

from pressora.agent.adaptive_interaction import (
    BANK, ENGINE, VERSION, Context, Request, Session, State, day_of,
)
from pressora.services.safety import assess
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.reasoning import Evidence, ReasoningResult, Scope
from pressora.agent.reasoning_evidence import matches_evaluation
from pressora.database.base import utc_now
from pressora.database.models import DialogueRecord, ReasoningRecord
from pressora.database.repositories import PatientProfileRepository


INVITATION_POLICY = "13.0"


def automatic_invitation(findings):
    """Gate unsolicited offers only. Existing consented sessions keep their question bank."""
    keys = set(findings)
    if "flag" not in keys:
        return True
    independent = {"verification", "deviation", "repeated", "time_pattern", "rise", "fall"}
    return bool(keys & independent or {"schedule", "schedule_result"} <= keys)


def resumed_ids(memory, patient, now):
    return {event["decline"] for event in memory.proactive(patient).get("check_in_resumes", [])
            if event["day"] == day_of(now) and datetime.fromisoformat(event["at"]) <= now}


def current_pause(sessions, resumed, now):
    declines = [(answer.timestamp, item.id) for item in sessions for answer in item.answers
                if answer.option == "later" and item.id not in resumed
                and day_of(datetime.fromisoformat(answer.timestamp)) == day_of(now)
                and datetime.fromisoformat(answer.timestamp) <= now]
    return max(declines)[1] if declines else None


def save_attempt(record, item):
    """Keep one current session per measurement and retain closed attempts verbatim."""
    previous = dict(record.payload)
    prior = previous.pop("prior_attempts", [])
    if record.id != item.id:
        prior = [*prior, previous]
        record.id = item.id
    record.payload = {**item.payload(), **({"prior_attempts": prior} if prior else {})}


def previous_context(sessions, current, now, resumed=frozenset()):
    answered, references = set(), []
    declined = False
    for item in sessions:
        same = item.context.measurement == current.measurement_id
        if same and item.id not in resumed:
            continue
        for answer in item.answers:
            stamp = datetime.fromisoformat(answer.timestamp)
            if stamp > now or (not same and stamp > current.measured_at) or day_of(stamp) != day_of(now):
                continue
            q = BANK.get(answer.question)
            if not q or q.version != answer.version:
                continue
            references.append([item.id, answer.question, answer.kind, answer.timestamp])
            if (q.validity == "day" or answer.option in ("skip", "private")
                    or (same and q.id != "invite" and answer.option != "later")):
                answered.add(q.id)
            if answer.option == "later" and item.id not in resumed:
                declined = True
    return tuple(sorted(answered)), declined, references


def build_context(db, memory, patient, mid, sessions, now, *, with_safety=False, dynamic=None):
    static = memory.get_static_memory(patient)
    if dynamic is None:
        dynamic = memory.get_dynamic_memory(patient, include_patterns=False, include_reasoning=False)
    if not static or not dynamic or not dynamic.measurements:
        raise LookupError("No current reading.")
    current = max(dynamic.measurements, key=lambda r: (r.measured_at, r.measurement_id))
    if (mid != current.measurement_id or current.consistency_flag or current.measured_at > now
            or day_of(current.measured_at) != day_of(now)):
        raise ValueError("Reading is no longer current.")
    from pressora.database.models import ReadingRevision
    if db.scalar(select(ReadingRevision.id).where(ReadingRevision.patient_id == patient,
                  ReadingRevision.changed_at >= current.created_at).limit(1)):
        raise ValueError("History changed since this interaction.")
    row = db.scalar(select(ReasoningRecord).where(
        ReasoningRecord.patient_id == patient, ReasoningRecord.measurement_id == mid
    ).order_by(ReasoningRecord.id.desc()))
    if not row:
        raise LookupError("Missing decision.")
    trace = ReasoningResult.verified(row, Scope(patient, mid), now)
    if current.measured_at > row.generated_at:
        raise ValueError("Outdated reasoning.")
    facts = {f.key: f for f in trace.initial}
    saved = next((e for e in dynamic.measurement_evaluations if e.measurement_id == mid), None)
    if (not saved or not matches_evaluation(current, saved.result, static)
            or "comparison" not in facts or facts["comparison"].source != f"evaluation:{saved.evaluation_id}"
            or json.loads(facts["reading"].value) != json.loads(json.dumps(asdict(current), default=str))):
        raise ValueError("Unverified reading.")
    earlier = [r for r in dynamic.baseline_measurements if r.measured_at < current.measured_at]
    if "eligible_history" in facts:
        archived = json.loads(facts["eligible_history"].value)
        if archived != json.loads(json.dumps([asdict(r) for r in earlier], default=str)):
            raise ValueError("History changed.")
    meds = [m.medication_name for m in static.medications]
    if meds != json.loads(facts["medications"].value):
        raise ValueError("Medication context changed.")
    flags = {s.conclusion.key for s in trace.trace}
    safety = assess(memory, patient, mid, trace, now, dynamic)
    if safety.lead:
        flags.add("safety_hold")
    if meds:
        flags.add("medications")
    # H05 describes closed opportunities. The profile separately establishes a live schedule.
    if "schedule" in flags:
        flags.remove("schedule")
        if json.loads(facts["schedule_revisions"].value) == json.loads(json.dumps(
                [asdict(v) for v in memory.schedule_history(patient) if v.effective_at <= current.measured_at],
                default=str)):
            flags.add("schedule_result")
    if any(s.enabled for s in static.schedules):
        flags.add("schedule")
    resumed = resumed_ids(memory, patient, now)
    previous, declined, references = previous_context(sessions, current, now, resumed)
    evidence = dict(
        reasoning_id=row.id, signature=row.signature, selected_rule=trace.decision.selected_rule,
        measurement=[current.systolic, current.diastolic, current.heart_rate],
        eligible_ids=[r.measurement_id for r in earlier], evaluation_id=saved.evaluation_id,
        available={k: f.status.value for k, f in facts.items() if f.status != Evidence.AVAILABLE},
        prior_responses=references, source="validated_record",
        profile_revision=sha256(json.dumps(asdict(static), sort_keys=True, default=str).encode()).hexdigest(),
        evidence_keys=sorted(facts),
    )
    if safety.messages:
        evidence["safety_messages"] = [[m.rule, m.version] for m in safety.messages]
    context = Context(patient, mid, day_of(now), trace.decision.primary.value,
                   tuple(sorted(flags)), evidence, previous, declined)
    return (context, safety) if with_safety else context


class DialogueService:
    def __init__(self, database, user_id, limit=3):
        self.database, self.user_id, self.limit = database, user_id, limit

    def offer(self, measurement_id, *, automatic=False):
        return self._command(measurement_id, automatic=automatic)

    def resume(self, session_id):
        return self._command(None, sid=session_id)

    def answer(self, request: Request):
        return self._command(request.measurement, request.session, request)

    def pause_id(self):
        with self.database.session_scope() as db:
            profile = next(iter(PatientProfileRepository(db, self.user_id).list_for_user()), None)
            if not profile:
                return None
            memory = PatientMemory(db, self.user_id)
            now = utc_now()
            return current_pause(memory.dialogues(profile.id), resumed_ids(memory, profile.id, now), now)

    def resume_check_ins(self, expected):
        """Lift only the displayed pause. Return the current candidate for the usual offer path."""
        with self.database.session_scope() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            profile = next(iter(PatientProfileRepository(db, self.user_id).list_for_user()), None)
            if not profile:
                raise PermissionError("No patient profile.")
            memory = PatientMemory(db, self.user_id)
            pid = profile.id
            now = utc_now()
            sessions = memory.dialogues(pid)
            if not expected or expected != current_pause(sessions, resumed_ids(memory, pid, now), now):
                raise ValueError("This pause is no longer current.")
            ledger = memory.proactive(pid)
            ledger.setdefault("check_in_resumes", []).append(
                dict(day=day_of(now), at=now.isoformat(), decline=expected, source="patient"))
            memory.save_proactive(pid, ledger)
            dynamic = memory.get_dynamic_memory(pid, include_patterns=False, include_reasoning=False)
            latest = max(dynamic.measurements, key=lambda r: (r.measured_at, r.measurement_id), default=None)
            if (latest and not latest.consistency_flag and latest.measured_at <= now
                    and day_of(latest.measured_at) == day_of(now)):
                return latest.measurement_id
            return None

    def pending(self):
        with self.database.session_scope() as db:
            profiles = PatientProfileRepository(db, self.user_id).list_for_user()
            if not profiles:
                return None
            memory = PatientMemory(db, self.user_id)
            sessions = memory.dialogues(profiles[0].id)
            item = next((s for s in reversed(sessions) if s.active), None)
            if not item:
                return None
            try:
                ctx = build_context(db, memory, profiles[0].id, item.context.measurement, sessions, utc_now())
            except (ValueError, LookupError):
                return None
            return item if ctx == item.context and item.engine == ENGINE and item.bank == VERSION else None

    def _command(self, mid, sid=None, request=None, *, automatic=False):
        with self.database.session_scope() as db:
            # Acquire the SQLite writer reservation before reading the active question.
            db.execute(text("BEGIN IMMEDIATE"))
            profiles = PatientProfileRepository(db, self.user_id).list_for_user()
            if not profiles:
                raise PermissionError("No patient profile.")
            patient = profiles[0].id
            memory = PatientMemory(db, self.user_id)
            sessions = memory.dialogues(patient)
            if sid is not None:
                item = next((s for s in sessions if s.id == sid), None)
                if not item or not item.active:
                    raise ValueError("Dialogue unavailable.")
                if request and request.patient != patient:
                    raise PermissionError("Wrong patient.")
                mid = item.context.measurement
            elif request is not None:
                raise ValueError("Missing session.")
            else:
                item = next((s for s in reversed(sessions) if s.context.measurement == mid), None)
            now = utc_now()
            from pressora.database.models import PatientOptions
            options = db.get(PatientOptions,patient)
            if automatic and options and not options.invitations:
                return None
            context = build_context(db, memory, patient, mid, sessions, now)
            replacing = None
            if (item and not request and sid is None and not item.active and not context.declined
                    and (item.id in resumed_ids(memory, patient, now)
                         or (item.context.declined and item.reason == "no eligible question"))):
                replacing = db.get(DialogueRecord, item.id)
                item = None
            if automatic and not item and not automatic_invitation(context.findings):
                return None
            if not item:
                for old in sessions:
                    if old.active:
                        old.move(State.CANCELLED, "superseded by new reading")
                        save_attempt(db.get(DialogueRecord, old.id), old)
                item = Session.begin(uuid4().hex, context, now, self.limit)
                if replacing is not None:
                    save_attempt(replacing, item)
                else:
                    db.add(DialogueRecord(id=item.id, patient_id=patient, measurement_id=mid,
                                          payload=item.payload()))
            else:
                if context != item.context or item.bank != VERSION or item.engine != ENGINE:
                    raise ValueError("Check-in context changed.")
                if request:
                    item.accept(request, now)
                    save_attempt(db.get(DialogueRecord, item.id), item)
                elif item.active:
                    item.validate(item.request("finish"), now)
            return item

