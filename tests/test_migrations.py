"""Schema migration tests for existing Phase 02 databases."""

import sqlite3

from sqlalchemy import inspect

from pressora.database import Database
from pressora.database.repositories import PatientProfileRepository, UserRepository


def test_additive_migration_preserves_existing_user_and_patient_data(tmp_path) -> None:
    path = tmp_path / "phase-two.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            username VARCHAR(100) NOT NULL UNIQUE,
            password_hash VARCHAR(512) NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE patient_profiles (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL UNIQUE REFERENCES users(id),
            age INTEGER NOT NULL,
            sex VARCHAR(100) NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        INSERT INTO users VALUES (
            7, 'legacy.user', 'existing-hash', '2026-01-01', '2026-01-01'
        );
        INSERT INTO patient_profiles VALUES (
            11, 7, 40, 'existing-value', '2026-01-01', '2026-01-01'
        );
        """
    )
    connection.close()

    database = Database(path)
    database.initialize()
    database.initialize()
    assert "measurement_evaluations" in inspect(database.engine).get_table_names()
    with database.engine.connect() as connection:
        versions = set(
            connection.exec_driver_sql(
                "SELECT version FROM schema_migrations"
            ).scalars()
        )
    assert versions == {1, 2, 3, 4, 5, 6, 7, 8}
    assert {'pattern_results', 'schedule_revisions', 'reasoning_results', 'dialogue_sessions', 'safety_audits', 'proactive_memory'} <= set(inspect(database.engine).get_table_names())
    with database.session_scope() as session:
        user = UserRepository(session).get_by_id(7)
        profile = PatientProfileRepository(session, 7).get(11)
        assert user is not None
        assert profile is not None
        assert profile.age == 40
        assert profile.sex == "existing-value"
        assert profile.onboarding_step == 1
        assert profile.required_daily_frequency is None
        assert profile.onboarding_completed is False
    database.close()
