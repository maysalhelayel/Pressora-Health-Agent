# Phase 12A · Patient-specific Isolation Forest evaluation

**Decision — retain production version 6.0.** The candidate fixed many false alarms at the cost of more missed synthetic shifts. It passed two of five engineering objectives and failed the patient-level recall safeguard. This is an evaluation outcome, with no deployment or clinical approval.

[Protocol](phase12a/experiment_protocol.md) · [Dataset inventory](phase12a/dataset_inventory.md) · [All comparisons, intervals and charts](phase12a/model_comparison.md) · [Limitations](phase12a/limitations.md)

## Production contract

The measurement service supplies scoped evidence through pattern recognition. Agent module anomaly_detection.build_dataset checks patient ownership and restricts eligible observations to the requested half-open time interval through generation time. Raw rows supply exclusion counts. Only baseline_measurements supply training features. Nonpositive, noninteger, invalid and inconsistent observations are excluded. The latest eligible session is held out, and timestamp ties with that candidate cannot enter training. A minimum of 30 strictly earlier rows with some float32 variation is required. No separate minimum elapsed-day rule exists for this forest. The trend span rule is separate.

The three raw coordinates are systolic, diastolic and heart rate. There is no identifier, target label or clinical risk input. Each eligible analysis refits a patient-specific model. The result records training IDs, candidate, time, exclusions, settings, version and score. The offline study never writes patient memory. Production ignores study files, so removing the experimental module requires no migration or result rollback. No historical snapshot or algorithm identifier changed.

## Mathematical basis

Following [Liu, Ting and Zhou, Isolation Forest, ICDM 2008](https://doi.org/10.1109/ICDM.2008.17), randomly selected features and random splits between observed extrema recursively partition samples. An easily isolated point tends to require fewer splits. For a tree with terminal leaf size k, path length includes depth plus the expected residual search length c(k). With harmonic number H, c(m) = 2H(m−1) − 2(m−1)/m for m > 1 and c(1)=0. The implementation approximates harmonic numbers for larger leaves. The normalized isolation score is 2^(−mean path length / c(m)), with m the subsample size. It is a ranking statistic without probability calibration.

The [scikit-learn estimator](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html) uses lower score_samples for easier isolation. In installed version 1.6.1, Pressora sets s = −score_samples. The native decision is −s − offset_. Automatic offset is −0.5. Predict returns −1 for strictly negative decisions and +1 otherwise. Numeric contamination chooses a percentile of training score_samples. It controls the decision boundary, without estimating medical prevalence. The candidate uses s > 0.59 exclusively. sklearn predict still describes the original decision. Changing the cutoff leaves score rankings unchanged.

With t trees, m sampled rows and three features, typical tree construction costs O(t m log m), storage O(tm) and one scoring traversal O(t log m). Preparing and ordering n history rows adds O(n) storage and up to O(n log n) work. Sampling and library overhead also matter. Numeric contamination adds training-set scoring. Production uses t=100, automatic m=min(n,256), all features, no bootstrap, one worker and seed 42.

## Baseline and investigation

The pre-change suite passed 521 tests in 82.32 seconds. The [original benchmark](phase12a/baseline.json) reproduced in 10.204 seconds including repeated fits and consistency checks. Random(605) generated 64 training rows from independent discrete uniform offsets ±6, ±4 and ±5 about (118,76,72). Random(1212) supplied 20 ordinary draws then 20 more with +18 rotating over coordinates. Rows in the matrix are unshifted and shifted. Columns are unflagged and flagged.

![Original benchmark](phase12a/charts/phase12.svg)

TN 5, FP 15, FN 0, TP 20. Accuracy and balanced accuracy 62.50%, precision 57.14%, recall 100%, specificity 25%, F1 72.73%, FPR 75%, FNR 0%. ROC-AUC 0.7425 and trapezoidal PR-AUC 0.7394. Independent batch scores matched the stored trials and sklearn decision_function and predict. [Diagnostic reruns](phase12a/diagnosis.json) used the same 40 probes across seven history lengths and three seeds.

- **Confirmed** — the automatic cutoff flagged 40/64 training points themselves. On the same 40 queries, raising it to .59 reduced FP from 15 to 2 and TP from 20 to 7. The score distributions overlap. A small, flat discrete distribution contains many boundary points. The detector does not guarantee a fixed fraction of training flags.
- **Insufficient explanations on their own** — 62 distinct training vectors, 40 distinct queries, weak empirical correlations (maximum absolute off-diagonal 0.162), no temporal drift and no mismatch in the unshifted generator. The label code correctly applied its injection recipe. Seeds 73 and 101 each produced 16 FP at n=64. Increasing to 1000 rows still produced 18–19 FP. Neither seed nor short history alone explains the result.
- **Unresolved hypotheses** — shape, limited feature variation, correlation and temporal drift may interact. The new profiles vary these factors but do not isolate every causal effect. No evidence of a sign error, current-row leakage or wrong prediction mapping emerged. Generator labels cannot establish that each injected point is separable.

## Development and selection

The [inventory](phase12a/dataset_inventory.md) specifies independent profile, historical and probe streams, interventions and chronological ordering. Six development profiles were reserved for validation and twelve independent profiles for final testing. Fixed training histories precede all queries. Profile-specific processing uses only history. Labels are used for supervised evaluation and policy selection. The unsupervised trees never see labels. Tuning existing estimator settings introduces no new learning algorithm.

The [bounded search](phase12a/hyperparameter_results.json) used 60 structural fits and 72 calibration fits. Structural trials changed one factor at a time on validation histories of 200 rows, seed 42. Percentages below are mean FPR / recall.

| Setting | FPR / recall |
|---|---|
| 100 trees | 47.0 / 88.7 |
| 200, 300, 500 trees | 48.0 / 88.3, 47.2 / 88.7, 46.4 / 88.3 |
| max_samples 0.5, 0.75, 1.0 | 49.0 / 88.7, 50.0 / 89.1, 47.0 / 88.7 |
| Two features per tree | 54.2 / 90.7 |
| Bootstrap enabled | 70.4 / 94.6 |
| Median and IQR normalization | 47.0 / 88.7 |

More trees increased mean fit time from about 118 to 532 ms at 500 trees. Feature subsets test dependence on one coordinate. Bootstrap tests repeated sampling. Positive affine rescaling preserves split ordering and relative distances apart from finite precision. Median centering and IQR division therefore had little expected benefit. No extra correlated feature copies were added.

The raw structure was prespecified for threshold comparisons. On the same scores, percentile offsets reproduced the estimator convention. Validation FPR / recall was 49.6 / 87.9% for automatic, 3.5 / 25.0% at .01, 5.9 / 34.8% at .025, 9.8 / 45.7% at .05, 17.6 / 63.0% at .10 and 26.6 / 73.7% at .15. Twenty-one fixed cutoffs from .50 through .70 were also compared. Reusing scores avoided thousands of redundant fits.

![Validation threshold trade-off](phase12a/charts/threshold.svg)

Minimizing FPR + FNR + 2 max(0,FPR−.10) + 0.5 SD(profile FPR) selected [experimental-12A.1](phase12a/selected_configuration.json) at .59 with validation FPR 9.24% and recall 48.31%. The additional penalty reflects an engineering preference. The weights are subjective. Configuration and protocol digest were saved before the single final evaluation. No subsequent retuning took place.

## Independent evaluation

[Paired evidence](phase12a/heldout_evaluation.json) contains 12,096 primary cases and two separate seed repetitions. Each profile contributes six nested history sizes with 84 ordinary and 84 manipulated queries each. Equal patient weighting follows from identical group sizes. The historical 40-case benchmark is separate.

| Metric | Original | Candidate | Candidate goal |
|---|---:|---:|---|
| TN / FP | 3162 / 2886 | 5478 / 570 | |
| FN / TP | 854 / 5194 | 3249 / 2799 | |
| Accuracy | 69.08% | 68.43% | ≥85% missed |
| Balanced accuracy | 69.08% | 68.43% | |
| Precision | 64.28% | 83.08% | ≥80% met |
| Recall | 85.88% | 46.28% | ≥90% missed |
| Specificity | 52.28% | 90.58% | |
| F1 | 73.53% | 59.45% | ≥85% missed |
| FPR | 47.72% | 9.42% | ≤10% met |
| FNR | 14.12% | 53.72% | |
| ROC-AUC | .80234 | .80234 | |
| PR-AUC | .80554 | .80554 | |

![Original on held-out data](phase12a/charts/original.svg)
![Candidate on held-out data](phase12a/charts/candidate.svg)
![Score overlap](phase12a/charts/scores.svg)

Accuracy = (TP+TN)/N. Precision = TP/(TP+FP). Recall = TP/(TP+FN). Specificity = TN/(TN+FP). Balanced accuracy averages recall and specificity. F1 = 2TP/(2TP+FP+FN). FPR and FNR are the complements of specificity and recall. Undefined ratios are null. ROC integrates recall against FPR, PR integrates precision against recall using trapezoids. Single-class groups omit curve areas. Precision at prevalence p equals p·recall / (p·recall + (1−p)·FPR). Accuracy weights recall by p and specificity by 1−p. At 1% prevalence candidate precision fell to 4.7% despite high specificity. A policy that never flags would achieve 99% accuracy there.

The candidate corrected 2,316 decisions and made 2,395 newly wrong. Profile 0 with 30 earlier rows illustrates overlap. An ordinary (138,75,82) scored .60287 and remained flagged. A shifted (124,70,95) scored .58761 and became a miss. Repeated seed checks showed candidate FPR 9.4–9.5% and recall 45.9–47.2%. Whole-profile bootstrap intervals (500 draws, seed 126) were 5.93–13.20% FPR and 41.90–50.57% recall. The FPR objective remains uncertain.

At 30 earlier rows candidate FPR was 11.2% with 39.3% recall. At 1000 it was 7.1% with 50.0% recall. No tested length supports all objectives. The existing minimum stays unchanged. Worst profile recall was 35.52% (ID 2), worst FPR 22.02% (ID 4). Moderate versus large shift recall was 27.6% versus 71.0%. Combined shifts reached 72.2%, correlation breaks 54.5%, isolated pulse 33.7% and gradual drift 28.2%. Unshifted edge FPR was 14.6%. Constant or insufficient histories produce no score. See [complete subgroup tables](phase12a/model_comparison.md) for score dispersion, prevalence, seeds and costs.

## Timing and integration

[Performance samples](phase12a/performance.json) used Windows 11, Intel64 model 154, Python 3.12.2, NumPy 2.2.6 and scikit-learn 1.6.1. Each policy ran one warmup and seven timed repetitions. Total includes scoped dataset assembly, matrix conversion, fit and one score with classification. It excludes database loading, UI and result serialization. Linear percentile interpolation gives p95. Median total at 30 / 100 / 1000 / 5000 / 10000 earlier readings was 101 / 118 / 121 / 148 / 175 ms original and 103 / 132 / 121 / 148 / 183 ms candidate. The largest cumulative peak was 171,708 KiB. Both use identical trees. Timing differences reflect run variability. End-to-end application work [costs more](phase12a/application_performance.json).

A01 derives flag, A02 no_flag, A03 limited and A04 unavailable. C02 can retain a within-target comparison alongside a flag. C03 and C04 distinguish target deviations without and with flags. Integration case 41 confirmed the informative pose. The optional rest question accepts a flag or deviation, subject to existing context and repetition checks. Decline prevents another invitation that day. Proactive follow-up requires a current matching invitation and verified context. A score alone cannot authorize an invitation. Both report audiences preserved scoped results. The technical model section is reserved for professional output. No primary UI, action semantics, priority or safety rule changed. Zero approved medical rules were activated.

## Reproduction

Run from the project root in PowerShell with a fresh output directory. The experiment protects existing final evidence from accidental reselection. The digest checks protocol consistency, without authenticating files. Random streams are deterministic for the recorded versions. Timings vary.

```powershell
$python = '.\.venv\Scripts\python.exe'
$out = Join-Path $env:TEMP ("pressora-12a-" + [guid]::NewGuid())
foreach ($stage in 'baseline','development','heldout','performance','charts') {
    & $python -m pressora.synthetic_anomaly_optimization $stage --output $out
    if ($LASTEXITCODE) { throw "Failed $stage" }
}
& $python -m pytest -q
& $python -m pip check
foreach ($name in 'patterns','anomalies','reasoning','dialogue','proactive','reports','safety','integration','verification','performance') {
    & $python -m "pressora.synthetic_$name"
}
```

Final verification passed 538 tests in 125.44 seconds, including 17 new tests, with zero failures. Statement coverage was 88% across 6,906 statements. Dependency verification passed. The [existing module results](phase12a/evaluation.json) distinguish printed examples from verified assertions. See [coverage](phase12a/coverage.txt) and [testing log](TESTING_LOG.md). The new source files are pressora/synthetic_anomaly_optimization.py, pressora/synthetic_anomaly_charts.py and tests/test_anomaly_optimization.py. The study and phase12a evidence accompany updates to architecture, development, testing and the Phase 12 algorithm inventory.

## University defense

1. **Why is perfect recall insufficient?** Flagging everything also detects every injected shift. False alarms and missed shifts must both be measured.
2. **Why did ROC-AUC stay fixed?** The ranking stayed fixed. A threshold chooses one point on the curve.
3. **Why reserve new patients?** Validation decisions can exploit familiar profile patterns. Independent streams test transfer.
4. **Why retain the old configuration?** The candidate missed over half the injected shifts. Retention preserves compatibility while the original high flag rate remains unresolved.
5. **Does anomaly detection establish safety?** No. These experiments evaluate statistical differences from recorded history. Clinical assessment remains outside scope.
