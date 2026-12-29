# Explainability

## Deterministic explanation

There is no generated conversation or language model. Every result is composed
from fixed templates using:

- Measurement name, value, and unit.
- The patient's available minimum and/or maximum target.
- The comparison that matched.
- The stable symbolic rule identifier and evaluation status.
- Whether the complete target range is known.

For a missing target, the explanation says no comparison was made. For a
partial target, it names the available bound and explicitly states that the
complete range is unknown. Complete-range endpoints are inclusive.

## Stored provenance

The `measurement_evaluations` row stores:

- Patient and measurement identifiers.
- UTC-aware evaluation timestamp.
- Evaluation-rule version.
- JSON snapshot of the three target ranges (six possible bounds).
- JSON metric values, statuses, rule IDs, deterministic explanations, target
  completeness, and ordered rule traces.

The measurement and its evaluation are written in one transaction. If
evaluation persistence fails, the measurement insert rolls back. The snapshot
is immutable history; later profile target edits do not change it.

```mermaid
flowchart TD
    MEASURE["Validated actual values"] --> EVAL["Deterministic evaluator"]
    TARGET["Patient target bounds at evaluation time"] --> EVAL
    EVAL --> METRIC["Metric status + rule ID + explanation"]
    EVAL --> SNAPSHOT["Target snapshot"]
    METRIC --> STORE["Atomic evaluation record"]
    SNAPSHOT --> STORE
    STORE --> DISPLAY["Structured Flet result"]
    DISPLAY --> DISCLAIMER["Target comparison only; no clinical safety assessment"]
```

## Limits

An explanation makes the comparison traceable; it does not establish that a
target was entered correctly, that a device is accurate, or that a reading is
clinically safe. No diagnosis, triage, treatment guidance, or medical safety
assessment is implemented. The prototype is not suitable for real-world
clinical monitoring.


## Phase 07 reasoning

Rule order is reserved for academic reporting. Stored traces include initial sources, competing rules, conclusions, limitations, missing evidence, scope and versions. See the [Phase 07 study](PHASE_07_STUDY.md).
