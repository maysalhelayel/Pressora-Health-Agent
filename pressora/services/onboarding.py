"""Transactional patient-profile setup and resume state."""

from dataclasses import dataclass
from datetime import time
from typing import Protocol

from sqlalchemy.orm import Session

from pressora.agent.patient_memory import PatientMemory, StaticMemory
from pressora.database import Database
from pressora.database.models import PatientProfile
from pressora.database.repositories import (
    HealthConditionRepository,
    HealthTargetsRepository,
    MeasurementScheduleRepository,
    MedicationRepository,
    PatientProfileRepository,
)


SEX_OPTIONS = ("Male", "Female")


@dataclass(frozen=True)
class PatientEntry:
    name: str
    details: str | None = None


class SavedEntry(Protocol):
    id: int


class EntryRepository(Protocol):
    def create(self, patient_id: int, name: str, details: str | None) -> object: ...

    def delete(self, patient_id: int, record_id: int) -> bool: ...


@dataclass(frozen=True)
class OnboardingState:
    step: int
    completed: bool
    required_daily_frequency: int | None
    memory: StaticMemory | None


class OnboardingService:
    """Persist the four setup steps using the authenticated account scope."""

    def __init__(self, database: Database, user_id: int) -> None:
        self._database = database
        self._user_id = user_id

    def get_state(self) -> OnboardingState:
        with self._database.session_scope() as session:
            profiles = PatientProfileRepository(session, self._user_id)
            profile = next(iter(profiles.list_for_user()), None)
            if profile is None:
                return OnboardingState(1, False, None, None)
            memory = PatientMemory(session, self._user_id).get_static_memory(profile.id)
            if memory is None:
                raise RuntimeError("Patient memory could not be loaded.")
            schedules = MeasurementScheduleRepository(
                session, self._user_id
            ).list_for_patient(profile.id)
            completed = profile.onboarding_completed and (
                profile.required_daily_frequency is not None
                and (sum(schedule.enabled for schedule in schedules) == profile.required_daily_frequency
                     or (not any(schedule.enabled for schedule in schedules) and bool(
                         MeasurementScheduleRepository(session,self._user_id).revisions(profile.id))))
            )
            step = profile.onboarding_step if not completed else 4
            return OnboardingState(
                step=step,
                completed=completed,
                required_daily_frequency=profile.required_daily_frequency,
                memory=memory,
            )

    def save_personal_information(self, *, age: int, sex: str) -> None:
        selected_sex = next(
            (
                option
                for option in SEX_OPTIONS
                if option.casefold() == sex.strip().casefold()
            ),
            None,
        )
        if selected_sex is None:
            raise ValueError("Select a sex option from the list.")

        with self._database.session_scope() as session:
            repository = PatientProfileRepository(session, self._user_id)
            profile = next(iter(repository.list_for_user()), None)
            if profile is None:
                profile = repository.create(age, selected_sex, onboarding_step=2)
            else:
                profile = repository.update(
                    profile.id, age=age, sex=selected_sex
                )
                if profile is None:
                    raise RuntimeError("Patient profile disappeared during update.")
                repository.update_onboarding_state(
                    profile.id, onboarding_step=2, onboarding_completed=False
                )

    def save_medical_history(
        self,
        *,
        conditions: list[PatientEntry],
        medications: list[PatientEntry],
    ) -> None:
        with self._database.session_scope() as session:
            profile = self._require_profile(session)
            condition_repository = HealthConditionRepository(session, self._user_id)
            medication_repository = MedicationRepository(session, self._user_id)
            self._replace_entries(
                condition_repository,
                condition_repository.list_for_patient(profile.id),
                conditions,
                profile.id,
            )
            self._replace_entries(
                medication_repository,
                medication_repository.list_for_patient(profile.id),
                medications,
                profile.id,
            )
            PatientProfileRepository(session, self._user_id).update_onboarding_state(
                profile.id, onboarding_step=3, onboarding_completed=False
            )

    def save_health_targets(
        self,
        *,
        systolic_min: int | None,
        systolic_max: int | None,
        diastolic_min: int | None,
        diastolic_max: int | None,
        heart_rate_min: int | None,
        heart_rate_max: int | None,
    ) -> None:
        with self._database.session_scope() as session:
            profile = self._require_profile(session)
            targets = HealthTargetsRepository(session, self._user_id)
            targets.set_for_patient(
                profile.id,
                systolic_min=systolic_min,
                systolic_max=systolic_max,
                diastolic_min=diastolic_min,
                diastolic_max=diastolic_max,
                heart_rate_min=heart_rate_min,
                heart_rate_max=heart_rate_max,
            )
            PatientProfileRepository(session, self._user_id).update_onboarding_state(
                profile.id, onboarding_step=4, onboarding_completed=False
            )

    def save_schedule_draft(
        self,
        *,
        required_daily_frequency: int | None,
        scheduled_times: list[time],
    ) -> None:
        self._save_schedule_state(
            required_daily_frequency=required_daily_frequency,
            scheduled_times=scheduled_times,
            completed=False,
        )

    def complete_onboarding(
        self,
        *,
        required_daily_frequency: int,
        scheduled_times: list[time],
    ) -> None:
        self._validate_schedule(
            required_daily_frequency, scheduled_times, require_exact_count=True
        )
        self._save_schedule_state(
            required_daily_frequency=required_daily_frequency,
            scheduled_times=scheduled_times,
            completed=True,
        )

    def _save_schedule_state(
        self,
        *,
        required_daily_frequency: int | None,
        scheduled_times: list[time],
        completed: bool,
    ) -> None:
        self._validate_schedule(
            required_daily_frequency, scheduled_times, require_exact_count=completed
        )
        with self._database.session_scope() as session:
            profile = self._require_profile(session)
            schedules = MeasurementScheduleRepository(session, self._user_id)
            schedules.replace_schedule(profile.id, scheduled_times, active=completed)
            PatientProfileRepository(session, self._user_id).update_onboarding_state(
                profile.id,
                onboarding_step=4,
                onboarding_completed=completed,
                required_daily_frequency=required_daily_frequency,
            )

    @staticmethod
    def _validate_schedule(
        frequency: int | None,
        scheduled_times: list[time],
        *,
        require_exact_count: bool,
    ) -> None:
        if frequency is not None and (
            isinstance(frequency, bool) or not isinstance(frequency, int) or frequency < 1
        ):
            raise ValueError("Daily measurement frequency must be a positive integer.")
        if len(set(scheduled_times)) != len(scheduled_times):
            raise ValueError("Measurement times must not contain duplicates.")
        if any(item.tzinfo is not None for item in scheduled_times):
            raise ValueError("Measurement times must be local wall-clock times.")
        if require_exact_count and (
            frequency is None or len(scheduled_times) != frequency
        ):
            raise ValueError(
                "The number of active measurement times must match the daily frequency."
            )

    def _require_profile(self, session: Session) -> PatientProfile:
        profile = next(
            iter(PatientProfileRepository(session, self._user_id).list_for_user()),
            None,
        )
        if profile is None:
            raise LookupError("Patient profile not found for this account.")
        return profile

    @staticmethod
    def _replace_entries(
        repository: EntryRepository,
        existing: list[SavedEntry],
        entries: list[PatientEntry],
        patient_id: int,
    ) -> None:
        for record in existing:
            repository.delete(patient_id, record.id)
        for entry in entries:
            if not entry.name.strip():
                raise ValueError("Condition and medication names must not be empty.")
            repository.create(patient_id, entry.name, entry.details)
