"""Deterministic comparison of measurements with patient-defined targets."""

from datetime import datetime, timezone
from typing import Mapping

from pressora.agent.data_models import (
    EvaluationStatus,
    MeasurementEvaluationResult,
    MeasurementMetric,
    MetricEvaluation,
    PatientContext,
    RuleTrace,
    TargetCompleteness,
    TargetRange,
    ValidatedMeasurement,
)


RULE_VERSION = "1.0"
TARGET_BELOW_MINIMUM = "TARGET_BELOW_MINIMUM"
TARGET_ABOVE_MAXIMUM = "TARGET_ABOVE_MAXIMUM"
TARGET_WITHIN_RANGE = "TARGET_WITHIN_RANGE"
TARGET_WITHIN_AVAILABLE_BOUND = "TARGET_WITHIN_AVAILABLE_BOUND"
TARGET_MISSING = "TARGET_MISSING"


def evaluate_measurement(
    measurement: ValidatedMeasurement,
    context: PatientContext,
    *,
    evaluated_at: datetime | None = None,
) -> MeasurementEvaluationResult:
    """Compare each metric independently without a clinical safety conclusion."""
    timestamp = datetime.now(timezone.utc) if evaluated_at is None else evaluated_at
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Evaluation timestamp must be timezone-aware.")

    evaluations = {
        metric: _evaluate_metric(
            metric,
            measurement.value_for(metric),
            context.targets.range_for(metric),
        )
        for metric in MeasurementMetric
    }
    return MeasurementEvaluationResult(
        patient_id=context.patient_id,
        systolic=evaluations[MeasurementMetric.SYSTOLIC],
        diastolic=evaluations[MeasurementMetric.DIASTOLIC],
        heart_rate=evaluations[MeasurementMetric.HEART_RATE],
        applied_rules=tuple(
            RuleTrace(
                metric=metric,
                rule_identifier=evaluations[metric].rule_identifier,
                comparison=_comparison_for(evaluations[metric]),
                explanation=evaluations[metric].explanation,
            )
            for metric in MeasurementMetric
        ),
        target_completeness=TargetCompleteness(
            systolic=context.targets.systolic.is_complete,
            diastolic=context.targets.diastolic.is_complete,
            heart_rate=context.targets.heart_rate.is_complete,
        ),
        evaluated_at=timestamp,
        rule_version=RULE_VERSION,
    )


def serialize_target_snapshot(
    result: MeasurementEvaluationResult,
) -> dict[str, object]:
    return {
        metric.value: {
            "minimum": result.evaluation_for(metric).target.minimum,
            "maximum": result.evaluation_for(metric).target.maximum,
        }
        for metric in MeasurementMetric
    }


def serialize_evaluation_result(
    result: MeasurementEvaluationResult,
) -> dict[str, object]:
    return {
        "metrics": {
            metric.value: {
                "value": result.evaluation_for(metric).value,
                "status": result.evaluation_for(metric).status.value,
                "rule_identifier": result.evaluation_for(metric).rule_identifier,
                "explanation": result.evaluation_for(metric).explanation,
                "target_complete": result.evaluation_for(metric).target_complete,
            }
            for metric in MeasurementMetric
        },
        "applied_rules": [
            {
                "metric": trace.metric.value,
                "rule_identifier": trace.rule_identifier,
                "comparison": trace.comparison,
                "explanation": trace.explanation,
            }
            for trace in result.applied_rules
        ],
    }


def deserialize_evaluation_result(
    *,
    patient_id: int,
    measurement_id: int,
    evaluated_at: datetime,
    rule_version: str,
    target_snapshot: Mapping[str, object],
    result_payload: Mapping[str, object],
) -> MeasurementEvaluationResult:
    metrics_payload = _require_mapping(result_payload.get("metrics"), "metrics")
    evaluations: dict[MeasurementMetric, MetricEvaluation] = {}
    for metric in MeasurementMetric:
        metric_payload = _require_mapping(
            metrics_payload.get(metric.value), metric.value
        )
        range_payload = _require_mapping(
            target_snapshot.get(metric.value), f"{metric.value} target"
        )
        target = TargetRange(
            minimum=_optional_integer(range_payload.get("minimum"), "minimum"),
            maximum=_optional_integer(range_payload.get("maximum"), "maximum"),
        )
        target_complete = _required_boolean(
            metric_payload.get("target_complete"), "target_complete"
        )
        if target_complete != target.is_complete:
            raise ValueError("Stored target completeness does not match its snapshot.")
        evaluations[metric] = MetricEvaluation(
            metric=metric,
            value=_required_integer(metric_payload.get("value"), "value"),
            target=target,
            status=EvaluationStatus(
                _required_string(metric_payload.get("status"), "status")
            ),
            rule_identifier=_required_string(
                metric_payload.get("rule_identifier"), "rule_identifier"
            ),
            explanation=_required_string(
                metric_payload.get("explanation"), "explanation"
            ),
            target_complete=target_complete,
        )

    trace_payload = result_payload.get("applied_rules")
    if not isinstance(trace_payload, list):
        raise ValueError("Stored applied_rules must be a list.")
    traces: list[RuleTrace] = []
    for item in trace_payload:
        trace = _require_mapping(item, "rule trace")
        traces.append(
            RuleTrace(
                metric=MeasurementMetric(
                    _required_string(trace.get("metric"), "metric")
                ),
                rule_identifier=_required_string(
                    trace.get("rule_identifier"), "rule_identifier"
                ),
                comparison=_required_string(trace.get("comparison"), "comparison"),
                explanation=_required_string(
                    trace.get("explanation"), "explanation"
                ),
            )
        )
    if tuple(trace.metric for trace in traces) != tuple(MeasurementMetric):
        raise ValueError("Stored rule traces must contain each metric once in order.")
    return MeasurementEvaluationResult(
        patient_id=patient_id,
        measurement_id=measurement_id,
        systolic=evaluations[MeasurementMetric.SYSTOLIC],
        diastolic=evaluations[MeasurementMetric.DIASTOLIC],
        heart_rate=evaluations[MeasurementMetric.HEART_RATE],
        applied_rules=tuple(traces),
        target_completeness=TargetCompleteness(
            systolic=evaluations[MeasurementMetric.SYSTOLIC].target.is_complete,
            diastolic=evaluations[MeasurementMetric.DIASTOLIC].target.is_complete,
            heart_rate=evaluations[MeasurementMetric.HEART_RATE].target.is_complete,
        ),
        evaluated_at=evaluated_at,
        rule_version=rule_version,
    )


def _evaluate_metric(
    metric: MeasurementMetric,
    value: int,
    target: TargetRange,
) -> MetricEvaluation:
    unit = metric.unit
    label = metric.label
    if not target.is_specified:
        return MetricEvaluation(
            metric=metric,
            value=value,
            target=target,
            status=EvaluationStatus.TARGET_NOT_SPECIFIED,
            rule_identifier=TARGET_MISSING,
            explanation=(
                f"No physician-defined target is specified for {label}; "
                "no comparison was made."
            ),
            target_complete=False,
        )
    if target.minimum is not None and value < target.minimum:
        return MetricEvaluation(
            metric=metric,
            value=value,
            target=target,
            status=EvaluationStatus.BELOW_TARGET,
            rule_identifier=TARGET_BELOW_MINIMUM,
            explanation=(
                f"{label} {value} {unit} is below the physician-defined minimum "
                f"of {target.minimum} {unit}."
            ),
            target_complete=target.is_complete,
        )
    if target.maximum is not None and value > target.maximum:
        return MetricEvaluation(
            metric=metric,
            value=value,
            target=target,
            status=EvaluationStatus.ABOVE_TARGET,
            rule_identifier=TARGET_ABOVE_MAXIMUM,
            explanation=(
                f"{label} {value} {unit} is above the physician-defined maximum "
                f"of {target.maximum} {unit}."
            ),
            target_complete=target.is_complete,
        )
    if target.is_complete:
        return MetricEvaluation(
            metric=metric,
            value=value,
            target=target,
            status=EvaluationStatus.WITHIN_TARGET,
            rule_identifier=TARGET_WITHIN_RANGE,
            explanation=(
                f"{label} {value} {unit} is within the physician-defined range "
                f"of {target.minimum} to {target.maximum} {unit}, including "
                "both boundaries."
            ),
            target_complete=True,
        )
    available_bound = (
        f"minimum of {target.minimum} {unit}"
        if target.minimum is not None
        else f"maximum of {target.maximum} {unit}"
    )
    return MetricEvaluation(
        metric=metric,
        value=value,
        target=target,
        status=EvaluationStatus.WITHIN_SPECIFIED_BOUND,
        rule_identifier=TARGET_WITHIN_AVAILABLE_BOUND,
        explanation=(
            f"{label} {value} {unit} satisfies the specified {available_bound}; "
            "the complete target range is unknown."
        ),
        target_complete=False,
    )


def _comparison_for(evaluation: MetricEvaluation) -> str:
    if evaluation.rule_identifier == TARGET_BELOW_MINIMUM:
        return "actual value < specified minimum"
    if evaluation.rule_identifier == TARGET_ABOVE_MAXIMUM:
        return "actual value > specified maximum"
    if evaluation.rule_identifier == TARGET_WITHIN_RANGE:
        return "minimum <= actual value <= maximum"
    if evaluation.rule_identifier == TARGET_WITHIN_AVAILABLE_BOUND:
        return "actual value satisfies the available bound; opposite bound unknown"
    return "no target bound available; no comparison performed"


def _require_mapping(value: object, name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"Stored {name} must be an object.")
    return value


def _required_integer(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Stored {name} must be an integer.")
    return value


def _optional_integer(value: object, name: str) -> int | None:
    return None if value is None else _required_integer(value, name)


def _required_boolean(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"Stored {name} must be a boolean.")
    return value


def _required_string(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Stored {name} must be text.")
    return value
