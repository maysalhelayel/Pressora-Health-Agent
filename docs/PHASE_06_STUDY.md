# Phase 06 study notes · Patient-specific Isolation Forest

## 1. Research question and scope

Can the system describe how easily the latest eligible session is isolated
relative to this patient's earlier recordings, while guaranteeing that a reversed
or equal pressure pair cannot affect model inputs or outputs?

The experiment tests software behavior with controlled examples. The output
is a statistical observation. It cannot establish a diagnosis, measurement
accuracy, urgency, safety, or a need for any treatment.

| Concept | Question | Implemented evidence |
| --- | --- | --- |
| Numerical validation | Can the value be represented as a positive whole number? | Decimal parsing, finite check, maximum SQLite signed integer 9,223,372,036,854,775,807 |
| Internal consistency | Is systolic greater than diastolic? | Reject new reversed/equal pairs, retain and flag legacy sessions |
| Measurement quality | Does the entry match the device and circumstances? | User verification prompt and digit-count history flags. Physical technique and accuracy remain unknown |
| Historical filtering | Which sessions can contribute evidence? | Account scope, date range, baseline_measurements, complete numeric triples and strict chronological holdout |
| Statistical pattern recognition | What does recorded history describe? | Trailing means, regression, population dispersion and grouped summaries |
| Unsupervised anomaly detection | How easily is a session isolated? | Isolation Forest trained on earlier eligible sessions without labels |
| Clinical safety | Does a reading establish health status or urgency? | Outside this system's implemented scope |

A target comparison is a separate symbolic operation against a saved physician
target. A target deviation and an isolation flag can disagree. Neither drives
robot expressions, automated treatment, reminders or safety decisions.

## 2. Measurement quality review

The workspace specifies manual whole-number entry in mmHg and bpm. It
contains no manufacturer, device model, manual, calibrated range, precision
contract or verified technique data. SQLite capacity is a storage constraint.
No device range was inferred.

The interactive check asks the user to compare the display for four or
more numeric digits or an otherwise accepted representation beyond plain
digits, such as scientific notation. Four digits is a configurable-in-code
transcription heuristic to catch possible extra digits. It has no physiological
meaning and does not cause analytical exclusion. The same check applies to
all three fields. Confirming proceeds with the same value. Editing clears
confirmation. The pressure relationship and hard numerical validation
precede confirmation and cannot be overridden. A valid extreme triple
remains eligible even after an isolation flag.

The draft preserves typed text. Existing storage keeps normalized integers,
so notation, confirmation actions and exact keystrokes are not audit fields.
Programmatic service submissions still require numerical and relational
validity, but cannot answer the UI confirmation prompt. Numeric digit flags
are derived again for historical display. Missing digits, wrong units,
transcription errors within three digits, device calibration, motion,
measurement conditions and patient technique remain unresolved. A device
profile would require a documented source and separate verification.

## 3. Implementation and anti-leakage contract

The Health patterns action calls PatternService.review. Within the authenticated
account it loads raw memory and revisions with include_patterns=False.
The existing Phase 05 analysis produces descriptive observations. The new
pressora/agent/anomaly_detection.py independently constructs a ForestDataset.

```text
assert memory.patient_id equals analysis patient
count inconsistent raw sessions in [start, end) through generation time for audit
iterate only memory.baseline_measurements for potential feature rows
    keep rows in the period with all three positive, representable integers
    count invalid or missing numeric triples separately
order by actual measurement time then measurement ID
hold out the last eligible row as query q
exclude every other row tied with q in time
let X contain strictly earlier eligible triples
if q is absent, n < forest_min, or X has no float32 variation
    return INSUFFICIENT_DATA with null prediction, score and decision
fit on X only, score q once, store result in the versioned review
```

Each row is x = (systolic mmHg, diastolic mmHg, pulse bpm). No target,
identifier, schedule, timing, excluded count, raw-history statistic or later
reading enters the tree. IDs are retained separately for traceability.
A later inconsistent session does not move the holdout. The candidate
is explicitly identified by timestamp and ID. It is separate from exclusions.
The count equals the number of training candidates before any tree subsampling.
If the period has three eligible sessions, only two can train the model.

The Phase 05 descriptive methods include the latest eligible session.
Adherence still uses the occurrence of recorded sessions independently of
numeric values. No adherence metric is a forest feature. No outlier-label
feedback removes earlier observations from a subsequent fit.

## 4. Mathematical foundation and settings

Isolation Forest recursively partitions randomly selected features at random
split points. A reading isolated in fewer splits tends to have a higher score.
For tree t, let h_t(x) be the number of traversed edges plus the expected
remaining isolation depth c(m) for the m training rows in its terminal leaf.
For subsample size ψ and T trees,

```text
c(0) = c(1) = 0, c(2) = 1
c(m) = 2 H_(m−1) − 2(m−1)/m
H_k = sum from i=1 to k of 1/i
average depth = (1/T) sum over t of h_t(x)
s(x) = 2 ^ (−average depth / c(ψ))
```

The pinned implementation approximates H_(m−1) with ln(m−1) + Euler's
constant for m > 2. Pressora stores s = −score_samples(q). With automatic
contamination the estimator offset is −0.5. The decision margin is 0.5 − s.
A negative margin maps to prediction −1, otherwise +1. These are statistical
labels. The score is dimensionless and is not a calibrated probability.

| Setting | Default | Design rationale |
| --- | --- | --- |
| forest_min | 30 earlier sessions | Engineering guard against tiny histories. No empirical claim that 30 is sufficient clinically |
| forest_trees | 100 | Fixed ensemble size for repeatable desktop experiments |
| forest_seed | 42 | Reproducible splits for a fixed environment and row order |
| max_samples | auto, min(256,n) | Bound each tree's subsample |
| max_features | 1.0 | Make every metric available to each tree |
| bootstrap | False | Sample without replacement within each tree |
| contamination | auto | Avoid choosing a patient-specific outlier prevalence |
| n_jobs | 1 | Bound concurrent worker use in the local application |
| Tree depth cap | ceil(log2(max(ψ,2))) | Library isolation tree depth limit |

Settings exposes the minimum, tree count and seed. Other choices are fixed in
detect and recorded with the installed scikit-learn version. There is no
imputation, clipping or fitted scaler. Trees use numerical split ranges.
Float32 conversion can collapse adjacent very large integers. Constant
matrices after conversion are insufficient. With n rows, sorting takes
O(n log n). Expected tree construction work on subsamples is approximately
O(T ψ log ψ) plus library sampling and input processing. One query traverses
O(T log ψ) bounded tree levels. The matrix and trees use O(3n + T ψ) space.

Sources for the algorithm and estimator conventions are Liu, Ting and Zhou,
[Isolation Forest, ICDM 2008](https://ieeexplore.ieee.org/document/4781136)
and the [scikit-learn 1.6 IsolationForest reference](https://scikit-learn.org/1.6/modules/generated/sklearn.ensemble.IsolationForest.html).
The installed 1.6.1 implementation in sklearn/ensemble/_iforest.py was
checked for the depth correction, sample cap and automatic offset.

## 5. Historical validity and persistence

The read-only review found five stored sessions and two inconsistent pairs.
Three snapshots were version 5.0. Two contained inconsistent history. Counts
reflect this review only. No application database rows were rewritten or removed.

Version 6.0 supersedes all previous snapshots for current use, including
5.1 because it has no forest result. On demand, the service recomputes from
account-scoped evidence and persists AnomalyResult inside existing JSON.
The model itself is transient. No schema migration, pickle or cross-account
model cache is needed. The result includes the candidate, training IDs,
settings, library version, exclusions, score, decision, label, explanation
and status. Older payloads can be decoded for audit with anomaly absent.

The deduplication signature covers normalized findings, evidence, explicit
query bounds and model settings. Moving generation and automatic range
timestamps are excluded to allow unchanged reviews to reuse their original
cutoff. Dynamic memory suppresses an old, malformed, explicitly scoped,
signature-mismatched or source-mismatched latest snapshot. It checks the
measurement IDs, timestamps, values, flags and schedule revisions. If the
latest stored report is scoped, memory can be empty until a fresh review.
Consumers should request PatternService.review for current results.

A damaged payload occupying the same unique key is preserved. The review
returns the recomputed in-memory result and refuses to publish the damaged
row as current. No automatic repair is attempted. The signature supports
deduplication and accidental change detection, with no authenticity or
encryption guarantee. Wall-clock passage and independent evaluation edits
are not continuously monitored. On-demand review re-reads the source.
The local SQLite store remains unencrypted.

## 6. Reproducible synthetic study

Run `python -m pressora.synthetic_anomalies` in the project environment.
No device, patient account or database is used. A fixed Python seed of 605
creates daily triples around (118,76,72) with independent discrete uniform
offsets in [−6,6], [−4,4] and [−5,5]. Each experiment holds out the final
query. The contamination challenge adds a reversed pair with a very large
pulse and an equal pair after the query. These are synthetic software data.

| Experiment | Earlier eligible | Excluded | Score | Margin | Prediction |
| --- | ---: | ---: | ---: | ---: | --- |
| Center (118,76,72) | 64 | 0 | 0.463025 | +0.036975 | +1 |
| Center with invalid sessions | 64 | 2 | 0.463025 | +0.036975 | +1 |
| Distant (200,105,140) | 64 | 0 | 0.665754 | −0.165754 | −1 |
| Distant with invalid sessions | 64 | 2 | 0.665754 | −0.165754 | −1 |
| Pulse changed (118,76,140) | 64 | 0 | 0.523137 | −0.023137 | −1 |
| Short baseline with invalid sessions | 29 | 2 | unavailable | unavailable | insufficient |
| Minimum boundary | 30 | 0 | 0.461840 | +0.038160 | +1 |
| Constant baseline | 64 | 0 | unavailable | unavailable | insufficient |

The regression tests capture the actual arrays passed to sklearn.fit and
compare them element by element. Both paired trials produced exactly equal
scores, decisions, training IDs and predictions before rounding. The 29-row
trial verifies that adding invalid sessions cannot trigger fitting.
The current local data returned INSUFFICIENT_DATA in a read-only analysis
with two prior eligible sessions, one query and two exclusions.

## 7. Interpretation and evidence for slides

Use the distinction table, filtering pseudocode, path-length formula, paired
experiments and limitations as separate teaching figures. The experiment
supports a narrow invariance claim on deterministic fixtures. It provides
no estimate of sensitivity, specificity, clinical accuracy or generalization.
A single random seed, univariate digit warnings, correlated repeated measures,
changes in recording habits, skewed coverage, synthetic distributions and
small sample size constrain interpretation. Raw values outside the training
range may follow identical tree paths. The method cannot establish cause or
rank medical severity. There is no predictive medical model, automated
intervention, adaptive questioning or Phase 07 logic.

Rendered Flet evidence from a temporary synthetic account at 390 × 844
includes the [robot home](phase06/home.png), [entry confirmation](phase06/verification.png)
and [statistical review](phase06/review.png). Confirmation can require
vertical scrolling. The browser harness drove application callbacks.
Physical touch, native desktop and assistive technology remain unverified.
