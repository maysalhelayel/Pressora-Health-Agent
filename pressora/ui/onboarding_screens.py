"""Responsive four-step patient profile setup screens."""

from collections.abc import Callable
from datetime import time

import flet as ft

from pressora.agent.patient_memory import StaticMemory
from pressora.services.onboarding import OnboardingState, PatientEntry, SEX_OPTIONS
from pressora.ui.theme import (
    ACCENT,
    ACCENT_SOFT,
    BORDER,
    SURFACE,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    create_brand_header,
    create_card,
    create_error_text,
    create_primary_button,
    create_text_field,
)


def build_personal_step(
    state: OnboardingState,
    on_continue: Callable[[str, str, ft.Text], None],
    on_sign_out: Callable[[], None],
    on_back=None,
) -> ft.Control:
    memory = state.memory
    age = create_text_field(
        "Age",
        value=str(memory.profile.age) if memory is not None else "",
        hint_text="Enter age in years",
        keyboard_type=ft.KeyboardType.NUMBER,
    )
    stored_sex = memory.profile.sex.strip().casefold() if memory is not None else ""
    sex_value = next(
        (option for option in SEX_OPTIONS if option.casefold() == stored_sex),
        None,
    )
    sex = ft.Dropdown(
        label="Sex",
        value=sex_value,
        options=[
            ft.dropdown.Option(key=option, text=option)
            for option in SEX_OPTIONS
        ],
        hint_text="Select an option",
        filled=True,
        fill_color=SURFACE,
        border_radius=12,
        border_color=BORDER,
        focused_border_color=ACCENT,
        text_size=15,
    )
    error = create_error_text()

    def continue_step(event: ft.ControlEvent) -> None:
        selected_sex = sex.value
        if selected_sex is None:
            error.value = "Choose a sex option from the list."
            event.page.update()
            return
        error.value = ""
        on_continue(age.value or "", selected_sex, error)

    body = ft.Column(
        [
            ft.Text(
                "This information personalizes your health profile. It is not used "
                "to diagnose or recommend treatment.",
                color=TEXT_SECONDARY,
                size=14,
            ),
            age,
            sex,
        ],
        spacing=14,
    )
    return _step_frame(
        1,
        "Personal information",
        "Start with the basics. You can continue your setup later.",
        body,
        error,
        on_sign_out,
        on_back,
        "Continue",
        continue_step,
        editing=state.completed,
    )


def build_history_step(
    state: OnboardingState,
    on_continue: Callable[
        [list[PatientEntry], list[PatientEntry], ft.Text], None
    ],
    on_back: Callable[[], None],
    on_sign_out: Callable[[], None],
) -> ft.Control:
    error = create_error_text()
    condition_rows = ft.Column(spacing=10)
    medication_rows = ft.Column(spacing=10)
    conditions: list[tuple[ft.TextField, ft.TextField]] = []
    medications: list[tuple[ft.TextField, ft.TextField]] = []

    def add_entry(
        rows: ft.Column,
        fields: list[tuple[ft.TextField, ft.TextField]],
        label: str,
        name: str = "",
        details: str = "",
    ) -> None:
        name_field = create_text_field(label, value=name, expand=True)
        details_field = create_text_field(
            "Optional details", value=details, expand=True
        )
        field_pair = (name_field, details_field)
        fields.append(field_pair)
        row = ft.Container(
            content=ft.Row(
                [
                    ft.Column(
                        [name_field, details_field],
                        spacing=8,
                        expand=True,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        tooltip=f"Remove {label.lower()}",
                        icon_color=TEXT_SECONDARY,
                        on_click=lambda event: remove_entry(
                            event, rows, fields, field_pair, row
                        ),
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=ft.Colors.SECONDARY_CONTAINER,
            border=ft.border.all(1, BORDER),
            border_radius=14,
            padding=12,
        )
        rows.controls.append(row)

    def remove_entry(
        event: ft.ControlEvent,
        rows: ft.Column,
        fields: list[tuple[ft.TextField, ft.TextField]],
        field_pair: tuple[ft.TextField, ft.TextField],
        row: ft.Container,
    ) -> None:
        fields.remove(field_pair)
        rows.controls.remove(row)
        event.page.update()

    memory = state.memory
    for condition in memory.conditions if memory is not None else ():
        add_entry(
            condition_rows,
            conditions,
            "Condition name",
            condition.condition_name,
            condition.notes or "",
        )
    for medication in memory.medications if memory is not None else ():
        add_entry(
            medication_rows,
            medications,
            "Medication name",
            medication.medication_name,
            medication.details or "",
        )

    def collect_entries(
        fields: list[tuple[ft.TextField, ft.TextField]],
    ) -> list[PatientEntry] | None:
        result: list[PatientEntry] = []
        for name_field, details_field in fields:
            name = (name_field.value or "").strip()
            details = (details_field.value or "").strip() or None
            if not name and details is None:
                continue
            if not name:
                error.value = "Add a name or remove the empty entry."
                return None
            result.append(PatientEntry(name, details))
        return result

    def continue_step(event: ft.ControlEvent) -> None:
        error.value = ""
        collected_conditions = collect_entries(conditions)
        if collected_conditions is None:
            event.page.update()
            return
        collected_medications = collect_entries(medications)
        if collected_medications is None:
            event.page.update()
            return
        on_continue(collected_conditions, collected_medications, error)

    def add_condition(event: ft.ControlEvent) -> None:
        add_entry(condition_rows, conditions, "Condition name")
        event.page.update()

    def add_medication(event: ft.ControlEvent) -> None:
        add_entry(medication_rows, medications, "Medication name")
        event.page.update()

    body = ft.Column(
        [
            ft.Text(
                "Add any information you want to remember. Both lists are optional.",
                color=TEXT_SECONDARY,
                size=14,
            ),
            _entry_section(
                "Health conditions",
                condition_rows,
                add_condition,
            ),
            _entry_section(
                "Medications",
                medication_rows,
                add_medication,
            ),
        ],
        spacing=18,
    )
    return _step_frame(
        2,
        "Medical history",
        "Record only what you choose to share.",
        body,
        error,
        on_sign_out,
        on_back,
        "Save and continue",
        continue_step,
        editing=state.completed,
    )


def build_targets_step(
    state: OnboardingState,
    on_continue: Callable[[dict[str, int | None], ft.Text], None],
    on_back: Callable[[], None],
    on_sign_out: Callable[[], None],
) -> ft.Control:
    targets = state.memory.health_targets if state.memory is not None else None
    fields = {
        "systolic_min": create_text_field(
            "Minimum systolic", keyboard_type=ft.KeyboardType.NUMBER
        ),
        "systolic_max": create_text_field(
            "Maximum systolic", keyboard_type=ft.KeyboardType.NUMBER
        ),
        "diastolic_min": create_text_field(
            "Minimum diastolic", keyboard_type=ft.KeyboardType.NUMBER
        ),
        "diastolic_max": create_text_field(
            "Maximum diastolic", keyboard_type=ft.KeyboardType.NUMBER
        ),
        "heart_rate_min": create_text_field(
            "Minimum heart rate", keyboard_type=ft.KeyboardType.NUMBER
        ),
        "heart_rate_max": create_text_field(
            "Maximum heart rate", keyboard_type=ft.KeyboardType.NUMBER
        ),
    }
    if targets is not None:
        for key, field in fields.items():
            value = getattr(targets, key)
            field.value = "" if value is None else str(value)
    error = create_error_text()

    def continue_step(event: ft.ControlEvent) -> None:
        values: dict[str, int | None] = {}
        error.value = ""
        try:
            for key, field in fields.items():
                raw = (field.value or "").strip()
                if not raw:
                    values[key] = None
                    continue
                try:
                    value = int(raw)
                except ValueError:
                    raise ValueError(
                        "Enter target values as non-negative whole numbers."
                    ) from None
                if value < 0:
                    raise ValueError("Target values must be non-negative whole numbers.")
                values[key] = value
            for metric in ("systolic", "diastolic", "heart_rate"):
                minimum = values[f"{metric}_min"]
                maximum = values[f"{metric}_max"]
                if minimum is not None and maximum is not None and minimum > maximum:
                    raise ValueError(
                        f"{metric.replace('_', ' ').title()} minimum must not "
                        "exceed its maximum."
                    )
        except ValueError as exception:
            error.value = str(exception)
            event.page.update()
            return
        on_continue(values, error)

    body = ft.Column(
        [
            ft.Container(
                content=ft.Text(
                    "Enter targets only as provided by your physician. Leave any "
                    "unknown value blank; Pressora will not suggest targets.",
                    size=14,
                    color=TEXT_PRIMARY,
                ),
                bgcolor=ACCENT_SOFT,
                border_radius=12,
                padding=14,
            ),
            _target_group(
                "Systolic pressure (mmHg)",
                fields["systolic_min"],
                fields["systolic_max"],
            ),
            _target_group(
                "Diastolic pressure (mmHg)",
                fields["diastolic_min"],
                fields["diastolic_max"],
            ),
            _target_group(
                "Heart rate (bpm)",
                fields["heart_rate_min"],
                fields["heart_rate_max"],
            ),
        ],
        spacing=16,
    )
    return _step_frame(
        3,
        "Physician-defined targets",
        "All targets are optional. You can leave every field blank.",
        body,
        error,
        on_sign_out,
        on_back,
        "Save and continue",
        continue_step,
        editing=state.completed,
    )


def build_schedule_step(
    state: OnboardingState,
    page: ft.Page,
    on_complete: Callable[[int, list[time], ft.Text], None],
    on_save_draft: Callable[[int | None, list[time], ft.Text], None],
    on_back: Callable[[], None],
    on_sign_out: Callable[[], None],
) -> ft.Control:
    error = create_error_text()
    times_column = ft.Column(spacing=10)
    time_fields: list[tuple[ft.Dropdown, ft.Dropdown]] = []

    def update_schedule_input(_: ft.ControlEvent | None = None) -> None:
        error.value = ""
        page.update()

    def add_time(value: time | None = None, *, refresh: bool = True) -> None:
        error.value = ""
        selected_hour = (
            str(value.hour % 12 or 12) if value is not None else None
        )
        selected_period = None
        if value is not None:
            selected_period = "AM" if value.hour < 12 else "PM"
        hour = ft.Dropdown(
            label="Hour",
            value=selected_hour,
            options=[
                ft.dropdown.Option(key=str(number), text=f"{number:02d}")
                for number in range(1, 13)
            ],
            hint_text="Select hour",
            filled=True,
            fill_color=SURFACE,
            border_radius=12,
            border_color=BORDER,
            focused_border_color=ACCENT,
            text_size=15,
            expand=2,
        )
        period = ft.Dropdown(
            label="AM/PM",
            value=selected_period,
            options=[
                ft.dropdown.Option(key="AM", text="AM"),
                ft.dropdown.Option(key="PM", text="PM"),
            ],
            hint_text="AM or PM",
            filled=True,
            fill_color=SURFACE,
            border_radius=12,
            border_color=BORDER,
            focused_border_color=ACCENT,
            text_size=15,
            expand=1,
        )
        hour.on_change = update_schedule_input
        period.on_change = update_schedule_input
        slot = (hour, period)
        time_fields.append(slot)
        row = ft.Container(
            content=ft.Row(
                [
                    hour,
                    period,
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        tooltip="Remove measurement time",
                        icon_color=TEXT_SECONDARY,
                        on_click=lambda event: remove_time(event, slot, row),
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=12,
            bgcolor=SURFACE,
            border=ft.border.all(1, BORDER),
            border_radius=14,
        )
        times_column.controls.append(row)
        if refresh:
            page.update()

    def remove_time(
        _: ft.ControlEvent,
        slot: tuple[ft.Dropdown, ft.Dropdown],
        row: ft.Container,
    ) -> None:
        error.value = ""
        time_fields.remove(slot)
        times_column.controls.remove(row)
        page.update()

    def parse_times() -> list[time] | None:
        parsed: list[time] = []
        for hour_field, period_field in time_fields:
            selected_hour = (hour_field.value or "").strip()
            selected_period = (period_field.value or "").strip()
            if not selected_hour and not selected_period:
                continue
            if not selected_hour or not selected_period:
                error.value = "Choose both an hour and AM/PM for each time."
                return None
            try:
                hour_value = int(selected_hour)
            except ValueError:
                error.value = "Choose a valid hour between 01 and 12."
                return None
            if hour_value not in range(1, 13) or selected_period not in {
                "AM",
                "PM",
            }:
                error.value = "Choose a valid hour and AM/PM period."
                return None
            hour_24 = hour_value % 12
            if selected_period == "PM":
                hour_24 += 12
            parsed.append(time(hour_24, 0))
        if len(set(parsed)) != len(parsed):
            error.value = "Measurement times must not contain duplicates."
            return None
        return parsed

    def complete(event: ft.ControlEvent) -> None:
        error.value = ""
        selected_times = parse_times()
        if selected_times is None:
            event.page.update()
            return
        if not selected_times:
            error.value = "Add at least one measurement time to continue."
            event.page.update()
            return
        on_complete(len(selected_times), selected_times, error)

    def save_progress(event: ft.ControlEvent) -> None:
        error.value = ""
        selected_times = parse_times()
        if selected_times is None:
            event.page.update()
            return
        frequency = len(selected_times) if selected_times else None
        on_save_draft(frequency, selected_times, error)

    for schedule in state.memory.schedules if state.memory is not None else ():
        if schedule.enabled:
            add_time(schedule.scheduled_time, refresh=False)
    if not time_fields:
        add_time(refresh=False)
    body = ft.Column(
        [
            ft.Text(
                "Choose the measurement hours recommended for your care. Select "
                "an hour and AM/PM for each time; minutes are set to :00. No "
                "reminders will be sent in this phase.",
                color=TEXT_SECONDARY,
                size=14,
            ),
            ft.Text(
                "Measurement times",
                size=16,
                weight=ft.FontWeight.BOLD,
                color=TEXT_PRIMARY,
            ),
            times_column,
            ft.TextButton(
                "Add a time",
                icon=ft.Icons.ADD,
                on_click=lambda _: add_time(refresh=True),
            ),
        ],
        spacing=14,
    )
    footer = ft.Column(
        [
            ft.Row(
                [
                    ft.TextButton("Sign out", on_click=lambda _: on_sign_out()),
                    ft.TextButton(
                        "Back",
                        icon=ft.Icons.ARROW_BACK,
                        on_click=lambda _: on_back(),
                    ),
                    ft.OutlinedButton(
                        "Save progress",
                        on_click=save_progress,
                    ),
                    create_primary_button("Finish setup", complete),
                ],
                wrap=True,
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        ]
    )
    return _step_frame(
        4,
        "Measurement schedule",
        "Select one or more times using the 12-hour clock.",
        body,
        error,
        on_sign_out,
        on_back,
        "Finish setup",
        complete,
        footer_override=footer,
    )


def _step_frame(
    step: int,
    title: str,
    subtitle: str,
    body: ft.Control,
    error: ft.Text,
    on_sign_out: Callable[[], None],
    on_back: Callable[[], None] | None,
    button_label: str,
    on_continue: Callable[[ft.ControlEvent], None],
    *,
    footer_override: ft.Control | None = None,
    editing=False,
) -> ft.Control:
    if editing:
        subtitle = {1:"Updates your current profile.", 2:"These are your records. Removing an entry is not advice to stop treatment.",
                    3:"New targets apply only to future readings."}[step]
        if step != 1:
            button_label = "Save changes"
    footer = footer_override if footer_override is not None else ft.Row(
        [
            ft.TextButton("Sign out", on_click=lambda _: on_sign_out()),
            *(
                [
                    ft.TextButton(
                        "Back",
                        icon=ft.Icons.ARROW_BACK,
                        on_click=lambda _: on_back(),
                    )
                ]
                if on_back is not None
                else []
            ),
            create_primary_button(button_label, on_continue),
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        wrap=True,
    )
    card = create_card(
        ft.Column(
            [
                create_brand_header(compact=True),
                ft.Container(height=8),
                ft.Row(
                    [
                        ft.Text(
                            f"STEP {step} OF 4",
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color=ACCENT,
                        ),
                        ft.Container(expand=True),
                        ft.Text(f"{step * 25}%", size=14, color=TEXT_SECONDARY),
                    ], visible=not editing,
                ),
                ft.ProgressBar(
                    value=step / 4,
                    color=ACCENT,
                    bgcolor=ACCENT_SOFT,
                    bar_height=5, visible=not editing,
                ),
                ft.Text(
                    title,
                    size=25,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                ft.Text(subtitle, size=14, color=TEXT_SECONDARY),
                body,
                error,
                ft.Divider(color=BORDER),
                footer,
            ],
            spacing=12,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        padding=26,
    )
    return ft.ResponsiveRow(
        [
            ft.Container(
                content=card,
                col={"xs": 12, "sm": 12, "md": 10, "lg": 9},
            )
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        columns=12,
    )


def _entry_section(
    title: str,
    rows: ft.Column,
    on_add: Callable[[ft.ControlEvent], None],
) -> ft.Column:
    return ft.Column(
        [
            ft.Row(
                [
                    ft.Text(
                        title,
                        size=17,
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    ft.Container(expand=True),
                    ft.TextButton("Add", icon=ft.Icons.ADD, on_click=on_add),
                ]
            ),
            rows,
        ],
        spacing=8,
    )


def _target_group(
    title: str, minimum: ft.TextField, maximum: ft.TextField
) -> ft.Column:
    return ft.Column(
        [
            ft.Text(title, size=15, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            ft.ResponsiveRow(
                [
                    ft.Container(content=minimum, col={"xs": 12, "sm": 6}),
                    ft.Container(content=maximum, col={"xs": 12, "sm": 6}),
                ],
                columns=12,
            ),
        ],
        spacing=8,
    )
