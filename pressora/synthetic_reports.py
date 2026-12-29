"""Deterministic report acceptance experiments using synthetic memory only."""
from dataclasses import replace
from datetime import timedelta
import json
from time import perf_counter

from pressora.agent.data_models import PatientContext, PatientTargetRanges, TargetRange, ValidatedMeasurement
from pressora.agent.health_reports import Consent, Kind, LIMIT, Request, build
from pressora.agent.health_knowledge_base import RELEASE
from pressora.agent.measurement_evaluation import evaluate_measurement
from pressora.agent.pattern_models import ScheduleRevision
from pressora.agent.patient_memory import (
    HealthConditionMemory, HealthTargetsMemory, MedicationMemory, MeasurementEvaluationMemory,
    PatientProfileMemory, StaticMemory,
)
from pressora.services.report_pdf import render
from pressora.synthetic_anomalies import fixture
from pressora.synthetic_patterns import BASE, synthetic

NOW = BASE + timedelta(days=10)
PROFILE = StaticMemory(PatientProfileMemory(1, 42, "Female", 1, BASE, BASE),
                       (HealthConditionMemory(1, "Example condition", None),),
                       (MedicationMemory(1, "Example medication", None),),
                       HealthTargetsMemory(100, 120, None, None, None, None), ())
ALL = Request(period="All history")
DOCTOR = replace(ALL, kind=Kind.DOCTOR)
SHARE = Consent("Synthetic Example", True, True, True, True)


def comparisons(memory, targets=lambda i: TargetRange(100, 120)):
    evaluations = []
    for i, row in enumerate(memory.measurements):
        if row.consistency_flag:
            continue
        context = PatientContext(1, 42, "Female", (), (), PatientTargetRanges(systolic=targets(i)))
        values = ValidatedMeasurement(row.systolic, row.diastolic, row.heart_rate)
        result = replace(evaluate_measurement(values, context, evaluated_at=row.measured_at),
                         measurement_id=row.measurement_id)
        evaluations.append(MeasurementEvaluationMemory(i+1, row.measurement_id, row.measured_at,
                                                       result.rule_version, result))
    return replace(memory, measurement_evaluations=tuple(evaluations))


def example(kind):
    data = comparisons(fixture(count=45, query=(157, 92, 105), contaminated=True))
    return build(PROFILE, data, [ScheduleRevision(BASE, ("03:00",))],
                 replace(ALL, kind=kind, consent=SHARE if kind == Kind.DOCTOR else Consent()),
                 BASE + timedelta(days=46))


def scenarios():
    results = []

    def check(title, expected, read, memory="increasing", request=ALL, now=NOW, revisions=(), ledger=None):
        records = synthetic(memory) if isinstance(memory, str) else memory
        start = perf_counter()
        try:
            snap = build(PROFILE, records, revisions, request, now, ledger)
            data = snap.read(1)
            actual = read(data, snap)
        except PermissionError:
            if title != "Cross-patient isolation":
                raise
            data, actual = {}, "rejected"
        results.append(dict(scenario=title, expected=expected, actual=actual, passed=expected == actual,
                            eligible=data.get("eligible"), recorded=data.get("recorded"),
                            statistics=[m["stats"] for m in data.get("metrics", [])],
                            findings=[f["id"] for f in data.get("findings", [])],
                            milliseconds=round((perf_counter()-start)*1000, 2)))

    check("Empty", 0, lambda d, s: d["eligible"], "missing")
    check("Single", 107, lambda d, s: d["metrics"][0]["latest"], "insufficient")
    check("Multiple", 106, lambda d, s: d["metrics"][0]["stats"]["mean"])
    for title, direction, dataset in (("Increasing", "INCREASING", "increasing"),
                                      ("Decreasing", "DECREASING", "decreasing"),
                                      ("Stable", "APPROXIMATELY_STABLE", "constant"),
                                      ("Weak", "WEAK_LINEAR_FIT", "high_variability")):
        check(title, direction, lambda d, s: d["metrics"][0]["direction"], dataset)
    check("Variability", 30, lambda d, s: d["metrics"][0]["stats"]["standard_deviation"], "high_variability")
    check("Morning and evening", 10, lambda d, s: d["metrics"][0]["temporal"][0]["mean_delta"], "morning_evening")
    check("Repeated deviations", 3, lambda d, s: d["metrics"][0]["runs"][0]["count"], "deviations")
    check("Missing targets", 7, lambda d, s: d["metrics"][1]["counts"]["TARGET_NOT_SPECIFIED"])
    check("Partial targets", 7, lambda d, s: d["metrics"][0]["partial"],
          comparisons(synthetic("increasing"), lambda i: TargetRange(None, 130)))
    check("Changed targets", 3, lambda d, s: d["metrics"][0]["counts"]["ABOVE_TARGET"],
          comparisons(synthetic("increasing"), lambda i: TargetRange(90, 99 if i < 3 else 120)))
    check("Inconsistent excluded", [2, 4], lambda d, s: [d["inconsistent"], d["eligible"]],
          fixture(count=3, contaminated=True))
    check("Insufficient baseline", None, lambda d, s: d["anomaly"]["score"])
    check("Personal statistical flag", -1, lambda d, s: d["anomaly"]["prediction"],
          fixture(query=(175, 103, 125)), now=BASE + timedelta(days=70))
    check("Compatible findings", True, lambda d, s: {"trend.systolic", "spread.systolic"} <=
          {f["id"] for f in d["findings"]})
    check("No opportunities", None, lambda d, s: d["schedule"]["percentage"])
    schedule = [ScheduleRevision(BASE, ("11:00",))]
    check("Completed opportunities", 7, lambda d, s: d["schedule"]["completed"], revisions=schedule)
    check("Dismissal is separate", [1, 0], lambda d, s: [d["reminders"]["dismissed"], d["schedule"]["missed"]],
          revisions=schedule, now=BASE + timedelta(days=7),
          ledger=dict(patient=1, reminders={"one": dict(transitions=[dict(after="dismissed", at=BASE.isoformat())])}))
    check("Date range", 3, lambda d, s: d["eligible"], request=Request(period="Custom dates",
          first=BASE.date(), last=BASE.date()+timedelta(days=2)))
    check("Future excluded", 1, lambda d, s: d["eligible"], now=BASE+timedelta(days=1))
    check("Cross-patient isolation", "rejected", lambda d, s: "accepted", synthetic("constant", 2))
    check("Identity consent", True, lambda d, s: SHARE.name in s.content, request=replace(DOCTOR, consent=SHARE))
    check("Identity excluded", [], lambda d, s: d["profile"], request=DOCTOR)
    check("Shared metrics", True, lambda d, s: d["metrics"] ==
          build(PROFILE, synthetic("increasing"), [], DOCTOR, NOW).read(1)["metrics"])
    check("Medical rules disabled", True, lambda d, s: not RELEASE.enabled and "disabled" in LIMIT)
    check("PDF generation", True, lambda d, s: render(s, 1).startswith(b"%PDF-"))
    check("Large history", 1001, lambda d, s: d["eligible"], fixture(count=1000), now=BASE+timedelta(days=1001))
    check("Reproducible snapshot", True, lambda d, s: build(PROFILE, synthetic("increasing"), [], ALL, NOW) == s)
    return results


if __name__ == "__main__":
    rows = scenarios()
    print(json.dumps(rows, indent=2))
    raise SystemExit(0 if all(r["passed"] for r in rows) else 1)

