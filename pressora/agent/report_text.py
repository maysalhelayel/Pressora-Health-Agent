"""Shared English templates for preview and local export."""
from pressora.agent.health_reports import Kind, METRICS, TARGETS, bounds, local, number


def intro(d):
    n = d["eligible"]
    if not n:
        return "There are no eligible readings for this period."
    return f"You recorded {n} eligible reading{'s' if n != 1 else ''} during this period."


def exclusions(d):
    return (f"{d['recorded']} recorded · {d['eligible']} eligible · "
            f"{d['inconsistent']} excluded for pressure order or patient choice · {d['invalid']} for invalid numbers.")


def distribution(m):
    return [(title, m["counts"][key]) for key, title in TARGETS.items() if m["counts"][key]]


def schedule(d):
    a = d["schedule"]
    if not a["expected"]:
        return "No closed scheduled times. Measurement adherence is unavailable."
    return (f"{a['completed']} of {a['expected']} closed times matched a reading. "
            f"Uncompleted: {a['missed']}. Measurement adherence: {a['percentage']:.1f}%.")


def metric_lines(m, professional):
    s = m["stats"]
    if not s:
        return ["No eligible readings."]
    unit = m["unit"]
    lines = [f"Latest: {m['latest']} {unit} · {local(m['points'][-1][0])}",
             f"Average: {number(s['mean'])} · Lowest: {s['minimum']} · Highest: {s['maximum']} {unit}",
             f"Median: {number(s['median'])} · Standard deviation: {number(s.get('standard_deviation'))}"]
    if m["moving"] is not None:
        lines.append(f"Average of the last five readings: {number(m['moving'])} {unit}")
    if not m["direction"]:
        lines.append("A trend needs at least three readings spanning one day.")
    if professional:
        lines.append(f"Slope ({unit}/day): {number(m['slope'])} · R²: {number(m['fit'])}")
        lines.append(f"Time-of-day comparisons: {len(m['temporal'])} · Repeated runs: {len(m['runs'])}")
    lines.append(f"Archived comparisons: {m['comparisons']} · One-sided: {m['partial']} · "
                 f"Unavailable: {len(m['points']) - m['comparisons']}")
    return lines


def history_row(row):
    cells = [local(row["at"])]
    for metric in METRICS:
        item = row["evaluations"].get(metric.value)
        values = [str(row[metric.value])]
        if item:
            values += [TARGETS[item["status"]], bounds(item["minimum"], item["maximum"])]
        else:
            values.append("Unavailable")
        cells.append(" · ".join(values))
    return cells


def sections(d):
    if d["profile"]:
        yield "Shared details · current profile", d["profile"]
    if d["title"] == Kind.DOCTOR:
        yield "Current targets · reference only", [
            f"{metric.label}: {target} {metric.unit}" if target != "Unspecified"
            else f"{metric.label}: Unspecified" for metric, target in zip(METRICS, d["targets"])]
    if d["answers"]:
        yield "Self-reported circumstances", d["answers"]
    if d["title"] != Kind.DOCTOR:
        return
    a = d["anomaly"]
    yield "Personal comparison · Isolation Forest", [
        "Latest eligible reading held out. Only strictly earlier readings in this period train the model.",
        f"Status: {a['status'].replace('_', ' ').lower()} · Training observations: {len(a['training_ids'])} "
        f"· Minimum: {a['parameters']['minimum']} · Score: {number(a['score'])}",
        "Training exclusions: " + (", ".join(f"{k.lower().replace('_', ' ')} ({v})"
                                             for k, v in a["exclusions"].items()) or "None"),
        a["explanation"], *a["quality_flags"]]
    r = d["reasoning"]
    if r:
        yield "Rule-based observations", [
            "Selected history through " + local(r["through"]) + ". Recomputed " + local(r["at"]) + ".",
            f"{r['rule']} · {r['message']}", *r["secondary"], "Rules: " + ", ".join(r["rules"])]
    yield "Measurement reminders", [
        f"Offered: {d['reminders'].get('presented', 0)} · Deferred: {d['reminders'].get('deferred', 0)} · "
        f"Dismissed: {d['reminders'].get('dismissed', 0)}. Dismissal does not determine adherence."]
    yield "Methods and limits", [
        " · ".join(f"{k.title()} {v}" for k, v in d["versions"].items()),
        "Population standard deviation requires two observations. Time groups require three dates each. "
        "Group means are unpaired. A linear fit describes the observed period only.",
        "Current profile details do not establish historical conditions. The table uses archived limits. "
        "A matching recorded session can count toward the schedule even when excluded from statistics."]

