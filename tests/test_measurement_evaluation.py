"""Validation and deterministic target-comparison rule tests."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from pressora.agent.data_models import (
    EvaluationStatus,
    MeasurementInput,
    MeasurementMetric,
    PatientContext,
    PatientTargetRanges,
    TargetRange,
    ValidatedMeasurement,
    ValidationIssueCode,
)
from pressora.agent.measurement_evaluation import (
    TARGET_ABOVE_MAXIMUM,
    TARGET_BELOW_MINIMUM,
    TARGET_MISSING,
    TARGET_WITHIN_AVAILABLE_BOUND,
    TARGET_WITHIN_RANGE,
    evaluate_measurement,
)
from pressora.agent.perception import (
    validate_measurement_input,
    validate_measurement_value,
)


def _context(
    targets: PatientTargetRanges,
    *,
    patient_id: int = 1,
) -> PatientContext:
    return PatientContext(
        patient_id=patient_id,
        age=40,
        sex="Female",
        conditions=(),
        medications=(),
        targets=targets,
    )


@pytest.mark.parametrize(
    ("value", "code"),
    [
        (None, ValidationIssueCode.MISSING),
        ("", ValidationIssueCode.MISSING),
        ("   ", ValidationIssueCode.MISSING),
        ("not a number", ValidationIssueCode.NON_NUMERIC),
        (True, ValidationIssueCode.BOOLEAN_NOT_ALLOWED),
        (float("nan"), ValidationIssueCode.NON_FINITE),
        (float("inf"), ValidationIssueCode.NON_FINITE),
        (float("-inf"), ValidationIssueCode.NON_FINITE),
        (Decimal("NaN"), ValidationIssueCode.NON_FINITE),
        ("1e100000", ValidationIssueCode.OUT_OF_STORAGE_RANGE),
        (0, ValidationIssueCode.NOT_POSITIVE),
        (-1, ValidationIssueCode.NOT_POSITIVE),
        (Decimal("0.5"), ValidationIssueCode.NOT_WHOLE_NUMBER),
    ],
)
def test_measurement_value_validation_rejects_malformed_values(value, code) -> None:
    _, issue = validate_measurement_value(value, MeasurementMetric.SYSTOLIC)

    assert issue is not None
    assert issue.code is code
    assert issue.metric is MeasurementMetric.SYSTOLIC


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (120, 120),
        (120.0, 120),
        (Decimal("120"), 120),
        (" 120 ", 120),
    ],
)
def test_measurement_value_validation_accepts_positive_whole_numbers(
    value, expected
) -> None:
    normalized, issue = validate_measurement_value(
        value, MeasurementMetric.HEART_RATE
    )

    assert issue is None
    assert normalized == expected


def test_combined_validation_reports_each_invalid_metric() -> None:
    result = validate_measurement_input(
        MeasurementInput(systolic="bad", diastolic=None, heart_rate=0)
    )

    assert not result.is_valid
    assert result.measurement is None
    assert [issue.code for issue in result.issues] == [
        ValidationIssueCode.NON_NUMERIC,
        ValidationIssueCode.MISSING,
        ValidationIssueCode.NOT_POSITIVE,
    ]


@pytest.mark.parametrize(
    ("target", "value", "status", "rule"),
    [
        (
            TargetRange(100, 120),
            99,
            EvaluationStatus.BELOW_TARGET,
            TARGET_BELOW_MINIMUM,
        ),
        (
            TargetRange(100, 120),
            110,
            EvaluationStatus.WITHIN_TARGET,
            TARGET_WITHIN_RANGE,
        ),
        (
            TargetRange(100, 120),
            121,
            EvaluationStatus.ABOVE_TARGET,
            TARGET_ABOVE_MAXIMUM,
        ),
        (
            TargetRange(100, 120),
            100,
            EvaluationStatus.WITHIN_TARGET,
            TARGET_WITHIN_RANGE,
        ),
        (
            TargetRange(100, 120),
            120,
            EvaluationStatus.WITHIN_TARGET,
            TARGET_WITHIN_RANGE,
        ),
        (
            TargetRange(minimum=100),
            99,
            EvaluationStatus.BELOW_TARGET,
            TARGET_BELOW_MINIMUM,
        ),
        (
            TargetRange(minimum=100),
            100,
            EvaluationStatus.WITHIN_SPECIFIED_BOUND,
            TARGET_WITHIN_AVAILABLE_BOUND,
        ),
        (
            TargetRange(maximum=120),
            121,
            EvaluationStatus.ABOVE_TARGET,
            TARGET_ABOVE_MAXIMUM,
        ),
        (
            TargetRange(maximum=120),
            120,
            EvaluationStatus.WITHIN_SPECIFIED_BOUND,
            TARGET_WITHIN_AVAILABLE_BOUND,
        ),
        (
            TargetRange(),
            110,
            EvaluationStatus.TARGET_NOT_SPECIFIED,
            TARGET_MISSING,
        ),
    ],
)
def test_evaluation_status_and_rule_identifiers(
    target, value, status, rule
) -> None:
    context = _context(
        PatientTargetRanges(
            systolic=target,
            diastolic=TargetRange(),
            heart_rate=TargetRange(),
        )
    )
    result = evaluate_measurement(
        ValidatedMeasurement(value, 80, 70),
        context,
        evaluated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )

    assert result.systolic.status is status
    assert result.systolic.rule_identifier == rule
    assert result.applied_rules[0].rule_identifier == rule


def test_partial_bound_satisfaction_explicitly_marks_unknown_complete_range() -> None:
    result = evaluate_measurement(
        ValidatedMeasurement(115, 80, 70),
        _context(
            PatientTargetRanges(
                systolic=TargetRange(minimum=100),
                diastolic=TargetRange(maximum=85),
                heart_rate=TargetRange(),
            )
        ),
    )

    assert result.systolic.status is EvaluationStatus.WITHIN_SPECIFIED_BOUND
    assert result.systolic.target_complete is False
    assert "complete target range is unknown" in result.systolic.explanation
    assert result.diastolic.status is EvaluationStatus.WITHIN_SPECIFIED_BOUND
    assert result.diastolic.target_complete is False
    assert result.target_completeness.systolic is False
    assert result.target_completeness.diastolic is False
    assert result.target_completeness.heart_rate is False


def test_each_metric_is_evaluated_independently_and_targets_are_patient_specific() -> None:
    measurement = ValidatedMeasurement(115, 95, 75)
    patient_one = evaluate_measurement(
        measurement,
        _context(
            PatientTargetRanges(
                systolic=TargetRange(110, 120),
                diastolic=TargetRange(70, 90),
                heart_rate=TargetRange(60, 80),
            ),
            patient_id=1,
        ),
    )
    patient_two = evaluate_measurement(
        measurement,
        _context(
            PatientTargetRanges(
                systolic=TargetRange(120, 130),
                diastolic=TargetRange(90, 100),
                heart_rate=TargetRange(70, 75),
            ),
            patient_id=2,
        ),
    )

    assert patient_one.systolic.status is EvaluationStatus.WITHIN_TARGET
    assert patient_one.diastolic.status is EvaluationStatus.ABOVE_TARGET
    assert patient_one.heart_rate.status is EvaluationStatus.WITHIN_TARGET
    assert patient_two.systolic.status is EvaluationStatus.BELOW_TARGET
    assert patient_two.diastolic.status is EvaluationStatus.WITHIN_TARGET
    assert patient_two.heart_rate.status is EvaluationStatus.WITHIN_TARGET
    assert patient_one.patient_id != patient_two.patient_id
    assert len(patient_one.applied_rules) == 3


def test_explanations_are_deterministic_and_target_comparison_only() -> None:
    context = _context(
        PatientTargetRanges(
            systolic=TargetRange(110, 130),
            diastolic=TargetRange(),
            heart_rate=TargetRange(maximum=90),
        )
    )
    measurement = ValidatedMeasurement(125, 80, 70)
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)

    first = evaluate_measurement(measurement, context, evaluated_at=timestamp)
    second = evaluate_measurement(measurement, context, evaluated_at=timestamp)

    assert first == second
    assert first.systolic.explanation == (
        "Systolic blood pressure 125 mmHg is within the physician-defined "
        "range of 110 to 130 mmHg, including both boundaries."
    )
    assert "safe" not in first.systolic.explanation.casefold()


@pytest.mark.parametrize(
    ("minimum", "maximum", "message"),
    [
        (100, 99, "must not exceed"),
        (True, 100, "non-negative integer"),
        (-1, None, "non-negative integer"),
    ],
)
def test_target_range_rejects_invalid_ranges(minimum, maximum, message) -> None:
    with pytest.raises(ValueError, match=message):
        TargetRange(minimum, maximum)


def test_naive_evaluation_timestamp_is_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        evaluate_measurement(
            ValidatedMeasurement(120, 80, 70),
            _context(PatientTargetRanges()),
            evaluated_at=datetime(2026, 1, 1),
        )
