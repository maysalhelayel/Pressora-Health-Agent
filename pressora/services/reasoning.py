"""Authenticated reasoning entry points for new and previously saved readings."""

from datetime import timedelta

from pressora.agent.patient_memory import PatientMemory
from pressora.agent.reasoning import ReasoningResult, Scope
from pressora.agent.reasoning_evidence import reason
from pressora.database import Database
from pressora.database.base import utc_now
from pressora.database.repositories import PatientProfileRepository


def reason_in_session(memory: PatientMemory, patient_id: int, measurement_id: int, *, history=None) -> ReasoningResult:
    static = memory.get_static_memory(patient_id)
    current = memory.measurement_by_id(patient_id, measurement_id)
    if current is None:
        raise LookupError("Measurement not available for this account.")
    if current.consistency_flag == "EXCLUDED_BY_PATIENT":
        raise ValueError("Excluded readings cannot be analyzed.")
    if current.measured_at > utc_now():
        raise ValueError("Future readings cannot be evaluated as current evidence.")
    if history is None:
        history = memory.get_dynamic_memory(
            patient_id, end=current.measured_at + timedelta(microseconds=1),
            include_patterns=False, include_reasoning=False,
        )
    if static is None or history is None:
        raise PermissionError("Patient profile required.")
    revision = memory.revision_key(patient_id, current.measured_at)
    result = reason(Scope(patient_id, measurement_id), static, history,
                    memory.schedule_history(patient_id), utc_now(),
                    **({"revision": revision} if revision is not None else {}))
    return memory.save_reasoning(result)


class ReasoningService:
    def __init__(self, database: Database, user_id: int):
        self.database = database
        self.user_id = user_id

    def review(self, measurement_id: int) -> ReasoningResult:
        with self.database.session_scope() as session:
            profiles = PatientProfileRepository(session, self.user_id).list_for_user()
            if not profiles:
                raise PermissionError("Patient profile required.")
            memory = PatientMemory(session, self.user_id)
            return reason_in_session(memory, profiles[0].id, measurement_id)
