"""Patient-scoped SQLAlchemy repositories using caller-owned transactions."""

from datetime import datetime, time, timezone
from typing import TypeVar

from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import Session
from sqlalchemy.dialects.sqlite import insert

from pressora.database.base import PatientOwned, utc_now
from pressora.database.models import (
    HealthCondition,
    HealthTargets,
    Measurement,
    MeasurementEvaluation,
    MeasurementSchedule,
    Medication,
    PatientProfile,
    PatternRecord,
    ReasoningRecord,
    ScheduleRevisionRecord,
    SymptomResponse,
    User,
)
from pressora.security.passwords import hash_password


PatientModel = TypeVar("PatientModel", bound=PatientOwned)


class _UnsetType:
    """Sentinel distinguishing an omitted optional field from explicit null."""


_UNSET = _UnsetType()


def _validate_range(minimum: int | None, maximum: int | None, name: str) -> None:
    if minimum is not None:
        _validate_nonnegative_integer(minimum, f"{name} minimum")
    if maximum is not None:
        _validate_nonnegative_integer(maximum, f"{name} maximum")
    if minimum is not None and maximum is not None and minimum > maximum:
        raise ValueError(f"{name} minimum must not exceed its maximum.")


def _validate_nonnegative_integer(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer.")
    if value < 0:
        raise ValueError(f"{name} must be non-negative.")


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware.")


def _identity(session, key, model):
    from pressora.database.models import AccountSequence
    high = select(func.coalesce(func.max(model.id), 0)).scalar_subquery()
    session.execute(update(AccountSequence).where(AccountSequence.id == key)
                    .values(high=func.max(AccountSequence.high, high) + 1))
    return session.scalars(select(AccountSequence.high).where(AccountSequence.id == key)).one()


class UserRepository:
    """CRUD operations for account records; patient memory never uses this API."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, username: str, password: str) -> User:
        normalized_username = username.strip().casefold()
        if not normalized_username:
            raise ValueError("Username must not be empty.")
        user = User(
            id=_identity(self.session, 1, User),
            username=normalized_username,
            password_hash=hash_password(password),
        )
        self.session.add(user)
        self.session.flush()
        return user

    def get_by_id(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def get_by_username(self, username: str) -> User | None:
        return self.session.scalar(
            select(User).where(
                func.lower(User.username) == username.strip().casefold()
            )
        )

    def update(
        self,
        user_id: int,
        *,
        username: str | None = None,
        password: str | None = None,
    ) -> User | None:
        user = self.get_by_id(user_id)
        if user is None:
            return None
        if username is not None:
            normalized_username = username.strip().casefold()
            if not normalized_username:
                raise ValueError("Username must not be empty.")
            user.username = normalized_username
        if password is not None:
            user.password_hash = hash_password(password)
        user.updated_at = utc_now()
        self.session.flush()
        return user

    def delete(self, user_id: int) -> bool:
        user = self.get_by_id(user_id)
        if user is None:
            return False
        self.session.delete(user)
        self.session.flush()
        return True


class PatientScopedRepository:
    """Shared ownership checks for data belonging to a patient's user."""

    def __init__(self, session: Session, user_id: int) -> None:
        self.session = session
        self.user_id = user_id

    def _owns_patient(self, patient_id: int) -> bool:
        return self.session.scalar(
            select(PatientProfile.id).where(
                PatientProfile.id == patient_id,
                PatientProfile.user_id == self.user_id,
            )
        ) is not None

    def _owned_query(
        self, model: type[PatientModel], patient_id: int
    ) -> Select[tuple[PatientModel]]:
        return (
            select(model)
            .join(PatientProfile, model.patient_id == PatientProfile.id)
            .where(
                model.patient_id == patient_id,
                PatientProfile.user_id == self.user_id,
            )
        )

    def _get_owned(
        self, model: type[PatientModel], patient_id: int, record_id: int
    ) -> PatientModel | None:
        return self.session.scalar(
            self._owned_query(model, patient_id).where(model.id == record_id)
        )

    def _list_owned(
        self, model: type[PatientModel], patient_id: int
    ) -> list[PatientModel]:
        if not self._owns_patient(patient_id):
            return []
        return list(self.session.scalars(self._owned_query(model, patient_id)).all())

    def _delete_owned(
        self, model: type[PatientModel], patient_id: int, record_id: int
    ) -> bool:
        record = self._get_owned(model, patient_id, record_id)
        if record is None:
            return False
        self.session.delete(record)
        self.session.flush()
        return True


class PatientProfileRepository:
    """Patient profiles restricted to the repository's authenticated user ID."""

    def __init__(self, session: Session, user_id: int) -> None:
        self.session = session
        self.user_id = user_id

    def create(
        self, age: int, sex: str, *, onboarding_step: int = 1
    ) -> PatientProfile:
        normalized_sex = sex.strip()
        _validate_nonnegative_integer(age, "Age")
        if not normalized_sex:
            raise ValueError("Sex must not be empty.")
        if onboarding_step not in range(1, 5):
            raise ValueError("Onboarding step must be between 1 and 4.")
        profile = PatientProfile(
            id=_identity(self.session, 2, PatientProfile),
            user_id=self.user_id,
            age=age,
            sex=normalized_sex,
            onboarding_step=onboarding_step,
        )
        self.session.add(profile)
        self.session.flush()
        return profile

    def get(self, patient_id: int) -> PatientProfile | None:
        return self.session.scalar(
            select(PatientProfile).where(
                PatientProfile.id == patient_id,
                PatientProfile.user_id == self.user_id,
            )
        )

    def list_for_user(self) -> list[PatientProfile]:
        return list(
            self.session.scalars(
                select(PatientProfile).where(PatientProfile.user_id == self.user_id)
            ).all()
        )

    def update(
        self, patient_id: int, *, age: int, sex: str
    ) -> PatientProfile | None:
        profile = self.get(patient_id)
        if profile is None:
            return None
        normalized_sex = sex.strip()
        _validate_nonnegative_integer(age, "Age")
        if not normalized_sex:
            raise ValueError("Sex must not be empty.")
        profile.age = age
        profile.sex = normalized_sex
        profile.updated_at = utc_now()
        self.session.flush()
        return profile

    def update_onboarding_state(
        self,
        patient_id: int,
        *,
        onboarding_step: int,
        onboarding_completed: bool | None = None,
        required_daily_frequency: int | None | _UnsetType = _UNSET,
    ) -> PatientProfile | None:
        profile = self.get(patient_id)
        if profile is None:
            return None
        if onboarding_step not in range(1, 5):
            raise ValueError("Onboarding step must be between 1 and 4.")
        if not isinstance(required_daily_frequency, _UnsetType):
            if required_daily_frequency is not None:
                _validate_nonnegative_integer(
                    required_daily_frequency, "Daily measurement frequency"
                )
                if required_daily_frequency == 0:
                    raise ValueError("Daily measurement frequency must be positive.")
            profile.required_daily_frequency = required_daily_frequency
        profile.onboarding_step = onboarding_step
        if onboarding_completed is not None:
            profile.onboarding_completed = onboarding_completed
        profile.updated_at = utc_now()
        self.session.flush()
        return profile

    def delete(self, patient_id: int) -> bool:
        profile = self.get(patient_id)
        if profile is None:
            return False
        self.session.delete(profile)
        self.session.flush()
        return True


class HealthConditionRepository(PatientScopedRepository):
    """CRUD operations for patient-provided health conditions."""

    def create(
        self, patient_id: int, condition_name: str, notes: str | None = None
    ) -> HealthCondition:
        if not self._owns_patient(patient_id):
            raise LookupError("Patient profile not found for this account.")
        normalized_name = condition_name.strip()
        if not normalized_name:
            raise ValueError("Condition name must not be empty.")
        condition = HealthCondition(
            patient_id=patient_id, condition_name=normalized_name, notes=notes
        )
        self.session.add(condition)
        self.session.flush()
        return condition

    def get(self, patient_id: int, condition_id: int) -> HealthCondition | None:
        return self._get_owned(HealthCondition, patient_id, condition_id)

    def list_for_patient(self, patient_id: int) -> list[HealthCondition]:
        return self._list_owned(HealthCondition, patient_id)

    def update(
        self,
        patient_id: int,
        condition_id: int,
        *,
        condition_name: str | None = None,
        notes: str | None | _UnsetType = _UNSET,
    ) -> HealthCondition | None:
        condition = self.get(patient_id, condition_id)
        if condition is None:
            return None
        if condition_name is not None:
            normalized_name = condition_name.strip()
            if not normalized_name:
                raise ValueError("Condition name must not be empty.")
            condition.condition_name = normalized_name
        if not isinstance(notes, _UnsetType):
            if notes is not None and not isinstance(notes, str):
                raise ValueError("Condition notes must be text or None.")
            condition.notes = notes
        self.session.flush()
        return condition

    def delete(self, patient_id: int, condition_id: int) -> bool:
        return self._delete_owned(HealthCondition, patient_id, condition_id)


class MedicationRepository(PatientScopedRepository):
    """CRUD operations for patient-reported medications without treatment logic."""

    def create(
        self, patient_id: int, medication_name: str, details: str | None = None
    ) -> Medication:
        if not self._owns_patient(patient_id):
            raise LookupError("Patient profile not found for this account.")
        normalized_name = medication_name.strip()
        if not normalized_name:
            raise ValueError("Medication name must not be empty.")
        medication = Medication(
            patient_id=patient_id, medication_name=normalized_name, details=details
        )
        self.session.add(medication)
        self.session.flush()
        return medication

    def get(self, patient_id: int, medication_id: int) -> Medication | None:
        return self._get_owned(Medication, patient_id, medication_id)

    def list_for_patient(self, patient_id: int) -> list[Medication]:
        return self._list_owned(Medication, patient_id)

    def update(
        self,
        patient_id: int,
        medication_id: int,
        *,
        medication_name: str | None = None,
        details: str | None | _UnsetType = _UNSET,
    ) -> Medication | None:
        medication = self.get(patient_id, medication_id)
        if medication is None:
            return None
        if medication_name is not None:
            normalized_name = medication_name.strip()
            if not normalized_name:
                raise ValueError("Medication name must not be empty.")
            medication.medication_name = normalized_name
        if not isinstance(details, _UnsetType):
            if details is not None and not isinstance(details, str):
                raise ValueError("Medication details must be text or None.")
            medication.details = details
        self.session.flush()
        return medication

    def delete(self, patient_id: int, medication_id: int) -> bool:
        return self._delete_owned(Medication, patient_id, medication_id)


class HealthTargetsRepository(PatientScopedRepository):
    """Create, update, and retrieve nullable patient-defined target ranges."""

    def set_for_patient(
        self,
        patient_id: int,
        *,
        systolic_min: int | None = None,
        systolic_max: int | None = None,
        diastolic_min: int | None = None,
        diastolic_max: int | None = None,
        heart_rate_min: int | None = None,
        heart_rate_max: int | None = None,
    ) -> HealthTargets:
        if not self._owns_patient(patient_id):
            raise LookupError("Patient profile not found for this account.")
        _validate_range(systolic_min, systolic_max, "Systolic")
        _validate_range(diastolic_min, diastolic_max, "Diastolic")
        _validate_range(heart_rate_min, heart_rate_max, "Heart rate")

        targets = self.get_for_patient(patient_id)
        if targets is None:
            targets = HealthTargets(patient_id=patient_id)
            self.session.add(targets)
        targets.systolic_min = systolic_min
        targets.systolic_max = systolic_max
        targets.diastolic_min = diastolic_min
        targets.diastolic_max = diastolic_max
        targets.heart_rate_min = heart_rate_min
        targets.heart_rate_max = heart_rate_max
        self.session.flush()
        return targets

    def get_for_patient(self, patient_id: int) -> HealthTargets | None:
        if not self._owns_patient(patient_id):
            return None
        return self.session.scalar(
            select(HealthTargets).where(HealthTargets.patient_id == patient_id)
        )

    def delete(self, patient_id: int) -> bool:
        targets = self.get_for_patient(patient_id)
        if targets is None:
            return False
        self.session.delete(targets)
        self.session.flush()
        return True


class ReasoningRepository(PatientScopedRepository):
    def save(self, result):
        from hashlib import sha256
        import json

        pid, mid = result.scope.patient_id, result.scope.measurement_id
        if mid is None or not self._get_owned(Measurement, pid, mid):
            raise PermissionError("Measurement is not owned by this account.")
        payload = result.payload()
        stable = {k: v for k, v in payload.items() if k != "timestamp"}
        signature = sha256(json.dumps(stable, sort_keys=True, allow_nan=False).encode()).hexdigest()
        self.session.execute(insert(ReasoningRecord).values(
            patient_id=pid, measurement_id=mid, signature=signature, payload=payload,
            generated_at=datetime.fromisoformat(result.timestamp),
        ).on_conflict_do_nothing(index_elements=["patient_id", "measurement_id", "signature"]))
        saved = self.session.scalar(self._owned_query(ReasoningRecord, pid).where(
            ReasoningRecord.measurement_id == mid, ReasoningRecord.signature == signature))
        if {k: v for k, v in saved.payload.items() if k != "timestamp"} != stable:
            raise ValueError("Stored reasoning trace failed verification.")
        return saved

    def history(self, patient_id, ids):
        if not ids:
            return []
        return list(self.session.scalars(self._owned_query(ReasoningRecord, patient_id)
                     .where(ReasoningRecord.measurement_id.in_(ids)).order_by(ReasoningRecord.id)))


class PatternRepository(PatientScopedRepository):
    def save(self, patient_id, signature, result):
        if not self._owns_patient(patient_id) or result.patient_id != patient_id:
            raise PermissionError("Pattern ownership mismatch.")
        self.session.execute(insert(PatternRecord).values(
            patient_id=patient_id, signature=signature,
            generated_at=datetime.fromisoformat(result.generated_at), payload=result.payload(),
        ).on_conflict_do_nothing(index_elements=["patient_id", "signature"]))
        return self.session.scalar(self._owned_query(PatternRecord, patient_id).where(
            PatternRecord.signature == signature
        ))

    def latest(self, patient_id):
        return self.session.scalar(self._owned_query(PatternRecord, patient_id).order_by(
            PatternRecord.generated_at.desc(), PatternRecord.id.desc()
        ).limit(1))

    def history(self, patient_id):
        return list(self.session.scalars(self._owned_query(PatternRecord, patient_id)
                                         .order_by(PatternRecord.id)))


class MeasurementScheduleRepository(PatientScopedRepository):
    """CRUD operations for multiple daily patient-specific measurement times."""

    def create(
        self, patient_id: int, scheduled_time: time, enabled: bool = True
    ) -> MeasurementSchedule:
        if not self._owns_patient(patient_id):
            raise LookupError("Patient profile not found for this account.")
        if scheduled_time.tzinfo is not None:
            raise ValueError("Schedule times must be local wall-clock times.")
        schedule = MeasurementSchedule(
            patient_id=patient_id, scheduled_time=scheduled_time, enabled=enabled
        )
        self.session.add(schedule)
        self.session.flush()
        self.snapshot(patient_id)
        return schedule

    def get(
        self, patient_id: int, schedule_id: int
    ) -> MeasurementSchedule | None:
        return self._get_owned(MeasurementSchedule, patient_id, schedule_id)

    def list_for_patient(self, patient_id: int) -> list[MeasurementSchedule]:
        if not self._owns_patient(patient_id):
            return []
        return list(
            self.session.scalars(
                self._owned_query(MeasurementSchedule, patient_id).order_by(
                    MeasurementSchedule.scheduled_time
                )
            ).all()
        )

    def update(
        self,
        patient_id: int,
        schedule_id: int,
        *,
        scheduled_time: time | None = None,
        enabled: bool | None = None,
    ) -> MeasurementSchedule | None:
        schedule = self.get(patient_id, schedule_id)
        if schedule is None:
            return None
        if scheduled_time is not None:
            if scheduled_time.tzinfo is not None:
                raise ValueError("Schedule times must be local wall-clock times.")
            schedule.scheduled_time = scheduled_time
        if enabled is not None:
            schedule.enabled = enabled
        self.session.flush()
        self.snapshot(patient_id)
        return schedule

    def delete(self, patient_id: int, schedule_id: int) -> bool:
        deleted = self._delete_owned(MeasurementSchedule, patient_id, schedule_id)
        if deleted:
            self.snapshot(patient_id)
        return deleted

    def revisions(self, patient_id):
        return list(self.session.scalars(self._owned_query(ScheduleRevisionRecord, patient_id)
            .order_by(ScheduleRevisionRecord.effective_at, ScheduleRevisionRecord.id)))

    def snapshot(self, patient_id, *, active=True):
        if not self._owns_patient(patient_id):
            raise PermissionError("Unknown patient.")
        times = sorted({s.scheduled_time.isoformat() for s in self.list_for_patient(patient_id)
                        if s.enabled and active})
        previous = self.session.scalar(self._owned_query(ScheduleRevisionRecord, patient_id)
                                       .order_by(ScheduleRevisionRecord.id.desc()).limit(1))
        if previous is None or times != previous.times:
            self.session.add(ScheduleRevisionRecord(patient_id=patient_id, times=times))
            self.session.flush()

    def replace_schedule(self, patient_id, times, *, active):
        if not self._owns_patient(patient_id):
            raise PermissionError('Unknown patient.')
        for row in self.list_for_patient(patient_id):
            self.session.delete(row)
        self.session.flush()
        for clock in times:
            self.session.add(MeasurementSchedule(
                patient_id=patient_id, scheduled_time=clock, enabled=True
            ))
        self.session.flush()
        self.snapshot(patient_id, active=active)


class MeasurementRepository(PatientScopedRepository):
    """CRUD and date-range retrieval for structurally valid measurements."""

    def create(
        self,
        patient_id: int,
        *,
        systolic: int,
        diastolic: int,
        heart_rate: int,
        measured_at: datetime,
    ) -> Measurement:
        if not self._owns_patient(patient_id):
            raise LookupError("Patient profile not found for this account.")
        for name, value in (
            ("Systolic", systolic),
            ("Diastolic", diastolic),
            ("Heart rate", heart_rate),
        ):
            _validate_nonnegative_integer(value, f"{name} measurement")
        _require_aware(measured_at, "Measurement timestamp")
        measurement = Measurement(
            patient_id=patient_id,
            systolic=systolic,
            diastolic=diastolic,
            heart_rate=heart_rate,
            measured_at=measured_at.astimezone(timezone.utc),
        )
        self.session.add(measurement)
        self.session.flush()
        return measurement

    def get(self, patient_id: int, measurement_id: int) -> Measurement | None:
        return self._get_owned(Measurement, patient_id, measurement_id)

    def list_for_patient(
        self,
        patient_id: int,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[Measurement]:
        if not self._owns_patient(patient_id):
            return []
        if start is not None:
            _require_aware(start, "Range start")
        if end is not None:
            _require_aware(end, "Range end")
        if start is not None and end is not None and start >= end:
            raise ValueError("Range start must be earlier than range end.")

        query = self._owned_query(Measurement, patient_id)
        if start is not None:
            query = query.where(Measurement.measured_at >= start)
        if end is not None:
            query = query.where(Measurement.measured_at < end)
        query = query.order_by(Measurement.measured_at.asc(), Measurement.id.asc())
        return list(self.session.scalars(query).all())

    def update(
        self,
        patient_id: int,
        measurement_id: int,
        *,
        systolic: int,
        diastolic: int,
        heart_rate: int,
        measured_at: datetime,
    ) -> Measurement | None:
        measurement = self.get(patient_id, measurement_id)
        if measurement is None:
            return None
        for name, value in (
            ("Systolic", systolic),
            ("Diastolic", diastolic),
            ("Heart rate", heart_rate),
        ):
            _validate_nonnegative_integer(value, f"{name} measurement")
        _require_aware(measured_at, "Measurement timestamp")
        measurement.systolic = systolic
        measurement.diastolic = diastolic
        measurement.heart_rate = heart_rate
        measurement.measured_at = measured_at.astimezone(timezone.utc)
        self.session.flush()
        return measurement

    def delete(self, patient_id: int, measurement_id: int) -> bool:
        return self._delete_owned(Measurement, patient_id, measurement_id)


class MeasurementEvaluationRepository(PatientScopedRepository):
    """Store and retrieve target comparisons for one patient's measurements."""

    def create(
        self,
        patient_id: int,
        measurement_id: int,
        *,
        evaluated_at: datetime,
        rule_version: str,
        target_snapshot: dict[str, object],
        result_payload: dict[str, object],
    ) -> MeasurementEvaluation:
        if not self._owns_patient(patient_id):
            raise LookupError("Patient profile not found for this account.")
        measurement = MeasurementRepository(self.session, self.user_id).get(
            patient_id, measurement_id
        )
        if measurement is None:
            raise LookupError("Measurement not found for this patient.")
        _require_aware(evaluated_at, "Evaluation timestamp")
        if not rule_version.strip():
            raise ValueError("Evaluation rule version must not be empty.")
        record = MeasurementEvaluation(
            patient_id=patient_id,
            measurement_id=measurement_id,
            evaluated_at=evaluated_at.astimezone(timezone.utc),
            rule_version=rule_version,
            target_snapshot=target_snapshot,
            result_payload=result_payload,
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get_for_measurement(
        self, patient_id: int, measurement_id: int
    ) -> MeasurementEvaluation | None:
        if not self._owns_patient(patient_id):
            return None
        return self.session.scalar(
            self._owned_query(MeasurementEvaluation, patient_id).where(
                MeasurementEvaluation.measurement_id == measurement_id
            )
        )

    def list_for_measurements(
        self,
        patient_id: int,
        measurement_ids: set[int],
    ) -> list[MeasurementEvaluation]:
        if not measurement_ids or not self._owns_patient(patient_id):
            return []
        query = self._owned_query(MeasurementEvaluation, patient_id).where(
            MeasurementEvaluation.measurement_id.in_(measurement_ids)
        )
        return list(
            self.session.scalars(
                query.order_by(
                    MeasurementEvaluation.evaluated_at.asc(),
                    MeasurementEvaluation.id.asc(),
                )
            ).all()
        )


class SymptomResponseRepository(PatientScopedRepository):
    """CRUD and patient-scoped retrieval for predefined-question responses."""

    def create(
        self,
        patient_id: int,
        measurement_id: int,
        question_identifier: str,
        selected_answer: str,
        response_at: datetime | None = None,
    ) -> SymptomResponse:
        if not self._owns_patient(patient_id):
            raise LookupError("Patient profile not found for this account.")
        measurement = MeasurementRepository(self.session, self.user_id).get(
            patient_id, measurement_id
        )
        if measurement is None:
            raise LookupError("Measurement not found for this patient.")
        normalized_question = question_identifier.strip()
        normalized_answer = selected_answer.strip()
        if not normalized_question or not normalized_answer:
            raise ValueError("Question identifier and answer must not be empty.")
        timestamp = utc_now() if response_at is None else response_at
        _require_aware(timestamp, "Response timestamp")
        response = SymptomResponse(
            patient_id=patient_id,
            measurement_id=measurement_id,
            question_identifier=normalized_question,
            selected_answer=normalized_answer,
            response_at=timestamp.astimezone(timezone.utc),
        )
        self.session.add(response)
        self.session.flush()
        return response

    def get(
        self, patient_id: int, response_id: int
    ) -> SymptomResponse | None:
        return self._get_owned(SymptomResponse, patient_id, response_id)

    def list_for_patient(
        self,
        patient_id: int,
        *,
        measurement_id: int | None = None,
    ) -> list[SymptomResponse]:
        if not self._owns_patient(patient_id):
            return []
        query = self._owned_query(SymptomResponse, patient_id)
        if measurement_id is not None:
            query = query.where(SymptomResponse.measurement_id == measurement_id)
        return list(
            self.session.scalars(
                query.order_by(SymptomResponse.response_at.asc(), SymptomResponse.id.asc())
            ).all()
        )

    def update(
        self,
        patient_id: int,
        response_id: int,
        *,
        question_identifier: str,
        selected_answer: str,
    ) -> SymptomResponse | None:
        response = self.get(patient_id, response_id)
        if response is None:
            return None
        normalized_question = question_identifier.strip()
        normalized_answer = selected_answer.strip()
        if not normalized_question or not normalized_answer:
            raise ValueError("Question identifier and answer must not be empty.")
        response.question_identifier = normalized_question
        response.selected_answer = normalized_answer
        self.session.flush()
        return response

    def delete(self, patient_id: int, response_id: int) -> bool:
        return self._delete_owned(SymptomResponse, patient_id, response_id)
