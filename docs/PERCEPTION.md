# Perception

## Purpose and boundary

`pressora/agent/perception.py` validates a structured reading and builds a
typed `PatientContext`. It has no Flet dependency and performs no target
comparison, clinical assessment, or diagnosis. The measurement service obtains
the patient profile from the authenticated account; a UI-provided patient ID
is not used as authority.

Inputs use these units:

| Field | Unit |
| --- | --- |
| Systolic blood pressure | mmHg |
| Diastolic blood pressure | mmHg |
| Heart rate | bpm |

## Validation behavior

`MeasurementInput` holds the raw values. `validate_measurement_input` returns a
`ValidationResult` with either normalized `ValidatedMeasurement` values or
field-specific `ValidationIssue` entries.

The validator rejects:

- Missing and blank values.
- Text that cannot be parsed as a number.
- Booleans, even though Python treats `bool` as a subclass of `int`.
- NaN, positive infinity, and negative infinity.
- Zero and negative values.
- Fractional values, because the existing measurement schema and device-entry
  prototype store whole-number readings.
- Integers above SQLite's signed integer storage limit. This is a storage
  limitation, not a physiological threshold.

## Pressure consistency

After numeric normalization, require systolic > diastolic. Equality and
reversed order produce INCONSISTENT_PRESSURE. A missing or malformed operand
keeps its original field issue. The keypad checks the pair before advancing
from diastolic entry. Both raw entries stay editable. Back returns to systolic
and previously entered pulse is retained. No values are swapped or inferred.

The service repeats the check before any write. There is no override for an
unchanged inconsistent pair. Verify the entries or measure again, then enter
the corrected values. Unusual ordered pairs remain eligible under the existing
numeric and storage constraints. Passing validation establishes no medical
safety finding.

For example, 25/88 and 88/88 both stop at the diastolic step. A previously
stored inconsistent session contributes no point to a moving average or
regression, including the pulse series. Four eligible readings plus one
excluded reading still leave a five-observation window incomplete.

## Phase 06 entry verification

Four or more digits or a non-plain representation such as scientific
notation triggers explicit confirmation on the interactive entry screen.
Editing clears the prompt. The raw draft is retained and ordinary entry
validation still applies. Device-specific bounds are unavailable. This
transcription check imposes no medical limits. It does not exclude an
otherwise valid observation from training. Device accuracy, units and
measurement technique cannot be verified by numeric validation alone.

## Patient context

`Perception.perceive` retrieves static memory using the account-scoped
`PatientMemory` facade. The context contains patient ID, age, sex, patient-
provided condition and medication names, and three `TargetRange` values.
Unspecified target bounds remain `None`; no default is supplied.

Only baseline-eligible historical measurements are loaded when `include_history=True`. Without
that request the context contains an empty history tuple. This phase does not
derive patterns or use history to alter a target comparison.

```mermaid
flowchart TD
    RAW["MeasurementInput"] --> VALIDATE["Structural validation"]
    VALIDATE -->|invalid| ISSUES["ValidationResult with field issues"]
    VALIDATE -->|valid| MEMORY["Account-scoped static memory"]
    MEMORY --> TARGETS["PatientContext and physician target bounds"]
    MEMORY --> HISTORY{"History requested?"}
    HISTORY -->|no| CONTEXT["Typed PatientContext"]
    HISTORY -->|yes| DYNAMIC["Patient-scoped stored measurements"]
    DYNAMIC --> CONTEXT
    TARGETS --> CONTEXT
    CONTEXT --> EVAL["Measurement evaluation module"]
```

## Pseudocode

```text
function perceive(patient_id, measurement_input, include_history):
    validation = validate all three fields and compare normalized pressures
    if validation has issues:
        return validation without patient context

    static_memory = patient_memory.get_static_memory(patient_id)
    if static_memory is absent:
        reject as not owned by this account

    targets = convert stored target bounds to TargetRange values
    history = empty
    if include_history:
        history = patient_memory.get_dynamic_memory(patient_id).measurements

    context = PatientContext(
        patient identity facts,
        patient-provided conditions and medications,
        targets,
        requested history
    )
    return normalized measurements and context
```

The comparison module receives only a validated measurement and this typed
context. Perception contains no physiological limits and makes no health
decision.
