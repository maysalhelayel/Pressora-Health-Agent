"""Relational SQLAlchemy models for patient data and measurement history."""

from datetime import datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    JSON,
    Index,
    Integer,
    String,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from pressora.database.base import Base, PatientOwned, TimestampMixin, UTCDateTime, utc_now


class ScheduleRevisionRecord(PatientOwned, Base):
    __tablename__ = "schedule_revisions"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    times: Mapped[list[str]] = mapped_column(JSON)


class ProactiveRecord(Base):
    __tablename__ = "proactive_memory"
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON)


class SafetyRecord(PatientOwned, Base):
    __tablename__ = "safety_audits"
    __table_args__ = (
        ForeignKeyConstraint(["measurement_id", "patient_id"],
                             ["measurements.id", "measurements.patient_id"], ondelete="CASCADE"),
        UniqueConstraint("patient_id", "measurement_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(index=True)
    measurement_id: Mapped[int] = mapped_column(index=True)
    payload: Mapped[dict] = mapped_column(JSON)


class DialogueRecord(PatientOwned, Base):
    __tablename__ = "dialogue_sessions"
    __table_args__ = (
        ForeignKeyConstraint(["measurement_id", "patient_id"],
                             ["measurements.id", "measurements.patient_id"], ondelete="CASCADE"),
        UniqueConstraint("patient_id", "measurement_id"),
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    patient_id: Mapped[int] = mapped_column(index=True)
    measurement_id: Mapped[int] = mapped_column(index=True)
    payload: Mapped[dict] = mapped_column(JSON)


class ReasoningRecord(PatientOwned, Base):
    __tablename__ = "reasoning_results"
    __table_args__ = (
        ForeignKeyConstraint(["measurement_id", "patient_id"],
                             ["measurements.id", "measurements.patient_id"], ondelete="CASCADE"),
        UniqueConstraint("patient_id", "measurement_id", "signature"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(index=True)
    measurement_id: Mapped[int] = mapped_column(index=True)
    signature: Mapped[str] = mapped_column(String(64))
    generated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    payload: Mapped[dict] = mapped_column(JSON)


class PatternRecord(PatientOwned, Base):
    __tablename__ = "pattern_results"
    __table_args__ = (UniqueConstraint("patient_id", "signature"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True
    )
    signature: Mapped[str] = mapped_column(String(64))
    generated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    payload: Mapped[dict] = mapped_column(JSON)


class User(TimestampMixin, Base):
    """Application account; password_hash contains only an Argon2id hash."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("length(trim(username)) > 0", name="ck_users_username_nonempty"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    patient_profiles: Mapped[list["PatientProfile"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )


class PatientProfile(TimestampMixin, Base):
    """One patient profile associated with one application user."""

    __tablename__ = "patient_profiles"
    __table_args__ = (
        CheckConstraint("age >= 0", name="ck_patient_profiles_age_nonnegative"),
        CheckConstraint(
            "typeof(age) = 'integer'", name="ck_patient_profiles_age_integer"
        ),
        CheckConstraint("length(trim(sex)) > 0", name="ck_patient_profiles_sex_nonempty"),
        CheckConstraint(
            "onboarding_step BETWEEN 1 AND 4",
            name="ck_patient_profiles_onboarding_step",
        ),
        CheckConstraint(
            "required_daily_frequency IS NULL OR "
            "(required_daily_frequency > 0 AND "
            "typeof(required_daily_frequency) = 'integer')",
            name="ck_patient_profiles_daily_frequency",
        ),
        CheckConstraint(
            "onboarding_completed = 0 OR "
            "(onboarding_step = 4 AND required_daily_frequency IS NOT NULL)",
            name="ck_patient_profiles_onboarding_completed",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    sex: Mapped[str] = mapped_column(String(100), nullable=False)
    onboarding_step: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    required_daily_frequency: Mapped[int | None] = mapped_column(Integer)
    onboarding_completed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("0")
    )
    user: Mapped[User] = relationship(back_populates="patient_profiles")
    conditions: Mapped[list["HealthCondition"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan", passive_deletes=True
    )
    medications: Mapped[list["Medication"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan", passive_deletes=True
    )
    health_targets: Mapped["HealthTargets | None"] = relationship(
        back_populates="patient", cascade="all, delete-orphan", passive_deletes=True
    )
    schedules: Mapped[list["MeasurementSchedule"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan", passive_deletes=True
    )
    measurements: Mapped[list["Measurement"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan", passive_deletes=True
    )


class HealthCondition(PatientOwned, Base):
    """Patient-provided health condition and optional notes."""

    __tablename__ = "health_conditions"
    __table_args__ = (
        CheckConstraint(
            "length(trim(condition_name)) > 0", name="ck_health_conditions_name_nonempty"
        ),
        Index("ix_health_conditions_patient_id", "patient_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    condition_name: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(2000))
    patient: Mapped[PatientProfile] = relationship(back_populates="conditions")


class Medication(PatientOwned, Base):
    """Patient-provided medication details; no treatment logic is attached."""

    __tablename__ = "medications"
    __table_args__ = (
        CheckConstraint(
            "length(trim(medication_name)) > 0", name="ck_medications_name_nonempty"
        ),
        Index("ix_medications_patient_id", "patient_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    medication_name: Mapped[str] = mapped_column(String(200), nullable=False)
    details: Mapped[str | None] = mapped_column(String(2000))
    patient: Mapped[PatientProfile] = relationship(back_populates="medications")


class HealthTargets(PatientOwned, TimestampMixin, Base):
    """Optional physician-defined numeric ranges; all bounds may be unspecified."""

    __tablename__ = "health_targets"
    __table_args__ = (
        UniqueConstraint("patient_id", name="uq_health_targets_patient_id"),
        CheckConstraint(
            "systolic_min IS NULL OR systolic_max IS NULL OR systolic_min <= systolic_max",
            name="ck_health_targets_systolic_order",
        ),
        CheckConstraint(
            "diastolic_min IS NULL OR diastolic_max IS NULL OR diastolic_min <= diastolic_max",
            name="ck_health_targets_diastolic_order",
        ),
        CheckConstraint(
            "heart_rate_min IS NULL OR heart_rate_max IS NULL OR heart_rate_min <= heart_rate_max",
            name="ck_health_targets_heart_rate_order",
        ),
        CheckConstraint(
            "(systolic_min IS NULL OR systolic_min >= 0) AND "
            "(systolic_max IS NULL OR systolic_max >= 0) AND "
            "(diastolic_min IS NULL OR diastolic_min >= 0) AND "
            "(diastolic_max IS NULL OR diastolic_max >= 0) AND "
            "(heart_rate_min IS NULL OR heart_rate_min >= 0) AND "
            "(heart_rate_max IS NULL OR heart_rate_max >= 0)",
            name="ck_health_targets_nonnegative",
        ),
        CheckConstraint(
            "(systolic_min IS NULL OR typeof(systolic_min) = 'integer') AND "
            "(systolic_max IS NULL OR typeof(systolic_max) = 'integer') AND "
            "(diastolic_min IS NULL OR typeof(diastolic_min) = 'integer') AND "
            "(diastolic_max IS NULL OR typeof(diastolic_max) = 'integer') AND "
            "(heart_rate_min IS NULL OR typeof(heart_rate_min) = 'integer') AND "
            "(heart_rate_max IS NULL OR typeof(heart_rate_max) = 'integer')",
            name="ck_health_targets_integer_ranges",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    systolic_min: Mapped[int | None] = mapped_column(Integer)
    systolic_max: Mapped[int | None] = mapped_column(Integer)
    diastolic_min: Mapped[int | None] = mapped_column(Integer)
    diastolic_max: Mapped[int | None] = mapped_column(Integer)
    heart_rate_min: Mapped[int | None] = mapped_column(Integer)
    heart_rate_max: Mapped[int | None] = mapped_column(Integer)
    patient: Mapped[PatientProfile] = relationship(back_populates="health_targets")


class MeasurementSchedule(PatientOwned, Base):
    """One daily local wall-clock measurement time and its enabled state."""

    __tablename__ = "measurement_schedules"
    __table_args__ = (
        UniqueConstraint(
            "patient_id", "scheduled_time", name="uq_schedules_patient_time"
        ),
        Index("ix_measurement_schedules_patient_id", "patient_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    scheduled_time: Mapped[time] = mapped_column(Time(), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    patient: Mapped[PatientProfile] = relationship(back_populates="schedules")


class Measurement(PatientOwned, Base):
    """Blood pressure in mmHg and heart rate in bpm; no medical classification."""

    __tablename__ = "measurements"
    __table_args__ = (
        UniqueConstraint("id", "patient_id", name="uq_measurements_id_patient_id"),
        CheckConstraint("systolic >= 0", name="ck_measurements_systolic_nonnegative"),
        CheckConstraint(
            "typeof(systolic) = 'integer'", name="ck_measurements_systolic_integer"
        ),
        CheckConstraint(
            "diastolic >= 0", name="ck_measurements_diastolic_nonnegative"
        ),
        CheckConstraint(
            "typeof(diastolic) = 'integer'", name="ck_measurements_diastolic_integer"
        ),
        CheckConstraint("heart_rate >= 0", name="ck_measurements_heart_rate_nonnegative"),
        CheckConstraint(
            "typeof(heart_rate) = 'integer'", name="ck_measurements_heart_rate_integer"
        ),
        Index("ix_measurements_patient_measured_at", "patient_id", "measured_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    systolic: Mapped[int] = mapped_column(Integer, nullable=False)
    diastolic: Mapped[int] = mapped_column(Integer, nullable=False)
    heart_rate: Mapped[int] = mapped_column(Integer, nullable=False)
    measured_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, nullable=False
    )
    patient: Mapped[PatientProfile] = relationship(back_populates="measurements")
    symptom_responses: Mapped[list["SymptomResponse"]] = relationship(
        back_populates="measurement",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class MeasurementEvaluation(PatientOwned, Base):
    """Immutable patient-scoped target snapshot and rule comparison result."""

    __tablename__ = "measurement_evaluations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["measurement_id", "patient_id"],
            ["measurements.id", "measurements.patient_id"],
            ondelete="CASCADE",
            name="fk_measurement_evaluations_measurement_patient",
        ),
        UniqueConstraint(
            "measurement_id",
            "patient_id",
            name="uq_measurement_evaluations_measurement_patient",
        ),
        Index("ix_measurement_evaluations_patient_id", "patient_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    measurement_id: Mapped[int] = mapped_column(Integer, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(50), nullable=False)
    target_snapshot: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    result_payload: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)


class SymptomResponse(PatientOwned, Base):
    """Answer to a predefined question associated with a measurement."""

    __tablename__ = "symptom_responses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["measurement_id", "patient_id"],
            ["measurements.id", "measurements.patient_id"],
            ondelete="CASCADE",
            name="fk_symptom_responses_measurement_patient",
        ),
        CheckConstraint(
            "length(trim(question_identifier)) > 0",
            name="ck_symptom_responses_question_nonempty",
        ),
        CheckConstraint(
            "length(trim(selected_answer)) > 0",
            name="ck_symptom_responses_answer_nonempty",
        ),
        Index("ix_symptom_responses_measurement_id", "measurement_id"),
        Index("ix_symptom_responses_patient_id", "patient_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    measurement_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    question_identifier: Mapped[str] = mapped_column(String(100), nullable=False)
    selected_answer: Mapped[str] = mapped_column(String(500), nullable=False)
    response_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, nullable=False
    )
    measurement: Mapped[Measurement] = relationship(back_populates="symptom_responses")

class ReadingRevision(Base):
    """Append-only projection of one logical event. Version zero is the base row."""
    __tablename__ = "reading_revisions"
    __table_args__ = (
        ForeignKeyConstraint(["measurement_id", "patient_id"],
                             ["measurements.id", "measurements.patient_id"], ondelete="CASCADE"),
        UniqueConstraint("patient_id", "measurement_id", "number"),
        CheckConstraint("number = supersedes + 1 AND number > 0"),
        CheckConstraint("state IN ('active','excluded','non_event')"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int]
    measurement_id: Mapped[int]
    number: Mapped[int]
    supersedes: Mapped[int]
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    before: Mapped[list] = mapped_column(JSON)
    values_after: Mapped[list] = mapped_column(JSON)
    state: Mapped[str]
    action: Mapped[str]


class PatientOptions(Base):
    __tablename__ = "patient_options"
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), primary_key=True)
    invitations: Mapped[bool] = mapped_column(default=True)
    reminders: Mapped[bool] = mapped_column(default=True)


class ProfileArchive(Base):
    __tablename__ = "profile_archives"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    context: Mapped[dict] = mapped_column(JSON)


class AccountSequence(Base):
    """A single high-water mark prevents reuse of deleted account identifiers."""
    __tablename__ = "account_sequence"
    id: Mapped[int] = mapped_column(primary_key=True)
    high: Mapped[int]


PHASE14_TABLES = tuple(m.__table__ for m in (ReadingRevision, PatientOptions, ProfileArchive, AccountSequence))
