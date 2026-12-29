# Phase 12 · Agent integration and testing

Pressora is a local, stateful hybrid agent. It combines event reactions, time-based initiative, descriptive statistics, unsupervised scoring and symbolic decisions. It has fixed objectives and bounded choices. Robot poses convey application state. No emotion detection, reinforcement learning, online adaptation of rules or autonomous goal selection is implemented.

## Evidence index

[Source and import inventory](phase12/module_inventory.md) · [Methods and complexity](phase12/algorithm_inventory.md) · [Rules and questions](phase12/rule_inventory.md) · [Traceability](phase12/requirements_matrix.md) · [Security](phase12/security_review.md) · [Execution cases](phase12/integration_scenarios.json) · [Coverage](phase12/coverage.txt)

## Architecture and execution

The effective controller spans Flet callbacks and application services. The proposed agent/controller.py and action.py remain placeholders. MeasurementService.record_with_reasoning owns submission. UI handlers perform actions. Static import analysis found no remaining cycles after removing a redundant model import from database connection setup. This analysis includes conditional imports and cannot prove runtime independence.

```mermaid
flowchart TD
  App[Flet session and screens] --> S[Measurement and reasoning services]
  App --> D[Dialogue and proactive services]
  App --> R[Report and pattern services]
  S --> A[Perception, evaluation, analysis and inference]
  R --> A
  D --> K[Question bank and scheduler]
  S --> K2[Safety arbitration]
  R --> PDF[ReportLab renderer]
  S --> M[Patient memory and repositories]
  D --> M
  R --> M
  M --> DB[(SQLite via SQLAlchemy)]
```

```mermaid
flowchart LR
  Raw[Scoped raw sessions] --> Filter{Valid and consistent?}
  Filter -->|no| Flags[Preserved flagged history]
  Filter -->|yes| Base[Chronological baseline]
  Base --> Stats[Time series]
  Base --> Earlier[Strictly earlier training data]
  Earlier --> Forest[Forest score for current candidate]
  Archive[Verified comparison snapshots] --> Facts
  Stats --> Facts
  Forest --> Facts
  Facts --> Rules[Forward chaining]
  Rules --> Gate[Release and priority checks]
  Gate --> Pose[Message and held robot pose]
  Raw --> Attendance[Recording opportunities]
  Attendance --> Stats
```

```mermaid
sequenceDiagram
  participant U as User
  participant F as Flet
  participant S as Submission service
  participant M as Patient memory
  participant A as Agent functions
  U->>F: Log in and enter three values
  F->>S: Submit with authenticated identity
  S->>A: Validate numbers and pressure order
  alt Inconsistent input
    S-->>F: Keep entries for correction
  else Valid input
    S->>M: Load profile and scoped history
    S->>A: Perceive and compare against optional targets
    S->>M: Stage reading and comparison
    S->>A: Analyze, score, infer and arbitrate
    S->>M: Store reasoning and audit then commit
    S-->>F: Hold result until user chooses next action
  end
```

```mermaid
sequenceDiagram
  participant T as Active page timer
  participant S as Scheduler
  participant U as Patient
  participant D as Dialogue
  participant R as Reports
  T->>S: Resolve revision and due occurrence
  S-->>U: Offer when interaction permits
  U->>S: Defer, dismiss or take reading
  U->>D: After save, accept or decline
  D-->>U: Eligible question or finish
  U->>D: Answer or skip
  U->>R: Select interval and audience
  R-->>U: Scoped frozen preview
  U->>R: Explicit export from preview
```

### State and evidence contracts

The page session supplies identity. The database owns durable patient context. UTC timestamps bound evidence and the schedule uses local calendar time. Optional perception history excludes later observations. For model training the candidate, ties and future rows are excluded. Retained invalid rows are flagged. A recorded event may count toward attendance even when unsuitable for numerical analysis. Unusual consistent numbers retain eligibility. Entry validation cannot establish device accuracy.

Archive consumers verify scope, source values, target snapshots, versions and uniqueness where applicable. A stable reasoning digest and separate generation-time comparison catch stale or damaged data. A changed input cannot inherit the old comparison. Trends and reports now share the archived comparison filter. Obsolete evidence stays stored but is excluded or recomputed on review. Integrity checks assume trusted storage. Report preview is immutable, so later changes require a new preview. A separate reader saw no staged measurement during submission.

The 29 rules use explicit antecedents and monotone fact derivation, related to [forward reasoning with definite clauses](https://artint.info/3e/html/ArtInt3e.Ch5.S3.html). Higher priority then lexical ID orders matches. Duplicate derivations stop, incompatible values fail, compatible secondary conclusions can coexist. The 29 independent gate tests also remove required antecedents. These tests establish local behavior, with separate integration evidence for multi-step reachability. A within-target reading can still be statistically flagged (case 41). Missing targets remain TARGET_NOT_SPECIFIED. Priority descends through urgent safety, information, verification, targets, statistical findings, education and routine actions. Production clinical release remains blocked pending review. Case 35 substitutes test-only evidence and grants no production approval.

Dialogue has 12 states including reserved error handling, 13 question definitions including permission prompts and a default three substantive question limit. A stored current-version interaction must replay consistently. The H05 result now supplies schedule_result after revision checks, separate from an enabled schedule. Case 42 reaches the routine question. Self-reports retain their provenance. The nine-state scheduler evaluates six trigger types while the application is open. A 30-second polling interval is best effort. Deferral does not extend the original window. Occurrence keys must match the revision and due instant. Busy entry suppresses interruption. Dialogue and scheduler commits are separate from the reading transaction.

## PEAS and environment

Following [Russell and Norvig](https://aima.cs.berkeley.edu/), performance measures include correctly scoped writes, rule consistency, numerical agreement, reminder suppression, recovery and response time. The environment includes the patient, device readings entered by hand, clock, local database and filesystem. Actuators are prompts, corrections, robot expressions, stored results, reminders and requested reports. Sensors are form and button events, profile and history reads, timers and file-picker responses.

Stored fields are observable to authorized code. Actual physiology, measurement conditions and patient intent are partially observable. Transitions with fixed inputs, clock, configuration and seeded estimator are reproducible. Human behavior and event timing introduce uncertainty. Interaction is sequential because history and consent change future options. Time makes the environment dynamic even during inactivity. UI actions and states are discrete, with continuous elapsed time and physiological quantities sampled as integers. The system supports multiple isolated accounts without modeling strategic interaction between agents.

## Verification and scientific interpretation

Baseline 436 passed in 71.59 s. Final pytest run under coverage passed 521 in 115.63 s with zero failures. 5,885 of 6,537 measured statements executed (90% rounded). Branch coverage was not measured. Different instrumentation prevents a direct timing comparison. Package consistency passed.

[Evaluation summary](phase12/evaluation.json) records 18/18 reasoning, 29/29 dialogue, 34/34 proactive, 30/30 reports, 22/22 safety and 44/44 integration checks. [Patterns](phase12/patterns.txt) printed ten examples and [anomalies](phase12/anomalies.txt) eight. Both exited successfully without a built-in pass count. Integration cases also run in pytest and must not be added to its total.

Each integration case creates an isolated temporary SQLite store. Expected outcomes, required calls and facts are checked against observed values. Captured function names record participation, not a chronological trace. The cases span full saves and narrower service workflows. Policy pose checks do not establish rendered appearance for every case. Restart exercises reopening the store and authentication, not abrupt power loss.

[Reference calculations](phase12/verification.json) passed 11/11. Five-value trailing mean 108, population SD 4, regular slope 2 units/day with R² 1, irregular slope 2, morning minus evening 10 across four paired dates, closed opportunities 7/7 and two runs split by changed bounds matched expectations. Contamination retained exactly 64 training rows.

### Synthetic anomaly experiment

[Isolation Forest](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html) used 100 trees, seed 42, automatic sample size and contamination, all features, no bootstrap and one worker. Fewer than 30 prior eligible observations returns INSUFFICIENT_DATA. Constant data cannot support meaningful isolation. Score equals negative score_samples, decision equals 0.5 minus score and negative decisions flag the candidate. No tuning was performed.

Training used the same 64 synthetic rows for every trial. Holdout generator seed 1212 independently sampled integer offsets of ±6, ±4 and ±5 around (118, 76, 72). The second group added 18 to one coordinate in rotation. Candidate ID 65 never entered training. Repeated examples checked deterministic results. Equal numerical values can occur across IDs.

| Generator group | Unflagged | Flagged |
|---|---:|---:|
| Unshifted | 5 | 15 |
| Injected shift | 0 | 20 |

Precision 20/35 = 57.14%, recall 20/20 = 100%, F1 = 72.73%. The false-positive rate of 75% shows poor discrimination for this generator at the existing cutoff. Reused training data, small groups and artificial shifts limit inference. Labels describe injected changes only. No clinical validation, prospective outcomes or general population accuracy is established.

## Failure injection and recovery

| Failure | Verified behavior | Recovery |
|---|---|---|
| Database read | History failure exits protected flow with generic feedback | Sign in again after availability returns |
| Write, reasoning or audit failure | Transaction rolls back without partial evidence | Retry explicitly, case 40 saved once |
| Optional statistics or model fit | Unavailable evidence prevents a fabricated anomaly, valid comparison can survive | Recompute on later review |
| Dialogue write or invalid replay | Failure handled without inventing answers | Retry or leave interaction |
| Scheduler exception or bad identity | Invalid occurrence rejected, UI remains usable | Later poll for transient failure, repair damaged data separately |
| Preview or PDF failure | No successful export claim | Regenerate or choose another destination |
| Disposed robot control | Stale callback terminates | New view owns its own animation |

See test_integration.py, test_companion.py and test_reports.py. These are controlled failures. They do not exhaust concurrent interleavings or OS faults. [Security findings](phase12/security_review.md) include unencrypted local data and export risks.

## Performance

[Raw samples and environment](phase12/performance.json) · [Earlier run](phase12/before_optimization.json)

Windows 11, 12 logical CPUs, Python 3.12.2. Median milliseconds after one warmup and three measured calls. Nearest-rank p95 equals the maximum for three samples. Peak KiB is cumulative process memory. No timeout or recorded operation failures. Each temporary profile used n−1 seeded hourly readings plus a submission. Archived evaluations were sparse. Login includes profile retrieval. Pattern time includes forest work. The 30-row case lacks 30 earlier rows. Timings overlap in scope and should not be summed.

| n | Login | Validate | Submit | Patterns | Forest | Chain | Question | Reminder | Report | PDF | Peak KiB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 | 105.206 | 0.009 | 37.673 | 7.573 | 1.608 | 0.226 | 0.074 | 19.757 | 29.012 | 33.252 | 171284 |
| 100 | 94.858 | 0.007 | 162.146 | 163.682 | 131.033 | 0.257 | 0.052 | 15.765 | 262.322 | 69.713 | 237228 |
| 1000 | 98.24 | 0.013 | 256.953 | 205.927 | 127.463 | 0.284 | 0.059 | 53.653 | 401.623 | 511.567 | 246844 |
| 5000 | 82.055 | 0.007 | 749.05 | 375.918 | 155.291 | 0.229 | 0.046 | 242.059 | 1106.58 | 3528.707 | 260184 |
| 10000 | 100.192 | 0.007 | 2900.933 | 756.993 | 213.437 | 0.222 | 0.046 | 645.026 | 2261.14 | 5199.873 | 260184 |

Chunking PDF tables and simplifying wrapping reduced the observed 10,000-row PDF median from 22,368 to 5,200 ms. Other operations varied with load. These are development measurements during integration, before final defensive checks. Large reports and submissions can still delay interaction. Dense archived evidence and target devices require separate profiling.

## Rendered workflow

[Login](phase12/login.png) → [reminder](phase12/reminder.png) → [entry](phase12/entry.png) → [25/88 correction](phase12/correction.png) → [corrected entry](phase12/corrected.png) → [saved pose](phase12/saved.png) → [permission](phase12/check.png) → [branch](phase12/branch.png) → [reading](phase12/results.png) → [trends](phase12/trends.png) → [options](phase12/options.png) → [preview](phase12/report.png) → [export view](phase12/export.png) → [four-page PDF](phase12/workflow.pdf) and [first page](phase12/pdf.png).

Chromium rendered Flet against synthetic data. The harness authenticated through the controller and supplied a separate 2030 reminder clock. Light mode used 390×844, [dark enlarged reduced-motion scrolling](phase12/scroll.png) used 320×680 and [desktop](phase12/desktop.png) used 1240×900. Narrow screens require scrolling for lower actions. [Sampled animation](phase12/motion.png) combines 30 frames from three transitions at 220 ms intervals. It is a montage. The PDF service rendered the preview directly. Native file-picker behavior, physical devices, assistive technology and human usability remain unverified.

## Reproduction from the project root

```powershell
.\.venv\Scripts\python.exe -m pressora.app
$python = '.\.venv\Scripts\python.exe'
& $python -m pytest -q
& $python -m coverage run --source=pressora -m pytest -q
& $python -m coverage report -m
& $python -m pip check
foreach ($name in 'patterns','anomalies','reasoning','dialogue','proactive','reports','safety','integration','verification','performance') {
    & $python -m "pressora.synthetic_$name"
}
```

Coverage 7.18.1 was installed as development tooling. Run evaluation separately from the interactive app. Random credentials, generated identifiers and timing vary. Compare semantic outcomes with fixed fixtures and installed versions.

## Change inventory and review

New Python modules under pressora are synthetic_integration.py, synthetic_verification.py and synthetic_performance.py. Added tests/test_integration.py and extended tests/test_companion.py. Modified Python files grouped below by directory.

- pressora/agent — perception, patient_memory, pattern_recognition, reasoning_evidence, reasoning, adaptive_interaction, measurement_scheduler, safety, health_reports.
- pressora/services — measurements, reasoning, patterns, dialogue, proactive, report_pdf.
- pressora/ui — application, check_in, proactive, pattern_screen, reports.
- pressora/database/connection.py and pressora/security/passwords.py.

Added this study and the phase12 evidence directory. Updated README, project specification, architecture, development and testing logs. No schema change or live data migration. Schema remains v7.

### Defense questions

1. Why must earlier observations be selected before feature construction? A contaminated fit cannot be repaired by hiding its output rows.
2. How can a within-target reading be anomalous? Bounds and learned isolation measure different properties.
3. Why preserve snapshots after invalidation? They document prior decisions while current views can reject stale evidence.
4. Why can perfect synthetic recall be misleading? Fifteen unshifted samples were flagged and the sample distribution was artificial.
5. Which components are autonomous? The active-page timer initiates bounded actions. Goals and approval gates remain externally defined.

Prioritize independent validation of anomaly behavior, access controls and storage protection, device accessibility and dense-history performance before wider use. Clinical review remains pending. Phase 12 stops here.
