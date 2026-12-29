# Symbolic Rules

## Representation

Phase 04 uses explicit deterministic rules over validated integer readings and
patient-specific `TargetRange` values. Each metric receives one rule trace.
The engine does not infer new facts, chain rules, or use a clinical threshold.
Ordinary conditional comparisons are not forward chaining.

Target boundaries in a complete range are inclusive. A stored target range is
structurally valid only when each bound is a non-negative integer or `None` and
the minimum does not exceed the maximum.

## Stable rule identifiers

| Identifier | Condition | Result status | Explanation scope |
| --- | --- | --- | --- |
| `TARGET_BELOW_MINIMUM` | A minimum exists and `value < minimum`. | `BELOW_TARGET` | States that the value is below the specified minimum. |
| `TARGET_ABOVE_MAXIMUM` | A maximum exists and `value > maximum`. | `ABOVE_TARGET` | States that the value is above the specified maximum. |
| `TARGET_WITHIN_RANGE` | Both bounds exist and `minimum <= value <= maximum`. | `WITHIN_TARGET` | States that the value lies within the complete inclusive physician-defined range. |
| `TARGET_WITHIN_AVAILABLE_BOUND` | Exactly one bound exists and the value satisfies it. | `WITHIN_SPECIFIED_BOUND` | Identifies the available bound and explicitly says the complete range is unknown. |
| `TARGET_MISSING` | Neither bound exists. | `TARGET_NOT_SPECIFIED` | States that no comparison was made. |

`BELOW_TARGET` and `ABOVE_TARGET` can also result from a partial range when the
single available bound is not satisfied. For example, a reading below a
minimum-only target is still a direct comparison to that minimum; the missing
opposite bound remains unknown.

## Rule ordering

The evaluator checks rules in this order, independently for each metric:

1. Missing both bounds.
2. Below a specified minimum.
3. Above a specified maximum.
4. Within both specified bounds.
5. Satisfies the one available bound.

Given the target-range invariant, the below-minimum and above-maximum
conditions cannot both be true for one valid range. Exact minimum and maximum
values match `TARGET_WITHIN_RANGE` for complete ranges and
`TARGET_WITHIN_AVAILABLE_BOUND` for the corresponding partial range.

## Rule trace

Each `RuleTrace` records the metric, stable identifier, comparison expression,
and the deterministic explanation. Each `MetricEvaluation` also contains the
actual value, available bounds, status, explanation, and a boolean indicating
whether both target bounds were specified.

```mermaid
flowchart LR
    INPUT["Validated metric value"] --> RANGE["Patient TargetRange"]
    RANGE --> ORDER["Ordered deterministic conditions"]
    ORDER --> STATUS["One target-comparison status"]
    ORDER --> RULE["Stable rule identifier"]
    STATUS --> TRACE["MetricEvaluation + RuleTrace"]
    RULE --> TRACE
```

No rule identifier implies a diagnosis, emergency classification, normality,
or safety. These rules are subordinate to the future verified Medical Safety
and Health Knowledge Base layers, neither of which is implemented here.


## Phase 07 reasoning

The comparison engine supplies evidence to a separate forward-chaining engine. The study lists all 29 productions in pressora/agent/production_rules.py with conditions, priorities and templates. See the [Phase 07 study](PHASE_07_STUDY.md).
