"""Database, repository, security, and patient-memory integration tests."""

from datetime import datetime, time, timedelta, timezone

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from pressora.agent.patient_memory import PatientMemory
from pressora.database import Database, initialize_database
from pressora.database.models import Measurement
from pressora.database.models import SymptomResponse
from pressora.database.repositories import (
    HealthConditionRepository,
    HealthTargetsRepository,
    MeasurementRepository,
    MeasurementScheduleRepository,
    MedicationRepository,
    PatientProfileRepository,
    SymptomResponseRepository,
    UserRepository,
)
from pressora.security.passwords import verify_password


@pytest.fixture
def database(tmp_path):
    """Provide a fresh file-backed database isolated to one test."""
    configured = initialize_database(tmp_path / "pressora-test.db")
    yield configured
    configured.close()


def create_account(database: Database, username: str) -> tuple[int, int]:
    with database.session_scope() as session:
        user = UserRepository(session).create(username, "test-password")
        patient = PatientProfileRepository(session, user.id).create(35, "unspecified")
        return user.id, patient.id


def test_database_initialization_and_foreign_keys(database: Database) -> None:
    table_names = set(inspect(database.engine).get_table_names())
    assert {
        "users",
        "patient_profiles",
        "health_conditions",
        "medications",
        "health_targets",
        "measurement_schedules",
        "measurements",
        "symptom_responses",
    } <= table_names

    with database.engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1


def test_username_is_unique(database: Database) -> None:
    with database.session_scope() as session:
        UserRepository(session).create("same-user", "first-password")

    with pytest.raises(IntegrityError):
        with database.session_scope() as session:
            UserRepository(session).create("same-user", "second-password")


def test_password_hashing_and_incorrect_password_rejection(database: Database) -> None:
    with database.session_scope() as session:
        user = UserRepository(session).create("secure-user", "correct horse")
        stored_hash = user.password_hash
        assert stored_hash != "correct horse"
        assert stored_hash.startswith("$argon2id$")

    assert verify_password("correct horse", stored_hash)
    assert not verify_password("incorrect horse", stored_hash)
    assert not verify_password("anything", "not-a-valid-hash")


def test_patient_conditions_and_medications_are_related(database: Database) -> None:
    _, patient_id = create_account(database, "profile-user")
    with database.session_scope() as session:
        conditions = HealthConditionRepository(session, 1)
        medications = MedicationRepository(session, 1)
        conditions.create(patient_id, "Patient-provided condition", "Optional note")
        conditions.create(patient_id, "Another condition")
        medications.create(patient_id, "Patient-provided medication", "Details")

        assert len(conditions.list_for_patient(patient_id)) == 2
        assert medications.list_for_patient(patient_id)[0].details == "Details"


def test_health_targets_allow_unspecified_values_and_reject_reversed_ranges(
    database: Database,
) -> None:
    _, patient_id = create_account(database, "target-user")
    with database.session_scope() as session:
        targets = HealthTargetsRepository(session, 1)
        unspecified = targets.set_for_patient(patient_id)
        assert unspecified.systolic_min is None
        assert unspecified.systolic_max is None
        targets.set_for_patient(
            patient_id, systolic_min=100, systolic_max=140, heart_rate_min=60
        )
        assert targets.get_for_patient(patient_id).heart_rate_max is None
        with pytest.raises(ValueError, match="must not exceed"):
            targets.set_for_patient(patient_id, diastolic_min=90, diastolic_max=80)


def test_multiple_daily_schedules_are_supported(database: Database) -> None:
    _, patient_id = create_account(database, "schedule-user")
    with database.session_scope() as session:
        schedules = MeasurementScheduleRepository(session, 1)
        schedules.create(patient_id, time(8, 0))
        schedules.create(patient_id, time(20, 0), enabled=False)
        retrieved = schedules.list_for_patient(patient_id)
        assert [item.scheduled_time for item in retrieved] == [
            time(8, 0),
            time(20, 0),
        ]
        assert retrieved[1].enabled is False


def test_measurements_are_ordered_and_date_range_is_start_inclusive_end_exclusive(
    database: Database,
) -> None:
    _, patient_id = create_account(database, "measurement-user")
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with database.session_scope() as session:
        measurements = MeasurementRepository(session, 1)
        measurements.create(
            patient_id,
            systolic=120,
            diastolic=80,
            heart_rate=70,
            measured_at=start + timedelta(days=2),
        )
        measurements.create(
            patient_id,
            systolic=118,
            diastolic=78,
            heart_rate=68,
            measured_at=start,
        )
        measurements.create(
            patient_id,
            systolic=122,
            diastolic=82,
            heart_rate=72,
            measured_at=start + timedelta(days=1),
        )
        all_records = measurements.list_for_patient(patient_id)
        ranged = measurements.list_for_patient(
            patient_id, start=start, end=start + timedelta(days=2)
        )
        assert [record.measured_at for record in all_records] == [
            start,
            start + timedelta(days=1),
            start + timedelta(days=2),
        ]
        assert len(ranged) == 2


def test_symptom_response_is_stored_with_its_measurement(database: Database) -> None:
    _, patient_id = create_account(database, "response-user")
    measured_at = datetime(2026, 2, 1, tzinfo=timezone.utc)
    with database.session_scope() as session:
        measurement = MeasurementRepository(session, 1).create(
            patient_id,
            systolic=120,
            diastolic=80,
            heart_rate=70,
            measured_at=measured_at,
        )
        responses = SymptomResponseRepository(session, 1)
        responses.create(patient_id, measurement.id, "question-1", "selected-option")
        stored = responses.list_for_patient(patient_id)
        assert stored[0].measurement_id == measurement.id
        assert stored[0].selected_answer == "selected-option"


def test_database_rejects_response_linked_to_another_patients_measurement(
    database: Database,
) -> None:
    first_user_id, first_patient_id = create_account(database, "response-owner")
    _, second_patient_id = create_account(database, "other-response-owner")
    with database.session_scope() as session:
        measurement = MeasurementRepository(session, first_user_id).create(
            first_patient_id,
            systolic=120,
            diastolic=80,
            heart_rate=70,
            measured_at=datetime(2026, 2, 2, tzinfo=timezone.utc),
        )

    with pytest.raises(IntegrityError):
        with database.session_scope() as session:
            session.add(
                SymptomResponse(
                    patient_id=second_patient_id,
                    measurement_id=measurement.id,
                    question_identifier="question-1",
                    selected_answer="option-a",
                    response_at=datetime(2026, 2, 2, tzinfo=timezone.utc),
                )
            )
            session.flush()


def test_repository_update_and_delete_operations_are_patient_scoped(
    database: Database,
) -> None:
    user_id, patient_id = create_account(database, "crud-user")
    measured_at = datetime(2026, 2, 3, tzinfo=timezone.utc)
    with database.session_scope() as session:
        profiles = PatientProfileRepository(session, user_id)
        assert profiles.update(patient_id, age=36, sex="updated") is not None
        assert profiles.get(patient_id).age == 36

        conditions = HealthConditionRepository(session, user_id)
        condition = conditions.create(patient_id, "Condition")
        assert conditions.update(
            patient_id, condition.id, condition_name="Updated condition", notes=None
        ).condition_name == "Updated condition"
        assert conditions.delete(patient_id, condition.id)
        assert not conditions.delete(patient_id, condition.id)

        medications = MedicationRepository(session, user_id)
        medication = medications.create(patient_id, "Medication")
        assert medications.update(
            patient_id, medication.id, medication_name="Updated medication"
        ).medication_name == "Updated medication"
        assert medications.delete(patient_id, medication.id)

        targets = HealthTargetsRepository(session, user_id)
        assert targets.delete(patient_id) is False
        targets.set_for_patient(patient_id, systolic_min=100)
        assert targets.delete(patient_id)

        schedules = MeasurementScheduleRepository(session, user_id)
        schedule = schedules.create(patient_id, time(8, 0))
        assert schedules.update(
            patient_id, schedule.id, scheduled_time=time(9, 0), enabled=False
        ).enabled is False
        assert schedules.delete(patient_id, schedule.id)

        measurements = MeasurementRepository(session, user_id)
        measurement = measurements.create(
            patient_id,
            systolic=120,
            diastolic=80,
            heart_rate=70,
            measured_at=measured_at,
        )
        assert measurements.update(
            patient_id,
            measurement.id,
            systolic=121,
            diastolic=81,
            heart_rate=71,
            measured_at=measured_at + timedelta(minutes=1),
        ).systolic == 121
        responses = SymptomResponseRepository(session, user_id)
        response = responses.create(
            patient_id, measurement.id, "question-1", "option-a"
        )
        assert responses.update(
            patient_id,
            response.id,
            question_identifier="question-2",
            selected_answer="option-b",
        ).selected_answer == "option-b"
        assert responses.delete(patient_id, response.id)
        assert measurements.delete(patient_id, measurement.id)
        assert profiles.delete(patient_id)
        assert profiles.get(patient_id) is None
        users = UserRepository(session)
        assert users.update(
            user_id, username="updated-crud-user", password="updated-password"
        ).username == "updated-crud-user"
        assert verify_password(
            "updated-password", users.get_by_id(user_id).password_hash
        )
        assert users.delete(user_id)


def test_patient_memory_returns_static_and_dynamic_records_without_credentials(
    database: Database,
) -> None:
    measured_at = datetime(2026, 3, 1, tzinfo=timezone.utc)
    with database.session_scope() as session:
        user = UserRepository(session).create("memory-user", "private-password")
        memory = PatientMemory(session, user.id)
        patient_id = memory.create_profile(age=30, sex="unspecified")
        memory.add_condition(patient_id, "Patient-provided condition")
        memory.add_medication(patient_id, "Patient-provided medication")
        memory.set_health_targets(patient_id, systolic_min=100)
        memory.add_schedule(patient_id, time(9, 0))
        recorded = memory.record_measurement(
            patient_id,
            systolic=120,
            diastolic=80,
            heart_rate=70,
            measured_at=measured_at,
        )
        memory.record_symptom_response(
            patient_id, recorded.measurement_id, "question-1", "option-a"
        )

        static = memory.get_static_memory(patient_id)
        dynamic = memory.get_dynamic_memory(patient_id)
        assert static is not None
        assert static.profile.age == 30
        assert len(static.conditions) == 1
        assert len(static.medications) == 1
        assert static.health_targets.systolic_max is None
        assert len(static.schedules) == 1
        assert dynamic is not None
        assert len(dynamic.measurements) == 1
        assert len(dynamic.symptom_responses) == 1
        assert not hasattr(static, "password_hash")
        assert not hasattr(dynamic, "password_hash")
        assert "private-password" not in repr(static)
        assert "$argon2id$" not in repr(dynamic)


def test_repositories_isolate_data_between_accounts(database: Database) -> None:
    first_user_id, first_patient_id = create_account(database, "first-account")
    second_user_id, second_patient_id = create_account(database, "second-account")
    with database.session_scope() as session:
        first_memory = PatientMemory(session, first_user_id)
        first_memory.record_measurement(
            first_patient_id,
            systolic=120,
            diastolic=80,
            heart_rate=70,
            measured_at=datetime(2026, 4, 1, tzinfo=timezone.utc),
        )
        second_memory = PatientMemory(session, second_user_id)
        assert second_memory.get_static_memory(first_patient_id) is None
        assert second_memory.get_dynamic_memory(first_patient_id) is None
        with pytest.raises(LookupError):
            second_memory.add_condition(first_patient_id, "Must not cross accounts")
        assert second_memory.get_dynamic_memory(second_patient_id).measurements == ()


def test_foreign_key_integrity_rejects_unknown_patient(database: Database) -> None:
    with pytest.raises(IntegrityError):
        with database.session_scope() as session:
            session.add(
                Measurement(
                    patient_id=9999,
                    systolic=120,
                    diastolic=80,
                    heart_rate=70,
                    measured_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
                )
            )
            session.flush()


def test_session_scope_rolls_back_failed_transaction(database: Database) -> None:
    with pytest.raises(RuntimeError, match="force rollback"):
        with database.session_scope() as session:
            UserRepository(session).create("rolled-back-user", "private-password")
            raise RuntimeError("force rollback")

    with database.session_scope() as session:
        assert UserRepository(session).get_by_username("rolled-back-user") is None


def test_database_persists_records_after_close_and_reopen(tmp_path) -> None:
    database_path = tmp_path / "persistent-test.db"
    first = initialize_database(database_path)
    with first.session_scope() as session:
        user = UserRepository(session).create("persistent-user", "test-password")
        patient = PatientProfileRepository(session, user.id).create(42, "unspecified")
        MeasurementRepository(session, user.id).create(
            patient.id,
            systolic=115,
            diastolic=75,
            heart_rate=65,
            measured_at=datetime(2026, 6, 1, tzinfo=timezone.utc),
        )
    first.close()

    reopened = Database(database_path)
    reopened.initialize()
    with reopened.session_scope() as session:
        user = UserRepository(session).get_by_username("persistent-user")
        assert user is not None
        patient = PatientProfileRepository(session, user.id).list_for_user()[0]
        assert len(MeasurementRepository(session, user.id).list_for_patient(patient.id)) == 1
    reopened.close()


def test_naive_measurement_timestamp_is_rejected(database: Database) -> None:
    _, patient_id = create_account(database, "timestamp-user")
    with database.session_scope() as session:
        repository = MeasurementRepository(session, 1)
        with pytest.raises(ValueError, match="timezone-aware"):
            repository.create(
                patient_id,
                systolic=120,
                diastolic=80,
                heart_rate=70,
                measured_at=datetime(2026, 7, 1),
            )
