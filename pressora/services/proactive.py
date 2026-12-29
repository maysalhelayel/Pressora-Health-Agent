"""Single-writer dispatcher. No user account or timer is shared between pages."""
from uuid import uuid4
from dataclasses import replace

from sqlalchemy import text

from pressora.agent.adaptive_interaction import ENGINE, VERSION, State, day_of
from pressora.agent.health_knowledge_base import Tier
from pressora.agent.measurement_scheduler import Clock, Context, Event, Policy, dispatch, resolve
from pressora.agent.patient_memory import PatientMemory
from pressora.database.models import PatientOptions
from pressora.database.repositories import PatientProfileRepository
from pressora.services.dialogue import automatic_invitation, build_context


def follow_up_id(sessions, facts):
    """A pending session alone cannot turn a statistical flag into a reminder."""
    if not automatic_invitation(facts.findings):
        return ""
    return next((s.id for s in sessions if s.state == State.INVITING
                 and s.context == facts and s.bank == VERSION and s.engine == ENGINE), "")


class ProactiveService:
    def __init__(self, database, uid, clock=None, policy=Policy()):
        self.database, self.uid = database, uid
        self.clock, self.policy = clock or Clock(), policy
        self.session = uuid4().hex

    def send(self, event: Event, *, ready=False, resting=False, key="", valid=lambda: True):
        if not valid():
            return None, None
        with self.database.session_scope() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            profiles = PatientProfileRepository(db, self.uid).list_for_user()
            if not profiles:
                raise PermissionError("No patient profile.")
            pid = profiles[0].id
            memory = PatientMemory(db, self.uid)
            ledger = memory.proactive(pid)
            now = self.clock.now()
            dynamic = memory.get_dynamic_memory(pid, include_patterns=False, include_reasoning=False)
            slots = resolve(pid, now, memory.schedule_history(pid), dynamic.measurements)
            context = Context(ready=ready, resting=resting)
            latest = max(dynamic.measurements, key=lambda r: (r.measured_at, r.measurement_id), default=None)
            if latest and day_of(latest.measured_at) == day_of(now):
                sessions = memory.dialogues(pid)
                mid = latest.measurement_id
                try:
                    facts, report = build_context(db, memory, pid, mid, sessions, now, with_safety=True, dynamic=dynamic)
                except (ValueError, LookupError):
                    # Stale reasoning cannot authorize follow-ups or education.
                    if any(a.get("primary_message") for a in memory.safety_history(pid, [mid])):
                        context = Context(ready=False, safety=(Tier.INFORMATION,))
                else:
                    invitation = follow_up_id(sessions, facts)
                    education = next((m.message for m in report.messages if m.priority == Tier.EDUCATION), "")
                    answered = any(s.context.measurement == mid and s.state in (
                        State.SKIPPED, State.CANCELLED, State.WAITING) for s in sessions)
                    context = Context(ready=ready, resting=resting, follow=invitation,
                                      limited="limited" in facts.findings and not facts.declined and not answered and not invitation,
                                      education=education, measurement=mid,
                                      safety=tuple(m.priority for m in report.messages
                                                   if m.priority != Tier.EDUCATION))
            if not valid():
                return None, None
            options = db.get(PatientOptions,pid)
            if options:
                context = replace(context, follow=context.follow if options.invitations else "",
                                  reminders=options.reminders)
            result = dispatch(ledger, slots, now, event, self.session, context, key, self.policy)
            if not valid():
                return None, None
            memory.save_proactive(pid, ledger)
            return result, ledger.get("reminders", {}).get(key)

