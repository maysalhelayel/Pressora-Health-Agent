# Production rule audit

Rule set 7.0.1. Every listed condition is required with the indicated status and value. Any missing or mismatched antecedent excludes firing. Existing identical conclusions suppress repeats. Conflicting values reject the inference. Larger priority wins, then lexical ID. All derived conclusions below have AVAILABLE status.

| ID | Antecedents and required evidence | Consequent | Priority | Action | Explanation template |
|---|---|---|---:|---|---|
| I01 | inconsistent=yes (AVAILABLE) | correction=yes | 990 | CORRECT_INPUT | Check both pressure entries or measure again. Systolic must exceed diastolic. |
| I02 | check_digits=yes (AVAILABLE) | verification=yes | 980 | VERIFY_MEASUREMENT | Verify the entered digits against the device display. |
| I03 | analysis=invalid (INVALID) | blocked=yes | 970 | REVIEW_INFORMATION | The analysis does not match this reading. Review the record. |
| I04 | analysis=old (OUTDATED) | stale=yes | 965 | REVIEW_INFORMATION | Earlier analysis cannot explain this reading. Review the record. |
| I05 | analysis=missing (UNAVAILABLE) | unavailable=yes | 960 | REVIEW_INFORMATION | Analysis is unavailable for this reading. |
| I06 | comparison=invalid (INVALID) | mismatch=yes | 975 | REVIEW_INFORMATION | The comparison could not be verified for this reading. |
| I07 | comparison=missing (UNAVAILABLE) | no_comparison=yes | 974 | REVIEW_INFORMATION | No saved comparison is available for this reading. |
| G01 | consistent=yes (AVAILABLE) AND comparison=yes (AVAILABLE) | comparable=yes | 900 | derive only | The saved comparison matches the recorded values and target snapshot. |
| G02 | comparable=yes (AVAILABLE) AND analysis=yes (AVAILABLE) | usable=yes | 890 | derive only | The analysis is bound to this reading and its eligible history. |
| T01 | comparable=yes (AVAILABLE) AND missing_target=yes (AVAILABLE) | target_gap=yes | 510 | EXPLAIN_TARGETS | At least one measurement has no configured target. |
| T02 | comparable=yes (AVAILABLE) AND all_within=yes (AVAILABLE) | within=yes | 500 | EXPLAIN_TARGETS | All three readings fall within their configured targets. |
| T03 | comparable=yes (AVAILABLE) AND outside=yes (AVAILABLE) | deviation=yes | 650 | EXPLAIN_TARGETS | At least one reading is outside a configured target. |
| T04 | comparable=yes (AVAILABLE) AND partial_target=yes (AVAILABLE) | partial=yes | 505 | EXPLAIN_TARGETS | At least one target has only one specified bound. |
| H01 | usable=yes (AVAILABLE) AND run=yes (AVAILABLE) | repeated=yes | 610 | PRESENT_HISTORY | The history includes consecutive deviations against unchanged bounds. |
| H02 | usable=yes (AVAILABLE) AND increasing=yes (AVAILABLE) | rise=yes | 600 | PRESENT_HISTORY | At least one measured series has an increasing historical trend. |
| H03 | usable=yes (AVAILABLE) AND decreasing=yes (AVAILABLE) | fall=yes | 600 | PRESENT_HISTORY | At least one measured series has a decreasing historical trend. |
| H04 | usable=yes (AVAILABLE) AND recurring=yes (AVAILABLE) | time_pattern=yes | 590 | PRESENT_HISTORY | Daily group averages differed consistently on paired dates. |
| H05 | usable=yes (AVAILABLE) AND adherence_available=yes (AVAILABLE) | schedule=yes | 450 | PRESENT_HISTORY | Recorded schedule coverage is available in Health patterns. |
| A01 | usable=yes (AVAILABLE) AND outlier=yes (AVAILABLE) | flag=yes | 700 | EXPLAIN_STATISTICAL_FLAG | This reading was statistically unusual relative to earlier readings. |
| A02 | usable=yes (AVAILABLE) AND unflagged=yes (AVAILABLE) | no_flag=yes | 400 | EXPLAIN_STATISTICAL_FLAG | The model did not flag this reading. This does not assess medical safety. |
| A03 | usable=yes (AVAILABLE) AND forest=limited (INSUFFICIENT_DATA) | limited=yes | 550 | EXPLAIN_INSUFFICIENT_DATA | There is insufficient historical evidence for an anomaly score. |
| A04 | usable=yes (AVAILABLE) AND forest=missing (UNAVAILABLE) | no_model=yes | 560 | EXPLAIN_INSUFFICIENT_DATA | No statistical result is available for this reading. |
| C01 | deviation=yes (AVAILABLE) AND repeated=yes (AVAILABLE) | review_run=yes | 730 | REVIEW_INFORMATION | Review the current target difference alongside the recorded deviation history. |
| C02 | within=yes (AVAILABLE) AND flag=yes (AVAILABLE) | within_flagged=yes | 760 | PRESENT_MULTIPLE | The readings meet the configured targets and differ statistically from prior readings. |
| C03 | deviation=yes (AVAILABLE) AND no_flag=yes (AVAILABLE) | outside_unflagged=yes | 755 | PRESENT_MULTIPLE | At least one reading is outside its target. The model issued no statistical flag. |
| C04 | deviation=yes (AVAILABLE) AND flag=yes (AVAILABLE) | outside_flagged=yes | 760 | PRESENT_MULTIPLE | The reading differs from a configured target and was statistically flagged. |
| C05 | review_run=yes (AVAILABLE) AND rise=yes (AVAILABLE) | combined_history=yes | 780 | PRESENT_MULTIPLE | Review the target differences and the increasing historical trend together. |
| C06 | time_pattern=yes (AVAILABLE) AND rise=yes (AVAILABLE) | combined_time=yes | 740 | PRESENT_MULTIPLE | A recurring time-of-day difference and an increasing trend were recorded. |
| S01 | recorded=yes (AVAILABLE) | acknowledged=yes | 100 | ACKNOWLEDGE_RECORDING | The measurement was recorded. |

## Reachability and conflicts

All 29 individual positive gates and each omitted antecedent are exercised independently in test_every_rule_with_required_evidence. These are gate tests. Ordinary successful saves cannot reach I01 because inconsistent input is rejected first. Historical review can reach I01. I03 through I07 and A04 are defensive paths. I04, I05 and A04 normally require a stale, missing or substituted analysis provider. G01 and G02 only derive premises. C05 requires earlier comparison, deviation, usability, history and rising-trend derivations. T01, T03 and T04 can legitimately coexist for different metrics. C02 and C04 require mutually incompatible comparisons. A01 and A02 require mutually exclusive facts. Combined rules retain their direct premises in the trace while suppressing duplicate explanations. No duplicate rule ID or conclusion key exists. No production rule, threshold or priority changed.

## Versioned question bank

| ID | Priority | Category | Wording |
|---|---:|---|---|
| invite | 0 | permission | Would you like a short check-in? |
| verify | 100 | verification | Would you like to check the numbers you entered? |
| device | 100 | verification | Do these numbers match your device display? |
| rest | 85 | circumstances | Were you resting before taking this reading? |
| movement | 90 | circumstances | Were you moving while taking this reading? |
| med_permission | 80 | permission | May I ask about your usual medication routine? |
| med_today | 80 | medication | Have you taken your usual scheduled medication today? |
| med_time | 80 | medication | Was it taken at your usual time? |
| pattern | 70 | history | Was this reading taken at your usual time? |
| routine | 60 | routine | Was it easy to follow your measurement schedule today? |
| experience | 50 | experience | Was it easy to take this reading? |
| steady | 70 | experience | Was it difficult to keep the device steady? |
| difficulty | 70 | experience | Was the device difficult to use? |
