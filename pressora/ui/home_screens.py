"""Authenticated home and read-only health profile screens."""

from collections.abc import Callable
from dataclasses import replace
from threading import Lock

import flet as ft

from pressora.agent.measurement_scheduler import Event
from pressora.services.onboarding import OnboardingState
from pressora.ui.visual import navigation
from pressora.ui.theme import TOUCH, WIDE, STEP
from pressora.ui.companion import Companion, InteractionPanel, dialogue
from pressora.ui.expressions import ExpressionController, Interaction, saved_notice
from pressora.ui.measurement_controls import glass_card
from pressora.ui.measurement_screens import build_measurement_entry_screen, build_measurement_result_screen
from pressora.ui.theme import (
    ACCENT,
    ACCENT_SOFT,
    BORDER,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    create_brand_header,
    create_card,
    create_primary_button,
)


class HomeScreen(ft.ResponsiveRow):
    """Persistent companion with interchangeable session content."""

    def __init__(self, page, username, submit, profile, patterns, logout, motion, prefs=None, routes=None, check_in=None):
        super().__init__(alignment=ft.MainAxisAlignment.CENTER)
        self.host = page
        self.check_in = check_in
        self.notify = lambda event: None
        self.prefs, self.routes, self.review = prefs, routes, None
        self.username = username[:1].upper() + username[1:]
        self.submit = submit
        self.motion = motion
        self.robot = Companion(reduced=motion["reduced"], dark=bool(prefs and prefs.dark))
        self.words = InteractionPanel(self.robot.reduced)
        self.panel = InteractionPanel(self.robot.reduced)
        self.resting = False
        self.session_number = 0
        self.busy = False
        self.save_lock = Lock()
        self.current = lambda: True

        def nav(icon, label, action):
            return ft.IconButton(icon=icon, tooltip=label, icon_color=ACCENT,
                                 bgcolor=ft.Colors.SURFACE, width=TOUCH, height=TOUCH,
                                 on_click=lambda _: action())

        self.toggle = nav(ft.Icons.MOTION_PHOTOS_OFF, "Reduce motion", self.toggle_motion)
        self.sync_motion()
        def theme():
            if not self.prefs:
                return
            self.prefs.dark = not self.prefs.dark
            self.prefs.save()
            self.host.theme_mode = ft.ThemeMode.DARK if self.prefs.dark else ft.ThemeMode.LIGHT
            self.robot.dark = self.prefs.dark
            self.robot.apply(self.robot.pose)
            self.sun.icon = ft.Icons.LIGHT_MODE if self.prefs.dark else ft.Icons.DARK_MODE_OUTLINED
            self.host.update()

        self.sun = nav(ft.Icons.LIGHT_MODE if self.robot.dark else ft.Icons.DARK_MODE_OUTLINED,
                       "Toggle theme", theme)
        header = ft.Row([
            ft.Row([
                ft.Icon(ft.Icons.MONITOR_HEART_OUTLINED, color=ACCENT, size=26),
                ft.Text("Pressora", size=21, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            ], tight=True, spacing=6),
            ft.Row([self.sun, self.toggle,
                    nav(ft.Icons.LOGOUT, "Sign out", logout)], tight=True, spacing=4),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True, spacing=4)
        self.defer = ft.TextButton("Not now", height=TOUCH, on_click=lambda _: self.idle(True),
                                   style=ft.ButtonStyle(color=ACCENT))
        self.left = ft.Container(
            content=ft.Column([self.robot, dialogue(self.words), self.defer],
                              spacing=4, tight=True,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=390,
        )
        self.layout = ft.ResponsiveRow([
            ft.Container(content=self.left, alignment=ft.alignment.center, col={"xs": 12, "md": 6}),
            ft.Container(content=self.panel, width=398, alignment=ft.alignment.center,
                         col={"xs": 12, "md": 6}),
        ], vertical_alignment=ft.CrossAxisAlignment.CENTER, run_spacing=4, spacing=24)
        self.viewport = ft.Column([self.layout], expand=True, scroll=ft.ScrollMode.AUTO,
                                  horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.frame = ft.Column([header, self.viewport], spacing=8,
                               horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        if routes and prefs:
            def start_if_idle():
                if self.resting and not self.reminder:
                    self.start()
                elif self.viewport.page:
                    self.viewport.scroll_to(offset=0, duration=0)
            self.frame.controls.append(navigation(prefs, replace(routes, new=start_if_idle), "Home"))
        self.controls = [ft.Container(alignment=ft.alignment.top_center,
                                      content=ft.SafeArea(ft.Container(width=910, content=self.frame)))]
        self.start(initial=True)

    def resize(self):
        if self.review:
            self.review.resize()
            return
        wide = (getattr(self.host, "width", None) or 390) >= WIDE
        height = getattr(self.host, "height", None) or 844
        self.controls[0].height = height
        for child in self.layout.controls:
            child.col = 6 if wide else 12

        # Reserve room for the prompt in short landscape windows.
        size = 216 if self.resting or self.reminder else 104 if height < 890 else 144
        self.robot.resize(min(310, max(108, height-300)) if wide else size)
        self.controls[0].padding = ft.padding.only(top=22 if wide and height >= 560 else 5, left=10, right=10, bottom=4)
        self.frame.spacing = 18 if wide and height >= 560 else 4
        self.viewport.padding = ft.padding.only(bottom=12)
        self.layout.vertical_alignment = ft.CrossAxisAlignment.START if wide and height < 560 else ft.CrossAxisAlignment.CENTER
        self.layout.controls[0].padding = ft.padding.symmetric(vertical=18 if wide and height >= 560 else 0)

    def sync_motion(self):
        self.robot.reduced = self.motion["reduced"]
        self.robot.sync_task()
        self.robot.apply(self.robot.pose)
        self.toggle.tooltip = "Enable motion" if self.robot.reduced else "Reduce motion"
        self.toggle.icon = ft.Icons.MOTION_PHOTOS_ON if self.robot.reduced else ft.Icons.MOTION_PHOTOS_OFF
        for panel in (self.words, self.panel):
            panel.duration = panel.reverse_duration = 0 if self.robot.reduced else STEP

    def toggle_motion(self):
        self.motion["reduced"] = not self.motion["reduced"]
        self.sync_motion()
        if self.prefs:
            self.prefs.save()
        self.host.update()

    def prompt(self, index):
        if self.robot.hold_pose:
            return
        if index:
            self.pristine = False
        self.prompt_index = index
        self.robot.react((Interaction.LOGIN, Interaction.QUESTION, Interaction.FOLLOW_UP)[index])
        self.words.message((
            f"Hi {self.username}, what is your systolic pressure?",
            "What is your diastolic pressure?",
            "What is your heart rate?",
        )[index])

    def start(self, initial=False):
        if self.busy or not self.current():
            return
        self.session_number += 1
        self.pristine = True
        self.reminder = ""
        self.resting = False
        self.robot.begin_entry()
        self.resize()
        token = self.session_number
        self.defer.visible = True
        self.defer.text = "Not now"

        def save(reading, error):
            if not self.save_lock.acquire(False):
                return
            if token != self.session_number or not self.current():
                self.save_lock.release()
                return
            self.busy = True
            entry = self.panel.content
            entry.disabled = True
            try:
                self.robot.react(Interaction.PROCESS)
                self.words.message("Checking and saving your reading.")
                if self.viewport.page:
                    self.viewport.scroll_to(offset=0, duration=0)
                self.host.update()
                result = self.submit(reading, error)
                if token != self.session_number or not self.current():
                    return
                entry.disabled = False
                if result is None:
                    self.save_failed = True
                    self.robot.react(Interaction.ERROR)
                    self.words.message("I could not save this reading. Please review the message below.")
                else:
                    self.show_saved(result)
                    self.notify(Event.SAVE)
                self.host.update()
            finally:
                self.busy = False
                self.save_lock.release()

        def react(event):
            if token != self.session_number or self.busy:
                return
            self.pristine = False
            if self.save_failed:
                self.prompt(self.prompt_index)
                self.save_failed = False
            self.robot.react(event)

        self.save_failed = False
        self.panel.content = glass_card(build_measurement_entry_screen(
            self.host, save, lambda: self.idle(False), lambda: self.idle(False),
            prompt=self.prompt, express=react, reduced=lambda: self.robot.reduced,
        ))
        if not initial:
            self.host.update()
            if self.viewport.page:
                self.viewport.scroll_to(offset=0, duration=0)

    def show_saved(self, result):
        self.session_number += 1
        token = self.session_number
        self.defer.visible = False
        self.resting = True
        if self.viewport.page:
            self.viewport.scroll_to(offset=0, duration=0)
        safety = getattr(result, "safety", None)
        messages = safety.messages if safety else ()
        self.robot.show_result(ExpressionController.choose(
            Interaction.COMPLETE, result.reasoning, result.evaluation, safety))
        self.resize()
        self.words.message(safety.lead.message if safety and safety.lead else saved_notice(result.reasoning))

        def open_reading(_):
            if token != self.session_number or self.review is not None:
                return
            saved_controls = self.controls

            def return_to_saved():
                if self.review is not review or token != self.session_number:
                    return
                self.review = None
                self.controls = saved_controls
                if self.prefs:
                    self.robot.dark = self.prefs.dark
                self.sync_motion()
                self.resize()
                self.host.update()

            routes = replace(self.routes, home=return_to_saved) if self.routes else None
            review = build_measurement_result_screen(
                result.evaluation, return_to_saved,
                embedded=True, reasoning=result.reasoning, prefs=self.prefs, routes=routes,
                robot=self.robot, safety=safety,
            )
            self.review = review
            self.controls = [review]
            self.host.update()

        optional = self.check_in(result.evaluation.measurement_id) if self.check_in and not (safety and safety.lead) else []
        self.panel.content = glass_card(ft.Column([
            *[ft.Text(line, size=16) for m in messages for line in (m.message, m.explanation, m.citation)],
            create_primary_button("My Reading", open_reading, icon=ft.Icons.MONITOR_HEART_OUTLINED),
            ft.TextButton("New Reading", icon=ft.Icons.ADD, height=48,
                          on_click=lambda _: self.start() if token == self.session_number else None),
            *optional,
        ], tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))

    def idle(self, deferred, *, notify=True):
        if self.busy or self.robot.hold_pose:
            return
        self.session_number += 1
        self.resting = True
        self.resize()
        self.robot.react(Interaction.SKIP)
        self.defer.visible = False
        self.save_failed = False
        self.pristine = False
        self.reminder = ""
        self.words.message("Take your time. Start whenever you are ready." if deferred
                           else "Measurement canceled. Nothing was saved.")
        self.panel.content = ft.Container(
            padding=ft.padding.only(top=20),
            content=glass_card(ft.Column([
                create_primary_button("Record measurement", lambda _: self.start(), icon=ft.Icons.ADD),
                *(self.check_in(None) if self.check_in else []),
            ], tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)),
        )
        if self.viewport.page:
            self.viewport.scroll_to(offset=0, duration=0)
        self.host.update()
        if notify:
            self.notify(Event.RESUME)


def build_profile_screen(
    state: OnboardingState,
    on_back: Callable[[], None],
    on_logout: Callable[[], None],
    on_edit: Callable[[], None],
    on_settings=None,
    on_ecg=None,
) -> ft.Control:
    memory = state.memory
    if memory is None:
        return ft.Container(
            content=ft.Text("Health profile is not available."),
            padding=24,
        )

    profile = memory.profile
    targets = memory.health_targets
    condition_items = [
        ft.ListTile(
            leading=ft.Icon(ft.Icons.FAVORITE_BORDER, color=ACCENT),
            title=ft.Text(item.condition_name, color=TEXT_PRIMARY),
            subtitle=ft.Text(
                item.notes or "No additional details", color=TEXT_SECONDARY
            ),
        )
        for item in memory.conditions
    ]
    medication_items = [
        ft.ListTile(
            leading=ft.Icon(ft.Icons.MEDICATION_OUTLINED, color=ACCENT),
            title=ft.Text(item.medication_name, color=TEXT_PRIMARY),
            subtitle=ft.Text(
                item.details or "No additional details", color=TEXT_SECONDARY
            ),
        )
        for item in memory.medications
    ]
    schedule_items = [
        ft.ListTile(
            leading=ft.Icon(ft.Icons.SCHEDULE_OUTLINED, color=ACCENT),
            title=ft.Text(
                item.scheduled_time.strftime("%I:%M %p").lstrip("0"),
                color=TEXT_PRIMARY,
            ),
            subtitle=ft.Text("Daily measurement time", color=TEXT_SECONDARY),
        )
        for item in memory.schedules
        if item.enabled
    ]
    if not condition_items:
        condition_items = [_empty_text("No conditions added")]
    if not medication_items:
        medication_items = [_empty_text("No medications added")]
    if not schedule_items:
        schedule_items = [_empty_text("No active measurement times")]

    target_values = [
        (
            "Systolic blood pressure",
            targets.systolic_min if targets else None,
            targets.systolic_max if targets else None,
            "mmHg",
        ),
        (
            "Diastolic blood pressure",
            targets.diastolic_min if targets else None,
            targets.diastolic_max if targets else None,
            "mmHg",
        ),
        (
            "Heart rate",
            targets.heart_rate_min if targets else None,
            targets.heart_rate_max if targets else None,
            "bpm",
        ),
    ]
    target_controls = [
        ft.ListTile(
            title=ft.Text(label, color=TEXT_PRIMARY),
            subtitle=ft.Column(
                [
                    ft.Text(
                        f"Minimum: {_format_target(minimum, unit)}",
                        size=13,
                        color=TEXT_SECONDARY,
                    ),
                    ft.Text(
                        f"Maximum: {_format_target(maximum, unit)}",
                        size=13,
                        color=TEXT_SECONDARY,
                    ),
                ],
                spacing=2,
                tight=True,
            ),
        )
        for label, minimum, maximum, unit in target_values
    ]
    card = create_card(
        ft.Column(
            [
                ft.ResponsiveRow(
                    [
                        ft.Container(
                            content=ft.Row(
                                [
                                    ft.IconButton(
                                        icon=ft.Icons.ARROW_BACK,
                                        tooltip="Back to home",
                                        icon_color=TEXT_SECONDARY,
                                        on_click=lambda _: on_back(),
                                    ),
                                    ft.Container(create_brand_header(compact=True), expand=True),
                                ],
                                spacing=8,
                            ),
                            col={"xs": 12, "md": 8},
                        ),
                        ft.Container(
                            content=ft.Row(
                                [
                                    ft.TextButton(
                                        "Sign out",
                                        icon=ft.Icons.LOGOUT,
                                        on_click=lambda _: on_logout(),
                                        style=ft.ButtonStyle(color=ACCENT),
                                    )
                                ],
                                alignment=ft.MainAxisAlignment.END,
                            ),
                            col={"xs": 12, "md": 4},
                        ),
                    ],
                    columns=12,
                    spacing=8,
                    run_spacing=4,
                ),
                ft.Divider(height=1, color=BORDER),
                ft.Text(
                    "Health profile",
                    size=27,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                *([create_primary_button("ECG images", lambda _: on_ecg(), icon=ft.Icons.MONITOR_HEART_OUTLINED)] if on_ecg else []),
                *([create_primary_button("Settings", lambda _: on_settings(), icon=ft.Icons.SETTINGS_OUTLINED)] if on_settings else []),
                ft.Text(
                    "Personal information",
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                ft.ListTile(
                    title=ft.Text("Age", color=TEXT_SECONDARY),
                    subtitle=ft.Text(str(profile.age), color=TEXT_PRIMARY),
                ),
                ft.ListTile(
                    title=ft.Text("Sex", color=TEXT_SECONDARY),
                    subtitle=ft.Text(profile.sex, color=TEXT_PRIMARY),
                ),
                _section("Health conditions", condition_items),
                _section("Medications", medication_items),
                _section("Physician-defined targets", target_controls),
                _section("Measurement schedule", schedule_items),
                ft.Container(
                    content=ft.Text(
                        "Targets are shown as entered and are not medical advice.",
                        size=12,
                        color=TEXT_SECONDARY,
                    ),
                    bgcolor=ACCENT_SOFT,
                    border_radius=12,
                    padding=12,
                ),
                ft.ResponsiveRow(
                    [
                        ft.Container(
                            content=ft.OutlinedButton(
                                "Edit profile",
                                icon=ft.Icons.EDIT_OUTLINED,
                                on_click=lambda _: on_edit(),
                                height=48,
                                expand=True,
                            ),
                            col={"xs": 12, "sm": 6},
                        ),
                        ft.Container(
                            content=create_primary_button(
                                "Back to home",
                                lambda _: on_back(),
                                expand=True,
                            ),
                            col={"xs": 12, "sm": 6},
                        ),
                    ],
                    spacing=12,
                    run_spacing=8,
                    columns=12,
                ),
            ],
            spacing=16,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=20,
    )
    return _responsive_panel(card)


def _section(title: str, controls: list[ft.Control]) -> ft.Column:
    return ft.Column(
        [
            ft.Text(title, size=17, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            *controls,
        ],
        spacing=2,
    )


def _empty_text(value: str) -> ft.Text:
    return ft.Text(value, size=13, color=TEXT_SECONDARY)


def _format_target(value: int | None, unit: str) -> str:
    return "Not specified" if value is None else f"{value} {unit}"


def _responsive_panel(card: ft.Control) -> ft.ResponsiveRow:
    return ft.ResponsiveRow(
        [
            ft.Container(
                content=card,
                col={"xs": 12, "sm": 12, "md": 10, "lg": 8},
            )
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        columns=12,
    )
