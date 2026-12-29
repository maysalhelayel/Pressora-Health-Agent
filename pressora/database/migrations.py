"""Additive, versioned SQLite schema migrations."""

from sqlalchemy import Engine, select, text

from pressora.database.models import (
    PHASE14_TABLES, MeasurementEvaluation, MeasurementSchedule, PatternRecord, PatientProfile,
    ScheduleRevisionRecord, ReasoningRecord, DialogueRecord, SafetyRecord, ProactiveRecord,
)


_ONBOARDING_MIGRATION_VERSION = 1
_MEASUREMENT_EVALUATION_MIGRATION_VERSION = 2

_PATIENT_PROFILE_COLUMNS = {
    "onboarding_step": "INTEGER NOT NULL DEFAULT 1",
    "required_daily_frequency": "INTEGER",
    "onboarding_completed": "BOOLEAN NOT NULL DEFAULT 0",
}


def apply_migrations(engine: Engine) -> None:
    """Apply additive migrations without dropping or rewriting patient rows."""
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        connection.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version INTEGER PRIMARY KEY, "
            "applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        applied_versions = set(
            connection.execute(
                text("SELECT version FROM schema_migrations")
            ).scalars()
        )
        if _ONBOARDING_MIGRATION_VERSION not in applied_versions:
            existing_columns = {
                row[1]
                for row in connection.exec_driver_sql(
                    "PRAGMA table_info(patient_profiles)"
                )
            }
            for column_name, column_definition in _PATIENT_PROFILE_COLUMNS.items():
                if column_name not in existing_columns:
                    connection.exec_driver_sql(
                        f"ALTER TABLE patient_profiles ADD COLUMN "
                        f"{column_name} {column_definition}"
                    )
            connection.execute(
                text("INSERT INTO schema_migrations (version) VALUES (:version)"),
                {"version": _ONBOARDING_MIGRATION_VERSION},
            )

        if _MEASUREMENT_EVALUATION_MIGRATION_VERSION not in applied_versions:
            MeasurementEvaluation.__table__.create(connection, checkfirst=True)
            connection.execute(
                text("INSERT INTO schema_migrations (version) VALUES (:version)"),
                {"version": _MEASUREMENT_EVALUATION_MIGRATION_VERSION},
            )

        if 3 not in applied_versions:
            for model in (ScheduleRevisionRecord, PatternRecord):
                model.__table__.create(connection, checkfirst=True)
            # A legacy schedule is known only from the instant it was observed.
            active = select(MeasurementSchedule.patient_id, MeasurementSchedule.scheduled_time).join(
                PatientProfile, MeasurementSchedule.patient_id == PatientProfile.id
            ).where(PatientProfile.onboarding_completed.is_(True),
                    MeasurementSchedule.enabled.is_(True)).order_by(MeasurementSchedule.scheduled_time)
            baselines = {}
            for patient_id, clock in connection.execute(active):
                baselines.setdefault(patient_id, []).append(clock.isoformat())
            for patient_id, times in baselines.items():
                connection.execute(ScheduleRevisionRecord.__table__.insert().values(
                    patient_id=patient_id, times=times
                ))
            connection.execute(text("INSERT INTO schema_migrations (version) VALUES (3)"))

        if 4 not in applied_versions:
            ReasoningRecord.__table__.create(connection, checkfirst=True)
            connection.execute(text("INSERT INTO schema_migrations (version) VALUES (4)"))

        if 5 not in applied_versions:
            DialogueRecord.__table__.create(connection, checkfirst=True)
            connection.execute(text("INSERT INTO schema_migrations (version) VALUES (5)"))

        if 6 not in applied_versions:
            SafetyRecord.__table__.create(connection, checkfirst=True)
            connection.execute(text("INSERT INTO schema_migrations (version) VALUES (6)"))

        if 7 not in applied_versions:
            ProactiveRecord.__table__.create(connection, checkfirst=True)
            connection.execute(text("INSERT INTO schema_migrations (version) VALUES (7)"))

        if 8 not in applied_versions:
            for table in PHASE14_TABLES:
                table.create(connection, checkfirst=True)
            connection.exec_driver_sql(
                "INSERT OR IGNORE INTO account_sequence(id,high) SELECT 1,coalesce(max(id),0) FROM users")
            connection.exec_driver_sql(
                "INSERT OR IGNORE INTO account_sequence(id,high) SELECT 2,coalesce(max(id),0) FROM patient_profiles")
            connection.execute(text("INSERT INTO schema_migrations (version) VALUES (8)"))
