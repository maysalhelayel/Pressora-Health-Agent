# Phase 07 study and engineering report

Pressora is an educational prototype. Clinical safety assessment has not been implemented. All experiments and images use synthetic observations. No result establishes health, danger, causation or treatment need.

## Research question and terminology

Can a recorded observation activate multiple independently explainable results while preserving the origin and scope of every premise? Symbolic AI represents knowledge with explicit symbols and relations and computes consequences by formal operations on those representations. Here the language is a finite set of ground propositions. A production system separates persistent condition-action rules, transient working memory and the interpreter that matches and fires rules.

|Category|Role in Pressora|
|---|---|
|AI paradigms|Symbolic inference and unsupervised machine learning|
|Architecture|A production system inside the agent layer, with authenticated services and a separate presentation layer|
|Algorithms|Forward chaining for inference, linear regression for historical direction and Isolation Forest for unusual observations|
|Techniques|Temporal holdout, validation, deterministic priority ordering, duplicate suppression and explanation tracing|
|Design patterns|Repository for scoped persistence, patient memory facade, evidence adapter and transaction boundary around submission|
|Framework and libraries|Flet renders controls. SQLAlchemy maps SQLite records. scikit-learn computes the forest. Python dataclasses and enums represent the reasoning contract.|

## Logic and computation

A Fact binds scope (patient and evaluated measurement), key, value, source and evidence status. Structured values use JSON. A predicate such as consistent=yes is a ground assertion. A Condition checks the exact key, expected value and status. UNKNOWN, UNAVAILABLE, INSUFFICIENT_DATA, INVALID and OUTDATED are distinct. Absence cannot satisfy an explicit negative finding. A Conclusion supplies one new key and value with its rule ID as source.

For a definite clause b1 AND ... AND bk implies h, let B be its premise set. Define T(F) = F union {h | B is a subset of F for some rule B implies h}. With positive premises and consistent evidence, F subset G implies T(F) subset T(G). Repeated application from the initial facts reaches the least closed superset. Pressora adds one enabled head at a time. Priorities determine the proof order. Every enabled new head eventually appears because no premise is retracted and the supply of heads is finite. Contradictions abort this computation.

```text
validate scope, timestamp and unique rule IDs
load facts by key and sort rules by descending priority then ascending ID
repeat
    match every condition against working memory
    reject conflicting values and skip existing identical heads
    form the ordered agenda of enabled rules with new heads
    if empty then stop
    insert the first head after checking mutually exclusive predicates
    log the agenda, winner, premises, version, conclusion and explanation
rank all fired action rules and retain compatible secondary explanations
```

```mermaid
flowchart TD
    A[Authenticated input] --> B{Validation passed?}
    B -->|No| C[Preserve entries for correction]
    B -->|Yes| D[Stage measurement and comparison]
    D --> E[Recompute bounded history and verify provenance]
    E --> F[Build scoped facts including evidence gaps]
    F --> G{New conclusion enabled?}
    G -->|Yes| H[Rank, fire, add and trace]
    H --> G
    G -->|No| I[Select actions and persist trace]
    I --> J[Commit then render robot response]
```

```mermaid
flowchart LR
    A[Consistent and matching comparison] --> G[G01 comparable]
    G --> U[G02 usable with validated report]
    G --> T[T02 within with complete matching targets]
    U --> F[A01 flag with forest outlier]
    T --> C[C02 present both findings]
    F --> C
```

At most R additions occur for R single-head rules, even with cycles. Duplicate assertions add no information. For F initial facts and at most K conditions per rule, average constant-time dictionary operations and bounded predicate lengths give O(F log F + R log R + R squared times K) time including sorting. Full agenda history costs O(R squared) space plus O(F + RK) facts and premises and the bytes of evidence payloads. This excludes retrieval, JSON encoding, regression and forest fitting. Full histories in successive traces can consume quadratic cumulative storage as observation counts grow.

Backward chaining starts with a query and recursively searches for supporting premises. It could answer a narrow question such as whether a target is missing. A submission needs all compatible findings, including unexpected combinations. Forward chaining computes these in one closure and supplies a reproducible proof without choosing a query in advance.

## Evidence and transaction boundaries

The service resolves the authenticated profile. The adapter records age, sex, documented conditions, medications, schedule and profile targets as context. Empty lists of undocumented information carry unknown status. These attributes never trigger causal or treatment inferences. Manual entry leaves device accuracy unknown. Numerical validity, pressure ordering, a digit check and statistical unusualness answer separate questions. A confirmed unusual value can still elicit a verification message.

Each evaluation must match its patient, nested and outer measurement IDs, version, timestamp and a fresh comparison using saved target bounds and the recorded numbers. Invalid historical comparisons are withheld from comparison analysis. Inconsistent historical pressure pairs remain stored and are excluded from magnitude baselines. Recording events can still inform schedule coverage. The historical window ends one microsecond after the observation. The adapter removes every other reading at the same instant and later observations and limits schedule revisions to the window.

The reasoning service bypasses cached analytical and reasoning snapshots. Health patterns can remain unopened. Fresh results are checked for owner, algorithm version, period, generation time, metric coverage and ordered eligible rows. The forest uses strictly earlier eligible training IDs and the exact current candidate and time. The adapter checks count, score and prediction consistency. See the [Phase 06 study](PHASE_06_STUDY.md) for the statistical method and settings. The default minimum is 30 earlier observations with additional variation requirements. Statistical trends can include the current observation. Missing model output and insufficient history yield distinct facts. Recognized analysis errors suppress analytical interpretation. Foreign ownership, contradictions and persistence failures propagate and roll back the transaction.

Migration 4 adds reasoning_results with a composite measurement and patient foreign key. Authenticated submission stages the reading, comparison and trace within one transaction. ReasoningService.review can revisit an existing ID. A scoped unique signature over canonical JSON including evidence and versions omits the reasoning timestamp. SQLite conflict handling reuses an equivalent trace. A changed evidence set can create a new trace. Earlier records stay available through dynamic memory. The digest supports deduplication and provides no authentication guarantee.

## Conflict resolution and explanations

Integrity rules rank 960 through 990. Priorities above 1000 remain open for future separately validated policy. No clinical rules occupy that range. Equal priorities use ascending identifiers. The agenda is rebuilt after every insertion. Working memory rejects differing values or statuses for one key, contradictory pressure states, conflicting forest flags and incompatible all-within assertions. Different metrics may simultaneously have an unspecified target and a deviation. The highest ranked fired action wins even if it fired early. Secondary messages omit the recording acknowledgment, duplicate text and direct premises already explained by the primary message. The complete trace preserves all firings. The fallback is review.

In the multi-step fixture, G01 derives comparable and G02 derives usable. T03 derives deviation and H01 derives repeated. Newly enabled C01 outranks H02 and creates review_run. H02 then creates rise, enabling C05 to select PRESENT_MULTIPLE. The run, trend and deviation may concern different metrics. This combination asserts coexistence only. In the competing fixture I02 wins over C04 even after C04 combines a statistical flag and a target difference. In the within-and-flagged fixture C02 explains both findings without treating them as contradictory.

ReasoningResult contains scoped initial facts and sources, ordered Firing records with competing agendas, missing evidence, limitations, timestamp, versions (engine 7.0 and rules 7.0.1) and a Decision. The robot acknowledges saving and presents the selected fixed template. The result panel retains secondary findings, a clinical limitation, an expandable firing sequence and individual target explanations. An attentive pose accompanies flagged or integrity-related responses. The recording acknowledgment expresses completion of storage only.

## Rule inventory

All conclusions have value yes. Unmarked premises require AVAILABLE status. Each row lists conjunctive premises.

|ID and name|Priority|Conditions|Conclusion|Action|Explanation template|
|---|---:|---|---|---|---|
|I01 Correct ordering|990|inconsistent=yes|correction|CORRECT_INPUT|Check both pressure entries or measure again. Systolic must exceed diastolic.|
|I02 Check transcription|980|check_digits=yes|verification|VERIFY_MEASUREMENT|Verify the entered digits against the device display.|
|I03 Reject invalid evidence|970|analysis=invalid (INVALID)|blocked|REVIEW_INFORMATION|The analysis does not match this reading. Review the record.|
|I04 Reject outdated evidence|965|analysis=old (OUTDATED)|stale|REVIEW_INFORMATION|Earlier analysis cannot explain this reading. Review the record.|
|I05 Missing analysis|960|analysis=missing (UNAVAILABLE)|unavailable|REVIEW_INFORMATION|Analysis is unavailable for this reading.|
|I06 Invalid comparison|975|comparison=invalid (INVALID)|mismatch|REVIEW_INFORMATION|The comparison could not be verified for this reading.|
|I07 Missing comparison|974|comparison=missing (UNAVAILABLE)|no_comparison|REVIEW_INFORMATION|No saved comparison is available for this reading.|
|G01 Accept comparison|900|consistent=yes, comparison=yes|comparable|-|The saved comparison matches the recorded values and target snapshot.|
|G02 Accept historical evidence|890|comparable=yes, analysis=yes|usable|-|The analysis is bound to this reading and its eligible history.|
|T01 Unspecified targets|510|comparable=yes, missing_target=yes|target_gap|EXPLAIN_TARGETS|At least one measurement has no configured target.|
|T02 Within complete bounds|500|comparable=yes, all_within=yes|within|EXPLAIN_TARGETS|All three readings fall within their configured targets.|
|T03 Target deviation|650|comparable=yes, outside=yes|deviation|EXPLAIN_TARGETS|At least one reading is outside a configured target.|
|T04 Partial target|505|comparable=yes, partial_target=yes|partial|EXPLAIN_TARGETS|At least one target has only one specified bound.|
|H01 Earlier deviations|610|usable=yes, run=yes|repeated|PRESENT_HISTORY|The history includes consecutive deviations against unchanged bounds.|
|H02 Rising series|600|usable=yes, increasing=yes|rise|PRESENT_HISTORY|At least one measured series has an increasing historical trend.|
|H03 Falling series|600|usable=yes, decreasing=yes|fall|PRESENT_HISTORY|At least one measured series has a decreasing historical trend.|
|H04 Recurring time groups|590|usable=yes, recurring=yes|time_pattern|PRESENT_HISTORY|Daily group averages differed consistently on paired dates.|
|H05 Schedule coverage|450|usable=yes, adherence_available=yes|schedule|PRESENT_HISTORY|Recorded schedule coverage is available in Health patterns.|
|A01 Statistical flag|700|usable=yes, outlier=yes|flag|EXPLAIN_STATISTICAL_FLAG|This reading was statistically unusual relative to earlier readings.|
|A02 No statistical flag|400|usable=yes, unflagged=yes|no_flag|EXPLAIN_STATISTICAL_FLAG|The model did not flag this reading. This does not assess medical safety.|
|A03 Insufficient history|550|usable=yes, forest=limited (INSUFFICIENT_DATA)|limited|EXPLAIN_INSUFFICIENT_DATA|There is insufficient historical evidence for an anomaly score.|
|A04 Unavailable model|560|usable=yes, forest=missing (UNAVAILABLE)|no_model|EXPLAIN_INSUFFICIENT_DATA|No statistical result is available for this reading.|
|C01 Deviation with a run|730|deviation=yes, repeated=yes|review_run|REVIEW_INFORMATION|Review the current target difference alongside the recorded deviation history.|
|C02 Within and flagged|760|within=yes, flag=yes|within_flagged|PRESENT_MULTIPLE|The readings meet the configured targets and differ statistically from prior readings.|
|C03 Outside without flag|755|deviation=yes, no_flag=yes|outside_unflagged|PRESENT_MULTIPLE|At least one reading is outside its target. The model issued no statistical flag.|
|C04 Outside and flagged|760|deviation=yes, flag=yes|outside_flagged|PRESENT_MULTIPLE|The reading differs from a configured target and was statistically flagged.|
|C05 Run with trend|780|review_run=yes, rise=yes|combined_history|PRESENT_MULTIPLE|Review the target differences and the increasing historical trend together.|
|C06 Time and trend|740|time_pattern=yes, rise=yes|combined_time|PRESENT_MULTIPLE|A recurring time-of-day difference and an increasing trend were recorded.|
|S01 Recording acknowledgement|100|recorded=yes|acknowledged|ACKNOWLEDGE_RECORDING|The measurement was recorded.|

## Synthetic results

[Full expected and observed facts, actions, rule sequences and traces](phase07/scenarios.json). All 18 symbolic cases passed. A rejected scope has no action.

|Case|Observed firing order|Selected action|Result|
|---|---|---|---|
|Within targets|G01, G02, T02|EXPLAIN_TARGETS|Pass|
|Outside target|G01, G02, T03|EXPLAIN_TARGETS|Pass|
|Missing target|G01, G02, T01|EXPLAIN_TARGETS|Pass|
|Insufficient anomaly history|G01, G02, A03|EXPLAIN_INSUFFICIENT_DATA|Pass|
|Within and flagged|G01, G02, A01, T02, C02|PRESENT_MULTIPLE|Pass|
|Outside without flag|G01, G02, T03, A02, C03|PRESENT_MULTIPLE|Pass|
|Repeated deviations|G01, G02, T03, H01, C01|REVIEW_INFORMATION|Pass|
|Increasing trend|G01, G02, H02|PRESENT_HISTORY|Pass|
|Compatible findings|G01, G02, H02, H04, C06, H05|PRESENT_MULTIPLE|Pass|
|Competing actions|I02, G01, G02, A01, T03, C04|VERIFY_MEASUREMENT|Pass|
|Inconsistent input|I01|CORRECT_INPUT|Pass|
|Verification required|I02|VERIFY_MEASUREMENT|Pass|
|Outdated analysis|I04, G01|REVIEW_INFORMATION|Pass|
|Wrong candidate ID|I03, G01|REVIEW_INFORMATION|Pass|
|Other patient|-|Rejected|Pass|
|Multi-step activation|G01, G02, T03, H01, C01, H02, C05|PRESENT_MULTIPLE|Pass|
|Duplicate facts|G01, G02, T02|EXPLAIN_TARGETS|Pass|
|Termination|S01|ACKNOWLEDGE_RECORDING|Pass|

## Verification and reproduction

Run from the project root in PowerShell. The first command starts the interactive application. Close it before running the remaining commands in the same shell.

```powershell
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pressora.synthetic_reasoning
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

The complete suite passed 193 tests in 49.34 seconds with zero failures. The prior suite had 153 tests. The migration expectation now includes version 4. Dependency verification returned "No broken requirements found." The 18 scenario tests are included in the total. Their isolated fixtures supply symbolic premises directly, including intentionally invalid states. The experiment compares ordered identifiers, derived conclusions and actions with predefined expectations. The other-patient fixture expects rejection before inference. This evaluates deterministic behavior, without estimating clinical accuracy.

Integration tests separately exercised fresh evidence with a real forest, tied timestamps, later records, damaged snapshots, incorrect candidate and owner, stale analysis, historical consistency, quality facts, replay, rollback and robot responses. The synthetic pattern generator now binds the nested evaluation to the same measurement ID as its wrapper. This exposed a fixture provenance error during testing.

### Rendered application

These are Flet browser renders in headless Chrome with a temporary synthetic account and isolated database. Controller callbacks drove submission. The screenshots verify visible states without measuring physical touch behavior or animation smoothness.

|Immediate entry at 390 x 844|First result at 390 x 844|
|---|---|
|![Robot and circular keypad](phase07/home.png)|![Insufficient evidence with comparison](phase07/limited.png)|

The initial 118/80/75 observation had no earlier baseline. The later 200/105/140 example used synthetic wide bounds, added eligible history and inconsistent exclusions. The robot explains the statistical flag alongside target agreement. These fixture numbers have no clinical meaning.

![Combined findings at 1200 x 1510](phase07/combined.png)

## File inventory

New code and tests

- pressora/agent/production_rules.py, pressora/agent/reasoning_evidence.py
- pressora/services/reasoning.py, pressora/synthetic_reasoning.py
- tests/test_reasoning.py, tests/test_reasoning_integration.py

Modified code and tests

- pressora/agent/reasoning.py, pressora/agent/patient_memory.py, pressora/agent/perception.py
- pressora/services/measurements.py, pressora/services/patterns.py
- pressora/database/models.py, pressora/database/migrations.py, pressora/database/repositories.py
- pressora/ui/application.py, pressora/ui/home_screens.py, pressora/ui/measurement_screens.py
- pressora/synthetic_patterns.py, tests/test_migrations.py, tests/test_companion.py

New documentation and artifacts

- docs/PHASE_07_STUDY.md and docs/phase07/{scenarios.json,home.png,limited.png,combined.png}

Updated guides

- README.md
- docs/{ARCHITECTURE,ALGORITHMS,PATIENT_MEMORY,DATABASE_DESIGN,EXPLAINABILITY,SYMBOLIC_RULES,USER_FLOW,PROJECT_SPECIFICATION,PATTERN_RECOGNITION,DEVELOPMENT_LOG,TESTING_LOG}.md

## Limits and defense questions

Replays use the present profile alongside archived comparisons and time-bounded observations. They cannot reconstruct every historical profile change. A backfilled earlier observation may change a replay. Source corruption that prevents deserialization can abort submission. Synchronous recomputation adds transaction latency. Persisted evidence duplicates sensitive context and requires appropriate access controls and retention planning before deployment. The finite rule set lacks general theorem proving, confidence calibration and clinical validation. Statistical association alone provides no causal explanation. The Action enum is an extension point. Adaptive dialogue and clinical policy remain outside the implementation.

1. Why does adding one head per iteration still reach closure? Explain monotonicity, finite heads and the absence of retractions.
2. Why can C02 fire without a contradiction? Compare configured intervals with a learned personal distribution.
3. Why retain the entire agenda? Reconstruct which competing rule lost and how later evidence activated a higher priority action.
4. Why recompute instead of reading the latest snapshot? Discuss candidate identity, history cutoffs and stale versions.
5. What does 18 of 18 establish? Distinguish rule conformance from external validity and clinical outcomes.

## References

- Poole and Mackworth, [Artificial Intelligence: Foundations of Computational Agents, third edition, section 5.3](https://artint.info/3e/html/ArtInt3e.Ch5.S3.html). Definite clauses and bottom-up versus top-down proof.
- Russell and Norvig, [Artificial Intelligence: A Modern Approach](https://aima.cs.berkeley.edu/contents.html), chapters 7 to 9. Logical agents and inference.
- Liu, Ting and Zhou (2008), [Isolation Forest](https://doi.org/10.1109/ICDM.2008.17). Statistical evidence supplied by Phase 06.
