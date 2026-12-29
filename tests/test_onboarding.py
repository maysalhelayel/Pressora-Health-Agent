"""Patient onboarding persistence, resumption, and access-control tests."""

from datetime import time

import pytest

from pressora.agent.patient_memory import PatientMemory
from pressora.database import Database, initialize_database
from pressora.database.models import HealthCondition
from pressora.database.repositories import (
    HealthConditionRepository,
    MeasurementScheduleRepository,
    PatientProfileRepository,
    UserRepository,
)
from pressora.services.authentication import AuthenticationService
from pressora.services.onboarding import OnboardingService, PatientEntry


@pytest.fixture
def database(tmp_path):
    configured = initialize_database(tmp_path / "onboarding-test.db")
    yield configured
    configured.close()


def create_user(database: Database, username: str) -> int:
    user = AuthenticationService(database).register(
        username, "a long onboarding passphrase"
    )
    return user.user_id


def start_profile(onboarding: OnboardingService) -> None:
    onboarding.save_personal_information(age=29, sex="Female")


def test_registration_resumes_at_personal_information(database: Database) -> None:
    user_id = create_user(database, "resume.user")
    onboarding = OnboardingService(database, user_id)

    state = onboarding.get_state()
    assert state.step == 1
    assert not state.completed
    assert state.memory is None

    start_profile(onboarding)
    assert onboarding.get_state().step == 2
    onboarding.save_personal_information(age=30, sex="Male")
    with database.session_scope() as session:
        assert len(PatientProfileRepository(session, user_id).list_for_user()) == 1
    assert onboarding.get_state().memory.profile.age == 30
    assert onboarding.get_state().memory.profile.sex == "Male"


@pytest.mark.parametrize("sex", ["55", "Other", "Intersex"])
def test_personal_information_rejects_values_outside_the_selection_list(
    database: Database, sex: str
) -> None:
    user_id = create_user(database, "sex-choice.user")
    onboarding = OnboardingService(database, user_id)

    with pytest.raises(ValueError, match="Select a sex option"):
        onboarding.save_personal_information(age=29, sex=sex)

    assert onboarding.get_state().memory is None


def test_targets_allow_empty_and_partial_values(
    database: Database,
) -> None:
    onboarding = OnboardingService(database, create_user(database, "targets.user"))
    start_profile(onboarding)
    onboarding.save_medical_history(conditions=[], medications=[])
    assert onboarding.get_state().step == 3

    onboarding.save_health_targets(
        systolic_min=None,
        systolic_max=None,
        diastolic_min=None,
        diastolic_max=None,
        heart_rate_min=None,
        heart_rate_max=None,
    )
    assert onboarding.get_state().step == 4

    onboarding.save_health_targets(
        systolic_min=100,
        systolic_max=None,
        diastolic_min=None,
        diastolic_max=None,
        heart_rate_min=None,
        heart_rate_max=None,
    )
    state = onboarding.get_state()
    assert state.step == 4
    assert state.memory.health_targets.systolic_min == 100
    assert state.memory.health_targets.diastolic_min is None
    assert state.memory.health_targets.heart_rate_max is None
    assert state.memory.conditions == ()
    assert state.memory.medications == ()


def test_completed_profile_without_targets_remains_complete(
    database: Database,
) -> None:
    user_id = create_user(database, "legacy-target.user")
    onboarding = OnboardingService(database, user_id)
    start_profile(onboarding)
    onboarding.save_medical_history(conditions=[], medications=[])

    with database.session_scope() as session:
        profiles = PatientProfileRepository(session, user_id)
        profile = profiles.list_for_user()[0]
        MeasurementScheduleRepository(session, user_id).create(
            profile.id, time(8, 0)
        )
        profiles.update_onboarding_state(
            profile.id,
            onboarding_step=4,
            onboarding_completed=True,
            required_daily_frequency=1,
        )

    state = onboarding.get_state()
    assert state.completed
    assert state.step == 4


def test_invalid_target_ranges_do_not_advance_onboarding(database: Database) -> None:
    onboarding = OnboardingService(database, create_user(database, "range.user"))
    start_profile(onboarding)
    onboarding.save_medical_history(conditions=[], medications=[])

    with pytest.raises(ValueError, match="must not exceed"):
        onboarding.save_health_targets(
            systolic_min=150,
            systolic_max=100,
            diastolic_min=None,
            diastolic_max=None,
            heart_rate_min=None,
            heart_rate_max=None,
        )
    assert onboarding.get_state().step == 3


def test_schedule_frequency_mismatch_is_rejected_and_draft_resumes(
    database: Database,
) -> None:
    onboarding = OnboardingService(database, create_user(database, "draft.user"))
    start_profile(onboarding)
    onboarding.save_medical_history(conditions=[], medications=[])
    onboarding.save_health_targets(
        systolic_min=100,
        systolic_max=None,
        diastolic_min=None,
        diastolic_max=None,
        heart_rate_min=None,
        heart_rate_max=None,
    )
    onboarding.save_schedule_draft(
        required_daily_frequency=2, scheduled_times=[time(8, 0)]
    )

    with pytest.raises(ValueError, match="must match"):
        onboarding.complete_onboarding(
            required_daily_frequency=2, scheduled_times=[time(8, 0)]
        )

    resumed = OnboardingService(database, create_user(database, "different.user"))
    assert resumed.get_state().step == 1

    assert onboarding.get_state().step == 4
    assert onboarding.get_state().required_daily_frequency == 2
    assert [
        item.scheduled_time for item in onboarding.get_state().memory.schedules
    ] == [time(8, 0)]


def test_completed_profile_is_persisted_and_exposed_in_static_memory(
    database: Database,
) -> None:
    user_id = create_user(database, "complete.user")
    onboarding = OnboardingService(database, user_id)
    start_profile(onboarding)
    onboarding.save_medical_history(
        conditions=[PatientEntry("Patient-provided condition", "Optional details")],
        medications=[PatientEntry("Patient-provided medication")],
    )
    onboarding.save_health_targets(
        systolic_min=100,
        systolic_max=130,
        diastolic_min=None,
        diastolic_max=None,
        heart_rate_min=None,
        heart_rate_max=None,
    )
    onboarding.complete_onboarding(
        required_daily_frequency=2,
        scheduled_times=[time(8, 0), time(20, 0)],
    )

    state = OnboardingService(database, user_id).get_state()
    assert state.completed
    assert state.required_daily_frequency == 2
    assert state.memory.profile.required_daily_frequency == 2
    assert len(state.memory.conditions) == 1
    assert state.memory.conditions[0].notes == "Optional details"
    assert len(state.memory.medications) == 1
    assert state.memory.health_targets.systolic_min == 100
    assert [item.scheduled_time for item in state.memory.schedules] == [
        time(8, 0),
        time(20, 0),
    ]


def test_schedule_rejects_duplicate_times_and_profile_is_account_scoped(
    database: Database,
) -> None:
    first_user_id = create_user(database, "first.onboard")
    second_user_id = create_user(database, "second.onboard")
    first_onboarding = OnboardingService(database, first_user_id)
    second_onboarding = OnboardingService(database, second_user_id)
    start_profile(first_onboarding)
    first_onboarding.save_medical_history(conditions=[], medications=[])
    first_onboarding.save_health_targets(
        systolic_min=100,
        systolic_max=None,
        diastolic_min=None,
        diastolic_max=None,
        heart_rate_min=None,
        heart_rate_max=None,
    )

    with pytest.raises(ValueError, match="duplicates"):
        first_onboarding.complete_onboarding(
            required_daily_frequency=2, scheduled_times=[time(8, 0), time(8, 0)]
        )

    assert second_onboarding.get_state().step == 1
    assert second_onboarding.get_state().memory is None


def test_failed_history_save_rolls_back_deletions(database: Database) -> None:
    user_id = create_user(database, "rollback.profile")
    onboarding = OnboardingService(database, user_id)
    start_profile(onboarding)
    onboarding.save_medical_history(
        conditions=[PatientEntry("Existing condition")], medications=[]
    )

    with pytest.raises(ValueError, match="must not be empty"):
        onboarding.save_medical_history(
            conditions=[PatientEntry(" ")], medications=[]
        )

    with database.session_scope() as session:
        profile = PatientProfileRepository(session, user_id).list_for_user()[0]
        conditions = HealthConditionRepository(session, user_id).list_for_patient(
            profile.id
        )
        assert [condition.condition_name for condition in conditions] == [
            "Existing condition"
        ]


def test_memory_service_is_bound_to_session_user_not_ui_patient_id(
    database: Database,
) -> None:
    user_id = create_user(database, "scope.owner")
    onboarding = OnboardingService(database, user_id)
    start_profile(onboarding)
    onboarding.save_medical_history(conditions=[], medications=[])
    onboarding.save_health_targets(
        systolic_min=100,
        systolic_max=None,
        diastolic_min=None,
        diastolic_max=None,
        heart_rate_min=None,
        heart_rate_max=None,
    )
    onboarding.complete_onboarding(
        required_daily_frequency=1, scheduled_times=[time(9, 0)]
    )

    with database.session_scope() as session:
        user = UserRepository(session).get_by_id(user_id)
        assert user is not None
        memory = PatientMemory(session, user.id)
        profile = PatientProfileRepository(session, user.id).list_for_user()[0]
        assert memory.get_static_memory(profile.id).profile.age == 29
        assert not hasattr(memory.get_static_memory(profile.id), "password_hash")
