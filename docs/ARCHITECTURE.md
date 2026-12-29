# Architecture

## Status and principles

Phase 04 adds structured measurement perception and deterministic comparison
with the authenticated patient's physician-defined targets. The UI does not
contain SQL or comparison rules. No clinical safety assessment, diagnosis,
treatment or medical outcome prediction is implemented. Phase 05 adds descriptive
regression. Phase 06 adds a separate unsupervised statistical flag.

The intended future system is modular and hybrid: verified Medical Safety
logic must take priority over personalization or statistical analysis. The
current comparison rules use only patient-entered target bounds; no medical
thresholds or clinically validated rules are implemented.

## Current module responsibilities

| Area | Current responsibility |
| --- | --- |
| `pressora/app.py` | Flet entry point; lazily creates one shared database manager and closes it on exit. |
| `pressora/ui/application.py` | Per-client UI controller, route protection, service calls, and safe feedback. |
| `pressora/ui/auth_screens.py` | Username/password login and registration controls. |
| `pressora/ui/onboarding_screens.py` | Four structured profile-setup screens. |
| `pressora/ui/home_screens.py` | Protected companion home with a persistent robot, interchangeable entry and result panels, and profile view. |
| `pressora/ui/companion.py` | Native character geometry, animation lifecycle, visual states, dialogue and presentation controls. |
| `pressora/ui/measurement_controls.py` | Shared floating card, reading display and circular keypad. |
| `pressora/ui/measurement_screens.py` | Three-step numeric measurement prototype and structured comparison-result view. |
| `pressora/ui/theme.py` | Shared Flet-only colors and control helpers. |
| `pressora/services/authentication.py` | Username/password validation, registration/login, safe identity DTO, and per-client session abstraction. |
| `pressora/services/onboarding.py` | Account-scoped, transactional persistence and onboarding resume state. |
| `pressora/services/measurements.py` | Validates input, selects the authenticated account's profile, runs perception and comparison, and atomically saves a measurement with its evaluation. |
| `pressora/database/connection.py` | SQLite engine, foreign keys, sessions, transactions, initialization, and migration invocation. |
| `pressora/database/migrations.py` | Versioned additive migrations for onboarding fields and measurement evaluation records. |
| `pressora/database/models.py` | Relational entities, constraints, and ORM relationships, including immutable evaluation snapshots. |
| `pressora/database/repositories.py` | Account-scoped database operations for profiles, targets, measurements, and evaluations. |
| `pressora/security/passwords.py` | Argon2id hash and password-verification functions. |
| `pressora/agent/data_models.py` | Immutable typed inputs, targets, patient context, validation results, rule traces, and evaluation results. |
| `pressora/agent/perception.py` | Structural input validation and assembly of static patient context plus optionally requested measurement history. |
| `pressora/agent/measurement_evaluation.py` | Pure symbolic comparisons against available patient-specific target bounds; deterministic explanations and serialization helpers. |
| `pressora/agent/patient_memory.py` | Patient-scoped static/dynamic memory facade and persisted comparison retrieval; no clinical reasoning. |
| `pressora/agent/anomaly_detection.py` | Filtered historical feature construction, strict holdout and patient-specific Isolation Forest. |
| `pressora/agent/pattern_models.py` | Versioned input and output contracts. |
| `pressora/agent/pattern_recognition.py` | Historical computations without Flet or database writes. |
| `pressora/services/patterns.py` | Account resolution, period selection, analysis and transactional storage. |
| `pressora/ui/pattern_screen.py` | Protected development preview using native charts and the floating panel. |

The remaining proposed modules are
`action.py` and `controller.py`. They remain placeholders.

## Account and request flow

1. Flet creates a `PressoraApplication` controller for one client.
2. The controller reads the identity from that client's `page.session`; without
   an authenticated identity it renders only the login/registration flow.
3. The authentication service verifies credentials or creates an account.
   It returns a minimal identity object without a password hash.
4. For an authenticated account, the onboarding service derives the patient
   scope from `user_id`, loads persisted progress, and displays the required
   setup step.
5. Each step writes through repositories inside a transaction. The target step
   accepts six blank fields. Schedule completion requires
   at least one distinct time; its stored daily frequency is derived from the
   number of configured time slots.
   Missing targets do not invalidate completed profiles.
6. Completed users can open the home and read-only profile screens. Logout
   clears the client session.
7. The profile's **Edit profile** action opens the same four-step flow with
   stored values prefilled. Edits use the existing account-scoped onboarding
   service and are persisted step by step.
8. An authenticated patient can open the measurement prototype. Perception
   validates the three structured readings, retrieves that account's static
   memory and optionally requested history, and produces a typed patient
   context. The evaluation module compares each reading only with the
   corresponding available patient-entered target.
9. The measurement service inserts the measurement and its evaluation result
   in one database transaction. The evaluation row stores a snapshot of all
   physician target bounds and the versioned rule output.
10. The result screen presents the target comparison and explicitly states
    that clinical safety assessment has not been implemented.

```mermaid
flowchart LR
    UI["Protected Flet measurement prototype"] --> SVC["Measurement service"]
    SVC --> VAL["Perception validation"]
    VAL --> MEM["Account-scoped patient memory"]
    MEM --> CTX["Patient context and optional history"]
    CTX --> EVAL["Symbolic target comparison"]
    EVAL --> TX["Atomic measurement + target snapshot + result"]
    TX --> UIRESULT["Target-comparison result screen"]
```

## Persistence and migration

`Database.session_scope()` commits successful work and rolls back and
re-raises exceptions. Repository methods flush but do not commit, allowing the
onboarding service to replace records atomically. SQLite foreign-key checks
are enabled on each connection.

Schema initialization creates missing tables and applies an additive,
versioned migration. Migration version 1 adds onboarding step, completion, and
optional daily-frequency fields to existing patient profiles. Version 2 adds
the patient-scoped `measurement_evaluations` table with a composite foreign
key to its measurement, rule version, evaluation timestamp, target snapshot,
and structured rule result. Existing patient rows are preserved. The default
database path is `data/pressora.db`.

## Intended future agent flow

The future Health Knowledge Base and Medical Safety module must use verified,
authoritative medical sources and take priority over personalized target
comparisons and any later statistical or learned output. Phase 04 does not
implement that safety layer. Historical data is available to perception only
when requested. Phase 05 computes historical observations independently.

## Phase 05 request flow

Home checks the session and completed setup. PatternService resolves the single
profile in the account, reads dynamic memory and schedule revisions, computes
a versioned result, and saves or reuses the matching record in one session.
The controller checks the user again before displaying the result. The Health patterns view remains on demand. Phase 07 also calls the typed
analysis directly during submission. The authenticated reasoning service builds
a measurement-specific evidence set and the independent agent engine returns
a traced decision before commit. See the [reasoning architecture](PHASE_07_STUDY.md).

## Pressure consistency before Phase 06

Both entry and service validation share the ordering rule in data_models.
Historical rows receive a derived flag at read time. No data migration,
historical edits or automatic re-evaluation occur. Dynamic memory separates
raw observations from baseline-eligible sessions. The Health patterns preview
merges eligible and flagged histories for display only. Each exclusion
notice shares the text control of its reading so that the reason stays
attached to the correct timestamp and values when the list wraps.

Analysis version 5.1 includes both partitions in its input signature. Dynamic
memory omits prior-version snapshots from current results. The next requested
review calculates a new snapshot. Repository history retains old payloads for
audit only. Consumers must check the analysis version before using archived
results. See PATIENT_MEMORY.md for the data contract.

## Phase 06 statistical review

The on-demand review calls detect with the authenticated dynamic memory.
Only baseline_measurements supplies feature rows. Raw history is accessed
for exclusion counts. Scoring the latest eligible session separately prevents
training on the query. The UI renders the result under Health patterns.
The home companion remains responsible for measurement entry. No anomaly
score controls the robot, access to saving or medical conclusions.

Version 6.0 supersedes older results. The service recomputes from source
evidence and checks equivalent stored findings before reusing them. Dynamic
memory returns current compatible snapshots only. See [study notes](PHASE_06_STUDY.md)
for the signature policy, limitations and experiments.

## Architectural boundaries

- UI, services, repositories, and agent memory are separate layers.
- Patient reads/writes require account scope; UI never accepts a patient ID as
  authority for ownership.
- Authentication is local and has no login or registration screen backed by a
  remote identity provider.
- No medical threshold, disease classifier, clinical safety classification,
  diagnosis, triage, or treatment logic is present. The current rule engine
  reports target comparisons only.
- No final UI, external LLM, free-text/voice conversation, or ECG integration
  is present.
- SQLite is local and has no project-provided encryption at rest or production
  multi-host guarantees. No regulatory compliance is claimed.


## Phase 07A mobile reviews

The Flet Review shell in ui/visual.py positions the robot and navigation outside the scrollable body. ui/reading.py presents archived comparisons and scoped reasoning. ui/pattern_screen.py uses report-zone date filtering and a separate current target reference. The profile_schedule input key keeps static schedule data separate from the H05 conclusion. See the [design](PHASE_07A_DESIGN.md).


## Phase 07B robot presentation

The Flet layer uses Interaction events and the authenticated reasoning result to select an immutable Pose. ExpressionController resolves priority once per result. Companion handles facial paths, gestures, theme-specific local light and one cancellable task. The analytical pipeline has no dependency on visual state. See the [robot report and visual evidence](PHASE_07B_ROBOT.md).


## Phase 08 guided interaction

The Flet check-in delegates to DialogueService. It validates a stored reasoning decision against patient memory, invokes the independent adaptive_interaction state machine and persists the result. The question_bank module owns priority, branches and validity. The saved result remains accessible independently. See the [study and reproduction steps](PHASE_08_STUDY.md).


## Phase 09 health knowledge and safety

An immutable release catalog separates sources, entries, rule approvals and activation. The safety adapter consumes scoped forward-chaining evidence without changing the 29 rules. The domain engine orders outcomes. Lead guidance precedes robot feedback, comparison cards and optional dialogue. See the [study and evidence](PHASE_09_STUDY.md).


## Phase 10 proactive behavior and scheduling

A page-local foreground bridge dispatches lifecycle, timer, measurement and dialogue events. ProactiveService resolves the signed-in profile and uses measurement_scheduler to project existing adherence matches, reconcile reminder state, prioritize candidates and record decisions. Scheduling has no clinical authority. See the [study and evidence](PHASE_10_STUDY.md).


## Phase 11 health reports

ReportService reads patient memory in an authenticated transaction. The health_reports module recomputes period-specific analysis and rule findings and freezes a consent-filtered snapshot. Shared report_text templates supply the Flet preview and local ReportLab PDF. No database migration or persistent report cache is used. See the [study and evidence](PHASE_11_STUDY.md).


## Phase 12 integration and testing

Flet handlers and scoped application services coordinate processing. A shared historical cutoff constrains evidence. Submission commits the reading, comparison, reasoning and audit together. Dialogue and reminders have separate transactions. See [execution diagrams](PHASE_12_STUDY.md).


## Phase 12A anomaly evaluation

The offline synthetic_anomaly_optimization and synthetic_anomaly_charts modules operate on generated data and local experiment artifacts. Production has no dependency on experimental thresholds. Patient-scoped forest version 6.0, evidence contracts and schema v7 remain unchanged. See the [study](PHASE_12A_STUDY.md).


## Phase 13 final UI and interactive robot

The shared Home and Review navigation surrounds a scrollable content region. Flet worker callbacks retain transactional service ownership. Companion generation checks, view identity, session tokens and a nonblocking save lock guard stale work. Automatic invitation policy 13.0 gates unsolicited dialogue and proactive FOLLOW without changing persisted analytical results. See the [Phase 13 study](PHASE_13_STUDY.md).


## Phase 14 - History, settings and patient data management

History and Management resolve authenticated ownership within SQLite transactions. Patient memory projects one revision per event before analysis. Changed evidence invalidates dependent findings even across date windows. See [history architecture](phase14/history_architecture.md) and [revision policy](phase14/revision_policy.md).
