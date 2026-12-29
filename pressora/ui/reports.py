"""Responsive report configuration and preview on the existing Review shell."""
import asyncio
from datetime import date, datetime
from threading import Lock

import flet as ft

from pressora.agent.health_reports import (Consent, Kind, LIMIT, PERIODS, Request, ZONE, local)
from pressora.agent.report_text import (distribution, exclusions, history_row, intro, metric_lines,
                                        schedule, sections)
from pressora.services.reports import ReportService
from pressora.ui.expressions import Expression, Interaction
from pressora.ui.pattern_screen import labeled_chart, selector, LABELS
from pressora.ui.theme import ACCENT, ACCENT_SOFT
from pressora.ui.visual import Review, button, card, column


def preview_expression(data):
    return Expression.LEARNING if data["anomaly"]["prediction"] is None else Expression.INFORMATIVE


def report_screen(app, user):
    page, p = app.page, app.prefs
    service = ReportService(app.database, user.user_id)
    kind = 0
    metric = 0
    offset = 0
    current = data = None
    busy = False
    lock = Lock()
    picker = None
    period = ft.Dropdown(label="Reporting period", value=PERIODS[1],
                         options=[ft.dropdown.Option(x) for x in PERIODS])
    first = ft.TextField(label="Start date (YYYY-MM-DD)")
    last = ft.TextField(label="End date (YYYY-MM-DD)")
    custom = column([first, last])
    custom.visible = False
    name = ft.TextField(label="Patient name for this report", visible=False, max_length=100)
    consent = [ft.Checkbox(label=x, value=False) for x in (
        "Patient name", "Age and sex", "Documented conditions", "Documented medications",
        "Self-reported circumstances")]

    def active():
        return app._switcher.content is view and app.authenticated_session.current_user == user

    def refresh(message=None, event=None, top=False):
        if not active():
            return
        if message:
            view.message = message
        if event:
            view.robot.react(event)
        view.title = data["title"] if data else Kind.PATIENT.value
        view.resize()
        page.update()
        if top and view.scroll_body.page:
            view.scroll_body.scroll_to(offset=0, duration=0)

    def visibility(_):
        custom.visible = period.value == PERIODS[-1]
        name.visible = bool(consent[0].value)
        page.update()

    period.on_change = consent[0].on_change = visibility

    def choose(index):
        nonlocal kind
        kind = index
        refresh()

    def change_metric(index):
        nonlocal metric
        metric = index
        refresh()

    def configure():
        nonlocal current, data, offset
        if busy:
            return
        current = data = None
        offset = 0
        refresh("Choose what to include. Nothing is sent automatically.", Interaction.HISTORY, True)

    async def generate():
        nonlocal busy, current, data
        if not active() or not lock.acquire(False):
            return
        try:
            identity = (name.value or "").strip() if consent[0].value else ""
            if consent[0].value and not identity:
                raise ValueError
            custom_dates = period.value == PERIODS[-1]
            request = Request(tuple(Kind)[kind], period.value,
                              date.fromisoformat(first.value) if custom_dates else None,
                              date.fromisoformat(last.value) if custom_dates else None,
                              Consent(identity, *(bool(c.value) for c in consent[1:])))
            busy = True
            refresh("Preparing your report.", Interaction.PROCESS)
            snapshot = await asyncio.to_thread(service.generate, request)
            if active():
                current = snapshot
                data = snapshot.read(snapshot.patient)
                busy = False
                view.robot.express(preview_expression(data))
                refresh(intro(data), top=True)
        except (ValueError, TypeError):
            busy = False
            refresh("Check the name and dates. Use YYYY-MM-DD and avoid future dates.", Interaction.ERROR)
        except Exception:
            busy = False
            refresh("This report could not be prepared. Please try again.", Interaction.ERROR)
        finally:
            lock.release()

    def export():
        nonlocal picker
        if not active() or not current or busy or picker is not None:
            return
        if getattr(page, "web", False) or getattr(page, "platform", None) in (
                ft.PagePlatform.ANDROID, ft.PagePlatform.IOS):
            refresh("Open Pressora on desktop to save a PDF.", Interaction.HISTORY)
            return
        snapshot = current

        async def selected(event):
            nonlocal picker, busy
            if picker in page.overlay:
                page.overlay.remove(picker)
            picker = None
            page.update()
            if not event.path and active() and current is snapshot:
                refresh("Export canceled. Your preview is still available.", Interaction.HISTORY)
                return
            if not active() or current is not snapshot or not lock.acquire(False):
                return
            try:
                from pressora.services.report_pdf import save_new
                busy = True
                refresh("Creating the PDF.", Interaction.PROCESS)
                content = await asyncio.to_thread(service.pdf, snapshot)
                if active() and current is snapshot:
                    await asyncio.to_thread(save_new, event.path, content)
                    busy = False
                    view.robot.express(Expression.HAPPY)
                    refresh("Your PDF was saved.", top=True)
            except Exception:
                busy = False
                refresh("Could not save. Choose a new filename in a writable folder.", Interaction.ERROR)
            finally:
                lock.release()

        picker = ft.FilePicker(on_result=selected)
        page.overlay.append(picker)
        page.update()
        picker.save_file(dialog_title="Save a private copy", file_name="Pressora-report.pdf",
                         file_type=ft.FilePickerFileType.CUSTOM, allowed_extensions=["pdf"])

    def form():
        return [card(p.text("Report type", bold=True),
                     p.text("Patient summary" if kind == 0 else "Doctor report with detailed evidence", 15),
                     selector(p, ("Patient", "Doctor"), kind, choose), period, custom),
                card(p.text("Include in preview and PDF", bold=True),
                     p.text("All personal details are optional. The doctor report includes recorded readings and targets.", 15),
                     consent[0], name, *consent[1:]),
                button(p, "Generate preview", lambda: page.run_task(generate), ft.Icons.DESCRIPTION_OUTLINED, True),
                p.text("PDF saving is available in the desktop app.", 14),
                button(p, "Back to trends", app.show_patterns)]

    def bar(label, n, total):
        return column([p.text(f"{label} · {n} of {total} ({100*n/total:.1f}%)", 15),
                       ft.ProgressBar(value=n/total, color=ACCENT, bgcolor=ACCENT_SOFT, height=7)])

    def history():
        def move(delta):
            nonlocal offset
            offset += delta
            refresh()
        rows = data["history"]
        items = [p.text("Eligible readings · saved targets", bold=True)]
        for row in rows[offset:offset+10]:
            at, *cells = history_row(row)
            items.append(p.text(at, bold=True))
            items.extend(p.text(f"{label}: {cell}", 15) for label, cell in zip(LABELS, cells))
        if offset:
            items.append(button(p, "Previous readings", lambda: move(-10)))
        if offset + 10 < len(rows):
            items.append(button(p, "Next readings", lambda: move(10)))
        return card(*items)

    def preview():
        d = data
        professional = d["title"] == Kind.DOCTOR
        m = d["metrics"][metric]
        points = [(datetime.fromisoformat(t).astimezone(ZONE), v) for t, v in m["points"]]
        yield card(p.text(d["period"], 17, bold=True),
                   p.text("Snapshot at generation time. Generate a new preview after changes.", 14),
                   p.text("Generated " + local(d["generated"]) + " · Asia/Amman", 14),
                   p.text(exclusions(d), 15), p.text(LIMIT, 14))
        parts = [selector(p, LABELS, metric, change_metric), p.text(m["label"], bold=True)]
        if points:
            parts.append(p.text(f"{m['latest']} {m['unit']} · {local(m['points'][-1][0])}", 17, bold=True))
            parts.append(labeled_chart(p, points, m["unit"], m["band"], True))
            parts.append(p.text("Tap a dot for a reading. Lines connect recorded points. Shading shows unchanged archived limits.", 14))
        else:
            parts.append(ft.Icon(ft.Icons.INSERT_CHART_OUTLINED, size=46, color=ACCENT))
        parts.extend(p.text(line, 15) for line in metric_lines(m, professional)[1 if points else 0:])
        parts.extend(bar(title, count, m["comparisons"]) for title, count in distribution(m))
        yield card(*parts)
        findings = [p.text(f["text"], 16) for f in d["findings"]]
        if findings:
            yield card(p.text("Patterns in this period", bold=True), *findings[:3],
                       *([ft.ExpansionTile(title=p.text("More observations"), controls=findings[3:])]
                         if len(findings) > 3 else []))
        a = d["schedule"]
        yield card(p.text("Measurement routine", bold=True), p.text(schedule(d)),
                   *([bar("Completed", a["completed"], a["expected"])] if a["expected"] else []))
        for title, lines in sections(d):
            yield card(p.text(title, bold=True), *[p.text(line, 15) for line in lines])
        if professional and d["history"]:
            yield history()
        yield card(p.text("Private PDF", bold=True),
                   p.text("Review all three measurements and shared details before saving. The file is not encrypted.", 15),
                   button(p, "Export PDF", export, ft.Icons.SAVE_ALT, True),
                   button(p, "Change options", configure))
        yield button(p, "Back to trends", app.show_patterns)

    def body():
        if busy:
            return [card(p.text("Please keep this view open.", 15), ft.ProgressBar(color=ACCENT))]
        if data is None:
            return form()
        return list(preview())

    view = Review(p, app.routes, "My Health Report", "Choose what to include. Nothing is sent automatically.",
                  body, "Trends")
    return view

