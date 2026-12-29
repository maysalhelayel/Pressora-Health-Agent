"""Descriptive observations over a single account's historical memory."""

from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime, time, timedelta
from itertools import combinations, groupby
from statistics import mean, median, pstdev
from zoneinfo import ZoneInfo

from pressora.agent.anomaly_detection import detect
from pressora.agent.data_models import EvaluationStatus, MeasurementMetric, needs_entry_check
from pressora.agent.pattern_models import (
    VERSION, AdherenceResult, HistoricalAnalysisContext, MovingAverageResult,
    PatternRecognitionResult, ScheduleRevision, Status, TargetFrequencyResult,
    TemporalPatternResult, TrendAnalysisResult, VariabilityResult,
)


def metadata(ctx, method, metric, count, available, explanation, limits=(), *, absent=False):
    status = Status.AVAILABLE if available else Status.INSUFFICIENT_DATA
    if absent:
        status = Status.NOT_APPLICABLE
    settings = asdict(ctx.settings)
    settings["groups"] = [list(pair) for pair in ctx.settings.groups]
    if metric:
        settings["unit"] = metric.unit
    return dict(
        patient_id=ctx.patient_id, analysis_type=method,
        metric=metric.value if metric else "session",
        start=ctx.start.isoformat(), end=ctx.end.isoformat(),
        observation_count=count, parameters=settings, status=status,
        explanation=explanation, limitations=list(limits),
        algorithm_version=VERSION, generated_at=ctx.generated_at.isoformat(),
    )


def moving_average(ctx, metric, series):
    window = ctx.settings.window
    total = 0
    points = []
    for i, (stamp, value) in enumerate(series):
        total += value
        if i >= window:
            total -= series[i - window][1]
        if i + 1 >= window:
            points.append(dict(timestamp=stamp.isoformat(), value=total / window))
    return MovingAverageResult(
        **metadata(ctx, "SMA", metric, len(series), bool(points),
                   f"{len(points)} complete windows of {window} readings from {len(series)}.",
                   ["Windows count observations, regardless of elapsed time."]),
        window=window, points=points,
    )


def trend(ctx, metric, series):
    cfg = ctx.settings
    days = [(stamp - series[0][0]).total_seconds() / 86400 for stamp, _ in series]
    duration = days[-1] if days else 0
    enough = len(days) >= cfg.trend_min and duration > 0 and duration * 24 >= cfg.span_hours
    slope = intercept = score = direction = None
    limits = ["Descriptive fit only. Each observation has equal weight."]
    if len(set(days)) < len(days):
        limits.append("Duplicate timestamps retained.")
    if enough:
        from sklearn.linear_model import LinearRegression

        x = [[day] for day in days]
        y = [value for _, value in series]
        centered = [value - y[0] for value in y]
        model = LinearRegression().fit(x, centered)
        slope, intercept = float(model.coef_[0]), float(model.intercept_) + y[0]
        spread = max(y) - min(y)
        if spread:
            score = float(model.score(x, centered))
        if abs(slope) * duration <= cfg.stable_fraction * spread:
            direction = "APPROXIMATELY_STABLE"
        elif score < cfg.min_r2:
            direction = "WEAK_LINEAR_FIT"
        else:
            direction = "INCREASING" if slope > 0 else "DECREASING"
        explanation = f"{direction}: {slope:.4g} {metric.unit}/day over {duration:.3g} days."
    else:
        explanation = (f"Need {cfg.trend_min} readings, two distinct times and at least "
                       f"{cfg.span_hours:g} hours of coverage.")
    return TrendAnalysisResult(
        **metadata(ctx, "linear_trend", metric, len(days), enough, explanation, limits),
        duration_days=duration, slope=slope, intercept=intercept,
        r_squared=score, direction=direction,
    )


def describe(values):
    return dict(mean=mean(values), median=median(values), minimum=min(values),
                maximum=max(values), standard_deviation=pstdev(values),
                range=max(values) - min(values))


def variability(ctx, metric, series):
    values = [v for _, v in series]
    enough = len(values) >= ctx.settings.stats_min
    return VariabilityResult(
        **metadata(ctx, "variability", metric, len(values), enough,
                   f"Population summary of {len(values)} readings." if enough
                   else f"Need {ctx.settings.stats_min} readings for variability.",
                   ["Only the observed period is described."]),
        statistics=describe(values) if enough else {},
    )


def temporal(ctx, metric, series):
    cfg = ctx.settings
    zone = ZoneInfo(cfg.zone)
    grouped = {name: [] for name, _ in cfg.groups}
    for stamp, value in series:
        local = stamp.astimezone(zone)
        name = next((label for label, hour in reversed(cfg.groups) if local.hour >= hour),
                    cfg.groups[-1][0])
        grouped[name].append((local.date(), value))
    groups, differences = {}, []
    for name, rows in grouped.items():
        dates = {day for day, _ in rows}
        groups[name] = dict(count=len(rows), days=len(dates))
        if rows:
            groups[name].update(describe([v for _, v in rows]))
    for left, right in combinations(grouped, 2):
        a, b = groups[left], groups[right]
        if min(a["days"], b["days"]) >= cfg.group_days:
            daily = []
            for name in (left, right):
                buckets = {}
                for day, value in grouped[name]:
                    buckets.setdefault(day, []).append(value)
                daily.append({d: mean(v) for d, v in buckets.items()})
            paired = daily[0].keys() & daily[1].keys()
            higher = sum(daily[0][d] > daily[1][d] for d in paired)
            lower = sum(daily[0][d] < daily[1][d] for d in paired)
            recurring = None
            if len(paired) >= cfg.group_days:
                if higher == len(paired):
                    recurring = "HIGHER"
                elif lower == len(paired):
                    recurring = "LOWER"
            differences.append(dict(left=left, right=right, mean_delta=a["mean"] - b["mean"],
                                    paired_days=len(paired), recurring=recurring))
    return TemporalPatternResult(
        **metadata(ctx, "local_time", metric, len(series), bool(differences),
                   f"{len(differences)} group comparisons in {cfg.zone}. "
                   f"Each group needs {cfg.group_days} distinct dates.",
                   ["Group means are unpaired. Recurrence requires matching dates. No causes inferred."]),
        groups=groups, differences=differences,
    )


def target_frequency(ctx, metric, rows):
    # A flagged session interrupts a run without entering its denominator.
    snapshots = [None if r.get("consistency_flag") else r["evaluations"].get(metric.value)
                 for r in rows]
    eligible_count = sum(not r.get("consistency_flag") for r in rows)
    counts = Counter(s["status"] for s in snapshots if s)
    n = sum(counts.values())
    partial = sum((s["minimum"] is None) != (s["maximum"] is None) for s in snapshots if s)
    runs = []
    # A changed range, missing evaluation or different status breaks a run.
    for key, group in groupby(enumerate(snapshots), key=lambda pair: pair[1]):
        if key and key["status"] in ("ABOVE_TARGET", "BELOW_TARGET"):
            indices = [i for i, _ in group]
            if len(indices) >= 2:
                runs.append(dict(**key, count=len(indices), start=rows[indices[0]]["at"],
                                 end=rows[indices[-1]]["at"]))
    enough = n >= ctx.settings.target_min
    totals = {status.value: counts[status.value] for status in EvaluationStatus}
    return TargetFrequencyResult(
        **metadata(ctx, "target_frequency", metric, n, enough,
                   f"{n} saved comparisons, {partial} with one bound. "
                   f"{eligible_count - n} eligible readings lack an evaluation.",
                   ["One-bound counts overlap statuses. Runs use identical historical bounds."]),
        counts=totals, frequencies={k: v / n for k, v in totals.items()} if enough else {},
        partial_count=partial, partial_frequency=partial / n if enough else None,
        runs=runs if enough else [],
    )


def adherence(ctx: HistoricalAnalysisContext, readings, revisions: list[ScheduleRevision]):
    cfg = ctx.settings
    zone = ZoneInfo(cfg.zone)
    tolerance = timedelta(minutes=cfg.tolerance_minutes)
    cutoff = min(ctx.generated_at, ctx.end)
    versions = sorted((v for v in revisions if v.effective_at < cutoff),
                      key=lambda v: v.effective_at)
    limits = []
    if not versions or versions[0].effective_at > ctx.start:
        limits.append("No schedule history before " + (
            versions[0].effective_at.isoformat() if versions else "the cutoff"
        ) + ". Unrecorded periods excluded.")
    slots = []
    active = False
    for i, revision in enumerate(versions):
        start = max(ctx.start, revision.effective_at)
        end = versions[i + 1].effective_at if i + 1 < len(versions) else cutoff
        if end <= start or not revision.times:
            continue
        active = True
        day = start.astimezone(zone).date()
        while day <= end.astimezone(zone).date():
            for clock in sorted(set(revision.times)):
                local = datetime.combine(day, time.fromisoformat(clock), zone)
                due = local.astimezone(UTC)
                if due.astimezone(zone) != local:
                    continue
                if start <= due < end and due + tolerance < cutoff:
                    slots.append((due, start))
            day += timedelta(days=1)
    # Match earliest eligible unused reading to earliest closing window.
    observations = iter(sorted((r.measured_at, r.measurement_id) for r in readings
                               if ctx.start <= r.measured_at < cutoff))
    current = next(observations, None)
    matched, opportunities = 0, []
    for due, start in slots:
        while current and current[0] < max(start, due - tolerance):
            current = next(observations, None)
        match = None
        if current and current[0] <= due + tolerance:
            match = current[1]
            current = next(observations, None)
            matched += 1
        opportunities.append(dict(due=due.isoformat(), measurement_id=match))
    n = len(slots)
    enough = n >= cfg.opportunity_min
    return AdherenceResult(
        **metadata(ctx, "adherence", None, len(readings), enough,
                   f"{matched} of {n} closed opportunities matched within "
                   f"{cfg.tolerance_minutes} minutes." if active else
                   "No documented active schedule in this period.",
                   limits + ["Future and still-open windows excluded."], absent=not active),
        expected=n, completed=matched, missed=n - matched,
        percentage=100 * matched / n if enough else None, opportunities=opportunities,
    )


def analyze(ctx: HistoricalAnalysisContext, memory, revisions=()):
    if memory.patient_id != ctx.patient_id:
        raise PermissionError('Patient memory ownership mismatch.')
    readings = sorted(
        (r for r in memory.measurements if ctx.start <= r.measured_at < ctx.end
         and r.measured_at <= ctx.generated_at),
        key=lambda r: (r.measured_at, r.measurement_id),
    )
    evaluations = {e.measurement_id: e.result for e in memory.measurement_evaluations}
    rows = []
    for r in readings:
        evaluation = evaluations.get(r.measurement_id)
        snapshots = {}
        if evaluation:
            if evaluation.patient_id != ctx.patient_id:
                raise PermissionError("Evaluation ownership mismatch.")
            for metric in MeasurementMetric:
                item = evaluation.evaluation_for(metric)
                snapshots[metric.value] = dict(status=item.status.value,
                                              minimum=item.target.minimum,
                                              maximum=item.target.maximum)
        rows.append(dict(id=r.measurement_id, at=r.measured_at.astimezone(UTC).isoformat(),
                         consistency_flag=r.consistency_flag, evaluations=snapshots,
                         verify_fields=[m.value for m in MeasurementMetric
                                        if getattr(r, m.value) is not None
                                        and needs_entry_check(getattr(r, m.value))],
                         rule_version=evaluation.rule_version if evaluation else None,
                         **{m.value: getattr(r, m.value) for m in MeasurementMetric}))
    baseline = [r for r in readings if r.consistency_flag is None]
    eligible = [row for row in rows if not row["consistency_flag"]]
    excluded = [row for row in rows if row["consistency_flag"]]
    series = {
        m: [(r.measured_at.astimezone(UTC), getattr(r, m.value)) for r in baseline
            if getattr(r, m.value) is not None] for m in MeasurementMetric
    }
    revisions = [v for v in revisions if v.effective_at < min(ctx.end, ctx.generated_at)]
    schedule = adherence(ctx, readings, revisions)
    anomaly = detect(ctx, memory)
    results = {
        field: [method(ctx, m, points) for m, points in series.items()]
        for field, method in (("averages", moving_average), ("trends", trend),
                              ("variability", variability), ("temporal", temporal))
    }
    results["targets"] = [target_frequency(ctx, m, [r for r in rows if r["consistency_flag"] != "EXCLUDED_BY_PATIENT"]) for m in MeasurementMetric]
    available = any(r.status == Status.AVAILABLE for group in results.values() for r in group)
    return PatternRecognitionResult(
        **metadata(ctx, "history", None, len(eligible), available or schedule.status == Status.AVAILABLE,
                   f"{len(rows)} recorded sessions. {len(excluded)} excluded from measurement "
                   "analysis by patient choice or input validation. Adherence counts recorded sessions.",
                   ["Missing values are skipped per metric. No missing readings are estimated."]),
        history=eligible, excluded_history=excluded,
        revisions=[dict(at=v.effective_at.isoformat(), times=list(v.times)) for v in revisions],
        adherence=schedule, anomaly=anomaly, **results,
    )
