# Patient Memory Foundation

## Status

`pressora/agent/patient_memory.py` is implemented as a repository-backed data
access facade, independent of Flet. Phases 03 and 04 use it for onboarding,
profile display, patient-context perception, measurement persistence, and
retrieval of stored target-comparison results. It does not infer patterns,
classify clinical safety, diagnose, or generate treatment guidance.

Construct `PatientMemory(session, user_id)` within a
`Database.session_scope()` transaction. The required user identifier is the
account scope; methods that accept a patient ID still verify that it belongs to
that account.

## Static memory

Static memory represents profile and patient-provided context:

- Patient profile (age and sex)
- Health conditions and optional notes
- Medications and optional patient-provided details
- Physician-provided health target values; unknown values remain `None`
- Measurement schedule times and enabled state
- Daily frequency derived from the number of configured schedule times

`get_static_memory(patient_id)` returns an immutable `StaticMemory` value, or
`None` if that patient is not owned by the supplied account scope. Unknown
targets remain `None`; no default values are inserted. The onboarding service
uses the authenticated account's user ID to select its profile; the UI does not
provide an authoritative patient ID.

## Dynamic memory

Dynamic memory represents time-varying recorded information:

- Historical measurements, in chronological order
- Stored target-comparison results linked to those measurements
- Predefined-question symptom responses attached to those measurements

`get_dynamic_memory(patient_id, start=..., end=...)` optionally filters
measurements to the half-open time range `[start, end)`. Responses are limited
to the measurements included in that result. Measurement times must be
timezone-aware and are stored in UTC.

`record_measurement` and `record_symptom_response` write through the same
patient-scoped repositories. The caller controls commit/rollback by using the
database session context manager.

`record_measurement_evaluation` stores a structured evaluation result for an
existing patient measurement. The saved result includes the rule version,
evaluation timestamp, metric values/statuses, rule identifiers, deterministic
explanations, and a snapshot of all target bounds used. `get_dynamic_memory`
returns an evaluation only when its measurement is included in the requested
history result. Evaluation JSON is validated when converted back into typed
memory objects; malformed stored payloads raise an error rather than being
silently ignored.

The measurement service writes the measurement and comparison result within
one `Database.session_scope()` transaction. A failure in either write rolls
back both. The repositories derive ownership from the authenticated account
scope and verify the patient/measurement relationship.

## Phase 05 historical observations

Unfiltered `get_dynamic_memory` exposes the latest generated snapshot, when
present, in `detected_patterns`. Each PatternRecognitionResult carries the
actual period, settings, algorithm version and generation time. Read its
adherence field directly. In version 6.0, anomalies holds the corresponding
typed anomaly review, including insufficient or unflagged results. Check
status and prediction before interpretation. A scoped, older or changed
latest snapshot is withheld. Call PatternService.review to refresh inputs.

Filtered memory and analysis source reads omit old patterns to avoid nesting
results or returning unrelated periods. The facade verifies ownership,
retrieves schedule_history and writes through save_patterns. PatternRepository
provides history in insertion order. Use PatternRecognitionResult.restore on
the stored JSON payload for a typed historical result. Result containers
should be treated as read-only. No engine acts on the observations.

## Pressure consistency and baseline access

Raw measurements remain accessible only within the authenticated account.
MeasurementMemory.consistency_flag is INCONSISTENT_PRESSURE for systolic less
than or equal to diastolic. This is computed on read. DynamicMemory.measurements
and the archived target comparisons are audit data. Use baseline_measurements
for optional perception history and Phase 06 Isolation Forest features.
Raw rows count exclusions only in the forest pipeline. The model receives
three numeric columns and no patient identifiers or audit metadata.

Version 5.1 stores only eligible sessions in PatternRecognitionResult.history.
The separate excluded_history retains flagged values, IDs, timestamps and
archived comparison details. Counts, averages, regression, dispersion, time
groups and target frequencies exclude the entire flagged session including
pulse. Exclusions interrupt target runs. Adherence uses recording times and
IDs independently of values, so an existing recorded event still counts.
Raw repository writes bypass interactive validation and must never serve as
an unfiltered baseline. No rows are permanently marked or removed.

## Privacy boundary

Memory results are purpose-specific immutable data objects; they do not contain
account usernames or password hashes. The `UserRepository` is not exposed by
the memory facade. Patient records remain sensitive data, and local SQLite
storage has no database encryption at rest in this phase.

The four onboarding steps persist partial progress, so an authenticated user
can resume setup after signing in again. Phase 04 adds only explicit target
comparisons to dynamic memory; it does not create inferred patterns, anomaly
records, statistical analyses, or adherence records.


## Phase 07 reasoning

Dynamic memory exposes typed reasoning_results for the selected readings. Analytical source reads omit prior reasoning so conclusions cannot feed themselves. See the [Phase 07 study](PHASE_07_STUDY.md).


## Phase 08 guided interaction

Dynamic memory includes owned dialogues with reasoning-enabled reads. Self-reports are separate from documented profile data and analytical inputs. Reading circumstances remain scoped to the original reading. Daily questions expire at local midnight in Asia/Amman. Future responses are excluded. See the [study and reproduction steps](PHASE_08_STUDY.md).


## Phase 09 health knowledge and safety

PatientMemory.safety_history checks ownership and embedded scope. Dynamic memory includes audit snapshots with reasoning-enabled reads. These historical presentation records never become new clinical evidence. See the [study and evidence](PHASE_09_STUDY.md).


## Phase 10 proactive behavior and scheduling

PatientMemory.proactive reads an owned reminder ledger and validates the embedded patient ID. save_proactive persists guarded transitions and evidence references in the caller transaction. Dismissals and deferrals are excluded from clinical, statistical and adherence inputs. See the [study and evidence](PHASE_10_STUDY.md).
