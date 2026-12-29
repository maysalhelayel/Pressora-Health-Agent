"""Optional check-in controls, mounted only after saving or explicit recovery."""
import logging
from threading import Lock

import flet as ft
from sqlalchemy.exc import SQLAlchemyError

from pressora.agent.measurement_scheduler import Event
from pressora.services.dialogue import automatic_invitation
from pressora.agent.adaptive_interaction import State
from pressora.agent.question_bank import OPTIONS
from pressora.ui.expressions import ExpressionController, Interaction
from pressora.ui.visual import Review, button, card

FAILURES = (LookupError, ValueError, TypeError, RuntimeError, PermissionError, SQLAlchemyError)


def pause_controls(app, home, authenticated, service, pause):
    p = app.prefs
    token = home.session_number
    message = p.text("You chose Not now earlier. Check-ins are paused for today.", 14)
    panel = ft.Container()
    lock = Lock()

    def current():
        return authenticated() and app._switcher.content is home and home.session_number == token and not home.review

    def resume():
        if not current() or not lock.acquire(False):
            return
        try:
            try:
                mid = service.resume_check_ins(pause)
            except FAILURES:
                if current():
                    message.value = "Could not resume. Reopen Home to check your current pause."
                    app.page.update()
                return
            if not current():
                return
            controls = invitation(app, home, authenticated, service, mid) if mid is not None else []
            if not current():
                return
            message.value = "Check-ins resumed." if controls else "Check-ins resumed. No new questions right now."
            panel.content = ft.Column(controls, tight=True)
            home.robot.react(Interaction.FOLLOW_UP if controls else Interaction.COMPLETE)
            app.page.update()
        finally:
            lock.release()

    panel.content = button(p, "Resume Check-ins", resume, ft.Icons.CHAT_BUBBLE_OUTLINE)
    return [message, panel]


def invitation(app, home, authenticated, service, measurement_id, *, manual=False):
    p = app.prefs
    try:
        pause = service.pause_id()
        if pause:
            return pause_controls(app, home, authenticated, service, pause)
        if measurement_id is not None and not manual:
            from pressora.services.management import Management
            if not Management(service.database, service.user_id).preferences()[0]:
                token = home.session_number
                panel = ft.Container()

                def open_manual():
                    if not authenticated() or app._switcher.content is not home or home.session_number != token:
                        return
                    controls = invitation(app, home, authenticated, service, measurement_id, manual=True)
                    panel.content = ft.Column(controls, tight=True) if controls else p.text("No check-in available.", 14)
                    app.page.update()

                panel.content = button(p, "Open optional check-in", open_manual)
                return [panel]
        item = service.offer(measurement_id, automatic=not manual) if measurement_id is not None else service.pending()
    except FAILURES as exc:
        # Never log SQL parameters, patient identifiers or response content.
        logging.getLogger(__name__).warning("Check-in load failed (%s)", type(exc).__name__)
        if str(exc) in {"History changed since this interaction.", "History changed.",
                        "Check-in context changed.", "Medication context changed."}:
            return [p.text("Your information changed. This check-in no longer applies.", 14)]
        if str(exc) == "Reading is no longer current.":
            return [p.text("Check-ins are available only for today's latest eligible reading.", 14)]
        if str(exc) == "Damaged dialogue history.":
            return [p.text("A previous check-in could not be verified. Your reading is saved.", 14)]
        panel = ft.Container()
        token = home.session_number

        def retry():
            if not authenticated() or app._switcher.content is not home or home.session_number != token:
                return
            controls = invitation(app, home, authenticated, service, measurement_id, manual=manual)
            panel.content = ft.Column(controls, tight=True) if controls else p.text("No new questions for this reading.", 14)
            app.page.update()

        panel.content = ft.Column([p.text("Could not load your check-in. You can retry without saving again.", 14),
                                   button(p, "Retry check-in", retry)], tight=True)
        return [panel]
    if not item:
        return []
    if not item.active:
        if item.context.declined:
            return [p.text("You chose Not now earlier. Check-ins are paused for today.", 14)]
        if item.reason == "no eligible question":
            return [p.text("There are no new questions for this reading.", 14)]
        return [p.text("This check-in has ended.", 14)]
    if not manual and item.state == State.INVITING and not automatic_invitation(item.context.findings):
        return []
    token = home.session_number
    lock = Lock()
    panel = ft.Container()

    def start(option=None):
        if not lock.acquire(False):
            return
        try:
            if not authenticated() or app._switcher.content is not home or home.session_number != token or home.review:
                return
            try:
                active = service.answer(item.request(option)) if option else service.resume(item.id)
            except FAILURES:
                panel.content = p.text("Could not open this check-in. Your reading is unchanged.")
                app.page.update()
                return
            if not authenticated() or app._switcher.content is not home or home.session_number != token:
                return
            if not active.active:
                home.notify(Event.DECLINE)
                panel.content = ft.Column(pause_controls(app, home, authenticated, service, active.id), tight=True)
                app.page.update()
                return
            def return_home(pause=None):
                if not authenticated() or app._switcher.content is not view:
                    return
                if (measurement_id is None and not pause) or home.session_number != token:
                    app.routes.home()
                    return
                panel.content = (ft.Column(pause_controls(app, home, authenticated, service, pause), tight=True)
                                 if pause else None)
                home.robot.dark = p.dark
                home.sync_motion()
                home.resize()
                app._show(home)

            view = dialogue_view(app, authenticated, service, active, return_home)
            app._show(view)
        finally:
            lock.release()

    if measurement_id is None or item.state == State.WAITING:
        panel.content = button(p, "Resume check-in", start, ft.Icons.CHAT_BUBBLE_OUTLINE)
    else:
        panel.content = ft.Column([
            ft.Divider(), p.text(item.question.text, 16, bold=True),
            button(p, "Start check-in", lambda: start("yes"), ft.Icons.CHAT_BUBBLE_OUTLINE),
            button(p, "Not now", lambda: start("later")),
        ], tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, spacing=4)
    return [panel]


def dialogue_view(app, authenticated, service, session, return_home):
    p = app.prefs
    lock = Lock()
    failure = ""
    stale = False

    def presentation():
        if failure:
            return Interaction.ERROR, failure
        if session.active:
            return Interaction(session.question.expression), session.question.text
        if session.state == State.SKIPPED:
            return Interaction.SKIP, "Check-in skipped. Your reading is saved."
        if session.state == State.CANCELLED:
            return Interaction.SKIP, "Check-in ended. Your reading is saved."
        if any(a.question == "device" and a.option == "no" for a in session.answers):
            return Interaction.HISTORY, "Your answer was recorded. The original reading is unchanged."
        return Interaction.HISTORY, "Check-in complete. Thank you."

    def refresh():
        event, message = presentation()
        view.robot.react(event)
        view.message = message
        view.resize()
        app.page.update()

    def submit(request):
        nonlocal session, failure, stale
        if not lock.acquire(False):
            return
        try:
            if (not authenticated() or app._switcher.content is not view or not session.active
                    or session.current != request.question):
                return
            view.robot.react(Interaction.PROCESS)
            view.message = "Recording your choice."
            view.resize()
            app.page.update()
            try:
                session = service.answer(request)
                if not session.active:
                    app.foreground.send(Event.COMPLETE if session.state == State.COMPLETED else Event.DECLINE)
                if session.state == State.SKIPPED and request.option == "later":
                    return_home(session.id)
                    return
                failure = ""
            except SQLAlchemyError:
                failure = "Could not save your answer. Please try again."
            except FAILURES:
                stale = True
                failure = "This check-in is no longer current."
            if authenticated() and app._switcher.content is view:
                refresh()
                if view.scroll_body.page:
                    view.scroll_body.scroll_to(offset=0, duration=0)
        finally:
            lock.release()

    def body():
        if not session.active or stale:
            return [button(p, "Back to home", app.routes.home if stale else return_home, ft.Icons.HOME_OUTLINED, True)]
        q = session.question
        items = [p.text("Optional · Choose one answer", 15)]
        if failure:
            items.append(p.text(q.text, bold=True))
        if q.id in ("verify", "device"):
            top, bottom, pulse = session.context.evidence["measurement"]
            items.append(p.text(f"{top}/{bottom} mmHg · {pulse} bpm", 18, bold=True))
        for option in q.allowed:
            request = session.request(option)
            items.append(button(p, OPTIONS[option], lambda r=request: submit(r),
                                primary=option in q.options and option != "later"))
        return [card(*items)]

    event, message = presentation()
    view = Review(p, app.routes, "Quick check-in", message, body, "Home",
                  ExpressionController.choose(event))
    return view

