"""Patient-scoped context retrieval and measurement perception tests."""

from datetime import datetime, timezone

import pytest

from pressora.agent.data_models import MeasurementInput
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.perception import Perception
from pressora.database import Database, initialize_database
from pressora.database.repositories import (
    HealthTargetsRepository,
    PatientProfileRepository,
    UserRepository,
)


@pytest.fixture
def database(tmp_path):
    configured = initialize_database(tmp_path / "perception-test.db")
    yield configured
    configured.close()


def _create_patient(database: Database, username: str) -> tuple[int, int]:
    with database.session_scope() as session:
        user = UserRepository(session).create(username, "synthetic-test-password")
        profile = PatientProfileRepository(session, user.id).create(37, "Male")
        HealthTargetsRepository(session, user.id).set_for_patient(
            profile.id,
            systolic_min=105,
            systolic_max=125,
            diastolic_min=65,
            diastolic_max=85,
            heart_rate_min=55,
            heart_rate_max=95,
        )
        return user.id, profile.id


def test_perception_builds_static_context_and_optional_measurement_history(
    database,
) -> None:
    user_id, patient_id = _create_patient(database, "perception-owner")
    measured_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with database.session_scope() as session:
        memory = PatientMemory(session, user_id)
        memory.add_condition(patient_id, "Synthetic patient-provided condition")
        memory.add_medication(patient_id, "Synthetic patient-provided medication")
        memory.record_measurement(
            patient_id,
            systolic=118,
            diastolic=78,
            heart_rate=68,
            measured_at=measured_at,
        )
        perception = Perception(memory)
        without_history = perception.perceive(
            patient_id, MeasurementInput(120, 80, 70)
        )
        with_history = perception.perceive(
            patient_id,
            MeasurementInput(120, 80, 70),
            include_history=True,
        )

    assert without_history.validation.is_valid
    assert without_history.measurement is not None
    assert without_history.measurement.systolic == 120
    assert without_history.patient_context is not None
    assert without_history.patient_context.age == 37
    assert without_history.patient_context.conditions == (
        "Synthetic patient-provided condition",
    )
    assert without_history.patient_context.medications == (
        "Synthetic patient-provided medication",
    )
    assert without_history.patient_context.targets.systolic.minimum == 105
    assert without_history.patient_context.historical_measurements == ()
    assert with_history.patient_context is not None
    assert len(with_history.patient_context.historical_measurements) == 1
    assert (
        with_history.patient_context.historical_measurements[0].measured_at
        == measured_at
    )


def test_perception_rejects_another_account_patient(database) -> None:
    first_user, first_patient = _create_patient(database, "perception-first")
    _create_patient(database, "perception-second")

    with database.session_scope() as session:
        perception = Perception(PatientMemory(session, first_user + 1))
        with pytest.raises(LookupError, match="not found for this account"):
            perception.perceive(first_patient, MeasurementInput(120, 80, 70))


def test_invalid_measurement_does_not_construct_patient_context(database) -> None:
    user_id, patient_id = _create_patient(database, "perception-invalid")

    with database.session_scope() as session:
        result = Perception(PatientMemory(session, user_id)).perceive(
            patient_id,
            MeasurementInput(float("nan"), 80, 70),
        )

    assert not result.validation.is_valid
    assert result.validation.issues[0].code.value == "NON_FINITE"
    assert result.patient_context is None
