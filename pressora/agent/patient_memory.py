"""Patient-scoped static and dynamic memory backed by SQLAlchemy repositories."""

from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime, time

from sqlalchemy.orm import Session

from pressora.agent.data_models import MeasurementEvaluationResult, ValidationIssueCode, inconsistent_pressure, SQLITE_INTEGER_MAX
from pressora.agent.measurement_evaluation import (
    deserialize_evaluation_result,
    serialize_evaluation_result,
    serialize_target_snapshot,
)
from pressora.agent.pattern_models import VERSION, AnomalyResult, PatternRecognitionResult, ScheduleRevision
from pressora.agent.adaptive_interaction import Session as DialogueSession
from pressora.database.base import utc_now
from pressora.database.models import DialogueRecord, SafetyRecord, ProactiveRecord
from sqlalchemy import select
from pressora.agent.reasoning import ReasoningResult, Scope
from pressora.database.models import (
    HealthCondition,
    HealthTargets,
    Measurement,
    MeasurementEvaluation,
    MeasurementSchedule,
    Medication,
    PatientProfile,
    SymptomResponse,
)
from pressora.database.repositories import (
    HealthConditionRepository,
    HealthTargetsRepository,
    MeasurementRepository,
    MeasurementEvaluationRepository,
    MeasurementScheduleRepository,
    MedicationRepository,
    PatientProfileRepository,
    PatternRepository,
    ReasoningRepository,
    SymptomResponseRepository,
)


@dataclass(frozen=True)
class PatientProfileMemory:
    patient_id: int
    age: int
    sex: str
    required_daily_frequency: int | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class HealthConditionMemory:
    condition_id: int
    condition_name: str
    notes: str | None


@dataclass(frozen=True)
class MedicationMemory:
    medication_id: int
    medication_name: str
    details: str | None


@dataclass(frozen=True)
class HealthTargetsMemory:
    systolic_min: int | None
    systolic_max: int | None
    diastolic_min: int | None
    diastolic_max: int | None
    heart_rate_min: int | None
    heart_rate_max: int | None


@dataclass(frozen=True)
class MeasurementScheduleMemory:
    schedule_id: int
    scheduled_time: time
    enabled: bool


@dataclass(frozen=True)
class StaticMemory:
    """Stored profile and patient-provided context, without account credentials."""

    profile: PatientProfileMemory
    conditions: tuple[HealthConditionMemory, ...]
    medications: tuple[MedicationMemory, ...]
    health_targets: HealthTargetsMemory | None
    schedules: tuple[MeasurementScheduleMemory, ...]


@dataclass(frozen=True)
class MeasurementMemory:
    measurement_id: int
    systolic: int
    diastolic: int
    heart_rate: int
    measured_at: datetime
    created_at: datetime

    @property
    def consistency_flag(self) -> str | None:
        if any(v is not None and (type(v) is not int or not 0 < v <= SQLITE_INTEGER_MAX)
               for v in (self.systolic, self.diastolic, self.heart_rate)):
            return "INVALID_OR_MISSING_NUMBER"
        if inconsistent_pressure(self.systolic, self.diastolic):
            return ValidationIssueCode.INCONSISTENT_PRESSURE.value
        return None


@dataclass(frozen=True)
class ExcludedMeasurement(MeasurementMemory):
    @property
    def consistency_flag(self):
        return "EXCLUDED_BY_PATIENT"


@dataclass(frozen=True)
class MeasurementEvaluationMemory:
    evaluation_id: int
    measurement_id: int
    evaluated_at: datetime
    rule_version: str
    result: MeasurementEvaluationResult


@dataclass(frozen=True)
class SymptomResponseMemory:
    response_id: int
    measurement_id: int
    question_identifier: str
    selected_answer: str
    response_at: datetime


@dataclass(frozen=True)
class DynamicMemory:
    """Persisted measurement history and recorded guided-question responses."""

    measurements: tuple[MeasurementMemory, ...]
    symptom_responses: tuple[SymptomResponseMemory, ...]
    measurement_evaluations: tuple[MeasurementEvaluationMemory, ...] = ()
    detected_patterns: tuple[PatternRecognitionResult, ...] = ()
    anomalies: tuple[AnomalyResult, ...] = ()
    analysis_results: tuple[object, ...] = ()
    adherence_records: tuple[object, ...] = ()
    patient_id: int | None = None
    reasoning_results: tuple[ReasoningResult, ...] = ()
    safety_audits: tuple[dict, ...] = ()
    dialogues: tuple[DialogueSession, ...] = ()

    @property
    def baseline_measurements(self) -> tuple[MeasurementMemory, ...]:
        return tuple(row for row in self.measurements if row.consistency_flag is None)


def _profile_memory(profile: PatientProfile) -> PatientProfileMemory:
    return PatientProfileMemory(
        patient_id=profile.id,
        age=profile.age,
        sex=profile.sex,
        required_daily_frequency=profile.required_daily_frequency,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def _condition_memory(condition: HealthCondition) -> HealthConditionMemory:
    return HealthConditionMemory(
        condition_id=condition.id,
        condition_name=condition.condition_name,
        notes=condition.notes,
    )


def _medication_memory(medication: Medication) -> MedicationMemory:
    return MedicationMemory(
        medication_id=medication.id,
        medication_name=medication.medication_name,
        details=medication.details,
    )


def _targets_memory(targets: HealthTargets) -> HealthTargetsMemory:
    return HealthTargetsMemory(
        systolic_min=targets.systolic_min,
        systolic_max=targets.systolic_max,
        diastolic_min=targets.diastolic_min,
        diastolic_max=targets.diastolic_max,
        heart_rate_min=targets.heart_rate_min,
        heart_rate_max=targets.heart_rate_max,
    )


def _schedule_memory(schedule: MeasurementSchedule) -> MeasurementScheduleMemory:
    return MeasurementScheduleMemory(
        schedule_id=schedule.id,
        scheduled_time=schedule.scheduled_time,
        enabled=schedule.enabled,
    )


def _measurement_memory(measurement: Measurement) -> MeasurementMemory:
    return MeasurementMemory(
        measurement_id=measurement.id,
        systolic=measurement.systolic,
        diastolic=measurement.diastolic,
        heart_rate=measurement.heart_rate,
        measured_at=measurement.measured_at,
        created_at=measurement.created_at,
    )


def _measurement_evaluation_memory(
    evaluation: MeasurementEvaluation,
) -> MeasurementEvaluationMemory:
    result = deserialize_evaluation_result(
        patient_id=evaluation.patient_id,
        measurement_id=evaluation.measurement_id,
        evaluated_at=evaluation.evaluated_at,
        rule_version=evaluation.rule_version,
        target_snapshot=evaluation.target_snapshot,
        result_payload=evaluation.result_payload,
    )
    return MeasurementEvaluationMemory(
        evaluation_id=evaluation.id,
        measurement_id=evaluation.measurement_id,
        evaluated_at=evaluation.evaluated_at,
        rule_version=evaluation.rule_version,
        result=result,
    )


def _response_memory(response: SymptomResponse) -> SymptomResponseMemory:
    return SymptomResponseMemory(
        response_id=response.id,
        measurement_id=response.measurement_id,
        question_identifier=response.question_identifier,
        selected_answer=response.selected_answer,
        response_at=response.response_at,
    )


class PatientMemory:
    """Repository-backed memory facade scoped to one account's patient profile."""

    def __init__(self, session: Session, user_id: int) -> None:
        self._session = session
        self._reasoning = ReasoningRepository(session, user_id)
        self._patterns = PatternRepository(session, user_id)
        self._patients = PatientProfileRepository(session, user_id)
        self._conditions = HealthConditionRepository(session, user_id)
        self._medications = MedicationRepository(session, user_id)
        self._targets = HealthTargetsRepository(session, user_id)
        self._schedules = MeasurementScheduleRepository(session, user_id)
        self._measurements = MeasurementRepository(session, user_id)
        self._evaluations = MeasurementEvaluationRepository(session, user_id)
        self._responses = SymptomResponseRepository(session, user_id)

    def create_profile(self, *, age: int, sex: str) -> int:
        profile = self._patients.create(age=age, sex=sex)
        return profile.id

    def add_condition(
        self, patient_id: int, condition_name: str, notes: str | None = None
    ) -> int:
        return self._conditions.create(patient_id, condition_name, notes).id

    def add_medication(
        self, patient_id: int, medication_name: str, details: str | None = None
    ) -> int:
        return self._medications.create(patient_id, medication_name, details).id

    def set_health_targets(
        self,
        patient_id: int,
        *,
        systolic_min: int | None = None,
        systolic_max: int | None = None,
        diastolic_min: int | None = None,
        diastolic_max: int | None = None,
        heart_rate_min: int | None = None,
        heart_rate_max: int | None = None,
    ) -> None:
        self._targets.set_for_patient(
            patient_id,
            systolic_min=systolic_min,
            systolic_max=systolic_max,
            diastolic_min=diastolic_min,
            diastolic_max=diastolic_max,
            heart_rate_min=heart_rate_min,
            heart_rate_max=heart_rate_max,
        )

    def add_schedule(
        self, patient_id: int, scheduled_time: time, enabled: bool = True
    ) -> int:
        return self._schedules.create(patient_id, scheduled_time, enabled).id

    def record_measurement(
        self,
        patient_id: int,
        *,
        systolic: int,
        diastolic: int,
        heart_rate: int,
        measured_at: datetime,
    ) -> MeasurementMemory:
        measurement = self._measurements.create(
            patient_id,
            systolic=systolic,
            diastolic=diastolic,
            heart_rate=heart_rate,
            measured_at=measured_at,
        )
        return _measurement_memory(measurement)

    def record_measurement_evaluation(
        self,
        patient_id: int,
        result: MeasurementEvaluationResult,
    ) -> MeasurementEvaluationMemory:
        if result.patient_id != patient_id:
            raise LookupError("Evaluation result is not scoped to this patient.")
        if result.measurement_id is None:
            raise ValueError("Evaluation result must reference a saved measurement.")
        evaluation = self._evaluations.create(
            patient_id,
            result.measurement_id,
            evaluated_at=result.evaluated_at,
            rule_version=result.rule_version,
            target_snapshot=serialize_target_snapshot(result),
            result_payload=serialize_evaluation_result(result),
        )
        return _measurement_evaluation_memory(evaluation)

    def record_symptom_response(
        self,
        patient_id: int,
        measurement_id: int,
        question_identifier: str,
        selected_answer: str,
        response_at: datetime | None = None,
    ) -> SymptomResponseMemory:
        response = self._responses.create(
            patient_id,
            measurement_id,
            question_identifier,
            selected_answer,
            response_at,
        )
        return _response_memory(response)

    def get_static_memory(self, patient_id: int) -> StaticMemory | None:
        profile = self._patients.get(patient_id)
        if profile is None:
            return None
        targets = self._targets.get_for_patient(patient_id)
        return StaticMemory(
            profile=_profile_memory(profile),
            conditions=tuple(
                _condition_memory(item)
                for item in self._conditions.list_for_patient(patient_id)
            ),
            medications=tuple(
                _medication_memory(item)
                for item in self._medications.list_for_patient(patient_id)
            ),
            health_targets=None if targets is None else _targets_memory(targets),
            schedules=tuple(
                _schedule_memory(item)
                for item in self._schedules.list_for_patient(patient_id)
            ),
        )

    def measurement_by_id(self, patient_id: int, measurement_id: int) -> MeasurementMemory | None:
        row = self._measurements.get(patient_id, measurement_id)
        if row is None:
            return None
        from pressora.agent.revisions import latest, project
        return project(_measurement_memory(row), latest(self._session, patient_id, [measurement_id]).get(measurement_id))

    def save_reasoning(self, result: ReasoningResult) -> ReasoningResult:
        return ReasoningResult.verified(self._reasoning.save(result), result.scope, utc_now())

    def schedule_history(self, patient_id: int) -> list[ScheduleRevision]:
        return [ScheduleRevision(r.effective_at, tuple(r.times))
                for r in self._schedules.revisions(patient_id)]

    def save_patterns(self, patient_id, signature, result) -> PatternRecognitionResult:
        row = self._patterns.save(patient_id, signature, result)
        # Never reuse a damaged payload on a unique-key conflict.
        try:
            saved = PatternRecognitionResult.restore(row.payload)
            if saved.anomaly and saved.signature() == result.signature():
                return saved
        except (KeyError, TypeError, ValueError, AttributeError):
            pass
        return result

    def revision_key(self, patient_id, through=None):
        from pressora.database.models import ReadingRevision, Measurement
        if not self._patients.get(patient_id):
            raise PermissionError("Patient unavailable.")
        query = select(ReadingRevision.id).where(ReadingRevision.patient_id == patient_id)
        if through is not None:
            query = query.join(Measurement, Measurement.id == ReadingRevision.measurement_id).where(
                Measurement.patient_id == patient_id, Measurement.measured_at <= through)
        return self._session.scalar(query.order_by(ReadingRevision.id.desc()).limit(1))

    def _current_patterns(self, patient_id, measurements, evaluations):
        latest = self._patterns.latest(patient_id)
        if (not latest or not isinstance(latest.payload, dict)
                or latest.payload.get("algorithm_version") != VERSION):
            return ()
        try:
            saved = PatternRecognitionResult.restore(latest.payload)
            if (saved.parameters.get("revision_key") != self.revision_key(patient_id)
                    or saved.patient_id != patient_id or not saved.anomaly
                    or saved.anomaly.patient_id != patient_id
                    or saved.parameters.get("requested_start") or saved.parameters.get("requested_end")
                    or saved.signature() != latest.signature):
                return ()
            evidence = [(m.measurement_id, m.measured_at.isoformat(), m.systolic,
                         m.diastolic, m.heart_rate, m.consistency_flag) for m in measurements]
            archived = sorted((r["id"], r["at"], r["systolic"], r["diastolic"],
                               r["heart_rate"], r["consistency_flag"])
                              for r in saved.history + saved.excluded_history)
            if sorted(evidence) != archived or any(r["consistency_flag"] for r in saved.history):
                return ()
            snapshots = {e.measurement_id: e.result for e in evaluations}
            for row in saved.history:
                result = snapshots.get(row["id"])
                if not result:
                    if row["evaluations"]:
                        return ()
                    continue
                if result.rule_version != row["rule_version"]:
                    return ()
                for key in ("systolic", "diastolic", "heart_rate"):
                    item = getattr(result, key)
                    if row["evaluations"].get(key) != dict(status=item.status.value,
                            minimum=item.target.minimum, maximum=item.target.maximum):
                        return ()
            if saved.revisions != [dict(at=v.effective_at.isoformat(), times=list(v.times))
                                   for v in self.schedule_history(patient_id)]:
                return ()
            return (saved,)
        except (KeyError, TypeError, ValueError, AttributeError):
            return ()

    def proactive(self, patient_id):
        if self._patients.get(patient_id) is None:
            raise PermissionError("Patient unavailable.")
        record = self._session.get(ProactiveRecord, patient_id)
        if record and record.payload.get("patient") != patient_id:
            raise PermissionError("Reminder scope mismatch.")
        return deepcopy(record.payload) if record else {"patient": patient_id}

    def save_proactive(self, patient_id, ledger):
        if ledger.get("patient") != patient_id or self._patients.get(patient_id) is None:
            raise PermissionError("Reminder scope mismatch.")
        self._session.merge(ProactiveRecord(patient_id=patient_id, payload=ledger))

    def safety_history(self, patient_id, ids=None):
        if self._patients.get(patient_id) is None:
            raise PermissionError("Patient unavailable.")
        query = select(SafetyRecord).where(SafetyRecord.patient_id == patient_id)
        if ids is not None:
            query = query.where(SafetyRecord.measurement_id.in_(ids))
        audits = []
        for row in self._session.scalars(query.order_by(SafetyRecord.id)):
            if row.payload.get("scope") != asdict(Scope(patient_id, row.measurement_id)):
                raise PermissionError("Safety audit ownership mismatch.")
            audits.append(row.payload)
        return tuple(audits)

    def dialogues(self, patient_id, ids=None):
        if self._patients.get(patient_id) is None:
            raise PermissionError("Patient unavailable.")
        query = select(DialogueRecord).where(DialogueRecord.patient_id == patient_id)
        if ids is not None:
            query = query.where(DialogueRecord.measurement_id.in_(ids))
        result = []
        for row in self._session.scalars(query.order_by(DialogueRecord.measurement_id)):
            payload = dict(row.payload)
            prior = payload.pop("prior_attempts", [])
            for archived in prior:
                old = DialogueSession.restore(archived)
                if old.active or (old.context.patient, old.context.measurement) != (patient_id, row.measurement_id):
                    raise PermissionError("Invalid archived check-in.")
                result.append(old)
            item = DialogueSession.restore(payload)
            if (item.id, item.context.patient, item.context.measurement) != (
                    row.id, patient_id, row.measurement_id):
                raise PermissionError("Dialogue ownership mismatch.")
            result.append(item)
        return tuple(result)

    def get_dynamic_memory(
        self,
        patient_id: int,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        include_patterns: bool = True,
        include_reasoning: bool = True,
    ) -> DynamicMemory | None:
        if self._patients.get(patient_id) is None:
            return None
        measurements = self._measurements.list_for_patient(
            patient_id, start=start, end=end
        )
        measurement_ids = {measurement.id for measurement in measurements}
        responses = self._responses.list_for_patient(patient_id)
        from pressora.agent.revisions import comparison, latest, project
        revisions = latest(self._session, patient_id, measurement_ids)
        static = self.get_static_memory(patient_id) if revisions else None
        rows = tuple(r for item in measurements
                     if (r := project(_measurement_memory(item), revisions.get(item.id))) is not None)
        evaluations = tuple(e for item in self._evaluations.list_for_measurements(patient_id, measurement_ids)
                            if (e := comparison(_measurement_evaluation_memory(item),
                                                revisions.get(item.measurement_id), static)) is not None)
        patterns = ()
        if include_patterns and start is None and end is None:
            patterns = self._current_patterns(patient_id, rows, evaluations)
        traces = []
        if include_reasoning:
            stamps = {m.id:m.measured_at for m in measurements}
            # A trace in a narrow time range may depend on earlier, now revised observations.
            from pressora.database.models import ReadingRevision
            changes = self._session.execute(
                select(Measurement.measured_at, ReadingRevision.changed_at)
                .join(ReadingRevision, ReadingRevision.measurement_id == Measurement.id)
                .where(Measurement.patient_id == patient_id, ReadingRevision.patient_id == patient_id)
                .order_by(Measurement.measured_at)
            )
            cutoffs = {}
            latest_change = None
            change = next(changes, None)
            for mid in sorted(stamps, key=stamps.get):
                while change and change[0] <= stamps[mid]:
                    latest_change = max(latest_change, change[1]) if latest_change else change[1]
                    change = next(changes, None)
                cutoffs[mid] = latest_change
            for row in self._reasoning.history(patient_id, measurement_ids):
                changed = cutoffs[row.measurement_id]
                if changed and row.generated_at < changed:
                    continue
                traces.append(ReasoningResult.verified(row, Scope(patient_id, row.measurement_id), utc_now()))
        return DynamicMemory(
            reasoning_results=tuple(traces),
            safety_audits=self.safety_history(patient_id, measurement_ids) if include_reasoning else (),
            dialogues=self.dialogues(patient_id, measurement_ids) if include_reasoning else (),
            patient_id=patient_id,
            detected_patterns=patterns,
            anomalies=tuple(p.anomaly for p in patterns if p.anomaly is not None),
            measurements=rows,
            symptom_responses=tuple(
                _response_memory(item)
                for item in responses
                if item.measurement_id in measurement_ids
            ),
            measurement_evaluations=evaluations,
        )
