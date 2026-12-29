"""Read-only visual adapter over the authenticated historical report."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import flet as ft

from pressora.agent.data_models import MeasurementMetric
from pressora.agent.pattern_models import Status
from pressora.ui.expressions import ExpressionController, Expression, Interaction
from pressora.ui.theme import ACCENT, ACCENT_SOFT, BACKGROUND, BORDER, DRAW, SURFACE, TEXT_PRIMARY, TEXT_SECONDARY
from pressora.ui.visual import Preferences, Review, Routes, button, card, column, focus_style, heading, target_text

METRICS = tuple(MeasurementMetric)
LABELS = ("Top BP", "Bottom BP", "Heart rate")
PERIODS = (7, 30, None)


def filtered_rows(result, metric, days, *, anchor=None):
    zone = ZoneInfo(result.parameters["zone"])
    stop = datetime.fromisoformat(result.end)
    first = (anchor or stop).astimezone(zone).date()-timedelta(days=days-1) if days else None
    rows = []
    for row in result.history:
        when = datetime.fromisoformat(row["at"]).astimezone(zone)
        if (not row.get("consistency_flag") and row.get(metric.value) is not None
                and when < stop and (first is None or when.date() >= first)):
            rows.append((when, row[metric.value]))
    return sorted(rows, key=lambda pair: pair[0].timestamp())


def target_for(targets, metric):
    return tuple(getattr(targets, metric.value + suffix, None) for suffix in ("_min", "_max"))


def plot(p, points, unit, bounds, visible):
    start, end = points[0][0], points[-1][0]
    def x(t):
        return (t.timestamp()-start.timestamp())/3600
    span = x(end)
    margin = span*.09 if span else 1
    lo, hi = bounds
    values = [v for _, v in points] + [v for v in bounds if v is not None]
    ymin, ymax = min(values), max(values)
    pad = max(1, (ymax-ymin)*.18)
    series = []
    if lo is not None and hi is not None and lo < hi:
        series.append(ft.LineChartData(
            [ft.LineChartDataPoint(t, hi, show_tooltip=False, point=False)
             for t in (-margin, span+margin)], color="#00000000", stroke_width=0,
            below_line_bgcolor="#335ED6C4", below_line_cutoff_y=lo))
    series.append(ft.LineChartData([
        ft.LineChartDataPoint(x(t), v, tooltip=f"{t:%d %b %H:%M} · {v} {unit}",
                              tooltip_style=ft.TextStyle(color=TEXT_PRIMARY))
        for t, v in points], curved=False, point=True, stroke_width=3, color=ACCENT))
    return ft.LineChart(data_series=series, min_x=-margin, max_x=span+margin,
        min_y=ymin-pad, max_y=ymax+pad, height=182 if p.width < 720 else 272,
        left_axis=ft.ChartAxis(show_labels=False, labels_size=0),
        bottom_axis=ft.ChartAxis(show_labels=False, labels_size=0),
        horizontal_grid_lines=ft.ChartGridLines(color=BORDER, interval=max(1, (ymax-ymin)/3)),
        interactive=True, tooltip_bgcolor=SURFACE, tooltip_fit_inside_horizontally=True,
        animate=0 if p.reduced else DRAW, visible=visible)


def labeled_chart(p, points, unit, bounds, visible):
    # Explicit labels avoid native axis tick rounding at fractional time offsets.
    chart = plot(p, points, unit, bounds, visible)
    chart.expand = True
    values = [chart.max_y, (chart.min_y+chart.max_y)/2, chart.min_y]
    labels = ft.Column([p.text(f"{v:.4g}", 12, TEXT_SECONDARY) for v in values],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN, height=chart.height, width=48*p.scale)
    start, end = points[0][0], points[-1][0]
    fmt = "%d %b" if start.date() != end.date() else "%H:%M"
    dates = [start] if start == end else [start, end]
    axis = ft.Row([p.text(t.strftime(fmt), 12, TEXT_SECONDARY) for t in dates], wrap=True,
                  alignment=ft.MainAxisAlignment.CENTER if len(dates)==1 else ft.MainAxisAlignment.SPACE_BETWEEN)
    return ft.Column([ft.Row([labels, chart], spacing=4),
                      ft.Container(axis, padding=ft.padding.only(left=48*p.scale+4))],
                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH, visible=visible, spacing=6)


def selector(p, labels, selected, choose):
    items = []
    for i, label in enumerate(labels):
        active = i == selected
        items.append(ft.TextButton(
            content=p.text(label, 13 if p.large and p.width < 360 else 14, ft.Colors.ON_PRIMARY if active else TEXT_PRIMARY,
                   True, text_align=ft.TextAlign.CENTER),
            style=focus_style(p, 22, ACCENT if active else BACKGROUND),
            expand=not p.double, height=84 if p.double else 60 if p.large else 48,
            tooltip=label + (" selected" if active else ""),
            on_click=lambda _, idx=i: choose(idx)))
    return ft.Container(ft.Column(items, spacing=2, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH) if p.double else ft.Row(items, spacing=2), padding=3, bgcolor=BACKGROUND, border_radius=24)


def summary(p, report, i):
    fit, stats, targets, times = (group[i] for group in
                                  (report.trends, report.variability, report.targets, report.temporal))
    cfg = report.parameters
    def progress(n, required):
        return ft.ProgressBar(value=min(1, n/required), color=ACCENT, bgcolor=ACCENT_SOFT,
                              height=8, border_radius=6)
    rows = []
    direction = {"INCREASING": "Increasing", "DECREASING": "Decreasing",
                 "WEAK_LINEAR_FIT": "No clear direction", "APPROXIMATELY_STABLE": "Approximately steady"}
    if fit.status == Status.AVAILABLE:
        rows.append(p.text(direction.get(fit.direction, fit.explanation), bold=True))
    else:
        rows += [p.text(f"{fit.observation_count} reading{'s' if fit.observation_count != 1 else ''} · At least {cfg['trend_min']} needed across "
                        f"{cfg['span_hours']:g} hours at distinct times."),
                 progress(fit.observation_count, cfg["trend_min"])]
    if stats.status == Status.AVAILABLE and stats.statistics:
        s = stats.statistics
        rows.append(p.text(f"Recorded range · {s['minimum']:g}–{s['maximum']:g} {METRICS[i].unit}"))
    for run in targets.runs:
        rows.append(p.text(f"{run['count']} consecutive readings {run['status'].lower().replace('_', ' ')}."))
    for pair in times.differences:
        rows.append(p.text(f"{pair['left'].title()} minus {pair['right']} · "
                           f"{pair['mean_delta']:+.2f} {METRICS[i].unit} on average."))
    yield card(heading(p, ft.Icons.SHOW_CHART, LABELS[i] + " over time"), *rows)
    a = report.anomaly
    if a and a.status == Status.AVAILABLE:
        yield card(heading(p, ft.Icons.RADAR, "Personal pattern"),
                   p.text("This reading differs from your previous readings."
                          if a.prediction == -1 else "The reviewed reading had no statistical flag."),
                   p.text("This comparison uses all three measurements.", 14, TEXT_SECONDARY))
    elif a and a.status == Status.INSUFFICIENT_DATA:
        need = cfg["forest_min"]
        yield card(heading(p, ft.Icons.AUTO_GRAPH, "Building a personal comparison"),
                   p.text(f"{a.observation_count} of {need} earlier eligible readings."),
                   progress(a.observation_count, need),
                   p.text("We also need a reading to compare and enough variation in earlier values.",
                          14, TEXT_SECONDARY))
    else:
        yield card(p.text("Personal comparison unavailable."))
    s = report.adherence
    coverage = [heading(p, ft.Icons.EVENT_AVAILABLE, "Measurement schedule")]
    if s.status == Status.AVAILABLE and s.expected:
        coverage += [p.text(f"{s.completed} of {s.expected} closed opportunities · {s.percentage:.1f}%"),
                     progress(s.completed, s.expected)]
    else:
        coverage.append(p.text("No closed measurement opportunities yet." if not s.expected else s.explanation))
    yield card(*coverage)


def build_pattern_screen(result, on_back, prefs=None, routes=None, targets=None, history=False, on_delete=None, on_report=None):
    p = prefs or Preferences()
    routes = routes or Routes(*([on_back]*5))
    zone = ZoneInfo(result.parameters["zone"])
    def local(stamp):
        return datetime.fromisoformat(stamp).astimezone(zone).strftime("%d %b %Y · %H:%M")

    def history_row(row, label):
        if not on_delete:
            return p.text(label)
        red = "#FF9292" if p.dark else "#B42330"
        question = p.text("Delete this reading? This cannot be undone.", 15)
        confirmation = column([question])
        confirmation.visible = False

        def toggle(_):
            confirmation.visible = not confirmation.visible
            question.value = "Delete this reading? This cannot be undone."
            p.page.update()

        def confirm(_):
            if not confirmation.visible:
                return
            message = on_delete(row)
            if message:
                question.value = message
                history_view.robot.react(Interaction.ERROR)
                p.page.update()

        confirmation.controls.append(ft.Row([
            ft.TextButton("Cancel", height=44, on_click=toggle),
            ft.TextButton("Delete", height=44, style=ft.ButtonStyle(color=red), on_click=confirm),
        ], alignment=ft.MainAxisAlignment.END, wrap=True))
        return column([ft.Row([
            p.text(label, expand=True),
            ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=red, icon_size=20,
                          width=44, height=44, tooltip="Delete reading", on_click=toggle),
        ]), confirmation])

    def records():
        rows = sorted(result.history+result.excluded_history, key=lambda r: (r["at"], r["id"]), reverse=True)
        if not rows:
            yield p.text("No measurements in this period.")
        for r in rows:
            label = (f"{local(r['at'])}\n{r['systolic']}/{r['diastolic']} mmHg · {r['heart_rate']} bpm")
            if r.get("consistency_flag"):
                reason = ("Inconsistent pressure" if r["consistency_flag"] == "INCONSISTENT_PRESSURE"
                          else "Invalid numeric value")
                label += f"\n{reason} - Excluded from measurement analysis"
            if r.get("verify_fields"):
                label += "\nCheck recorded digits against the device display for " + ", ".join(
                    k.replace("_", " ") for k in r["verify_fields"]) + "."
            yield history_row(r, label)

    if history:
        history_view = Review(p, routes, "History", "Here are your recorded readings.",
                              lambda: [card(row) for row in records()], "History")
        return history_view

    # A cached full report can retain yesterday's generation time across midnight.
    anchor = datetime.now(zone) if ("requested_end" in result.parameters and
                                    result.parameters["requested_end"] is None) else None
    state = [0, 2]

    def choose(key, index):
        state[key] = index
        review.resize()
        if p.page:
            p.page.update()

    def body():
        i, period = state
        days = PERIODS[period]
        metric = METRICS[i]
        graphs = []
        for j, m in enumerate(METRICS):
            values = filtered_rows(result, m, days, anchor=anchor)
            if values:
                graphs.append(labeled_chart(p, values, m.unit, target_for(targets, m), i == j))
            if i == j:
                points = values
        display = [selector(p, LABELS, i, lambda n: choose(0, n)),
                   selector(p, ("7 days", "30 days", "All"), period, lambda n: choose(1, n))]
        bounds = target_for(targets, metric)
        if points:
            stamp, latest = points[-1]
            display += [p.text(f"Latest · {latest} {metric.unit}", 20, bold=True),
                        p.text(f"{stamp:%d %b %Y · %H:%M} · {zone}", 14, TEXT_SECONDARY),
                        *graphs, p.text("Current target only · " + target_text(*bounds, metric.unit), 14, ACCENT),
                        p.text("Tap a dot for its value or open the list below.", 14, TEXT_SECONDARY),
                        ft.ExpansionTile(title=p.text(f"{LABELS[i]} · {len(points)} " + ("reading" if len(points)==1 else "readings")),
                            controls=[p.text(f"{t:%d %b %Y %H:%M:%S} · {v} {metric.unit}") for t, v in points])]
        else:
            display += [ft.Icon(ft.Icons.INSERT_CHART_OUTLINED, size=48, color=ACCENT),
                        p.text("No eligible readings for this period.", text_align=ft.TextAlign.CENTER)]
        findings = column([p.text("Full history · All periods", 18, bold=True),
                           p.text(local(result.start)+" – "+local(result.end), 14, TEXT_SECONDARY),
                           *summary(p, result, i)])
        entry = [button(p, "My Health Report", on_report, ft.Icons.DESCRIPTION_OUTLINED)] if on_report else []
        return [*entry, ft.ResponsiveRow([ft.Container(card(*display), col={"xs": 12, "md": 7}),
                                  ft.Container(findings, col={"xs": 12, "md": 5})]),
                p.text("Statistical findings do not assess medical safety.", 14, TEXT_SECONDARY),
                button(p, "Back to home", on_back, ft.Icons.HOME_OUTLINED)]

    message = "Let\u2019s explore your readings." if len(result.history) < 2 else "Here’s how your readings have changed over time."
    pose = ExpressionController.trends(result)
    if pose.state == Expression.LEARNING:
        message = "More readings are needed for a personal comparison."
    review = Review(p, routes, "My Health Trends", message, body, "Trends", pose)
    return review

