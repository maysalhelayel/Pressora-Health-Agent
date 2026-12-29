"""Flet foreground bridge. All decisions and persistence live outside the view."""
from threading import RLock

import flet as ft
from sqlalchemy.exc import SQLAlchemyError

from pressora.agent.measurement_scheduler import Event, Policy, S, Trigger, monitor
from pressora.services.proactive import ProactiveService
from pressora.ui.expressions import Interaction
from pressora.ui.home_screens import HomeScreen
from pressora.ui.measurement_controls import glass_card
from pressora.ui.visual import button, column

FAILURES = (SQLAlchemyError, LookupError, PermissionError, ValueError, TypeError, RuntimeError, ArithmeticError)


class Foreground:
    def __init__(self, app, clock=None, policy=Policy()):
        self.app, self.clock, self.policy = app, clock, policy
        self.service = self.task = None
        self.active = True
        self.lock = RLock()
        self.generation = 0
        page = app.page
        page.on_app_lifecycle_state_change = lambda e: self.activate(e.state.value in ("show", "resume"))
        page.on_connect = lambda _: self.activate(True)
        page.on_disconnect = lambda _: self.activate(False)
        page.on_close = lambda _: self.stop()

    def start(self, uid):
        with self.lock:
            if self.service is None or self.service.uid != uid:
                self.stop()
                self.service = ProactiveService(self.app.database, uid, self.clock, self.policy)
                self.watch()
                return Event.LOGIN
            return Event.RESUME

    def watch(self):
        page = self.app.page
        service = self.service
        if self.active and service and self.task is None and hasattr(page, "run_task"):
            generation = self.generation

            def tick():
                with self.lock:
                    if self.service is service and generation == self.generation:
                        self.send(Event.TICK)
            self.task = page.run_task(monitor, tick, self.policy.interval)

    def cancel(self):
        self.generation += 1
        if self.task is not None:
            self.task.cancel()
            self.task = None

    def stop(self):
        with self.lock:
            self.cancel()
            service, self.service = self.service, None
        if service:
            try:
                service.send(Event.LOGOUT)
            except FAILURES:
                pass

    def activate(self, active):
        self.active = active
        screen = getattr(getattr(self.app, "_switcher", None), "content", None)
        robot = getattr(getattr(screen, "review", None) or screen, "robot", None)
        if robot:
            robot.pause(not active)
        with self.lock:
            if active:
                self.watch()
                self.send(Event.RESUME)
            else:
                self.cancel()

    def send(self, event, key=""):
        with self.lock:
            app, service = self.app, self.service
            home = app._switcher.content
            if not self.active or not service:
                return
            number = getattr(home, "session_number", None)
            pristine = getattr(home, "pristine", False)
            review = getattr(home, "review", None)

            def valid():
                user = app.authenticated_session.current_user
                return (self.active and service is self.service and user and user.user_id == service.uid
                        and home is app._switcher.content and number == getattr(home, "session_number", None)
                        and review is getattr(home, "review", None)
                        and pristine == getattr(home, "pristine", False))

            if not valid():
                return
            boundary = (isinstance(home, HomeScreen) and not home.busy and not home.review
                        and not home.robot.hold_pose and not home.save_failed and (pristine or home.resting))
            current = getattr(home, "reminder", "")
            if key and key != current:
                return
            try:
                result, row = service.send(event, ready=boundary and (not current or bool(key)),
                                           resting=boundary and home.resting, key=current, valid=valid)
            except FAILURES:
                if key and valid():
                    home.robot.react(Interaction.ERROR)
                    home.words.message("I could not update this reminder. Please try again.")
                    app.page.update()
                return
            if not valid() or not boundary:
                return
            if current and (not row or row["state"] != S.PRESENTED):
                home.reminder = ""
                if result == S.ACCEPTED:
                    home.start()
                else:
                    home.idle(True, notify=False)
                    if result == S.DEFERRED:
                        home.words.message("Reminder set for 15 minutes, if the app is open and the time still fits.")
                    elif result == S.DISMISSED:
                        home.words.message("Reminder dismissed. You can start whenever you like.")
                    app.page.update()
                return
            if result is not None and not current:
                self.present(home, result, valid)

    def present(self, home, candidate, valid):
        p = self.app.prefs
        if candidate.trigger in (Trigger.DEFERRED, Trigger.DUE):
            home.reminder = candidate.key
            home.resize()
            home.defer.visible = False
            home.defer.text = ""
            home.robot.react(Interaction.FOLLOW_UP)
            home.words.message("It's time for your scheduled reading. Would you like to take it now?")

            def answer(event):
                if valid() and home.reminder == candidate.key:
                    self.send(event, candidate.key)

            actions = [button(p, "Take reading", lambda: answer(Event.ACCEPT), ft.Icons.ADD, True)]
            if candidate.trigger == Trigger.DUE and self.policy.max_presentations > 1:
                actions.append(button(p, "Remind me in 15 minutes", lambda: answer(Event.DEFER)))
            actions.extend([button(p, "Not now", lambda: answer(Event.DISMISS)),
                            p.text("Reminders appear only while Pressora is open and active.", 14)])
            home.panel.content = glass_card(column(actions))
        else:
            home.robot.react(Interaction.QUESTION if candidate.trigger == Trigger.FOLLOW else Interaction.HISTORY)
            home.words.message({
                Trigger.FOLLOW: "Would you like to continue your optional check-in?",
                Trigger.CLOSED: "No reading was recorded for the last scheduled time.",
                Trigger.LIMITED: "More history is needed to show a trend.",
                Trigger.EDUCATION: candidate.message,
            }[candidate.trigger])
        self.app.page.update()

