"""Independent numerical references and labeled holdouts, without application records."""
from dataclasses import replace
from datetime import timedelta
import json
from math import sqrt, isclose
from random import Random

from pressora.agent.anomaly_detection import detect
from pressora.agent.pattern_models import HistoricalAnalysisContext, ScheduleRevision, Settings
from pressora.agent.pattern_recognition import analyze
from pressora.synthetic_anomalies import CONTEXT, fixture
from pressora.synthetic_patterns import BASE, synthetic
from pressora.synthetic_reports import comparisons, TargetRange


def reference_checks():
    checks = []
    def compare(title, expected, actual):
        checks.append(dict(test=title, expected=expected, actual=actual,
                           passed=isclose(expected, actual, abs_tol=1e-9)))
    end = BASE + timedelta(days=7)
    ctx = HistoricalAnalysisContext(1, BASE, end, end, Settings(zone="UTC"))
    data = synthetic("increasing")
    result = analyze(ctx, data, [ScheduleRevision(BASE, ("08:00",))])
    compare("Last five arithmetic mean", (104+106+108+110+112)/5, result.averages[0].points[-1]["value"])
    compare("Systolic population deviation", sqrt(112/7), result.variability[0].statistics["standard_deviation"])
    compare("Exact daily slope", 2, result.trends[0].slope)
    compare("Exact fit", 1, result.trends[0].r_squared)
    compare("Closed matched times", 7, result.adherence.completed)
    compare("Adherence percent", 100, result.adherence.percentage)
    timed = analyze(ctx, synthetic("morning_evening"))
    compare("Morning minus evening", 115-105, timed.temporal[0].differences[0]["mean_delta"])
    compare("Paired days", 4, timed.temporal[0].differences[0]["paired_days"])
    changes = comparisons(data, lambda i: TargetRange(80, 98 if i<3 else 99))
    compare("Runs split by bounds", 2, len(analyze(ctx, changes).targets[0].runs))
    extended = replace(ctx, end=end+timedelta(days=1), generated_at=end+timedelta(days=1))
    x, y = [0,.5,2,7], [100,101,104,114]
    slope = (4*sum(i*j for i,j in zip(x,y))-sum(x)*sum(y))/(4*sum(i*i for i in x)-sum(x)**2)
    compare("Irregular elapsed days", slope, analyze(extended, synthetic("irregular")).trends[0].slope)
    compare("History filtering", 64, detect(CONTEXT, fixture(contaminated=True)).observation_count)
    return checks


def holdouts():
    rng = Random(1212)
    rows = []
    for group in ("same generator", "injected shift"):
        for i in range(20):
            query = [118+rng.randint(-6,6), 76+rng.randint(-4,4), 72+rng.randint(-5,5)]
            label = group == "injected shift"
            if label:
                query[i%3] += 18
            sample = fixture(query=tuple(query))
            result = detect(CONTEXT, sample)
            assert result.training_ids == list(range(1,65)) and result.candidate_id == 65
            assert result.decision == .5-result.score and result.prediction in (-1,1)
            assert (result.prediction == -1) == (result.decision < 0)
            if i == 0:
                assert detect(CONTEXT, sample) == result
            rows.append(dict(group=group, query=query, expected=label, flagged=result.prediction == -1,
                             score=result.score, decision=result.decision))
    def count(expected, flagged):
        return sum(r["expected"] == expected and r["flagged"] == flagged for r in rows)
    tn, fp, fn, tp = count(False,False), count(False,True), count(True,False), count(True,True)
    return dict(confusion_matrix=[[tn,fp],[fn,tp]], false_positives=fp, false_negatives=fn,
                precision=tp/(tp+fp) if tp+fp else None, recall=tp/(tp+fn),
                f1=2*tp/(2*tp+fp+fn), trials=rows)


if __name__ == "__main__":
    checks = reference_checks()
    print(json.dumps(dict(reference_checks=checks, holdouts=holdouts()),indent=2))
    raise SystemExit(0 if all(c["passed"] for c in checks) else 1)

