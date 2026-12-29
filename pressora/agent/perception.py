"""Validation and patient-context assembly for structured measurements."""

from dataclasses import dataclass
from datetime import datetime
from pressora.database.base import utc_now
from decimal import Decimal, InvalidOperation
from numbers import Real

from pressora.agent.data_models import (
    HistoricalMeasurement,
    inconsistent_pressure,
    MeasurementInput,
    MeasurementMetric,
    PatientContext,
    PatientTargetRanges,
    SQLITE_INTEGER_MAX,
    TargetRange,
    ValidatedMeasurement,
    ValidationIssue,
    ValidationIssueCode,
    ValidationResult,
)
from pressora.agent.patient_memory import PatientMemory


@dataclass(frozen=True)
class PerceptionResult:
    """Validated input and patient context ready for measurement evaluation."""

    validation: ValidationResult
    measurement: ValidatedMeasurement | None
    patient_context: PatientContext | None


class Perception:
    """Perceive structured readings using account-scoped patient memory."""

    def __init__(self, patient_memory: PatientMemory) -> None:
        self._patient_memory = patient_memory

    def perceive(
        self,
        patient_id: int,
        measurement_input: MeasurementInput,
        *,
        include_history: bool = False,
        before: datetime | None = None,
    ) -> PerceptionResult:
        validation = validate_measurement_input(measurement_input)
        if not validation.is_valid:
            return PerceptionResult(validation, None, None)
        if validation.measurement is None:
            raise RuntimeError("Valid measurement input has no normalized value.")

        static_memory = self._patient_memory.get_static_memory(patient_id)
        if static_memory is None:
            raise LookupError("Patient profile not found for this account.")

        target_memory = static_memory.health_targets
        targets = PatientTargetRanges(
            systolic=TargetRange(
                None if target_memory is None else target_memory.systolic_min,
                None if target_memory is None else target_memory.systolic_max,
            ),
            diastolic=TargetRange(
                None if target_memory is None else target_memory.diastolic_min,
                None if target_memory is None else target_memory.diastolic_max,
            ),
            heart_rate=TargetRange(
                None if target_memory is None else target_memory.heart_rate_min,
                None if target_memory is None else target_memory.heart_rate_max,
            ),
        )
        historical_measurements: tuple[HistoricalMeasurement, ...] = ()
        if include_history:
            dynamic_memory = self._patient_memory.get_dynamic_memory(
                patient_id, end=min(before, utc_now()) if before else utc_now(),
                include_patterns=False, include_reasoning=False
            )
            if dynamic_memory is None:
                raise LookupError("Patient history not found for this account.")
            historical_measurements = tuple(
                HistoricalMeasurement(
                    systolic=item.systolic,
                    diastolic=item.diastolic,
                    heart_rate=item.heart_rate,
                    measured_at=item.measured_at,
                )
                for item in dynamic_memory.baseline_measurements
            )
        context = PatientContext(
            patient_id=static_memory.profile.patient_id,
            age=static_memory.profile.age,
            sex=static_memory.profile.sex,
            conditions=tuple(item.condition_name for item in static_memory.conditions),
            medications=tuple(
                item.medication_name for item in static_memory.medications
            ),
            targets=targets,
            historical_measurements=historical_measurements,
        )
        return PerceptionResult(validation, validation.measurement, context)


def validate_measurement_input(
    measurement: MeasurementInput,
) -> ValidationResult:
    issues: list[ValidationIssue] = []
    values: dict[MeasurementMetric, int] = {}
    raw_values = {
        MeasurementMetric.SYSTOLIC: measurement.systolic,
        MeasurementMetric.DIASTOLIC: measurement.diastolic,
        MeasurementMetric.HEART_RATE: measurement.heart_rate,
    }
    for metric, raw_value in raw_values.items():
        normalized, issue = validate_measurement_value(raw_value, metric)
        if issue is not None:
            issues.append(issue)
        elif normalized is not None:
            values[metric] = normalized
    pressure_issue = validate_pressure_pair(
        values.get(MeasurementMetric.SYSTOLIC), values.get(MeasurementMetric.DIASTOLIC)
    )
    if pressure_issue:
        issues.append(pressure_issue)
    if issues:
        return ValidationResult(measurement=None, issues=tuple(issues))
    return ValidationResult(
        measurement=ValidatedMeasurement(
            systolic=values[MeasurementMetric.SYSTOLIC],
            diastolic=values[MeasurementMetric.DIASTOLIC],
            heart_rate=values[MeasurementMetric.HEART_RATE],
        )
    )


def validate_pressure_pair(systolic: int | None, diastolic: int | None) -> ValidationIssue | None:
    if not inconsistent_pressure(systolic, diastolic):
        return None
    return ValidationIssue(
        metric=MeasurementMetric.DIASTOLIC,
        code=ValidationIssueCode.INCONSISTENT_PRESSURE,
        message=(
            f"Inconsistent reading: {systolic}/{diastolic} mmHg. Systolic must be higher "
            "than diastolic. Check both entries or measure again. Edit diastolic here "
            "or use Back to edit systolic."
        ),
    )


def validate_measurement_value(
    raw_value: object,
    metric: MeasurementMetric,
) -> tuple[int | None, ValidationIssue | None]:
    if raw_value is None or (isinstance(raw_value, str) and not raw_value.strip()):
        return None, _issue(metric, ValidationIssueCode.MISSING, "is required.")
    if isinstance(raw_value, bool):
        return None, _issue(
            metric,
            ValidationIssueCode.BOOLEAN_NOT_ALLOWED,
            "must be numeric, not a boolean.",
        )
    if isinstance(raw_value, str):
        numeric_text = raw_value.strip()
    elif isinstance(raw_value, (Real, Decimal)):
        numeric_text = str(raw_value)
    else:
        return None, _issue(metric, ValidationIssueCode.NON_NUMERIC, "must be numeric.")
    try:
        numeric_value = Decimal(numeric_text)
    except InvalidOperation:
        return None, _issue(metric, ValidationIssueCode.NON_NUMERIC, "must be numeric.")
    if not numeric_value.is_finite():
        return None, _issue(
            metric, ValidationIssueCode.NON_FINITE, "must be a finite number."
        )
    if numeric_value <= 0:
        return None, _issue(
            metric, ValidationIssueCode.NOT_POSITIVE, "must be greater than zero."
        )
    if numeric_value != numeric_value.to_integral_value():
        return None, _issue(
            metric,
            ValidationIssueCode.NOT_WHOLE_NUMBER,
            "must be a whole number for the current measurement database.",
        )
    if numeric_value > SQLITE_INTEGER_MAX:
        return None, _issue(
            metric,
            ValidationIssueCode.OUT_OF_STORAGE_RANGE,
            "exceeds the supported SQLite integer storage range.",
        )
    integer_value = int(numeric_value)
    return integer_value, None


def _issue(
    metric: MeasurementMetric,
    code: ValidationIssueCode,
    detail: str,
) -> ValidationIssue:
    return ValidationIssue(
        metric=metric,
        code=code,
        message=f"{metric.label} {detail}",
    )
