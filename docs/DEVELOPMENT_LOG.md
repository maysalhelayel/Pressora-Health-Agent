# Development Log

## 2026-12-24 — Phase 01 initialization

- Inspected the target workspace: it was empty apart from editor settings
  before project files and the automatically provisioned virtual environment
  were created.
- Available interpreters reported by the Python launcher: Python 3.12, 3.13,
  and 3.14.
- The available Python 3.12 interpreter reported version 3.12.2 and was chosen
  as the compatibility baseline instead of the automatically selected Python
  3.13 environment.
- PyPI package metadata was checked for the pinned Flet, pandas, NumPy,
  scikit-learn, and SQLAlchemy versions. The selected releases declare support
  for Python 3.12.
- The dependency resolver completed successfully on Windows/Python 3.12.2 and
  selected compatible binary wheels for the scientific dependencies.
- The pinned direct dependencies installed successfully:

  | Package | Installed version |
  | --- | --- |
  | Flet | 0.28.3 |
  | Flet Desktop | 0.28.3 |
  | SQLAlchemy | 2.0.48 |
  | pandas | 2.2.3 |
  | NumPy | 2.2.6 |
  | scikit-learn | 1.6.1 |
  | argon2-cffi | 23.1.0 |
  | pytest | 8.3.5 |

- Other installed environment packages, as reported by `pip list --format=freeze`:
  `anyio==4.16.0`, `argon2-cffi-bindings==26.2.0`, `certifi==2026.11.20`,
  `cffi==2.1.1`, `cloudpickle==3.1.3`, `colorama==0.4.6`, `greenlet==3.5.6`,
  `h11==0.16.0`, `httpcore==1.0.9`, `httpx==0.29.0`, `idna==3.22`,
  `iniconfig==2.3.1`, `joblib==1.6.0`, `oauthlib==3.3.1`,
  `packaging==26.4`, `pip==24.0`, `pluggy==1.7.0`, `pycparser==3.12`,
  `python-dateutil==4.0.0`, `pytz==2026.6`, `repath==0.9.0`,
  `scipy==1.18.1`, `six==1.17.0`, `threadpoolctl==3.8.0`,
  `typing_extensions==4.16.0`, and `tzdata==2026.6`.

## Phase 01 implementation boundary

The architecture modules are placeholders. The Flet app displays only a
development startup message. No database schema, authentication, patient
profile, clinical rules, agent logic, machine-learning method, or ECG
integration has been implemented.

## 2026-12-25 — Phase 02 database and memory foundation

- Added SQLAlchemy models for users, patient profiles, conditions, medications,
  nullable health targets, measurement schedules, measurements, and symptom
  responses.
- Added a centralized SQLite engine/session manager, foreign-key enforcement,
  schema initialization, UTC timestamp handling, and rollback-on-error
  transaction scopes.
- Added patient-scoped repositories and Argon2id password hash/verification
  helpers. No login or registration UI was added.
- Replaced the patient-memory placeholder with immutable static/dynamic memory
  views and repository-backed write/retrieval methods. Future analysis
  collections remain empty placeholders.
- Added a database initialization command. Default application database:
  `data/pressora.db` (ignored by Git); tests use temporary files.
- Added database design and patient-memory documentation. The schema stores
  structural non-negative values and ordered ranges only; it contains no
  medical thresholds or classifications.
- The Phase 02 test outcomes are recorded in `TESTING_LOG.md`.

## 2026-12-25 — Phase 03 authentication and onboarding

- Added an additive SQLite migration for persisted onboarding step, completion,
  and optional patient-entered daily measurement frequency.
- Added username/password registration and login services, generic failed
  login feedback, Argon2id integration, and a minimal identity object that
  excludes password hashes.
- Stored authenticated identity in per-client Flet session memory. Protected
  navigation returns unauthenticated clients to login; logout clears that
  client's session.
- Added a resumable four-step onboarding flow for personal information,
  optional patient-provided history, optional physician-defined targets, and
  daily frequency/times. Final completion requires exactly one unique active
  time per required daily measurement.
- Added protected home and read-only profile screens. The robot is explicitly
  a visual placeholder; no agent behavior was added.
- Pinned FastAPI 0.115.12 because Flet Web 0.28.3 passes its deprecated
  `openapi_prefix` argument. FastAPI 0.115.12 still accepts it and supports
  Python 3.12; its dependency resolver selected Starlette 0.46.2.
- Installed versions observed after the compatibility pin:

  | Component | Installed version |
  | --- | --- |
  | Python | 3.12.2 |
  | Flet / Flet Web / Flet CLI | 0.28.3 / 0.28.3 / 0.28.3 |
  | FastAPI / Starlette | 0.115.12 / 0.46.2 |
  | SQLAlchemy | 2.0.48 |
  | argon2-cffi | 23.1.0 |
  | Pytest | 8.3.5 |

- Initialized the existing `data/pressora.db`; migration version 1 is present
  and the database contains zero users and zero patient profiles.
- `python -m pip check`: no broken requirements found.
- `python -m pytest`: 35 passed.
- Flet web smoke test: local page returned HTTP 200 and rendered the Pressora
  login screen.
- No authentication UI, onboarding, database, or data-layer behavior claims
  healthcare regulatory compliance or clinical validation.

## 2026-12-25 — Onboarding validation and schedule controls

- Required at least one physician-provided target value before the patient can
  continue. Other unknown target fields remain blank; no target is generated.
- Routed previously completed profiles without any target value back to the
  required target step.
- Replaced the daily-frequency question and free-form time field with addable
  hour and AM/PM selectors. Minutes are fixed to `:00`, duplicate times are
  rejected, and the stored daily frequency is derived from the selected times.
- Updated the read-only profile to show schedule times in 12-hour format without
  a separate frequency count.
- Added a profile edit action that reopens the existing prefilled onboarding
  steps and saves changes through the same account-scoped service.

## 2026-12-25 — Phase 03 profile layout refinement

- Reworked the profile header into responsive brand/navigation and sign-out
  columns. They align on wider screens and stack on narrow screens to prevent
  the sign-out control from being clipped.
- Kept the profile vertically scrollable and refined section spacing, text
  hierarchy, and alignment using the established theme.
- Unspecified physician targets now display as `Not specified` without a unit;
  provided values continue to show their units.
- Preserved the temporary robot placeholder and existing authentication,
  onboarding, and database architecture. No agent or medical logic was added.

## 2026-12-25 — Phase 04 perception and measurement evaluation

- Added immutable typed measurement, patient-context, target-range,
  validation, metric-result, rule-trace, and completeness data structures.
- Implemented field-specific input validation and patient-scoped perception.
  Valid readings are positive whole numbers compatible with the existing
  SQLite integer schema; no physiological plausibility thresholds are applied.
- Implemented deterministic target comparisons with five stable rule IDs,
  inclusive complete-range boundaries, explicit partial-range handling, and
  fixed template explanations. No diagnosis, clinical risk class, or safety
  assessment is produced.
- Added a version-2 additive migration and a patient-scoped evaluation table.
  Measurement, target snapshot, rule result, timestamp, and rule version are
  persisted atomically; snapshots preserve the bounds used at evaluation time.
- Integrated saved evaluations into dynamic patient memory and added the
  three-step measurement prototype and structured result screen.
- Updated architecture, algorithm, database, patient-memory, and user-flow
  documentation. Added dedicated perception, measurement evaluation,
  symbolic rules, and explainability guides.
- Pattern recognition, machine learning, forward chaining, medical safety
  assessment, scheduling, reports, and ECG integration remain out of scope.

## 2026-12-26 - Phase 04 integration fixes

- The desktop process started at 03:06 on December 25 using the project
  environment and pressora.app. UI files were updated at 04:01-04:12.
  Close the old instance and launch from the project root in PowerShell
  with `.\.venv\Scripts\python.exe -m pressora.app`.
- Moved Record measurement above the companion panel. The existing controller
  routes authenticated input through Perception, evaluation and PatientMemory.
  The brand text can shrink, the step header wraps and the result uses the
  application scroll area without a second vertical scroll or expanded footer.
- Supersedes the earlier mandatory target rule. All fields may be blank,
  including when resuming completed accounts. Supplied ranges are still checked.
  No schema migration or clinical rules were added.

## 2026-12-26 · Phase 05 historical observations

- Added typed statistical results, independent metric processing, rolling
  averages, elapsed-day regression, descriptive distributions, paired local
  comparisons, historical target runs and one-to-one schedule accounting.
- Added migration 3 and secured snapshot storage in dynamic memory.
  Existing schedules have no reliable creation timestamp. Their tracked
  history begins at upgrade. New edits record revisions transactionally.
- Added the protected Health patterns preview with native Flet charts.
  Browser review identified fractional chart indices and prompted integer
  tick spacing. The original measurement controls remain unchanged.
- Added an isolated demonstration, numerical tests, persistence tests and
  documentation. No Phase 06 or independent ECG work was performed.

## Phase 05A · Companion home

Replaced the dashboard with inline entry after authenticated setup. The
robot and session controls share a responsive screen. Existing service calls
remain behind final submission. A local draft token guards against repeated
or discarded submissions and the controller rechecks the active page and
identity. No database schema or analysis code changed. See UI_DESIGN_SYSTEM.md.

## Phase 06 · Isolation Forest

Added a filtered, patient-local training dataset and a separately held-out
latest eligible session. On-demand review uses a fixed seed, 100 trees and
a minimum of 30 earlier sessions by default. Version 6.0 stores the typed
finding in the existing JSON snapshot and rejects incompatible current
results. No schema change, historical deletion or device-specific clinical
limit was introduced. Home keeps its immediate keypad and robot. A separate
verification action handles long or non-plain entries. See PHASE_06_STUDY.md.


## Phase 07 reasoning

Added the authenticated reasoning service, 29 versioned productions, transactionally stored explanations and robot responses. Corrected synthetic comparison IDs and added migration 4. See the [Phase 07 study](PHASE_07_STUDY.md).


## Phase 07A mobile reviews

Replaced dense result and historical views with responsive reading cards and a single selected chart. Added client preferences, fixed companion and navigation, expandable evidence and keyboard-focusable controls. A closed-window save regression required distinguishing the profile_schedule input from H05. Rules and analytical settings remain unchanged. See the [design](PHASE_07A_DESIGN.md).


## Phase 07B robot presentation

Extended the nine existing robot poses to eleven with informative and learning states. Added native canvas expressions, shoulder gestures, theme-aware lighting and reduced-motion behavior. Preserved the mobile navigation and the removal of technical details. No detection of patient emotions or clinical classification is performed. See the [robot report and visual evidence](PHASE_07B_ROBOT.md).


## Phase 08 guided interaction

Added 12 versioned definitions, 12 control states, scoped recovery, a three-question default budget and a mobile check-in using the existing robot. The 29 reasoning rules are unchanged. No Phase 09 behavior was added. See the [study and reproduction steps](PHASE_08_STUDY.md).


## Phase 09 health knowledge and safety

Added the Phase 09 catalog, approval gate, evidence and priority checks, audit storage and presentation integration. K01 and Q01 remain pending. No clinical reviewer or active medical rule is configured. See the [study and evidence](PHASE_09_STUDY.md).


## Phase 10 proactive behavior and scheduling

Added foreground scheduling, a manual clock, six deterministic triggers and a persistent nine-state reminder lifecycle. Browser testing exposed an inherited extra primary key in the initial mapping. The corrected model uses the patient key alone. No new dependencies, external messaging, medical rules or ECG features were added. See the [study and evidence](PHASE_10_STUDY.md).


## Phase 11 health reports

Added two review formats, five reporting windows, optional identity fields, archived target validation, chronological charts and local PDF export. The application never substitutes an account username for the optional report name. Schema 7 and the analytical engines are unchanged. See the [study and evidence](PHASE_11_STUDY.md).


## Phase 12 integration and testing

Aligned evidence filtering across reports and trends, verified replay and reminder identity, restored schedule-backed questions, guarded UI failure paths and reduced PDF table layout costs. No schema migration. See [change inventory](PHASE_12_STUDY.md).


## Phase 12A anomaly evaluation

Reproduced the 40-query benchmark and implemented a bounded validation search, frozen selection, paired evaluation, grouped uncertainty, timing and SVG rendering. The .59 candidate reduced false alarms but missed 53.72% of injected shifts. Retained version 6.0. No clinical rules activated. See the [study](PHASE_12A_STUDY.md).


## Phase 13 final UI and interactive robot

Refined the existing companion and measurement flow, added fixed home navigation and invitation safeguards, retained current rules and schema v7, and captured synthetic browser evidence. No new clinical logic or production model was introduced. See the [Phase 13 study](PHASE_13_STUDY.md).


## Phase 14 - History, settings and patient data management

Added patient-scoped history, confirmed corrections, analytical exclusions, nonexistent-event handling, prospective profile and schedule changes, device and patient preferences, password changes and transactional account deletion. [Study and inventory](PHASE_14_STUDY.md) and [privacy review](phase14/privacy_security_review.md). Database encryption remains pending approval.
