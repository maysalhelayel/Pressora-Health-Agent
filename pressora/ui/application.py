"""Per-client Flet application controller and protected navigation."""

from dataclasses import replace
from weakref import WeakSet
from datetime import datetime, time

import flet as ft
from sqlalchemy.exc import SQLAlchemyError

from pressora.agent.data_models import MeasurementInput
from pressora.database import Database
from pressora.services.authentication import (
    AuthenticatedSession,
    AuthenticationError,
    AuthenticationService,
)
from pressora.services.onboarding import (
    OnboardingService,
    OnboardingState,
    PatientEntry,
)
from pressora.services.measurements import (
    MeasurementService,
    MeasurementValidationError,
    Submission,
)
from pressora.services.patterns import PatternService
from pressora.services.dialogue import DialogueService
from pressora.ui.check_in import invitation
from pressora.ui.pattern_screen import build_pattern_screen
from pressora.ui.auth_screens import build_login_screen, build_registration_screen
from pressora.ui.home_screens import HomeScreen, build_profile_screen
from pressora.ui.onboarding_screens import (
    build_history_step,
    build_personal_step,
    build_schedule_step,
    build_targets_step,
)
from pressora.ui.theme import BACKGROUND, palette
from pressora.ui.visual import Preferences, Review, Routes


class PressoraApplication:
    """One UI controller per Flet client; identity lives in that page's session."""

    def __init__(self, page: ft.Page, database: Database, *, clock=None) -> None:
        self.prefs = Preferences(page)
        self.motion = self.prefs.motion
        self.routes = Routes(lambda: self.show_home(resting=True), self.show_patterns,
                             self.show_home, lambda: self.show_patterns(history=True), self.show_profile)
        self.page = page
        self.database = database
        if not hasattr(database, "clients"):
            database.clients = WeakSet()
        database.clients.add(self)
        self.authentication = AuthenticationService(database)
        self.authenticated_session = AuthenticatedSession(page.session)
        self.page.title = "Pressora"
        self.page.padding = 0
        self.page.theme = palette()
        self.page.dark_theme = palette(True)
        self.page.theme_mode = ft.ThemeMode.DARK if self.prefs.dark else ft.ThemeMode.LIGHT
        self.page.bgcolor = BACKGROUND
        self._switcher = ft.AnimatedSwitcher(
            content=ft.Container(),
            duration=240,
            transition=ft.AnimatedSwitcherTransition.FADE,
        )
        self._root = ft.Container(
            content=ft.Column(
                [self._switcher],
                expand=True,
                scroll=ft.ScrollMode.AUTO,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            bgcolor=BACKGROUND,
            expand=True,
            padding=16,
        )
        self.page.add(self._root)
        self.page.on_resized = self._on_resize
        from pressora.ui.proactive import Foreground
        self.foreground = Foreground(self, clock)
        self.show_login()

    def show_login(self, message: str = "") -> None:
        if self.authenticated_session.current_user is not None:
            self._route_authenticated_user()
            return
        self._show(build_login_screen(self._login, self.show_registration, message))

    def show_registration(self) -> None:
        if self.authenticated_session.current_user is not None:
            self._route_authenticated_user()
            return
        self._show(build_registration_screen(self._register, self.show_login))

    def show_home(self, resting=False) -> None:
        user = self.authenticated_session.current_user
        if user is None:
            self.show_login()
            return
        try:
            state = OnboardingService(self.database, user.user_id).get_state()
        except SQLAlchemyError:
            self._return_to_login(
                "Unable to load your profile right now. Please sign in again."
            )
            return
        if not state.completed:
            self.show_onboarding(state)
            return
        def submit(measurement, error):
            if self.authenticated_session.current_user != user or self._switcher.content is not home:
                return None
            return self._save_measurement(
                MeasurementService(self.database, user.user_id), measurement, error
            )

        def check_in(mid):
            service = DialogueService(self.database, user.user_id)
            def current():
                return self.authenticated_session.current_user == user
            if not current() or self._switcher.content is not home:
                return []
            return invitation(self, home, current, service, mid)

        home = HomeScreen(self.page, user.username, submit, self.show_profile,
                          self.show_patterns, self.logout, self.motion, self.prefs, self.routes, check_in)
        home.current = lambda: self._switcher.content is home and self.authenticated_session.current_user == user
        self._show(home)
        event = self.foreground.start(user.user_id)
        home.notify = self.foreground.send
        if resting:
            home.idle(True)
        else:
            self.foreground.send(event)

    def show_patterns(self, history=False) -> None:
        user = self.authenticated_session.current_user
        if user is None:
            self.show_login()
            return
        loading = self._switcher.content
        try:
            state = OnboardingService(self.database, user.user_id).get_state()
            if self._switcher.content is not loading or self.authenticated_session.current_user != user:
                return
            if not state.completed:
                self.show_home()
                return
            if history:
                from pressora.ui.history import timeline
                timeline(self,user)
                return
            loading = Review(self.prefs, self.routes, "My Health Trends", "Preparing your trends.",
                             lambda: [ft.ProgressBar()], "Trends")
            from pressora.ui.expressions import Interaction
            loading.robot.react(Interaction.PROCESS)
            self._show(loading)
            result = PatternService(self.database, user.user_id).review()
            if self._switcher.content is not loading:
                return
        except (PermissionError, SQLAlchemyError, LookupError, ValueError, TypeError, RuntimeError, ArithmeticError):
            if self._switcher.content is not loading or self.authenticated_session.current_user != user:
                return
            self._return_to_login("Unable to load patient history. Please sign in again.")
            return
        if self.authenticated_session.current_user == user:
            if state.memory and state.memory.profile.patient_id == result.patient_id:
                def reports():
                    if self._switcher.content is screen and self.authenticated_session.current_user == user:
                        from pressora.ui.reports import report_screen
                        self._show(report_screen(self, user))

                screen = build_pattern_screen(result, self.show_home, self.prefs, self.routes,
                                              state.memory.health_targets, False, None, reports)
                self._show(screen)

    def _save_measurement(
        self,
        service: MeasurementService,
        measurement: MeasurementInput,
        error: ft.Text,
    ) -> Submission | None:
        try:
            return service.record_with_reasoning(measurement)
        except MeasurementValidationError as exception:
            self._set_error(error, str(exception))
            return
        except (LookupError, ValueError, PermissionError, SQLAlchemyError, RuntimeError, ArithmeticError, TypeError):
            self._set_error(
                error,
                "Unable to save this measurement. Please try again.",
            )
            return

    def show_profile(self) -> None:
        user = self.authenticated_session.current_user
        if user is None:
            self.show_login()
            return
        try:
            state = OnboardingService(self.database, user.user_id).get_state()
        except SQLAlchemyError:
            self._return_to_login(
                "Unable to load your profile right now. Please sign in again."
            )
            return
        if not state.completed:
            self.show_onboarding(state)
            return
        self._show(
            build_profile_screen(
                state, self.show_home, self.logout, self.edit_profile, self.show_settings, self.show_ecg
            )
        )

    def show_ecg(self):
        user = self.authenticated_session.current_user
        if user is None:
            self.show_login()
            return
        if not OnboardingService(self.database, user.user_id).get_state().completed:
            self.show_onboarding()
            return
        from pressora.ui.ecg import ECGScreen
        if self.authenticated_session.current_user == user:
            self._show(ECGScreen(self, user))

    def show_settings(self):
        from pressora.ui.settings import settings
        user = self.authenticated_session.current_user
        if user:
            settings(self,user)

    def end_account_sessions(self, user, message):
        for client in list(self.database.clients):
            if client.authenticated_session.current_user == user:
                client.foreground.stop()
                client.authenticated_session.logout()
                if hasattr(client.page, "overlay"):
                    client.page.overlay.clear()
                client.show_login(message)

    def edit_profile(self) -> None:
        user = self.authenticated_session.current_user
        if user is None:
            self.show_login()
            return
        service = OnboardingService(self.database, user.user_id)
        try:
            state = service.get_state()
        except SQLAlchemyError:
            self._return_to_login(
                "Unable to load your profile right now. Please sign in again."
            )
            return
        if state.memory is None:
            self.show_onboarding(state)
            return
        from pressora.ui.settings import edit_section
        edit_section(self,user,"personal")

    def show_onboarding(self, state: OnboardingState | None = None) -> None:
        user = self.authenticated_session.current_user
        if user is None:
            self.show_login()
            return
        service = OnboardingService(self.database, user.user_id)
        try:
            current_state = service.get_state() if state is None else state
        except SQLAlchemyError:
            self._return_to_login(
                "Unable to load your setup progress. Please sign in again."
            )
            return
        if current_state.completed:
            self.show_home()
            return

        step = current_state.step
        if step == 1:
            screen = build_personal_step(
                current_state,
                lambda age, sex, error: self._save_personal(
                    service, age, sex, error
                ),
                self.logout,
            )
        elif step == 2:
            screen = build_history_step(
                current_state,
                lambda conditions, medications, error: self._save_history(
                    service, conditions, medications, error
                ),
                lambda: self._show_previous_step(service, step - 1),
                self.logout,
            )
        elif step == 3:
            screen = build_targets_step(
                current_state,
                lambda targets, error: self._save_targets(
                    service, targets, error
                ),
                lambda: self._show_previous_step(service, step - 1),
                self.logout,
            )
        else:
            screen = build_schedule_step(
                current_state,
                self.page,
                lambda frequency, times, error: self._complete_onboarding(
                    service, frequency, times, error
                ),
                lambda frequency, times, error: self._save_schedule_draft(
                    service, frequency, times, error
                ),
                lambda: self._show_previous_step(service, step - 1),
                self.logout,
            )
        self._show(screen)

    def logout(self) -> None:
        self.foreground.stop()
        self.authenticated_session.logout()
        self.show_login()

    def _login(self, username: str, password: str, error: ft.Text) -> None:
        try:
            user = self.authentication.login(username, password)
        except AuthenticationError as exception:
            self._set_error(error, str(exception))
            return
        except SQLAlchemyError:
            self._set_error(
                error, "Unable to sign in right now. Please try again."
            )
            return
        self.authenticated_session.authenticate(user)
        self._route_authenticated_user()

    def _register(
        self,
        username: str,
        password: str,
        confirmation: str,
        error: ft.Text,
    ) -> None:
        if password != confirmation:
            self._set_error(error, "The passwords do not match.")
            return
        try:
            user = self.authentication.register(username, password)
        except AuthenticationError as exception:
            self._set_error(error, str(exception))
            return
        except SQLAlchemyError:
            self._set_error(
                error, "Unable to create an account right now. Please try again."
            )
            return
        self.authenticated_session.authenticate(user)
        self.show_onboarding()

    def _route_authenticated_user(self) -> None:
        user = self.authenticated_session.current_user
        if user is None:
            self.show_login()
            return
        try:
            state = OnboardingService(self.database, user.user_id).get_state()
        except SQLAlchemyError:
            self._return_to_login(
                "Unable to load your profile right now. Please sign in again."
            )
            return
        if state.completed:
            self.show_home()
        else:
            self.show_onboarding(state)

    def _save_personal(
        self, service: OnboardingService, age_value: str, sex: str, error: ft.Text
    ) -> None:
        try:
            age = int(age_value.strip())
        except ValueError:
            self._set_error(error, "Enter age as a non-negative whole number.")
            return
        try:
            service.save_personal_information(age=age, sex=sex)
        except ValueError as exception:
            self._set_error(error, str(exception))
            return
        except SQLAlchemyError:
            self._set_error(
                error, "Unable to save your profile. Please try again."
            )
            return
        self._advance(service)

    def _save_history(
        self,
        service: OnboardingService,
        conditions: list[PatientEntry],
        medications: list[PatientEntry],
        error: ft.Text,
    ) -> None:
        try:
            service.save_medical_history(
                conditions=conditions, medications=medications
            )
        except (LookupError, ValueError) as exception:
            self._set_error(error, str(exception))
            return
        except SQLAlchemyError:
            self._set_error(
                error, "Unable to save your information. Please try again."
            )
            return
        self._advance(service)

    def _save_targets(
        self,
        service: OnboardingService,
        targets: dict[str, int | None],
        error: ft.Text,
    ) -> None:
        try:
            service.save_health_targets(**targets)
        except (LookupError, ValueError) as exception:
            self._set_error(error, str(exception))
            return
        except SQLAlchemyError:
            self._set_error(
                error, "Unable to save your targets. Please try again."
            )
            return
        self._advance(service)

    def _complete_onboarding(
        self,
        service: OnboardingService,
        frequency: int,
        times: list[time],
        error: ft.Text,
    ) -> None:
        try:
            service.complete_onboarding(
                required_daily_frequency=frequency, scheduled_times=times
            )
        except (LookupError, ValueError) as exception:
            self._set_error(error, str(exception))
            return
        except SQLAlchemyError:
            self._set_error(
                error, "Unable to finish setup. Your progress is still saved."
            )
            return
        self.show_home()
        from pressora.agent.measurement_scheduler import Event
        self.foreground.send(Event.UPDATE)

    def _save_schedule_draft(
        self,
        service: OnboardingService,
        frequency: int | None,
        times: list[time],
        error: ft.Text,
    ) -> None:
        try:
            service.save_schedule_draft(
                required_daily_frequency=frequency, scheduled_times=times
            )
        except (LookupError, ValueError) as exception:
            self._set_error(error, str(exception))
            return
        except SQLAlchemyError:
            self._set_error(
                error, "Unable to save your progress. Please try again."
            )
            return
        self.logout()

    def _show_previous_step(
        self, service: OnboardingService, previous_step: int
    ) -> None:
        try:
            state = service.get_state()
        except SQLAlchemyError:
            self._return_to_login(
                "Unable to load your setup progress. Please sign in again."
            )
            return
        if state.completed:
            self.show_home()
            return
        self.show_onboarding(replace(state, step=previous_step))

    def _advance(self, service: OnboardingService) -> None:
        try:
            state = service.get_state()
        except SQLAlchemyError:
            self._return_to_login(
                "Unable to load your saved progress. Please sign in again."
            )
            return
        self.show_onboarding(state)

    def _return_to_login(self, message: str) -> None:
        self.foreground.stop()
        self.authenticated_session.logout()
        self._show(build_login_screen(self._login, self.show_registration, message))

    def _show(self, screen: ft.Control) -> None:
        previous = self._switcher.content
        if previous is not screen and hasattr(previous, "clear_ecg"):
            previous.clear_ecg()
        old_view = getattr(previous, "review", None) or previous
        if old_view is not screen and hasattr(old_view, "robot"):
            old_view.robot.pause(True)
        if hasattr(screen, "robot"):
            screen.robot.pause(not self.foreground.active)
        self._root.padding = 0 if isinstance(screen, (HomeScreen, Review)) else 16
        self._switcher.duration = self._switcher.reverse_duration = 0 if self.prefs.reduced else 240
        self._switcher.content = screen
        self.page.update()

    def _on_resize(self, _: ft.ControlEvent) -> None:
        if isinstance(self._switcher.content, (HomeScreen, Review)):
            self._switcher.content.resize()
        self.page.update()

    def _set_error(self, error: ft.Text, message: str) -> None:
        error.value = message
        self.page.update()
