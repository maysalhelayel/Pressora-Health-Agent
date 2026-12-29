# Paired model comparison

Primary seed 42. Counts and proportions use identical events for the two final columns. The first column is a separate legacy benchmark.

| Measure | Phase 12 | Original held out | Candidate held out |
|---|---:|---:|---:|
| tn | 5 | 3162 | 5478 |
| fp | 15 | 2886 | 570 |
| fn | 0 | 854 | 3249 |
| tp | 20 | 5194 | 2799 |
| accuracy | 0.62500 | 0.69081 | 0.68428 |
| precision | 0.57143 | 0.64282 | 0.83081 |
| recall | 1.00000 | 0.85880 | 0.46280 |
| specificity | 0.25000 | 0.52282 | 0.90575 |
| fpr | 0.75000 | 0.47718 | 0.09425 |
| fnr | 0.00000 | 0.14120 | 0.53720 |
| f1 | 0.72727 | 0.73528 | 0.59446 |
| balanced | 0.62500 | 0.69081 | 0.68428 |
| roc_auc | 0.74250 | 0.80234 | 0.80234 |
| pr_auc | 0.73939 | 0.80554 | 0.80554 |

Both right 5,961. Both wrong 1,424. Corrected 2,316. Newly wrong 2,395. No improvement in ranking is possible by changing only the cutoff.

## Whole-profile bootstrap intervals

| Metric | Original 95% | Candidate 95% |
|---|---|---|
| accuracy | 63.94% to 74.03% | 67.09% to 69.88% |
| precision | 59.31% to 69.86% | 79.09% to 88.07% |
| recall | 81.41% to 90.31% | 41.90% to 50.57% |
| fpr | 35.41% to 60.43% | 5.93% to 13.20% |
| f1 | 70.96% to 76.49% | 56.15% to 62.09% |

## Profile

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| heldout-0 | original | 0.2817 | 0.7937 | 0.7560 | 0.7380 | 0.0866 |
| heldout-0 | candidate | 0.0218 | 0.4881 | 0.7331 | 0.9572 | 0.0866 |
| heldout-1 | original | 0.7242 | 0.9683 | 0.6220 | 0.5721 | 0.0622 |
| heldout-1 | candidate | 0.2123 | 0.5972 | 0.6925 | 0.7377 | 0.0622 |
| heldout-10 | original | 0.7738 | 0.8651 | 0.5456 | 0.5278 | 0.0599 |
| heldout-10 | candidate | 0.1190 | 0.4702 | 0.6756 | 0.7980 | 0.0599 |
| heldout-11 | original | 0.3095 | 0.8135 | 0.7520 | 0.7244 | 0.0793 |
| heldout-11 | candidate | 0.0417 | 0.3810 | 0.6696 | 0.9014 | 0.0793 |
| heldout-2 | original | 0.2857 | 0.7401 | 0.7272 | 0.7215 | 0.0868 |
| heldout-2 | candidate | 0.0595 | 0.3552 | 0.6478 | 0.8565 | 0.0868 |
| heldout-3 | original | 0.3750 | 0.8829 | 0.7540 | 0.7019 | 0.0838 |
| heldout-3 | candidate | 0.0635 | 0.4623 | 0.6994 | 0.8792 | 0.0838 |
| heldout-4 | original | 0.7778 | 0.9563 | 0.5893 | 0.5515 | 0.0613 |
| heldout-4 | candidate | 0.2202 | 0.5952 | 0.6875 | 0.7299 | 0.0613 |
| heldout-5 | original | 0.2401 | 0.7302 | 0.7450 | 0.7526 | 0.0817 |
| heldout-5 | candidate | 0.0040 | 0.3730 | 0.6845 | 0.9895 | 0.0817 |
| heldout-6 | original | 0.5655 | 0.8690 | 0.6518 | 0.6058 | 0.0806 |
| heldout-6 | candidate | 0.1052 | 0.4762 | 0.6855 | 0.8191 | 0.0806 |
| heldout-7 | original | 0.8036 | 0.9266 | 0.5615 | 0.5356 | 0.0527 |
| heldout-7 | candidate | 0.1607 | 0.4643 | 0.6518 | 0.7429 | 0.0527 |
| heldout-8 | original | 0.2619 | 0.8393 | 0.7887 | 0.7622 | 0.0812 |
| heldout-8 | candidate | 0.0595 | 0.3869 | 0.6637 | 0.8667 | 0.0812 |
| heldout-9 | original | 0.3274 | 0.9206 | 0.7966 | 0.7377 | 0.0888 |
| heldout-9 | candidate | 0.0635 | 0.5040 | 0.7202 | 0.8881 | 0.0888 |

## N

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| 30 | original | 0.5496 | 0.8720 | 0.6612 | 0.6134 | 0.0685 |
| 30 | candidate | 0.1121 | 0.3929 | 0.6404 | 0.7780 | 0.0685 |
| 50 | original | 0.5129 | 0.8522 | 0.6696 | 0.6243 | 0.0735 |
| 50 | candidate | 0.1121 | 0.4256 | 0.6567 | 0.7915 | 0.0735 |
| 100 | original | 0.4802 | 0.8790 | 0.6994 | 0.6467 | 0.0787 |
| 100 | candidate | 0.1012 | 0.4692 | 0.6840 | 0.8226 | 0.0787 |
| 200 | original | 0.4593 | 0.8710 | 0.7059 | 0.6547 | 0.0835 |
| 200 | candidate | 0.0893 | 0.4980 | 0.7044 | 0.8480 | 0.0835 |
| 500 | original | 0.4355 | 0.8423 | 0.7034 | 0.6592 | 0.0846 |
| 500 | candidate | 0.0794 | 0.4911 | 0.7059 | 0.8609 | 0.0846 |
| 1000 | original | 0.4256 | 0.8363 | 0.7054 | 0.6627 | 0.0847 |
| 1000 | candidate | 0.0714 | 0.5000 | 0.7143 | 0.8750 | 0.0847 |

## Seed

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| 42 | original | 0.4772 | 0.8588 | 0.6908 | 0.6428 | 0.0792 |
| 42 | candidate | 0.0942 | 0.4628 | 0.6843 | 0.8308 | 0.0792 |
| 73 | original | 0.4772 | 0.8636 | 0.6932 | 0.6441 | 0.0802 |
| 73 | candidate | 0.0951 | 0.4590 | 0.6820 | 0.8284 | 0.0802 |
| 101 | original | 0.4777 | 0.8611 | 0.6917 | 0.6432 | 0.0798 |
| 101 | candidate | 0.0942 | 0.4722 | 0.6890 | 0.8336 | 0.0798 |

## Shape

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| normal | original | 0.3874 | 0.8666 | 0.7396 | 0.6911 | 0.0853 |
| normal | candidate | 0.0635 | 0.4826 | 0.7096 | 0.8837 | 0.0853 |
| skew | original | 0.2743 | 0.7808 | 0.7532 | 0.7400 | 0.0824 |
| skew | candidate | 0.0412 | 0.3740 | 0.6664 | 0.9008 | 0.0824 |
| uniform | original | 0.7698 | 0.9291 | 0.5796 | 0.5469 | 0.0594 |
| uniform | candidate | 0.1781 | 0.5317 | 0.6768 | 0.7491 | 0.0594 |

## Stress

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| clean | original | 0.3874 | 0.8666 | 0.7396 | 0.6911 | 0.0853 |
| clean | candidate | 0.0635 | 0.4826 | 0.7096 | 0.8837 | 0.0853 |
| outliers | original | 0.2743 | 0.7808 | 0.7532 | 0.7400 | 0.0824 |
| outliers | candidate | 0.0412 | 0.3740 | 0.6664 | 0.9008 | 0.0824 |
| repeat | original | 0.7698 | 0.9291 | 0.5796 | 0.5469 | 0.0594 |
| repeat | candidate | 0.1781 | 0.5317 | 0.6768 | 0.7491 | 0.0594 |

## Rho

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| 0.15 | original | 0.5997 | 0.8710 | 0.6357 | 0.5922 | 0.0746 |
| 0.15 | candidate | 0.1166 | 0.5074 | 0.6954 | 0.8132 | 0.0746 |
| 0.55 | original | 0.2743 | 0.7808 | 0.7532 | 0.7400 | 0.0824 |
| 0.55 | candidate | 0.0412 | 0.3740 | 0.6664 | 0.9008 | 0.0824 |
| 0.85 | original | 0.5575 | 0.9246 | 0.6835 | 0.6238 | 0.0750 |
| 0.85 | candidate | 0.1250 | 0.5069 | 0.6910 | 0.8022 | 0.0750 |

## Variability

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| higher | original | 0.4633 | 0.8737 | 0.7052 | 0.6535 | 0.0789 |
| higher | candidate | 0.0909 | 0.4636 | 0.6863 | 0.8360 | 0.0789 |
| lower | original | 0.4911 | 0.8439 | 0.6764 | 0.6322 | 0.0794 |
| lower | candidate | 0.0976 | 0.4620 | 0.6822 | 0.8257 | 0.0794 |

## Type

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| ordinary | original | 0.4076 | N/A | 0.5924 | 0.0000 | N/A |
| ordinary | candidate | 0.0781 | N/A | 0.9219 | 0.0000 | N/A |
| edge | original | 0.7000 | N/A | 0.3000 | 0.0000 | N/A |
| edge | candidate | 0.1458 | N/A | 0.8542 | 0.0000 | N/A |
| systolic | original | N/A | 0.7975 | 0.7975 | 1.0000 | N/A |
| systolic | candidate | N/A | 0.3507 | 0.3507 | 1.0000 | N/A |
| diastolic | original | N/A | 0.8414 | 0.8414 | 1.0000 | N/A |
| diastolic | candidate | N/A | 0.4491 | 0.4491 | 1.0000 | N/A |
| pulse | original | N/A | 0.7708 | 0.7708 | 1.0000 | N/A |
| pulse | candidate | N/A | 0.3368 | 0.3368 | 1.0000 | N/A |
| combined | original | N/A | 0.9595 | 0.9595 | 1.0000 | N/A |
| combined | candidate | N/A | 0.7222 | 0.7222 | 1.0000 | N/A |
| combination | original | N/A | 0.9468 | 0.9468 | 1.0000 | N/A |
| combination | candidate | N/A | 0.5532 | 0.5532 | 1.0000 | N/A |
| broken | original | N/A | 0.9340 | 0.9340 | 1.0000 | N/A |
| broken | candidate | N/A | 0.5451 | 0.5451 | 1.0000 | N/A |
| gradual | original | N/A | 0.7616 | 0.7616 | 1.0000 | N/A |
| gradual | candidate | N/A | 0.2824 | 0.2824 | 1.0000 | N/A |
| positive | original | N/A | 0.9062 | 0.9062 | 1.0000 | N/A |
| positive | candidate | N/A | 0.5444 | 0.5444 | 1.0000 | N/A |
| negative | original | N/A | 0.8438 | 0.8438 | 1.0000 | N/A |
| negative | candidate | N/A | 0.4414 | 0.4414 | 1.0000 | N/A |
| moderate | original | N/A | 0.8025 | 0.8025 | 1.0000 | N/A |
| moderate | candidate | N/A | 0.2758 | 0.2758 | 1.0000 | N/A |
| large | original | N/A | 0.9475 | 0.9475 | 1.0000 | N/A |
| large | candidate | N/A | 0.7099 | 0.7099 | 1.0000 | N/A |

## Prevalence

| Group | Policy | FPR | Recall | Accuracy | Precision | Score SD |
|---|---|---:|---:|---:|---:|---:|
| 0.01 | original | 0.4772 | 0.8588 | 0.5262 | 0.0179 | N/A |
| 0.01 | candidate | 0.0942 | 0.4628 | 0.9013 | 0.0473 | N/A |
| 0.05 | original | 0.4772 | 0.8588 | 0.5396 | 0.0865 | N/A |
| 0.05 | candidate | 0.0942 | 0.4628 | 0.8836 | 0.2054 | N/A |
| 0.1 | original | 0.4772 | 0.8588 | 0.5564 | 0.1666 | N/A |
| 0.1 | candidate | 0.0942 | 0.4628 | 0.8615 | 0.3530 | N/A |
| 0.5 | original | 0.4772 | 0.8588 | 0.6908 | 0.6428 | N/A |
| 0.5 | candidate | 0.0942 | 0.4628 | 0.6843 | 0.8308 | N/A |

## Latency

Milliseconds, median / p95. Peak KiB is cumulative.

| Earlier | Policy | Fit | Score | Total | Peak KiB |
|---:|---|---:|---:|---:|---:|
| 30 | original | 96.58 / 114.49 | 4.14 / 5.12 | 101.08 / 119.41 | 168244 |
| 30 | candidate | 98.59 / 133.01 | 3.84 / 6.12 | 102.58 / 139.12 | 168244 |
| 100 | original | 111.32 / 138.88 | 5.43 / 7.73 | 118.05 / 146.74 | 168244 |
| 100 | candidate | 126.48 / 196.17 | 4.06 / 5.85 | 131.95 / 200.66 | 168244 |
| 1000 | original | 113.08 / 120.96 | 3.87 / 4.66 | 121.49 / 127.98 | 168244 |
| 1000 | candidate | 112.72 / 116.27 | 3.95 / 4.89 | 120.61 / 123.12 | 168244 |
| 5000 | original | 129.72 / 138.56 | 4.03 / 4.77 | 147.79 / 159.40 | 168520 |
| 5000 | candidate | 130.06 / 134.49 | 3.99 / 4.34 | 148.14 / 153.85 | 168540 |
| 10000 | original | 142.30 / 150.12 | 3.80 / 6.43 | 174.63 / 186.98 | 171700 |
| 10000 | candidate | 143.12 / 174.63 | 4.12 / 8.53 | 182.95 / 207.80 | 171708 |

## Chart index

- [Candidate](charts/candidate.svg)
- [History Fpr](charts/history_fpr.svg)
- [History Recall](charts/history_recall.svg)
- [Latency Fit](charts/latency_fit.svg)
- [Latency Score](charts/latency_score.svg)
- [Latency Total](charts/latency_total.svg)
- [Metrics](charts/metrics.svg)
- [Original](charts/original.svg)
- [Phase12](charts/phase12.svg)
- [Pr](charts/pr.svg)
- [Profiles Fpr](charts/profiles_fpr.svg)
- [Profiles Recall](charts/profiles_recall.svg)
- [Roc](charts/roc.svg)
- [Scores](charts/scores.svg)
- [Sensitivity](charts/sensitivity.svg)
- [Threshold](charts/threshold.svg)
