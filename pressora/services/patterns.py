"""Account-scoped, on-demand historical analysis."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from pressora.agent.reasoning_evidence import verified_comparisons
from pressora.agent.pattern_models import HistoricalAnalysisContext, PatternRecognitionResult, Settings
from pressora.agent.pattern_recognition import analyze
from pressora.agent.patient_memory import PatientMemory
from pressora.database import Database
from pressora.database.base import utc_now
from pressora.database.repositories import PatientProfileRepository


class PatternService:
    def __init__(self, database: Database, user_id: int):
        self.database = database
        self.user_id = user_id

    def review(self, *, start: datetime | None = None, end: datetime | None = None,
               settings: Settings = Settings()) -> PatternRecognitionResult:
        now = utc_now()
        if any(d is not None and d.utcoffset() is None for d in (start, end)):
            raise ValueError("Aware dates required.")
        stop = end.astimezone(UTC) if end else now
        if stop > now:
            raise ValueError("Choose an end time no later than now.")
        with self.database.session_scope() as session:
            profiles = PatientProfileRepository(session, self.user_id).list_for_user()
            if not profiles:
                raise PermissionError("Patient profile required.")
            patient_id = profiles[0].id
            memory = PatientMemory(session, self.user_id)
            history = memory.get_dynamic_memory(patient_id, start=start, end=stop,
                                                include_patterns=False, include_reasoning=False)
            if history is None:
                raise PermissionError("Patient unavailable.")
            return refresh_patterns(memory, patient_id, history, stop, start, end, settings, now)


def refresh_patterns(memory, patient_id, history, stop, start=None, end=None, settings=Settings(), now=None):
    now = now or stop
    revisions = [r for r in memory.schedule_history(patient_id) if r.effective_at < stop]
    dates = [m.measured_at for m in history.measurements] + [r.effective_at for r in revisions]
    begin = start.astimezone(UTC) if start else min(dates, default=stop - timedelta(days=1))
    ctx = HistoricalAnalysisContext(patient_id, begin, stop, now, settings)
    evaluations = verified_comparisons(memory.get_static_memory(patient_id), history.measurements,
                                       history.measurement_evaluations, now)
    # Retain excluded records for History and schedule matching.
    history = replace(history, measurement_evaluations=tuple(evaluations))
    result = analyze(ctx, history, revisions)
    # Distinguish explicitly scoped reports from the default live review.
    result.parameters.update(
        requested_start=begin.isoformat() if start else None,
        requested_end=stop.isoformat() if end else None,
    )
    if key := memory.revision_key(patient_id):
        result.parameters["revision_key"] = key
    return memory.save_patterns(patient_id, result.signature(), result)
