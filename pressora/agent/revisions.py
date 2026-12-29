"""Project immutable measurement revisions into scoped current memory."""
from dataclasses import replace

from sqlalchemy import select

from pressora.agent.data_models import MeasurementMetric, PatientContext, PatientTargetRanges, ValidatedMeasurement
from pressora.agent.measurement_evaluation import evaluate_measurement
from pressora.database.models import ReadingRevision


def latest(db, patient, ids):
    if not ids:
        return {}
    query = select(ReadingRevision).where(ReadingRevision.patient_id == patient,
        ReadingRevision.measurement_id.in_(ids)).order_by(ReadingRevision.number)
    return {r.measurement_id:r for r in db.scalars(query)}


def project(row, revision):
    if revision is None:
        return row
    if revision.state == "non_event":
        return None
    from pressora.agent.patient_memory import ExcludedMeasurement
    cls = ExcludedMeasurement if revision.state == "excluded" else type(row)
    return cls(row.measurement_id, *revision.values_after, row.measured_at, row.created_at)


def comparison(original, revision, static):
    """Reevaluate only against the immutable bounds captured for the original event."""
    if not revision or not original:
        return original
    if revision.state != "active":
        return None
    source = original.result
    bounds = PatientTargetRanges(*(source.evaluation_for(m).target for m in MeasurementMetric))
    profile = static.profile
    if source.patient_id != profile.patient_id or revision.patient_id != source.patient_id:
        raise PermissionError("Comparison scope mismatch.")
    context = PatientContext(source.patient_id, profile.age, profile.sex, (), (), bounds)
    result = evaluate_measurement(ValidatedMeasurement(*revision.values_after), context,
                                  evaluated_at=revision.changed_at)
    return replace(original, evaluated_at=revision.changed_at, rule_version=result.rule_version,
                   result=replace(result, measurement_id=source.measurement_id))

