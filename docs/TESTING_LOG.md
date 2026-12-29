# Testing Log

## 2026-12-24 — Phase 01 baseline

- A pytest smoke test has been added to verify importability of the required
  dependencies and construction of the minimal Flet startup page.
- Environment: Windows, Python 3.12.2 in `.venv`.
- `python -m pytest -q`: **2 passed** in 15.51 seconds.
- `python -m pip check`: **No broken requirements found.**
- Launched `python -m pressora.app`: the Flet desktop runtime process was
  created and remained active; it was then stopped after confirming startup.
  The callback test also verifies page construction without opening a window.

## Scope

These checks verify the development scaffold only. They do not validate
clinical safety, medical rules, data privacy behavior at runtime, algorithms,
or agent decisions.

## 2026-12-25 — Phase 02 database and memory tests

All database tests use isolated temporary SQLite files; no production or
patient database is used by the test suite.

- Covered schema initialization and SQLite foreign-key enforcement.
- Covered unique usernames, Argon2id hash/verification, and incorrect-password
  rejection.
- Covered profiles, condition/medication relations, nullable and invalid
  target ranges, and multiple daily schedules.
- Covered measurement writes, chronological ordering, half-open date filtering,
  timezone validation, symptom responses, and patient memory retrieval.
- Covered account isolation, foreign-key integrity, transaction rollback, and
  persistence after closing/reopening a database.
- `python -m pytest -q`: **18 passed** in 15.15 seconds, with no warnings.
- `python -m pip check`: **No broken requirements found.**
- The default database initialization command was verified separately; its
  empty local database file is excluded from version control.

These tests validate the software/data layer only. They do not validate
clinical safety, medical rules, regulatory compliance, encryption at rest,
algorithms, or agent decisions.

## 2026-12-25 — Phase 03 authentication, onboarding, and UI

All automated tests use temporary SQLite databases and synthetic records.

- Authentication tests cover password hashing, safe identity objects,
  username normalization/uniqueness, password validation, generic failed
  login messages, and per-client session isolation/logout.
- Onboarding tests cover optional data, target-range validation, schedule
  frequency/time consistency, resumption, transaction rollback, and
  account-scoped patient memory.
- Migration tests create a legacy Phase 02 database and verify existing
  account/profile records survive repeated initialization.
- Flet screen-construction smoke test builds login, registration, onboarding,
  home, and profile flows without opening a desktop window.
- Full suite: `python -m pytest` — **35 passed** in 11.30 seconds.
- Web runtime smoke test: `flet run --web --port 8550 --module pressora.app`;
  `http://127.0.0.1:8550/` returned **HTTP 200** and the login interface
  rendered in the browser.
- `python -m pip check`: **No broken requirements found.**
- The default database was initialized separately. Migration version 1 is
  recorded; the verified user and profile counts are both zero.

These checks do not validate clinical safety, privacy-regulation compliance,
encryption at rest, or the correctness of future agent algorithms.

## 2026-12-25 — Targets, time-picker, and profile editing

- Tests verify that blank physician targets block progress, partial physician
  targets are accepted while unknown values remain unset, and previously
  completed profiles without targets return to the target step.
- Flet tests cover the hour/AM-PM selectors, incomplete and duplicate time
  rejection, and deriving the stored daily frequency from selected times.
- The profile smoke test opens the edit flow, verifies existing values are
  prefilled, and saves updated age and sex.
- Full suite: `python -m pytest -q` — **42 passed** in 10.94 seconds.
- `python -m pip check`: **No broken requirements found.**

## 2026-12-25 — Phase 03 profile layout refinement

- Full suite: `.venv\Scripts\python.exe -m pytest -q` — **42 passed** in
  23.59 seconds.
- Dependency consistency: `.venv\Scripts\python.exe -m pip check` —
  **No broken requirements found.**
- The Flet profile screen was built and visually checked with synthetic,
  in-memory data at 680 px and 1280 px viewport widths. The browser document
  width matched each viewport, and the desktop header kept Sign out aligned
  at the right.
- Automated profile checks cover responsive header/action columns, vertical
  scrolling, provided and unspecified target labels, profile editing, and
  logout. The full suite also exercises login, registration, session
  isolation, account-scoped data, and persistence against temporary databases.
- All previews used synthetic records; the existing local database was not
  modified. These checks do not establish clinical safety, medical-rule
  correctness, privacy-regulation compliance, or regulatory compliance.

## 2026-12-25 — Phase 04 perception and measurement evaluation

- Full suite: `.venv\Scripts\python.exe -m pytest -q` — **90 passed** in
  77.69 seconds.
- Dependency consistency: `.venv\Scripts\python.exe -m pip check` —
  **No broken requirements found.**
- Syntax/bytecode compilation: `.venv\Scripts\python.exe -m compileall -q
  pressora tests` — completed successfully.
- New tests cover malformed and valid inputs, all target statuses and boundary
  cases, partial/unspecified targets, patient-specific outcomes, deterministic
  explanations, static and optional historical context, evaluation
  persistence/snapshots, account isolation, rollback, and UI flow.
- A browser preview using an isolated temporary SQLite database and synthetic
  patient data rendered the authenticated home and **Record measurement**
  action. Automated Flet tests drove all three entry steps through saving and
  rendering the comparison result. The default local database was not used.
- Pylance reported no diagnostics in the Phase 04 source files. Remaining
  workspace diagnostics are severity-4 warnings in pre-existing files.

These tests and the preview do not constitute medical validation, a clinical
safety assessment, or evidence that the prototype is suitable for real-world
monitoring.

## 2026-12-26 - Phase 04 integration verification

- Full suite `.\.venv\Scripts\python.exe -m pytest -q --tb=short` passed
  all 92 cases in 23.10 seconds. The focused UI and onboarding run passed
  21 cases in 5.96 seconds. pip check found no broken requirements.
- Two new cases invoke pressora.app.main with simulated Flet page/session
  objects and temporary SQLite databases. They exercise sign-in, home,
  Record measurement, three ordered inputs, Save and compare and Back to home.
  A new database session reads one linked measurement and evaluation per case.
  Status text, rule identifiers and explanations match the saved results.
- Synthetic input 118 / 80 / 75 with only systolic bounds 100-120 produced
  WITHIN_TARGET, TARGET_NOT_SPECIFIED and TARGET_NOT_SPECIFIED respectively.
  With all six bounds blank the three statuses were TARGET_NOT_SPECIFIED.
  These are software fixtures with no clinical interpretation.
- This run verified controls and callbacks. Desktop rendering, pixel clipping
  and physical scrolling were not visually tested.

## 2026-12-26 · Phase 05

- Ran `.\.venv\Scripts\python.exe -m pytest -q --tb=short`.
  **119 passed, 0 failed in 17.32 seconds**. The prior 93 tests remain,
  with the migration version assertion extended to version 3. Added 26 cases.
- `.\.venv\Scripts\python.exe -m pip check` reported no broken requirements.
- The in-memory demo exercised ten reproducible series. Temporary SQLite
  fixtures verified ownership, historical bounds, range filtering,
  schedule revisions, migration, reuse, retrieval and rollback.
- Simulated Flet tests verified authenticated navigation and all three
  charts. A separate rendered browser check verified narrow and wide views
  and desktop scrolling. See [evaluation and screenshots](PATTERN_EVALUATION.md)
  for the results, initial renderer limitation and untested environments.

## Phase 05A · Companion home

Ran `.\.venv\Scripts\python.exe -m pytest -q --tb=short` with 125 passed,
zero failures in 16.21 seconds. Updated tests that assumed a dashboard
button and text-based navigation. Six additional cases cover immediate
entry, setup gating, discard without writes, visual states, keyboard event
handlers, stale saves, navigation, resizing and reduced motion.

Rendered the real application with a temporary SQLite account using headless
Chrome and Flet CanvasKit. The harness invoked the login and control callbacks
programmatically. Captures cover 390 x 844 mobile, 1200 x 850 desktop and
1200 x 1250 result views. Corrected the resize event binding and shortened
the pulse prompt after initial review. See UI_DESIGN_SYSTEM.md for captures.
This exercise did not test a physical device, native window or screen reader.

## Pre-Phase 06 · Pressure consistency

The full run of `.\.venv\Scripts\python.exe -m pytest -q --tb=short` passed
136 tests with zero failures in 20.59 seconds. Eleven additional cases cover
equal and reversed pairs, unusually large and small ordered values, malformed
fields, service write prevention, keypad and keyboard correction, pulse
retention, historical exclusion, old snapshot suppression and account isolation.
The temporary historical fixture includes both original readings and saved
evaluations. Tests confirm neither changes after analysis.

Updated the stale-submit test to use an ordered pair and the high-variability
fixture to avoid accidental equality. UI checks used Flet callbacks. No new
physical-device or visual verification was performed for this change.

## Pre-Phase 06 consistency recheck

The full suite passed 137 tests with zero failures in 20.25 seconds using
`.\.venv\Scripts\python.exe -m pytest -q --tb=short`. The historical UI
test verifies each exclusion notice is attached to its own reading. The
additional numerical test confirms that the excluded session cannot fill
a five-reading window or change the fitted pressure or pulse slopes.
The local database review used SQLite read-only mode. Automated tests used
temporary databases. This recheck did not include a physical-device test.

## Phase 06 · Regression and synthetic evaluation

Ran `.\.venv\Scripts\python.exe -m pytest -q --tb=short` with **153 passed,
zero failures in 27.02 seconds**. Retained all 137 prior cases and added
16. pip check reported no broken requirements. Paired clean and contaminated
runs produced identical training arrays, counts, predictions, decisions and
scores. Additional coverage includes missing fields, extreme inputs,
constant features, timestamp ties, time ranges, account isolation,
insufficient history, persistence, damaged and obsolete snapshots, stale
results, and the robot entry confirmation flow.

The read-only check found five sessions, two inconsistent. The two eligible
prior observations did not qualify for scoring. All three archived 5.0
snapshots were suppressed. Test writes used temporary databases.
The [study notes](PHASE_06_STUDY.md) include eight experimental cases and
three captured browser views at 390 x 844. No physical-device test was run.


## Phase 07 reasoning

The full pytest suite passed 193 tests in 49.34 seconds, including 40 additional cases. pip check found no broken requirements. All 18 isolated symbolic scenarios passed. The study links the raw results and three rendered views. See the [Phase 07 study](PHASE_07_STUDY.md).


## Phase 07A mobile reviews

216 passed in 67.67 seconds including 23 new tests. All 18 isolated reasoning scenarios passed. pip check found no broken requirements. Browser captures verified mobile and desktop renders, theme and text settings, scientific expansion and point selection. See [evidence and limitations](PHASE_07A_DESIGN.md).


## Phase 07B robot presentation

Baseline 218 passed in 41.98 seconds. Updated suite 256 passed in 33.88 seconds. All 18 synthetic cases passed with 29 unchanged production rules. pip check found no broken requirements. Browser renders cover all states in two themes, actual processing, a simulated failure, limited data and simultaneous findings. See the [robot report and visual evidence](PHASE_07B_ROBOT.md).


## Phase 08 guided interaction

The original suite passed all 260 tests in 52.22 seconds. The updated suite passed all 299 tests in 134.59 seconds with no failures. pip check found no broken requirements. All 29 synthetic cases passed. The two suite timings were collected under different workloads. Run python -m pressora.synthetic_dialogue for the individual paths. Browser captures use an isolated account and include the return to the saved expression. Physical devices were not tested. See the [study and reproduction steps](PHASE_08_STUDY.md).


## Phase 09 health knowledge and safety

The baseline passed 299 tests in 42.93 seconds. The final suite passed 343 tests in 104.46 seconds with zero failures. Timings reflect separate runs. Dependency verification found no broken requirements. All 22 safety scenarios and all 29 dialogue scenarios passed. See the [study and evidence](PHASE_09_STUDY.md).


## Phase 10 proactive behavior and scheduling

The baseline passed 343 tests in 97.75 seconds. The updated suite passed all 389 tests in 121.13 seconds with zero failures. Dependency verification found no broken requirements. All 34 proactive, 29 dialogue and 22 safety scenarios passed. Timings are from separate runs. See the [study and evidence](PHASE_10_STUDY.md).


## Phase 11 health reports

The original suite passed 389 tests in 204.74 seconds. The updated suite passed all 436 tests in 53.85 seconds with zero failures. Timings reflect different workloads and do not establish a speed improvement. Dependency verification found no broken requirements. All 30 synthetic reporting cases passed. The desktop file picker was simulated. Actual PDF writes, page sizes, table headers, no-overwrite behavior and consent were tested. All eight example pages were inspected. See the [study and evidence](PHASE_11_STUDY.md).


## Phase 12 integration and testing

436 baseline tests passed. Final suite passed 521 tests with zero failures and 90% statement coverage. Integration passed 44/44. Synthetic shift detection produced 15 false positives from 20 unshifted inputs. See [study and reproduction](PHASE_12_STUDY.md).


## Phase 12A anomaly evaluation

Baseline 521 passed in 82.32 seconds. Added 17 passing tests. Full coverage run 538 passed in 125.44 seconds with zero failures. Statement coverage 88% (6906 statements, 857 missed), down from 90% including new offline tools. Dependency check passed. All ten existing synthetic entry points exited successfully. Integration 44/44 and numerical checks 11/11. The independent evaluation missed three of five engineering targets. See the [study](PHASE_12A_STUDY.md).


## Phase 13 final UI and interactive robot

Baseline 538 passed in 196.73 s. A focused test caught preference-key expansion. The first expanded run caught an unmounted monitor lookup (570 passed, one failed). Both defects were fixed. Final run 571 passed in 131.93 s, zero failures, 88% statement coverage, no broken dependencies. See the [49 scenarios](phase13/interaction_scenarios.json). See the [Phase 13 study](PHASE_13_STUDY.md).


## Phase 14 - History, settings and patient data management

The final suite passed 640 tests in 128.38 seconds against a baseline of 571. pip check reported no broken requirements. [Final output](phase14/full_suite.txt), [81 evidence entries](phase14/integration_scenarios.json), [benchmarks](phase14/performance.json) and [browser captures](phase14/screenshots/) document the run. The 639-test coverage run preceded the final regression.
