# Phase 09 study and completion report

Pressora is an academic prototype. **No medical assessment is active.** There is no qualified clinical approval in this release. Clinical effectiveness, regulatory compliance and suitability for real-world monitoring have not been established.

## Inventory and provenance

| Release item | Count | Disposition |
|---|---:|---|
| Knowledge entries | 1 | K01 v1 pending review |
| Knowledge sources | 1 | CDC-BP |
| Safety and education definitions | 1 | Q01 v1 disabled |
| Approved reviewers, approvals, active rules | 0 each | No clinical authorization |
| Urgent rules | 0 | No emergency simulation in the application |

CDC-BP records the Centers for Disease Control and Prevention page [Measuring Your Blood Pressure](https://www.cdc.gov/high-blood-pressure/measure/index.html), updated October 13, 2026 and accessed December 28, 2026. Its seated measurement section describes posture and arm support. K01 is confined to this preparation topic. It makes no claim about risk or device accuracy. Q01 requires a reading and excludes verification or blocked contexts. Its educational text is withheld. Review is due June 28, 2027 as a project checkpoint. There is no clinical effective date.

The eight topic slots cover blood pressure, heart rate, measurement preparation, medication safety, cardiovascular education, measurement limitations, professional advice and urgent guidance. Only preparation has a candidate. Pending, verified, expired and rejected are distinct statuses. A passed review date also blocks use independently of recorded status.

## Representation and architecture

The knowledge base is an immutable, versioned Python catalog of Source, Entry, Rule and Approval records. An entry links the exact source metadata to plain and technical descriptions, population, limitations, reviewer, validity and version. A rule declares positive predicates, exclusions, minimum history, optional evidence lifetime, output, explanation, priority and compatible engine revision. The enabled list is separate from approval.

The rule system is a closed set of predicates. The algorithm validates release metadata, filters observations, checks conditions and orders all compatible messages. The architecture connects the domain engine to an account-scoped service, SQLAlchemy persistence in SQLite, the Phase 08 selector and the Flet interface. Governance is the external human review and release process. A software status field cannot establish qualifications.

```mermaid
flowchart TD
    A[Validated reading] --> B[Target evaluation and stored history]
    B --> C[Existing analysis and 29 forward chaining rules]
    C --> D[Owned evidence adapter]
    E[Reviewed catalog and activation list] --> F[Release gate]
    F --> G[Safety evaluation]
    D --> G
    G --> H[Ordered outcomes and audit]
    H --> I[Saved result and My Reading]
    H --> J[Optional dialogue eligibility]
```

The ordinary symbolic engine adds conclusions by forward chaining. The separate safety engine consumes scoped positive predicates, available comparison and analysis evidence and status references. It never changes the production rules or Isolation Forest parameters. A statistical outlier describes a model result. A target comparison describes a configured interval. Self-reports stay in dialogue memory. None independently confers medical authority. A measurement passing numerical and pressure-order checks still has unknown device accuracy.

## Evaluation and priority

1. Resolve the authenticated profile and measurement. Reject mismatched scope, reasoning versions and invalid timestamps. Reuse the existing validated reasoning trace.
2. For history, count unique, numerically valid, internally consistent earlier observations for the same patient. Exclude the candidate, ties, future records, duplicates and inconsistent records. Keep excluded references with reasons and redact foreign IDs.
3. Resolve the exact knowledge revisions. Reject unavailable or incomplete sources, invalid dates, unverified entries, unsupported engines, unapproved definitions, expired authorizations and disabled revisions. A rejected gate short-circuits evidence checking.
4. For released rules check ownership, timestamps, optional rule-specific age and context expiry, consistency, contradictions, required facts, exclusions and minimum history. Missing, invalid, stale and insufficient evidence cannot execute a rule. Only a successful match produces a message. Empty output signifies absence of approved guidance.
5. Retain all messages, sorting by tier and then stable rule ID. The default order is urgent guidance, safety information, measurement verification, physician target comparison, statistics, education, routine interaction. The order argument must be a complete permutation with the first two positions protected. Existing ordinary findings keep their own Phase 07 rendering and detail. A secondary educational item appears below comparisons in My Reading.
6. Lead guidance takes the saved robot speech position and precedes gauges. The controller uses Serious for urgent guidance and Informative for other lead guidance, with Listening and Concerned available for answer and clarification events. Lead guidance holds routine questions, including recovery, independently of the ordinary three-question budget. No new clinical question has been introduced. Medication permission and profile guards remain intact.

For H history items the list-based duplicate check is O(H²) worst case. For R rules, K entries, A approvals and bounded per-rule definitions the release scan is O(R(K + A + R)) plus evidence lookups and O(R log R) ordering. History and audit references consume additional memory. There is no additional model fitting. These are implementation bounds, with no latency claim.

## Governance and change control

Use the [WHO handbook for guideline development, 2nd Edition](https://www.who.int/publications/i/item/9789241548960) as methodological background. The project process below is local. WHO and CDC have not endorsed these rules.

- Require a licensed clinician with current expertise in the population and subject. Record identity, credentials, jurisdiction, conflicts, dated decision and review record outside the application. A maintainer checks authorization before listing a reviewer. This release has no listed reviewer.
- Archive the source revision and exact passage. Review authority, publication date, evidence quality, population, units, exceptions, contraindications, uncertainty, competing guidance and wording. Reject unsupported extrapolations. Define relevant contextual evidence and freshness explicitly before any live release.
- Start disabled. Obtain entry verification and separate rule approval covering the exact definition and linked entries. Require review of omissions, conflicting outputs, boundary tests, accessibility and the deployment setting. A release maintainer then enables an exact ID and revision. A pending rule cannot be activated by the enabled list.
- Set an explicit review deadline and approval expiry for each release. Use UTC calendar dates with an inclusive start and exclusive end. Recheck immediately after source updates, withdrawal or reported defects. Mark unavailable sources, remove activation, revise and repeat review. Availability is maintained manually. No live network check occurs during a save.
- Preserve prior catalog revisions, review decisions and reasons in release archives. Any changed definition or source breaks exact approval equality. This initial change introduces catalog v1 and engine 9.0 with Q01 disabled. Clinical review tooling, identity verification, digital signatures and automated archival remain outside this prototype.

## Data, traceability and rollback

Migration 6 adds safety_audits with one JSON report per patient and measurement pair. A composite foreign key ties the audit to the owned measurement. The report stores the UTC evaluation time, patient and reading scope, reasoning and fact references, history inclusion and exclusions, tier ordering and per-rule revision, source and knowledge IDs, status, execution outcome, exclusion reason, explanation and message selected for display. The message is a presentation decision. It cannot establish that a person saw or understood it.

The measurement, evaluation, reasoning and report share one transaction. A failed audit insert rolls the entire save back. Existing historical readings are untouched and have no retrospective safety verdict. Explicit reading deletion cascades to its audit. PatientMemory scopes reads and checks payload ownership. Dialogue checks current eligibility again without creating a second save audit. Release definitions remain outside patient databases to avoid duplicated sources and mutable patient-level activation.

Before deployment, back up the database and verify restoration on a copy. The additive table can remain during application rollback. A full database rollback requires restoring the pre-migration backup with reconciliation of later writes. There is no destructive down migration or independent permanent audit archive.

## Experiments and verification

The baseline passed 299 tests in 42.93 seconds. The final suite passed 343 tests in 104.46 seconds with zero failures. Timings reflect separate runs. Dependency verification found no broken requirements. All 22 safety scenarios and all 29 dialogue scenarios passed.

The [machine-readable results](phase09/scenarios.json) include each expected and observed result and evaluation traces where applicable. TEST-R matches a synthetic token and emits “Synthetic routing test”. TEST-I is an independent information fixture. Both have fictitious approval records available only to the tests. With both enabled, TEST-R precedes TEST-I and the target and statistical tiers remain represented. A token-free outlier emits nothing. The transaction case injects a failed audit insert in a temporary database. These are software conformance checks with no clinical performance interpretation.

| Scenario | Expected | Actual | Verdict |
|---|---|---|---|
| Approved activation | executed | executed | Pass |
| Pending rejection | unapproved rule | unapproved rule | Pass |
| Expired source | expired source | expired source | Pass |
| Missing source | missing source | missing source | Pass |
| Invalid measurement | invalid measurement | invalid measurement | Pass |
| Inconsistent pressure | invalid measurement | invalid measurement | Pass |
| Insufficient evidence | insufficient | insufficient | Pass |
| Patient isolation | ownership mismatch | ownership mismatch | Pass |
| Historical exclusion | insufficient | insufficient | Pass |
| Statistical anomaly alone | missing | missing | Pass |
| Physician comparison | target comparison | target comparison | Pass |
| Compatible messages | TEST-R, TEST-I | TEST-R, TEST-I | Pass |
| Safety priority | urgent guidance, safety information, measurement verification, target comparison, statistics, education, interaction | urgent guidance, safety information, measurement verification, target comparison, statistics, education, interaction | Pass |
| Contradictory evidence | contradictory | contradictory | Pass |
| Stale context | stale | stale | Pass |
| Unavailable source | unavailable source | unavailable source | Pass |
| Disabled rule | disabled | disabled | Pass |
| Changed revision | no current approval | no current approval | Pass |
| Transaction failure | rolled back | rolled back | Pass |
| Dialogue hold | True | True | Pass |
| Robot precedence | serious | serious | Pass |
| No eligible rule | 0 | 0 | Pass |

## Actual application captures

The running Flet web app used a disposable synthetic profile and the production catalog with zero active rules. The capture harness invoked Flet callbacks in a local browser. No clinical alert was staged.

- [Saved reading and optional invitation](phase09/saved.png)
- [Mobile My Reading with the assessment limitation before gauges](phase09/reading.png)
- [Wide layout](phase09/wide.png)

## Reproduction

```powershell
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pressora.synthetic_safety
.\.venv\Scripts\python.exe -m pressora.synthetic_dialogue
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

## File inventory

- New implementation files include pressora/agent/safety.py, pressora/services/safety.py and pressora/synthetic_safety.py.
- Changed domain files include pressora/agent/health_knowledge_base.py, pressora/agent/patient_memory.py and pressora/agent/adaptive_interaction.py.
- Changed persistence and integration files include pressora/database/models.py, pressora/database/migrations.py, pressora/services/measurements.py and pressora/services/dialogue.py.
- Changed UI files include pressora/ui/expressions.py, pressora/ui/home_screens.py, pressora/ui/measurement_screens.py and pressora/ui/reading.py.
- Tests include new tests/test_safety.py and updated tests/test_companion.py and tests/test_migrations.py.
- Documentation includes this study, docs/phase09 artifacts, README.md, and the architecture, patient memory, database design, development and testing logs.

## Limitations and defense questions

No active medical guidance, emergency triage, symptom assessment, treatment recommendations, ECG integration or Phase 10 functionality exists. The current predicates support a limited closed vocabulary. Additional clinical evidence types require separate validation and review. The browser checks do not cover physical phones, patient comprehension, real emergencies or regulatory validation.

1. Why does an anomalous reading fail to authorize urgent guidance?
2. Which checks invalidate approval after a wording change?
3. How does the evidence cutoff prevent future observations from influencing older readings?
4. What is the difference between a stored presentation decision and verified delivery?
5. What are the tradeoffs of rolling back a reading when its audit cannot be saved?
6. Which controls would a clinical deployment need beyond these synthetic tests?
