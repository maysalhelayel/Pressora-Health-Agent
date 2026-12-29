"""Authenticated report collection. No report or derived model is written to memory."""
from dataclasses import replace

from sqlalchemy import text

from pressora.agent.health_reports import build
from pressora.agent.patient_memory import PatientMemory
from pressora.database.base import utc_now
from pressora.database.repositories import PatientProfileRepository


class ReportService:
    def __init__(self, database, user_id):
        self.database, self.user_id = database, user_id

    def generate(self, request):
        with self.database.session_scope() as db:
            db.execute(text("BEGIN"))
            profiles = PatientProfileRepository(db, self.user_id).list_for_user()
            if not profiles or not profiles[0].onboarding_completed:
                raise PermissionError("A completed profile is required.")
            pid = profiles[0].id
            now = utc_now()
            memory = PatientMemory(db, self.user_id)
            static = memory.get_static_memory(pid)
            dynamic = memory.get_dynamic_memory(pid, include_patterns=False, include_reasoning=False)
            if request.consent.answers:
                dynamic = replace(dynamic, dialogues=memory.dialogues(pid))
            revisions = memory.schedule_history(pid)
            ledger = memory.proactive(pid)
        return build(static, dynamic, revisions, request, now, ledger)

    def pdf(self, snapshot):
        from pressora.services.report_pdf import render
        with self.database.session_scope() as db:
            patient = PatientProfileRepository(db, self.user_id).get(snapshot.patient)
            if not patient or not patient.onboarding_completed:
                raise PermissionError("Report unavailable.")
        return render(snapshot, snapshot.patient)

