# Phase 14 study — History, settings and patient data management

## Research question

Can a patient repair an observation without creating a second event, rewriting old evidence or contaminating future analytical inputs? The synthetic checks demonstrate this for corrections, analytical exclusions and nonexistent events in the local prototype. They cannot establish medical accuracy or safety.

## Design and implementation

- [Architecture and schema 8 migration](phase14/history_architecture.md) covers authenticated queries, transactional changes, cache validity, backup and rollback.
- [Revision policy](phase14/revision_policy.md) distinguishes original records, current values, attendance, superseded findings and frozen report previews.
- [Settings inventory](phase14/settings_inventory.md) covers profile archives, six nullable physician-provided bounds, prospective schedule revisions and device versus account preferences.
- [Privacy review](phase14/privacy_security_review.md) covers authentication, deletion, file permissions, export controls, storage limitations and the encryption decision.

Revision management is a database operation. For reading i select the largest committed revision number, or zero for the original. Keep one event unless explicitly classified as nonexistent. Apply the existing eligibility rules and remove analytical exclusions before computing statistics. For an endpoint at time t, train only on eligible observations strictly before t. A revision changes the input set, never the model hyperparameters. Isolation Forest 6.0, symbolic inference and Automatic Invitation Policy 13.0 retain their previous roles. An isolated anomaly cannot initiate an automatic conversation. Medical safety rules remain disabled.

In a two-account experiment the first patient had 44 events. A correction changed 118/80 and pulse 75 to 119/80 and then pulse 81. The original systolic range was 100–120. After changing the active range to 130–140, the historical correction still compared within its recorded bounds. Exclusion left 44 attendance events and 43 eligible records. Marking the event nonexistent reduced the attendance count to 43. Restoring it returned 44 eligible observations. A prior report still showed 44 while a regenerated report during exclusion showed 43. These are synthetic test data.

## Verification

The pre-change suite passed 571 tests. The final run passed 640 tests in 128.38 seconds. Dependency verification found no broken requirements. The earlier coverage run in tests.txt passed 639 tests with 86% statement coverage before the last regression was added. See the [final test log](phase14/full_suite.txt) for the complete updated run. The [81 evidence entries](phase14/integration_scenarios.json) comprise 64 service, storage and preference assertions, 12 browser capture dimension checks and five pagination checks. All matched expectations. These include dependent steps in shared workflows. They are not 81 independent patient trials. Additional pytest checks cover migration rollback, foreground cancellation, manual interaction, reminder suppression and cross-window invalidation.

[Previous evaluation modules](phase14/evaluation.json) returned 18/18 reasoning, 29/29 dialogue, 34/34 proactive, 30/30 reports, 22/22 safety, 44/44 integration and 11/11 reference checks. The pattern and anomaly demonstrations produced 10 and 8 output lines respectively with successful exits and no separate pass oracle. The [existing performance harness](phase14/application_performance.json) reported no failures at five sizes. The Phase 12A replay completed baseline, development, held-out, performance and chart stages in a temporary directory. The selected configuration matched the archived file byte for byte. The experimental candidate had held-out precision 0.831 and recall 0.463. The replay did not change the deployed model.

## Service performance

Single runs in milliseconds on Windows 11, Python 3.12.2. See [machine details and raw data](phase14/performance.json). Next fetches up to 20 more records. Refresh is a separate pattern review. Correction includes its own refresh and reasoning. Deletion includes password verification.

| Rows | First | Next | Date | Detail | Correct | Refresh | Settings | Schedule | Delete account |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|30|6.7|2.7|3.2|7.9|58.7|37.8|4.4|14.5|145.4|
|100|6.4|2.9|3.4|7.6|366.7|201.6|2.2|31.9|123.4|
|1,000|10.6|4.9|6.5|11.9|983.7|339.5|2.6|32.1|131.9|
|5,000|6.7|2.7|4.7|16.6|1,908.6|1,094.1|3.0|33.9|171.7|
|10,000|11.2|2.8|9.6|34.8|3,602.9|2,042.9|2.8|16.7|228.1|

Bulk seed rows did not each carry full analytical traces. Real histories with many revisions, dense evidence or concurrent writers can cost more. These timings exclude browser rendering and network latency. No percentile or frame-rate guarantee is implied. The largest correction can delay other writes while it holds SQLite's writer lock.

## Browser evidence

The [screenshots](phase14/screenshots/) came from the running Flet application in headless Chrome with a disposable account. A harness drove controller callbacks, expanded the filter section and scrolled panels. Browser Tab events moved visible focus from [text size](phase14/screenshots/keyboard_0.png) to [motion](phase14/screenshots/keyboard_1.png). History was captured at 320, 360, 390, 430, 768, 1024 and 1440 pixels. The [320 px card](phase14/screenshots/history_320.png) wraps the comparison labels. [Dark history](phase14/screenshots/dark_history.png) shows the corrected value. Large type can require vertical scrolling, especially at [200%](phase14/screenshots/double_settings.png). The retained setup editors use their own styling. Only representative screens and interactions were inspected. Physical devices, every combination of size and theme, screen readers and complete keyboard traversal remain unverified.

## Defense questions

**Why retain the original?** It explains decisions and reports generated before an edit. The current revision determines future inputs.

**Why invalidate evidence before the requested date range?** A decision inside the range can depend on earlier observations outside it. A cutoff-aware change check prevents stale findings from being reused.

**How does the system prevent concurrent corrections?** The writer reserves the transaction and compares the expected revision with the committed head. A unique key and predecessor check protect the chain.

**Why separate exclusion from attendance?** A person may have taken a measurement but entered an unreliable value. A nonexistent event cannot support attendance.

**What does deletion guarantee?** Logical removal of owned rows in one transaction, verified with foreign keys and an injected failure. Backups, external PDFs and recoverable file fragments are outside that guarantee.

## Implementation inventory

New Python files are agent/revisions.py, services/history.py, services/management.py, ui/history.py, ui/settings.py, synthetic_management.py and synthetic_management_performance.py under pressora, plus tests/test_management.py.

Updated Python modules under pressora include database/{connection,migrations,models,repositories}, agent/{patient_memory,pattern_recognition,reasoning_evidence,measurement_scheduler,report_text}, services/{onboarding,patterns,dialogue,proactive,measurements,reasoning} and ui/{home_screens,application,onboarding_screens,reports,check_in}. The schema expectation in tests/test_migrations.py includes version 8. Documentation includes README.md, ARCHITECTURE.md, DATABASE_DESIGN.md, TESTING_LOG.md, DEVELOPMENT_LOG.md, this study and phase14 evidence.

## Reproduction

From the project root in PowerShell, use a protected backup before launching an existing store. The verification commands use synthetic stores.

```powershell
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pressora.synthetic_management
.\.venv\Scripts\python.exe -m pressora.synthetic_management_performance
```

The management command prints the 64 live workflow checks. The evidence file also records the captured browser and benchmark checks.
