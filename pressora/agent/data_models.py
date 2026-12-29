"""Typed, immutable data structures shared by measurement agent modules."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum


class MeasurementMetric(str, Enum):
    SYSTOLIC = "systolic"
    DIASTOLIC = "diastolic"
    HEART_RATE = "heart_rate"

    @property
    def label(self) -> str:
        return {
            MeasurementMetric.SYSTOLIC: "Systolic blood pressure",
            MeasurementMetric.DIASTOLIC: "Diastolic blood pressure",
            MeasurementMetric.HEART_RATE: "Heart rate",
        }[self]

    @property
    def unit(self) -> str:
        return "bpm" if self is MeasurementMetric.HEART_RATE else "mmHg"


class EvaluationStatus(str, Enum):
    BELOW_TARGET = "BELOW_TARGET"
    WITHIN_TARGET = "WITHIN_TARGET"
    ABOVE_TARGET = "ABOVE_TARGET"
    WITHIN_SPECIFIED_BOUND = "WITHIN_SPECIFIED_BOUND"
    TARGET_NOT_SPECIFIED = "TARGET_NOT_SPECIFIED"


MeasurementValue = int | float | Decimal | str | None


@dataclass(frozen=True)
class MeasurementInput:
    """Raw user/device input before structural validation."""

    systolic: MeasurementValue
    diastolic: MeasurementValue
    heart_rate: MeasurementValue


@dataclass(frozen=True)
class ValidatedMeasurement:
    """Positive whole-number measurements compatible with the current schema."""

    systolic: int
    diastolic: int
    heart_rate: int

    def value_for(self, metric: MeasurementMetric) -> int:
        return {
            MeasurementMetric.SYSTOLIC: self.systolic,
            MeasurementMetric.DIASTOLIC: self.diastolic,
            MeasurementMetric.HEART_RATE: self.heart_rate,
        }[metric]


def needs_entry_check(value: int) -> bool:
    """A four-or-more-digit entry prompts a transcription check, never rejection."""
    return value >= 1000


def inconsistent_pressure(systolic: int | None, diastolic: int | None) -> bool:
    """Compare only available bounds. Missing fields have separate validation."""
    return systolic is not None and diastolic is not None and systolic <= diastolic


class ValidationIssueCode(str, Enum):
    INCONSISTENT_PRESSURE = "INCONSISTENT_PRESSURE"
    MISSING = "MISSING"
    BOOLEAN_NOT_ALLOWED = "BOOLEAN_NOT_ALLOWED"
    NON_NUMERIC = "NON_NUMERIC"
    NON_FINITE = "NON_FINITE"
    NOT_POSITIVE = "NOT_POSITIVE"
    NOT_WHOLE_NUMBER = "NOT_WHOLE_NUMBER"
    OUT_OF_STORAGE_RANGE = "OUT_OF_STORAGE_RANGE"


@dataclass(frozen=True)
class ValidationIssue:
    metric: MeasurementMetric
    code: ValidationIssueCode
    message: str


@dataclass(frozen=True)
class ValidationResult:
    measurement: ValidatedMeasurement | None
    issues: tuple[ValidationIssue, ...] = ()

    @property
    def is_valid(self) -> bool:
        return self.measurement is not None and not self.issues

    @property
    def message(self) -> str:
        return " ".join(issue.message for issue in self.issues)


@dataclass(frozen=True)
class TargetRange:
    minimum: int | None = None
    maximum: int | None = None

    def __post_init__(self) -> None:
        for name, value in (("minimum", self.minimum), ("maximum", self.maximum)):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < 0
            ):
                raise ValueError(
                    f"Target {name} must be a non-negative integer or None."
                )
        if (
            self.minimum is not None
            and self.maximum is not None
            and self.minimum > self.maximum
        ):
            raise ValueError("Target minimum must not exceed its maximum.")

    @property
    def is_specified(self) -> bool:
        return self.minimum is not None or self.maximum is not None

    @property
    def is_complete(self) -> bool:
        return self.minimum is not None and self.maximum is not None


@dataclass(frozen=True)
class PatientTargetRanges:
    systolic: TargetRange = field(default_factory=TargetRange)
    diastolic: TargetRange = field(default_factory=TargetRange)
    heart_rate: TargetRange = field(default_factory=TargetRange)

    def range_for(self, metric: MeasurementMetric) -> TargetRange:
        return {
            MeasurementMetric.SYSTOLIC: self.systolic,
            MeasurementMetric.DIASTOLIC: self.diastolic,
            MeasurementMetric.HEART_RATE: self.heart_rate,
        }[metric]


@dataclass(frozen=True)
class HistoricalMeasurement:
    systolic: int
    diastolic: int
    heart_rate: int
    measured_at: datetime


@dataclass(frozen=True)
class PatientContext:
    patient_id: int
    age: int
    sex: str
    conditions: tuple[str, ...]
    medications: tuple[str, ...]
    targets: PatientTargetRanges
    historical_measurements: tuple[HistoricalMeasurement, ...] = ()


@dataclass(frozen=True)
class MetricEvaluation:
    metric: MeasurementMetric
    value: int
    target: TargetRange
    status: EvaluationStatus
    rule_identifier: str
    explanation: str
    target_complete: bool


@dataclass(frozen=True)
class RuleTrace:
    metric: MeasurementMetric
    rule_identifier: str
    comparison: str
    explanation: str


@dataclass(frozen=True)
class TargetCompleteness:
    systolic: bool
    diastolic: bool
    heart_rate: bool

    def is_complete_for(self, metric: MeasurementMetric) -> bool:
        return {
            MeasurementMetric.SYSTOLIC: self.systolic,
            MeasurementMetric.DIASTOLIC: self.diastolic,
            MeasurementMetric.HEART_RATE: self.heart_rate,
        }[metric]


@dataclass(frozen=True)
class MeasurementEvaluationResult:
    patient_id: int
    systolic: MetricEvaluation
    diastolic: MetricEvaluation
    heart_rate: MetricEvaluation
    applied_rules: tuple[RuleTrace, ...]
    target_completeness: TargetCompleteness
    evaluated_at: datetime
    rule_version: str
    measurement_id: int | None = None

    def __post_init__(self) -> None:
        if self.evaluated_at.tzinfo is None or self.evaluated_at.utcoffset() is None:
            raise ValueError("Evaluation timestamp must be timezone-aware.")
        if not self.rule_version.strip():
            raise ValueError("Evaluation rule version must not be empty.")

    def evaluation_for(self, metric: MeasurementMetric) -> MetricEvaluation:
        return {
            MeasurementMetric.SYSTOLIC: self.systolic,
            MeasurementMetric.DIASTOLIC: self.diastolic,
            MeasurementMetric.HEART_RATE: self.heart_rate,
        }[metric]


SQLITE_INTEGER_MAX = 9_223_372_036_854_775_807
