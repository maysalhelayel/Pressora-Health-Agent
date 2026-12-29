# Database Design

## Scope and status

Phases 02–04 and Phase 05 implement a local SQLite database through SQLAlchemy. The schema
stores account credentials as password hashes, relates health records to a
patient profile and owning account, persists onboarding progress, and stores
measurement comparisons with the target snapshot used at evaluation time. It
does not define clinical rules, medical classifications, or default health
targets.

The default file is `data/pressora.db` under the project root. Run
`python -m pressora.database` from the activated project environment to
initialize it. Automated tests use temporary database files.

## Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o| PATIENT_PROFILES : owns
    PATIENT_PROFILES ||--o{ HEALTH_CONDITIONS : records
    PATIENT_PROFILES ||--o{ MEDICATIONS : records
    PATIENT_PROFILES ||--o| HEALTH_TARGETS : has
    PATIENT_PROFILES ||--o{ MEASUREMENT_SCHEDULES : schedules
    PATIENT_PROFILES ||--o{ SCHEDULE_REVISIONS : tracks
    PATIENT_PROFILES ||--o{ PATTERN_RESULTS : analyzes
    PATIENT_PROFILES ||--o{ MEASUREMENTS : records
    MEASUREMENTS ||--o{ SYMPTOM_RESPONSES : has
    MEASUREMENTS ||--o| MEASUREMENT_EVALUATIONS : compared_with

    USERS {
        integer id PK
        string username UK
        string password_hash
        datetime created_at
        datetime updated_at
    }
    PATIENT_PROFILES {
        integer id PK
        integer user_id FK,UK
        integer age
        string sex
        integer onboarding_step
        integer required_daily_frequency "nullable"
        boolean onboarding_completed
        datetime created_at
        datetime updated_at
    }
    HEALTH_CONDITIONS {
        integer id PK
        integer patient_id FK
        string condition_name
        string notes
    }
    MEDICATIONS {
        integer id PK
        integer patient_id FK
        string medication_name
        string details
    }
    HEALTH_TARGETS {
        integer id PK
        integer patient_id FK,UK
        integer systolic_min
        integer systolic_max
        integer diastolic_min
        integer diastolic_max
        integer heart_rate_min
        integer heart_rate_max
        datetime created_at
        datetime updated_at
    }
    MEASUREMENT_SCHEDULES {
        integer id PK
        integer patient_id FK
        time scheduled_time
        boolean enabled
    }
    MEASUREMENTS {
        integer id PK
        integer patient_id FK
        integer systolic
        integer diastolic
        integer heart_rate
        datetime measured_at
        datetime created_at
    }
    MEASUREMENT_EVALUATIONS {
        integer id PK
        integer patient_id FK
        integer measurement_id FK
        datetime evaluated_at
        string rule_version
        json target_snapshot
        json result_payload
    }
    SYMPTOM_RESPONSES {
        integer id PK
        integer patient_id FK
        integer measurement_id FK
        string question_identifier
        string selected_answer
        datetime response_at
    }
```

`schema_migrations` is schema metadata, not patient data; it records applied
migration versions.

`SYMPTOM_RESPONSES` has a composite foreign key from
`(measurement_id, patient_id)` to `(measurements.id, measurements.patient_id)`.
This ensures a response cannot be attached to a measurement belonging to a
different patient, even if someone bypasses repository methods.

## Tables and relationships

| Table | Purpose and constraints |
| --- | --- |
| `users` | Unique username, Argon2id password hash, and UTC creation/update timestamps. No email or plaintext password column. |
| `patient_profiles` | One profile per user (`user_id` is unique); stores age, selected sex value, onboarding step/completion, and an internal daily-frequency value derived from configured schedule times. The onboarding service accepts the fixed sex choices documented in `USER_FLOW.md`. No weight, height, or BMI. |
| `health_conditions` | Zero or more patient-provided condition names and optional notes per profile. |
| `medications` | Zero or more patient-provided medication names and optional details per profile; no recommendation or treatment behavior. |
| `health_targets` | Zero or one physician-defined target set per profile. Each minimum and maximum is nullable and defaults to `NULL`; paired bounds must be ordered. All six bounds can remain `NULL` after onboarding. |
| `measurement_schedules` | Multiple local wall-clock times per profile; duplicate times for one profile are prohibited. The onboarding UI collects hour and AM/PM, fixes minutes to `:00`, and derives the stored daily frequency from the active schedule count. `enabled` defaults to true. |
| `measurements` | Blood pressure values in mmHg, heart rate in bpm, UTC measurement time, and UTC record-creation time. |
| `measurement_evaluations` | One patient-scoped target-comparison result per measurement. Stores the rule version, evaluation timestamp, JSON snapshot of all six target bounds, and JSON metric statuses/explanations/rule traces. |
| `symptom_responses` | A predefined question identifier and selected answer linked to a measurement and the same patient. |

All primary keys are generated integers. Patient foreign keys cascade deletes,
and SQLite foreign-key enforcement is enabled at connection time. Usernames,
condition names, medication names, question identifiers, and answers reject
blank text. Age, measurements, and target bounds are non-negative integers;
target minimums cannot exceed their corresponding maximums. These are data
integrity checks, not medical thresholds or classifications.

Measurement timestamps are required to be timezone-aware and are stored
normalized to UTC. Schedule times represent local wall-clock times; the schema
does not record a timezone or run a scheduling engine. Frequency is stored on
the patient profile as a derived count; schedule/time consistency is checked by
the onboarding service, not by a database trigger.

## Database architecture

`pressora/database/connection.py` owns the SQLAlchemy engine and session
factory. `Database.initialize()` creates missing tables and calls the
additive, versioned migration in `pressora/database/migrations.py`. Migration
version 1 adds the onboarding state and optional daily-frequency columns to
an existing Phase 02 `patient_profiles` table, preserving existing rows. It
also records the applied version in `schema_migrations`. Migration version 2
creates `measurement_evaluations` if it is absent. Each evaluation has a
composite foreign key to `(measurement_id, patient_id)` and is unique per
patient/measurement pair.

`Database.session_scope()` defines a transaction: successful work commits;
exceptions roll it back and are re-raised. Repository methods flush but do not
commit, allowing callers to combine operations atomically.

SQLAlchemy ORM expressions produce parameterized database operations.
`pressora/database/models.py` defines the relational tables, constraints,
indexes, and ORM relationships. `pressora/database/repositories.py` provides
entity-oriented create, retrieve, update, and delete methods.

## Repository Pattern

The Repository Pattern is a software design pattern: application code requests
entity operations through repository objects rather than embedding SQL in the
Flet UI or agent. Every patient-data repository is constructed with a `user_id`;
patient and child-record queries also require a `patient_id` and join back to
that owning user. An out-of-scope read returns no record, and writes for an
unowned patient fail. `AuthenticationService` uses the separate user
repository for credential lookup and returns only a minimal public identity to
the UI.

The repository pattern is not a health algorithm. SQLAlchemy is the ORM library;
SQLite is the database engine.

## Security and limitations

- Passwords are hashed using Argon2id through `argon2-cffi`. Password strings
  are not stored. Verification returns a boolean and does not log credentials.
- Patient memory objects contain patient data but no username or password hash.
- Patient-data repositories enforce user ownership in their queries. Foreign
  keys and the composite symptom-response relationship provide additional
  structural integrity.
- Database exceptions are surfaced; transaction failures roll back rather than
  being converted into success-shaped results.
- The measurement service saves a measurement and its evaluation in one
  transaction. The target snapshot is separate from the mutable current target
  profile, preserving historical explanations after target edits.
- The local SQLite file is **not encrypted at rest** by this project. Protect
  the file with operating-system access controls and do not commit it. This
  project does not claim compliance with healthcare privacy regulations.
- SQLite is intended here for a local development foundation, not concurrent
  multi-host access. Encryption, backups, retention, and production deployment
  controls are not implemented.
- `create_all()` is not a schema migration system; only the explicitly coded
  onboarding and evaluation migrations are supported so far.
- Requiring a physician-provided target value and deriving frequency from
  schedule entries are onboarding-service rules; direct low-level repository
  writes can bypass those workflow-level checks.
- No scheduler or reminder engine exists in this phase.
- Stored comparisons are not a clinical record validated against a medical
  standard. Database encryption at rest is not implemented.

## Phase 05 · additive migration 3

Both tables reference patient_profiles.id with ON DELETE CASCADE. The
initializer uses create-if-absent checks and schema_migrations records version
3. No legacy columns, patient rows or completed measurements are rewritten.

| Table | Stored data |
| --- | --- |
| schedule_revisions | Indexed patient ID, revision ID, effective UTC timestamp and JSON array of enabled local clock times |
| pattern_results | Indexed patient ID, record ID, UTC generation timestamp, input signature and versioned result JSON |

At upgrade, completed profiles with enabled schedules receive a baseline
effective at upgrade only. Earlier periods remain unknown. Repeated startup
does not duplicate baselines. Later schedule edits record the enabled set
in the same transaction. A draft suspends tracking. An empty array indicates
no active slots. The onboarding replacement records the final set once.

The unique pair (patient_id, signature) and SQLite conflict handling prevent
repeated writes of equivalent analyses. SHA-256 summarizes canonical source
rows, archived target facts, parameters, version, revisions, closed matches
and explicit period boundaries. Automatic clock movement alone reuses the
original snapshot and its actual cutoff. Explicit new periods create distinct
snapshots. The signature is a deduplication key and provides no encryption.

The stored source copy preserves history through later edits. Deleting an
individual reading does not erase earlier snapshot copies. Deleting the
profile cascades to snapshots. Before any real deployment define retention,
erasure and encryption policies. Tests cover repeated upgrade, legacy row
preservation and transaction rollback on temporary databases.

## Phase 06 · Versioned result payloads

No schema change is required. Existing pattern_results rows retain their
original JSON. Version 6.0 includes the typed anomaly finding, evidence IDs,
exclusion counts, configuration and model library version in the payload.
The deduplication signature covers findings and source data while ignoring
moving clock metadata. See [snapshot selection](PHASE_06_STUDY.md) for
supersession, stale data and damaged-row handling.


## Phase 07 reasoning

Migration 4 adds reasoning_results. A composite foreign key binds measurement_id and patient_id. A unique (patient_id, measurement_id, signature) key deduplicates the JSON trace independently of generated_at. Existing histories are retained. See the [Phase 07 study](PHASE_07_STUDY.md).


## Phase 08 guided interaction

Migration 5 adds dialogue_sessions with an ID, patient and measurement ownership, unique session per patient and reading, and a JSON snapshot. The composite foreign key cascades reading deletion. SQLite reserves the writer before request validation and commits answers with the next state. See the [study and reproduction steps](PHASE_08_STUDY.md).


## Phase 09 health knowledge and safety

Migration 6 creates safety_audits with a unique composite owner and reading pair. A failed insert rolls back the whole new reading transaction. Explicit reading deletion cascades. Old readings remain untouched. The previous app can leave the table in place. Restore a verified pre-migration backup for a full schema rollback after reconciling intervening data. See the [study and evidence](PHASE_09_STUDY.md).


## Phase 10 proactive behavior and scheduling

Migration 7 adds proactive_memory keyed by patient_id with cascading profile deletion. The JSON ledger stores scoped opportunity records and an audit log. SQLite reserves the writer before checking prior state. A failed reminder update rolls back independently of measurement saving. The table is additive and can remain during application rollback. See the [study and evidence](PHASE_10_STUDY.md).


## Phase 14 - History, settings and patient data management

Schema 8 adds reading_revisions, patient_options, profile_archives and account_sequence. Original readings and prior evidence stay intact. See [backup, migration and rollback](phase14/history_architecture.md) before opening an existing database.
