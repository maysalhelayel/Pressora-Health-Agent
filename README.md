# Pressora

Pressora is a university project for a personalized health-monitoring agent
focused on blood pressure and heart rate. Phase 04 adds structured measurement
entry, patient-context perception, deterministic comparisons with physician-
defined targets, and patient-scoped persistence. It remains a development
prototype, not a complete medical safety assessment or a diagnostic or
treatment system.

## Phase 15 - Independent ECG images

Open **Profile > ECG images** after sign-in. Select a local JPEG or PNG, review the preview and press **Analyze ECG**. This experimental classifier uses a separate local runtime. Its labels are uncalibrated research outputs. No ECG image or prediction is added to the agent's records, reasoning or reports.

Run `.\.venv\Scripts\python.exe -m pressora.app` for desktop. Alternatively run `.\.venv\Scripts\python.exe -m pressora.local_web` and open http://127.0.0.1:8550 on the same computer. Use one launcher at a time. Model initialization occurs on first analysis. The original compatible sibling interpreter is used on this workstation.

See the [Phase 15 study](docs/PHASE_15_STUDY.md), [runtime setup](docs/phase15/dependency_review.md), [artifact inventory](docs/phase15/model_inventory.md) and [verification results](docs/phase15/test_results.txt).

## Phase 14

History now supports date filters, reading details, confirmed corrections, reversible exclusions and revision history. Open Profile then Settings for profile data, optional physician-defined bounds, schedule, accessibility, interactions and account controls.

**Before first launch**, make a protected, consistent SQLite backup. Launch upgrades schema 7 to 8. Patient records and PDFs remain unencrypted. See the [Phase 14 study](docs/PHASE_14_STUDY.md) and [migration instructions](docs/phase14/history_architecture.md).

```powershell
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

## Project history

- Phase 01: project scaffold and environment smoke tests.
- Phase 02: SQLite persistence, patient-scoped repositories, Argon2id password
  utilities, and patient memory.
- Phase 03: authentication services, client-isolated sessions, four-step
  onboarding, and protected home/profile screens.
- Phase 04: measurement input validation, patient-context assembly,
  explainable symbolic target comparisons, atomic measurement/evaluation
  persistence, and a prototype Flet entry/result flow.

- Phase 05: the protected **Health patterns** development preview shows
  historical observations, averages, descriptive trends, time groups, saved
  target comparisons and adherence over documented schedules.

- Phase 05A: the [companion interface](docs/UI_DESIGN_SYSTEM.md) opens
  directly on the first optional reading after authentication and setup.

- Phase 06: **Health patterns** runs a patient-specific Isolation Forest
  review. It needs 30 earlier eligible sessions with variation plus a held-out
  reading by default. It reports exclusions and withholds unsupported scores.
  Run `python -m pressora.synthetic_anomalies` for the isolated experiments.
  See [Phase 06 study notes](docs/PHASE_06_STUDY.md).

- Phase 07 adds 29 forward-chaining rules and patient-scoped reasoning
  traces on submission. Run `python -m pressora.synthetic_reasoning` for
  the 18 isolated cases. See the [study, screenshots and test report](docs/PHASE_07_STUDY.md).

Medical safety
assessment, guided interaction engine, reports, scheduler, and ECG integration
are not implemented.

## Development setup

Python 3.12 is the tested baseline. In PowerShell, from the project root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Close any previously running desktop instance to load the updated screens.
From the project root in PowerShell, run the desktop application with

```powershell
.\.venv\Scripts\python.exe -m pressora.app
```

Or run the web interface locally:

```powershell
flet run --web --port 8550 --module pressora.app
```

The web command is provided by the pinned `flet-cli` dependency. The FastAPI
pin is also required: Flet Web 0.28.3 uses the deprecated `openapi_prefix`
constructor argument, which newer FastAPI releases removed.

Initialize the local database (also initialized on application startup):

```powershell
python -m pressora.database
```

The default file is `data/pressora.db`. It contains sensitive profile data,
is excluded from version control, and is not encrypted at rest by this project.
Use only synthetic data for development and tests.

The home keypad accepts systolic pressure, diastolic pressure and heart rate
in sequence. **Not now** or **Cancel** clears the current draft without a
database write. **Record measurement** starts again from idle. Only **Save
and compare** or submitting the final field records a complete session. The result
compares each value only with that patient's stored physician-defined target.
All six target fields may be blank. A metric with no bounds displays
`TARGET_NOT_SPECIFIED`. This prototype does not assess
clinical safety, diagnose, or recommend treatment.

After completing setup, open **Health patterns** from home. Analysis runs on
demand and saves a versioned snapshot. Schedule history starts when tracking
becomes available. The preview assumes Asia/Amman local time. The service
also accepts explicit time zones and half-open date ranges.

Run the isolated synthetic demonstration without touching any account:

```powershell
python -m pressora.synthetic_patterns
```

Run all automated tests:

```powershell
python -m pytest
```

## Project documents

- [Project specification](./docs/PROJECT_SPECIFICATION.md)
- [Architecture](./docs/ARCHITECTURE.md)
- [Database design](./docs/DATABASE_DESIGN.md)
- [Patient memory](./docs/PATIENT_MEMORY.md)
- [Perception](./docs/PERCEPTION.md)
- [Measurement evaluation](./docs/MEASUREMENT_EVALUATION.md)
- [Symbolic rules](./docs/SYMBOLIC_RULES.md)
- [Explainability](./docs/EXPLAINABILITY.md)
- [Authentication](./docs/AUTHENTICATION.md)
- [UI design system](./docs/UI_DESIGN_SYSTEM.md)
- [User flow](./docs/USER_FLOW.md)
- [Pattern recognition](./docs/PATTERN_RECOGNITION.md)
- [Time series analysis](./docs/TIME_SERIES_ANALYSIS.md)
- [Statistical methods](./docs/STATISTICAL_METHODS.md)
- [Synthetic evaluation](./docs/PATTERN_EVALUATION.md)
- [Algorithms](./docs/ALGORITHMS.md)
- [Development log](./docs/DEVELOPMENT_LOG.md)
- [Testing log](./docs/TESTING_LOG.md)

## Safety and scope

Evaluation states report comparisons with patient-entered physician targets;
they are not medical safety findings. No disease diagnosis, medication
recommendation, treatment modification, or clinical triage is implemented.
Patients should enter targets only as directed by their physician. SQLite
storage is local and unencrypted at rest. The project does not claim healthcare
privacy-regulation compliance or suitability for real-world clinical
monitoring.

No unsupported medical thresholds are used. Future Health Knowledge Base and
Medical Safety modules must use verified authoritative sources and take
priority over target comparisons. Medical outcome prediction,
adaptive interactions, proactive reminders, reports, and ECG integration are
not implemented. Do not modify the independent ECG project.


## Phase 07A mobile reviews

My Reading and My Health Trends now share a mobile-first robot, navigation, light and dark themes, larger review text and reduced motion. See the [design and rendered examples](docs/PHASE_07A_DESIGN.md).


## Phase 08 guided interaction

After saving, choose Start check-in for optional questions when available. Choose Not now to decline for the day. Use Resume check-in from resting Home after an interruption. See the [study and reproduction steps](docs/PHASE_08_STUDY.md).


## Phase 09 health knowledge and safety

No medical rules are active. My Reading shows target comparisons and statistical observations. The Phase 09 safety engine records why pending rules remain excluded. Run python -m pressora.synthetic_safety for isolated routing tests. See the [study and evidence](docs/PHASE_09_STUDY.md).


## Phase 10 proactive behavior and scheduling

Reminders appear only inside an open, active Pressora session. At a configured reading time, choose Take reading, Remind me in 15 minutes or Not now. A requested reminder can appear once more within the original window. Closing the application stops reminders. Run python -m pressora.synthetic_proactive for isolated scenarios. See the [study and evidence](docs/PHASE_10_STUDY.md).


## Phase 11 health reports

Open My Health Trends and choose My Health Report. Select a patient or doctor preview, reporting period and optional personal details. On desktop, Export PDF saves a private, unencrypted copy under a new filename. Web and mobile layouts support preview only. Run python -m pressora.synthetic_reports for the isolated evaluation. See the [study and evidence](docs/PHASE_11_STUDY.md).


## Phase 12 integration and testing

[Integration study, launch commands and evidence](docs/PHASE_12_STUDY.md). The local prototype has completed Phase 12 testing. Clinical validation remains pending.


## Phase 13 final UI and interactive robot

Phase 13 includes a responsive companion, accessible review text controls and statistical invitation guardrails. The production forest remains at version 6.0. Clinical release remains disabled. See the [Phase 13 study](docs/PHASE_13_STUDY.md).
