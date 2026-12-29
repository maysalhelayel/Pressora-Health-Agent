"""Authenticated recording workflow for measurements and target comparisons."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from pressora.agent.data_models import (
    MeasurementEvaluationResult,
    MeasurementInput,
    ValidationResult,
)
from pressora.agent.measurement_evaluation import evaluate_measurement
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.perception import Perception, validate_measurement_input
from pressora.agent.reasoning import ReasoningResult
from pressora.agent.safety import Report
from pressora.database.models import SafetyRecord
from pressora.services.safety import assess
from pressora.services.reasoning import reason_in_session
from pressora.database import Database
from pressora.database.base import utc_now
from pressora.database.repositories import MeasurementRepository, PatientProfileRepository


class MeasurementValidationError(ValueError):
    """Raised when submitted measurement input fails structural validation."""

    def __init__(self, result: ValidationResult) -> None:
        self.result = result
        super().__init__(result.message)


@dataclass(frozen=True)
class Submission:
    evaluation: MeasurementEvaluationResult
    reasoning: ReasoningResult
    safety: Report | None = None


class MeasurementService:
    """Record and evaluate readings for the authenticated account's patient."""

    def __init__(self, database: Database, user_id: int) -> None:
        self._database = database
        self._user_id = user_id

    def delete_reading(self, patient_id: int, measurement_id: int, measured_at: datetime, *, expected=None) -> bool:
        with self._database.session_scope() as session:
            from sqlalchemy import text
            from pressora.agent.revisions import latest
            session.execute(text("BEGIN IMMEDIATE"))
            readings = MeasurementRepository(session, self._user_id)
            row = readings.get(patient_id, measurement_id)
            if row is None or row.measured_at != measured_at:
                return False
            if expected is not None:
                last = latest(session,patient_id,[measurement_id]).get(measurement_id)
                if expected != (last.number if last else 0):
                    raise ValueError("Reading changed. Reload history.")
            return readings.delete(patient_id, measurement_id)

    def record_measurement(
        self,
        measurement_input: MeasurementInput,
        *,
        include_history: bool = False,
        measured_at: datetime | None = None,
    ) -> MeasurementEvaluationResult:
        return self.record_with_reasoning(
            measurement_input, include_history=include_history, measured_at=measured_at
        ).evaluation

    def record_with_reasoning(
        self, measurement_input: MeasurementInput, *,
        include_history: bool = False, measured_at: datetime | None = None,
    ) -> Submission:
        validation = validate_measurement_input(measurement_input)
        if not validation.is_valid:
            raise MeasurementValidationError(validation)
        if validation.measurement is None:
            raise RuntimeError("Valid measurement input has no normalized value.")

        timestamp = utc_now() if measured_at is None else measured_at
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("Measurement timestamp must be timezone-aware.")

        with self._database.session_scope() as session:
            profiles = PatientProfileRepository(session, self._user_id)
            profile = next(iter(profiles.list_for_user()), None)
            if profile is None:
                raise LookupError("Patient profile not found for this account.")

            memory = PatientMemory(session, self._user_id)
            perception = Perception(memory).perceive(
                profile.id,
                measurement_input,
                include_history=include_history, before=timestamp,
            )
            if not perception.validation.is_valid:
                raise MeasurementValidationError(perception.validation)
            if perception.measurement is None or perception.patient_context is None:
                raise RuntimeError("Perception did not produce a complete patient context.")

            evaluation = evaluate_measurement(
                perception.measurement,
                perception.patient_context,
            )
            saved_measurement = memory.record_measurement(
                profile.id,
                systolic=perception.measurement.systolic,
                diastolic=perception.measurement.diastolic,
                heart_rate=perception.measurement.heart_rate,
                measured_at=timestamp,
            )
            evaluation = replace(
                evaluation,
                measurement_id=saved_measurement.measurement_id,
            )
            memory.record_measurement_evaluation(profile.id, evaluation)
            history = memory.get_dynamic_memory(
                profile.id, end=timestamp + timedelta(microseconds=1),
                include_patterns=False, include_reasoning=False)
            trace = reason_in_session(memory, profile.id, saved_measurement.measurement_id, history=history)
            report = assess(memory, profile.id, saved_measurement.measurement_id, trace, utc_now(), history)
            session.add(SafetyRecord(patient_id=profile.id, measurement_id=saved_measurement.measurement_id,
                                     payload=report.payload()))
            return Submission(evaluation, trace, report)
