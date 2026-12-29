# Measurement Evaluation

## Scope

`pressora/agent/measurement_evaluation.py` is a pure deterministic comparator.
It evaluates systolic pressure, diastolic pressure, and heart rate separately
against the corresponding bounds in `PatientContext.targets`. It does not use
medical cutoffs, classify clinical risk, diagnose, or recommend treatment.

All targets are optional. Patients can enter bounds supplied by their
physician or leave every field blank. Missing bounds remain missing and are never replaced
with defaults.

## Algorithm

For each metric, rule order is:

1. If neither bound exists, apply `TARGET_MISSING` and do not compare.
2. If a minimum exists and the reading is below it, apply
   `TARGET_BELOW_MINIMUM`.
3. If a maximum exists and the reading is above it, apply
   `TARGET_ABOVE_MAXIMUM`.
4. If both bounds exist and neither comparison matched, apply
   `TARGET_WITHIN_RANGE`. Both boundaries are inclusive.
5. Otherwise, the reading satisfies the only available bound; apply
   `TARGET_WITHIN_AVAILABLE_BOUND` and state that the complete range is unknown.

The result contains the three metric evaluations, patient ID, target
completeness indicators, ordered rule traces, UTC-aware evaluation timestamp,
rule version `1.0`, and (after persistence) the measurement record ID.

```mermaid
flowchart TD
    START["One validated metric and its TargetRange"] --> MISSING{"No bounds?"}
    MISSING -->|yes| R5["TARGET_MISSING<br/>TARGET_NOT_SPECIFIED"]
    MISSING -->|no| BELOW{"Minimum exists and value < minimum?"}
    BELOW -->|yes| R1["TARGET_BELOW_MINIMUM<br/>BELOW_TARGET"]
    BELOW -->|no| ABOVE{"Maximum exists and value > maximum?"}
    ABOVE -->|yes| R2["TARGET_ABOVE_MAXIMUM<br/>ABOVE_TARGET"]
    ABOVE -->|no| COMPLETE{"Both bounds exist?"}
    COMPLETE -->|yes| R3["TARGET_WITHIN_RANGE<br/>WITHIN_TARGET"]
    COMPLETE -->|no| R4["TARGET_WITHIN_AVAILABLE_BOUND<br/>WITHIN_SPECIFIED_BOUND"]
```

## Pseudocode

```text
function evaluate(value, target):
    if target.minimum is absent and target.maximum is absent:
        return TARGET_NOT_SPECIFIED, TARGET_MISSING

    if target.minimum exists and value < target.minimum:
        return BELOW_TARGET, TARGET_BELOW_MINIMUM

    if target.maximum exists and value > target.maximum:
        return ABOVE_TARGET, TARGET_ABOVE_MAXIMUM

    if target.minimum exists and target.maximum exists:
        return WITHIN_TARGET, TARGET_WITHIN_RANGE

    return WITHIN_SPECIFIED_BOUND, TARGET_WITHIN_AVAILABLE_BOUND

function evaluate_measurement(measurement, patient_context):
    independently evaluate systolic, diastolic, and heart rate
    attach actual value, available target, status, rule, and fixed explanation
    return versioned result with completeness flags and rule traces
```

The order matters only to make behavior explicit; persisted target ranges are
already checked for `minimum <= maximum`. A partial range can only test its
available bound. It does not establish that the complete target range is known.

## Example (synthetic)

Input: systolic `120 mmHg`, diastolic `80 mmHg`, heart rate `72 bpm`.

Targets: systolic `110–130 mmHg`, diastolic unspecified, heart rate maximum
`100 bpm`.

| Metric | Status | Rule | Comparison explanation |
| --- | --- | --- | --- |
| Systolic | `WITHIN_TARGET` | `TARGET_WITHIN_RANGE` | 120 is inside the inclusive physician-defined range 110–130 mmHg. |
| Diastolic | `TARGET_NOT_SPECIFIED` | `TARGET_MISSING` | No comparison is made because no target is specified. |
| Heart rate | `WITHIN_SPECIFIED_BOUND` | `TARGET_WITHIN_AVAILABLE_BOUND` | 72 satisfies the maximum of 100 bpm; the complete target range is unknown. |

These are target-comparison results only, not medical safety findings.

## Persistence and limitations

The measurement service runs perception, comparison, and both database writes
inside a single transaction. The evaluation row stores the target snapshot and
rule output separately from the editable current target profile. This
preserves historical explanations after target changes.

Clinical safety assessment is not implemented. The result must not be
interpreted as reassurance or a complete health assessment. A future Medical
Safety module and Health Knowledge Base must use verified authoritative
sources and take priority over these target comparisons.
