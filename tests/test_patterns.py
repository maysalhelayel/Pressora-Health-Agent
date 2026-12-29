"""Numerical and temporal regression tests with fixed UTC instants."""

from dataclasses import replace
from datetime import timedelta

import pytest

from pressora.agent.pattern_models import HistoricalAnalysisContext, ScheduleRevision, Settings, Status
from pressora.agent.pattern_recognition import adherence, analyze
from pressora.agent.patient_memory import MeasurementMemory
from pressora.synthetic_patterns import BASE, example, synthetic


def context(**kwargs):
    end = BASE + timedelta(days=10)
    return HistoricalAnalysisContext(1, BASE, end, end, Settings(zone="UTC", **kwargs))


@pytest.mark.parametrize("window,first", [(3, 102), (5, 104), (7, 106)])
def test_observation_windows(window, first):
    result = example("increasing", Settings(window=window)).averages[0]
    assert [p["value"] for p in result.points] == list(range(first, first + 2 * (8 - window), 2))
    assert result.points[0]["timestamp"] == (BASE + timedelta(days=window - 1, hours=8)).isoformat()
    assert result.observation_count == 7


@pytest.mark.parametrize("name", ["missing", "insufficient"])
def test_no_invented_readings(name):
    result = example(name)
    assert not result.averages[0].points and not result.variability[0].statistics
    assert result.averages[0].status == Status.INSUFFICIENT_DATA
    assert result.trends[0].slope is None
    assert not result.temporal[0].differences


@pytest.mark.parametrize("name,slope,intercept", [
    ("increasing", 2, 100), ("decreasing", -2, 112), ("irregular", 2, 100), ("constant", 0, 110)
])
def test_elapsed_days(name, slope, intercept):
    fit = example(name).trends[0]
    assert fit.slope == pytest.approx(slope)
    assert fit.intercept == pytest.approx(intercept)
    assert fit.r_squared == (1 if slope else None)
    assert fit.direction == {2: "INCREASING", -2: "DECREASING", 0: "APPROXIMATELY_STABLE"}[slope]


def test_duplicate_instants_and_short_span():
    data = synthetic("increasing")
    for minutes in (0, 1):
        rows = tuple(replace(r, measured_at=BASE + timedelta(minutes=i * minutes))
                     for i, r in enumerate(data.measurements))
        result = analyze(context(), replace(data, measurements=rows))
        assert result.trends[0].status == Status.INSUFFICIENT_DATA
        assert result.trends[0].observation_count == 7
    mixed = replace(data, measurements=(rows[0], *data.measurements[1:], rows[0]))
    assert analyze(context(), mixed).trends[0].observation_count == 8


def test_partial_metric_and_order():
    data = synthetic("increasing")
    rows = (replace(data.measurements[-1], heart_rate=None), *data.measurements[:-1])
    result = analyze(context(), replace(data, measurements=rows))
    assert [r.observation_count for r in result.trends] == [7, 7, 6]
    assert result.history[-1]["heart_rate"] is None
    assert result.averages[0].points[-1]["value"] == 108


def test_statistics_and_weak_fit():
    result = example("high_variability")
    assert result.variability[0].statistics == dict(mean=110, median=110, minimum=80,
                                                    maximum=140, standard_deviation=30, range=60)
    assert result.trends[0].direction == "WEAK_LINEAR_FIT"
    assert example("low_variability").variability[0].statistics["standard_deviation"] == 1


def test_local_groups_and_recurrence():
    result = example("morning_evening").temporal[0]
    assert result.groups["morning"]["median"] == 115
    assert result.differences == [dict(left="morning", right="evening", mean_delta=10,
                                       paired_days=4, recurring="HIGHER")]
    assert not example("morning_evening", Settings(group_days=5)).temporal[0].differences
    shifted = example("morning_evening", Settings(zone="Asia/Amman")).temporal[0]
    assert shifted.groups["night"]["count"] == 4
    assert shifted.groups["evening"]["count"] == 0


def test_one_day_cannot_establish_recurrence():
    data = synthetic("morning_evening")
    rows = tuple(replace(r, measured_at=data.measurements[i % 2].measured_at)
                 for i, r in enumerate(data.measurements))
    assert not analyze(context(), replace(data, measurements=rows)).temporal[0].differences


def test_runs_unspecified_and_missing_evaluations():
    a, b, _ = example("deviations").targets
    assert [r["count"] for r in a.runs] == [3, 2]
    assert a.frequencies["ABOVE_TARGET"] == .5
    assert b.counts["WITHIN_TARGET"] == 0
    assert b.counts["TARGET_NOT_SPECIFIED"] == 6
    data = synthetic("deviations")
    missing = replace(data, measurement_evaluations=data.measurement_evaluations[1:])
    target = analyze(context(), missing).targets[0]
    assert target.observation_count == 5
    assert target.runs[0]["count"] == 2


def test_method_thresholds_and_determinism():
    a = example("constant")
    assert a.payload() == example("constant").payload()
    assert example("constant", Settings(target_min=8)).targets[0].frequencies == {}
    for params in (dict(window=0), dict(tolerance_minutes=-1), dict(group_days=1),
                   dict(min_r2=2), dict(groups=(("a", 3), ("b", 3)))):
        with pytest.raises(ValueError):
            Settings(**params)


def reading(hour, minute=0, number=1):
    return MeasurementMemory(number, 110, 75, 70, BASE + timedelta(hours=hour, minutes=minute), BASE)


def test_overlapping_windows_and_future():
    ctx = replace(context(), generated_at=BASE + timedelta(hours=10))
    revision = ScheduleRevision(BASE, ("08:00", "08:30", "09:45", "11:00"))
    a = adherence(ctx, [reading(8, 15)], [revision])
    assert (a.expected, a.completed, a.missed, a.percentage) == (2, 1, 1, 50)
    assert adherence(ctx, [reading(7, 30), reading(9, 0, 2)], [revision]).completed == 2
    assert adherence(replace(ctx, settings=Settings(zone="UTC", tolerance_minutes=5)),
                     [reading(8, 15)], [revision]).completed == 0


def test_unknown_schedule_and_revisions():
    ctx = replace(context(), end=BASE + timedelta(days=3))
    unknown = adherence(ctx, [], [])
    assert unknown.status == Status.NOT_APPLICABLE and unknown.percentage is None
    assert "No schedule history" in unknown.limitations[0]
    changes = [
        ScheduleRevision(BASE + timedelta(hours=9), ("08:00",)),
        ScheduleRevision(BASE + timedelta(days=2), ("11:00",)),
    ]
    a = adherence(ctx, [reading(8), reading(32), reading(59, number=2)], changes)
    assert a.expected == a.completed == 2
    assert a.percentage == 100
    assert a.limitations[0].startswith("No schedule history")


def test_memory_identity_is_mandatory():
    with pytest.raises(PermissionError):
        analyze(context(), synthetic("missing", patient_id=2))


def test_custom_groups_and_trend_gate():
    groups = (("early", 5), ("late", 15))
    cfg = Settings(zone="UTC", groups=groups, stable_fraction=1)
    assert example("increasing", cfg).trends[0].direction == "APPROXIMATELY_STABLE"
    assert example("morning_evening", cfg).temporal[0].groups["early"]["count"] == 4


def test_nonexistent_and_ambiguous_wall_times():
    from datetime import datetime, UTC

    for month, day, clock, count in [(3, 9, "02:30", 0), (11, 2, "01:30", 1)]:
        start = datetime(2025, month, day, tzinfo=UTC)
        end = start + timedelta(days=1)
        ctx = HistoricalAnalysisContext(1, start, end, end, Settings(zone="America/New_York"))
        result = adherence(ctx, [], [ScheduleRevision(start, (clock,))])
        assert result.expected == count
