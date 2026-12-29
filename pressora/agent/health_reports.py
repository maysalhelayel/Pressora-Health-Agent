"""Read-only reporting domain. A snapshot contains only immutable scalar values."""
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

from pressora.agent.data_models import MeasurementMetric, SQLITE_INTEGER_MAX
from pressora.agent.measurement_evaluation import RULE_VERSION as COMPARISON
from pressora.agent.pattern_models import HistoricalAnalysisContext, Settings, VERSION
from pressora.agent.pattern_recognition import analyze
from pressora.agent.patient_memory import DynamicMemory, StaticMemory
from pressora.agent.question_bank import BANK, OPTIONS
from pressora.agent.reasoning import Scope, ENGINE_VERSION, RULE_VERSION
from pressora.agent.reasoning_evidence import verified_comparisons, reason

ZONE = ZoneInfo(Settings().zone)
METRICS = tuple(MeasurementMetric)
LABELS = ("Top blood pressure", "Bottom blood pressure", "Heart rate")
PERIODS = ("Last 7 days", "Last 30 days", "Last 90 days", "All history", "Custom dates")
LIMIT = ("Medical safety rules are disabled pending clinical review. This report describes observations "
         "and cannot diagnose illness or establish medical safety.")
TARGETS = {"WITHIN_TARGET": "Within range", "ABOVE_TARGET": "Above", "BELOW_TARGET": "Below",
           "WITHIN_SPECIFIED_BOUND": "Meets one limit", "TARGET_NOT_SPECIFIED": "No target"}
DIRECTION = {"INCREASING": "increased", "DECREASING": "decreased",
             "APPROXIMATELY_STABLE": "changed little", "WEAK_LINEAR_FIT": "showed no clear direction"}


class Kind(StrEnum):
    PATIENT = "My Health Report"
    DOCTOR = "Pressora — Health Monitoring Summary"


@dataclass(frozen=True)
class Consent:
    name: str = ""
    demographics: bool = False
    conditions: bool = False
    medications: bool = False
    answers: bool = False


@dataclass(frozen=True)
class Request:
    kind: Kind = Kind.PATIENT
    period: str = PERIODS[1]
    first: date | None = None
    last: date | None = None
    consent: Consent = Consent()


@dataclass(frozen=True)
class Snapshot:
    patient: int
    identifier: str
    content: str

    def read(self, patient):
        if patient != self.patient:
            raise PermissionError("Report ownership mismatch.")
        if sha256(self.content.encode()).hexdigest() != self.identifier:
            raise ValueError("Report content changed.")
        data = json.loads(self.content)
        if data["patient"] != patient:
            raise PermissionError("Report ownership mismatch.")
        return data


def local(stamp):
    return datetime.fromisoformat(stamp).astimezone(ZONE).strftime("%d %b %Y %H:%M")


def number(value):
    return "Unavailable" if value is None else f"{value:.2f}".rstrip("0").rstrip(".")


def bounds(low, high):
    if low is None:
        return "Unspecified" if high is None else f"At most {high}"
    return f"At least {low}" if high is None else f"{low}–{high}"


def period(request, now, earliest):
    if now.utcoffset() is None or request.period not in PERIODS or not isinstance(request.kind, Kind):
        raise ValueError("Invalid report settings.")
    today = now.astimezone(ZONE).date()
    last = today
    if request.period == PERIODS[-1]:
        first, last = request.first, request.last
        if (type(first) is not date or type(last) is not date or first > last or last > today
                or first == date.min):
            raise ValueError("Choose valid dates ending no later than today.")
    elif request.period == PERIODS[-2]:
        first = min(today, earliest.astimezone(ZONE).date())
    else:
        first = today - timedelta(days=int(request.period.split()[1]) - 1)
    start = datetime.combine(first, time.min, ZONE).astimezone(UTC)
    end = min(datetime.combine(last + timedelta(days=1), time.min, ZONE).astimezone(UTC),
              now.astimezone(UTC) + timedelta(microseconds=1))
    return start, end, f"{first:%d %b %Y} – {last:%d %b %Y}"


def validate(static, memory, start, end, now):
    pid = static.profile.patient_id
    if memory.patient_id != pid:
        raise PermissionError("Wrong patient history.")
    rows = sorted((r for r in memory.measurements if start <= r.measured_at < end),
                  key=lambda r: (r.measured_at, r.measurement_id))
    by_id = {r.measurement_id: r for r in rows}
    if len(rows) != len(by_id):
        raise ValueError("Ambiguous measurement history.")
    valid = tuple(r for r in rows if all(type(v) is int and 0 < v <= SQLITE_INTEGER_MAX
                                        for v in (r.systolic, r.diastolic, r.heart_rate)))
    evaluations = verified_comparisons(static, rows, memory.measurement_evaluations, now)
    return DynamicMemory(valid, (), tuple(evaluations), patient_id=pid), len(rows)


def summarize(analysis):
    result = []
    for i, metric in enumerate(METRICS):
        points = [(r["at"], r[metric.value]) for r in analysis.history]
        stats = dict(analysis.variability[i].statistics)
        if len(points) == 1:
            stats.update(dict.fromkeys(("minimum", "maximum", "mean", "median"), points[0][1]))
        target = analysis.targets[i]
        ranges = {tuple(r["evaluations"].get(metric.value, {}).get(k) for k in ("minimum", "maximum"))
                  for r in analysis.history}
        band = next(iter(ranges)) if len(ranges) == 1 else (None, None)
        trend = analysis.trends[i]
        windows = analysis.averages[i].points
        result.append(dict(label=LABELS[i], unit=metric.unit, points=points, band=band,
                           latest=points[-1][1] if points else None, stats=stats,
                           counts=target.counts, frequencies=target.frequencies,
                           comparisons=target.observation_count, partial=target.partial_count,
                           runs=target.runs, slope=trend.slope, fit=trend.r_squared, direction=trend.direction,
                           moving=windows[-1]["value"] if windows else None,
                           temporal=analysis.temporal[i].differences))
    return result


@dataclass(frozen=True)
class Finding:
    id: str
    priority: int
    evidence: str
    condition: str
    explanation: str
    limitation: str
    template: str
    text: str
    period: str


def select_findings(a, metrics, dates):
    findings = []

    def add(code, rank, source, condition, explanation, limit, template, **values):
        findings.append(Finding(code, rank, source, condition, explanation, limit, template,
                                template.format(**values), dates))

    for i, m in enumerate(metrics):
        key, label = METRICS[i].value, m["label"]
        if m["direction"]:
            add("trend." + key, 30, "trends." + key, "Eligible linear fit", a.trends[i].explanation,
                "Descriptive only", "{label} {direction} over this period.",
                label=label, direction=DIRECTION[m["direction"]])
        if m["runs"]:
            run = max(m["runs"], key=lambda r: r["count"])
            add("repeat." + key, 20, "targets." + key, "Consecutive differences with the same limits",
                a.targets[i].explanation, "Longest run shown",
                "{label} was {side} the recorded target for {n} readings in a row.",
                label=label, side=run["status"].split("_")[0].lower(), n=run["count"])
        if "standard_deviation" in m["stats"]:
            add("spread." + key, 50, "variability." + key, "At least two readings",
                a.variability[i].explanation, "Observed range only",
                "{label} ranged from {low} to {high} {unit}.", label=label,
                low=m["stats"]["minimum"], high=m["stats"]["maximum"], unit=m["unit"])
        for d in m["temporal"]:
            add(f"time.{key}.{d['left']}.{d['right']}", 40, "temporal." + key,
                "At least three dates per group", a.temporal[i].explanation, "Unpaired means",
                "{label} averaged {delta} {unit} {relation} in the {left} than in the {right}."
                if d["mean_delta"] else "{label} had equal averages in the {left} and {right}.",
                label=label, delta=number(abs(d["mean_delta"])), unit=m["unit"],
                relation="higher" if d["mean_delta"] > 0 else "lower", **d)
    model = a.anomaly
    if model.prediction == -1:
        add("different", 10, "anomaly", "Prediction equals -1", model.explanation, "Statistical only",
            "The latest eligible reading differed from earlier readings in this period.")
    elif model.prediction is None:
        add("limited", 60, "anomaly", "Comparison unavailable", model.explanation, "Earlier data required",
            "There is not enough variation or history for a personal comparison.")
    routine = a.adherence
    if routine.expected:
        add("routine", 45, "adherence", "Closed opportunities available", routine.explanation,
            "Measurement schedule only", "Readings matched {n} of {total} scheduled times.",
            n=routine.completed, total=routine.expected)
    return sorted(findings, key=lambda f: (f.priority, f.id))


def profile_lines(static, consent):
    lines = []
    if consent.name.strip():
        lines.append("Name supplied for this report: " + consent.name.strip())
    if consent.demographics:
        lines.append(f"Age {static.profile.age} · Sex: {static.profile.sex}")
    for allowed, title, items in (
        (consent.conditions, "Documented conditions", [c.condition_name for c in static.conditions]),
        (consent.medications, "Documented medications", [m.medication_name for m in static.medications])):
        if allowed:
            lines.extend(f"{title}: {v}" for v in items or ["None documented"])
    return lines


def circumstances(sessions, patient, rows, start, end):
    answers = []
    for s in sessions:
        if s.context.patient != patient:
            raise PermissionError("Check-in scope mismatch.")
        row = rows.get(s.context.measurement)
        if not row or list(s.context.evidence.get("measurement", [])) != [row.systolic, row.diastolic, row.heart_rate]:
            continue
        for a in s.answers:
            q = BANK.get(a.question)
            at = datetime.fromisoformat(a.timestamp)
            if (q and q.category in ("circumstances", "experience", "verification") and a.version == q.version
                    and a.source == "self_report" and a.kind == "answered" and a.option in q.options
                    and start <= row.measured_at <= at < end):
                answers.append(f"{local(a.timestamp)} · {q.text} {OPTIONS[a.option]}")
    return answers


def build(static: StaticMemory, memory: DynamicMemory, revisions, request: Request, now, ledger=None):
    pid = static.profile.patient_id
    if ledger and ledger["patient"] != pid:
        raise PermissionError("Reminder scope mismatch.")
    earliest = min([now] + [r.measured_at for r in memory.measurements] + [v.effective_at for v in revisions])
    start, end, dates = period(request, now, earliest)
    verified, recorded = validate(static, memory, start, end, now)
    revisions = [v for v in revisions if v.effective_at < end]
    ctx = HistoricalAnalysisContext(pid, start, end, now)
    a = analyze(ctx, verified, revisions)
    metrics = summarize(a)
    rows = {r.measurement_id: r for r in verified.baseline_measurements}
    findings = select_findings(a, metrics, dates)
    reasoning = None
    if rows:
        current = list(rows.values())[-1]
        trace = reason(Scope(pid, current.measurement_id), static, verified, revisions, now)
        reasoning = dict(at=trace.timestamp, rule=trace.decision.selected_rule, message=trace.decision.message,
                         secondary=trace.decision.secondary, rules=[f.rule for f in trace.trace],
                         through=current.measured_at.isoformat())
    reminders = Counter(t["after"] for row in (ledger or {}).get("reminders", {}).values()
                        for t in row["transitions"] if start <= datetime.fromisoformat(t["at"]) < end)
    answers = circumstances(memory.dialogues, pid, rows, start, end) if request.consent.answers else []
    targets = static.health_targets
    current_targets = [bounds(getattr(targets, m.value + "_min", None),
                              getattr(targets, m.value + "_max", None)) for m in METRICS]
    data = dict(patient=pid, title=request.kind, period=dates, selection=request.period,
                start=start.isoformat(), end=end.isoformat(), generated=now.isoformat(),
                consent=asdict(request.consent), profile=profile_lines(static, request.consent),
                targets=current_targets, answers=answers, reminders=dict(reminders),
                recorded=recorded, eligible=len(rows), inconsistent=len(a.excluded_history),
                invalid=recorded-len(verified.measurements), history=a.history,
                evidence=dict(measurements=list(rows), excluded=[r["id"] for r in a.excluded_history],
                              comparisons=[e.evaluation_id for e in verified.measurement_evaluations],
                              revisions=a.revisions),
                metrics=metrics, findings=[asdict(f) for f in findings], reasoning=reasoning,
                anomaly=asdict(a.anomaly), schedule=asdict(a.adherence),
                statuses={k: [r.status for r in getattr(a, k)]
                          for k in ("averages", "trends", "variability", "temporal", "targets")},
                versions=dict(report="11.0", templates="11.0", patterns=VERSION, comparison=COMPARISON,
                              reasoning=ENGINE_VERSION, rules=RULE_VERSION))
    content = json.dumps(data, sort_keys=True, allow_nan=False, ensure_ascii=False)
    return Snapshot(pid, sha256(content.encode()).hexdigest(), content)

