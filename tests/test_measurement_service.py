"""Patient-scoped persistence and transaction tests for measurements."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select

from pressora.agent.data_models import MeasurementInput
from pressora.agent.patient_memory import PatientMemory
from pressora.database import Database, initialize_database
from pressora.database.models import MeasurementEvaluation
from pressora.database.repositories import (
    HealthTargetsRepository,
    MeasurementEvaluationRepository,
    MeasurementRepository,
    PatientProfileRepository,
    UserRepository,
)
from pressora.services.measurements import (
    MeasurementService,
    MeasurementValidationError,
)


@pytest.fixture
def database(tmp_path):
    configured = initialize_database(tmp_path / "measurement-service.db")
    yield configured
    configured.close()


def _create_patient(
    database: Database,
    username: str,
    *,
    systolic_min: int = 110,
    systolic_max: int = 130,
) -> tuple[int, int]:
    with database.session_scope() as session:
        user = UserRepository(session).create(username, "synthetic-test-password")
        profile = PatientProfileRepository(session, user.id).create(40, "Female")
        HealthTargetsRepository(session, user.id).set_for_patient(
            profile.id,
            systolic_min=systolic_min,
            systolic_max=systolic_max,
            diastolic_min=70,
            diastolic_max=90,
            heart_rate_min=60,
            heart_rate_max=100,
        )
        return user.id, profile.id


def test_measurement_and_evaluation_persist_with_target_snapshot(database) -> None:
    user_id, patient_id = _create_patient(database, "measurement-owner")
    service = MeasurementService(database, user_id)
    recorded_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = service.record_measurement(
        MeasurementInput("120", "80", "72"),
        measured_at=recorded_at,
    )

    with database.session_scope() as session:
        memory = PatientMemory(session, user_id).get_dynamic_memory(patient_id)
        assert memory is not None
        assert len(memory.measurements) == 1
        assert len(memory.measurement_evaluations) == 1
        evaluation = memory.measurement_evaluations[0].result
        assert evaluation.measurement_id == result.measurement_id
        assert evaluation.systolic.target.minimum == 110
        assert evaluation.systolic.target.maximum == 130
        assert evaluation.systolic.value == 120

        HealthTargetsRepository(session, user_id).set_for_patient(
            patient_id,
            systolic_min=121,
            systolic_max=140,
            diastolic_min=70,
            diastolic_max=90,
            heart_rate_min=60,
            heart_rate_max=100,
        )

    with database.session_scope() as session:
        memory = PatientMemory(session, user_id).get_dynamic_memory(patient_id)
        assert memory is not None
        saved_result = memory.measurement_evaluations[0].result
        assert saved_result.systolic.target.minimum == 110
        assert saved_result.systolic.target.maximum == 130


def test_identical_measurements_are_evaluated_against_each_patient_targets(
    database,
) -> None:
    first_user, _ = _create_patient(database, "patient-one")
    second_user, _ = _create_patient(
        database, "patient-two", systolic_min=125, systolic_max=140
    )
    measurement = MeasurementInput(120, 80, 72)

    first = MeasurementService(database, first_user).record_measurement(measurement)
    second = MeasurementService(database, second_user).record_measurement(measurement)

    assert first.systolic.status.value == "WITHIN_TARGET"
    assert second.systolic.status.value == "BELOW_TARGET"


def test_invalid_measurement_is_rejected_before_any_write(database) -> None:
    user_id, patient_id = _create_patient(database, "invalid-measurement")

    with pytest.raises(MeasurementValidationError, match="greater than zero"):
        MeasurementService(database, user_id).record_measurement(
            MeasurementInput(0, 80, 70)
        )

    with database.session_scope() as session:
        assert MeasurementRepository(session, user_id).list_for_patient(patient_id) == []
        assert session.scalar(
            select(func.count()).select_from(MeasurementEvaluation)
        ) == 0


def test_evaluation_failure_rolls_back_measurement_write(database, monkeypatch) -> None:
    user_id, patient_id = _create_patient(database, "rollback-measurement")

    def fail_create(
        repository,
        patient_id,
        measurement_id,
        *,
        evaluated_at,
        rule_version,
        target_snapshot,
        result_payload,
    ):
        assert repository.user_id == user_id
        assert patient_id > 0
        assert measurement_id > 0
        assert evaluated_at is not None
        assert rule_version
        assert target_snapshot
        assert result_payload
        raise RuntimeError("synthetic evaluation persistence failure")

    monkeypatch.setattr(MeasurementEvaluationRepository, "create", fail_create)
    with pytest.raises(RuntimeError, match="synthetic evaluation"):
        MeasurementService(database, user_id).record_measurement(
            MeasurementInput(120, 80, 72)
        )

    with database.session_scope() as session:
        assert MeasurementRepository(session, user_id).list_for_patient(patient_id) == []
        assert session.scalar(
            select(func.count()).select_from(MeasurementEvaluation)
        ) == 0


def test_service_rejects_account_without_patient_profile(database) -> None:
    with database.session_scope() as session:
        user = UserRepository(session).create("no-profile", "synthetic-test-password")

    with pytest.raises(LookupError, match="Patient profile not found"):
        MeasurementService(database, user.id).record_measurement(
            MeasurementInput(120, 80, 72)
        )


def test_patient_memory_rejects_cross_patient_evaluation_write(database) -> None:
    first_user, first_patient = _create_patient(database, "owner")
    second_user, _ = _create_patient(database, "other-owner")
    result = MeasurementService(database, first_user).record_measurement(
        MeasurementInput(120, 80, 72)
    )

    with database.session_scope() as session:
        second_memory = PatientMemory(session, second_user)
        assert second_memory.get_static_memory(first_patient) is None
        with pytest.raises(LookupError, match="not found for this account"):
            second_memory.record_measurement_evaluation(first_patient, result)
