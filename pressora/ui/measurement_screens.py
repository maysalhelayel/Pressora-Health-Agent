"""Flet screens for prototype measurement entry and target comparison."""

from collections.abc import Callable

import flet as ft

from pressora.agent.data_models import (
    MeasurementEvaluationResult,
    MeasurementInput,
    MeasurementMetric,
    needs_entry_check,
)
from pressora.agent.perception import validate_measurement_value, validate_pressure_pair
from pressora.agent.reasoning import ReasoningResult
from pressora.ui.expressions import Interaction
from pressora.ui.measurement_controls import (
    Reveal,
    floating_panel,
    measurement_display,
    numeric_keypad,
)
from pressora.ui.theme import (
    BORDER,
    ACCENT,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    create_error_text,
)


def build_measurement_entry_screen(
    page: ft.Page,
    on_submit: Callable[[MeasurementInput, ft.Text], None],
    on_back: Callable[[], None],
    on_cancel: Callable[[], None],
    *,
    prompt=None,
    express=None,
    reduced=lambda: False,
) -> ft.Control:
    metrics = (
        MeasurementMetric.SYSTOLIC,
        MeasurementMetric.DIASTOLIC,
        MeasurementMetric.HEART_RATE,
    )
    values: dict[MeasurementMetric, str] = {}
    step_index = 0
    submitting = False
    error = create_error_text()
    content = ft.Column(
        spacing=4, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH
    )
    field: ft.TextField
    pending: str | None = None
    confirm: ft.OutlinedButton

    def clear_check():
        nonlocal pending
        pending = None
        confirm.visible = False

    def enter(key: str) -> None:
        if submitting:
            return
        clear_check()
        current = field.value or ""
        if key == "Backspace":
            field.value = current[:-1]
        elif key == "C":
            field.value = ""
        else:
            field.value = current + key
        error.value = ""
        error.visible = False
        if express:
            express(Interaction.ANSWER)
        page.update()

    keypad = numeric_keypad(enter, reduced)

    def render_step(*, update_page: bool = True) -> None:
        nonlocal step_index, field, confirm
        metric = metrics[step_index]
        field = measurement_display(metric, values.get(metric, ""))

        if prompt:
            prompt(step_index)
        error.visible = bool(error.value)

        def typed(_):
            clear_check()
            error.value = ""
            error.visible = False
            if express:
                express(Interaction.ANSWER)
            page.update()

        field.on_change = typed

        current_field = field

        def go_back(_: ft.ControlEvent) -> None:
            nonlocal step_index
            if current_field is not field or submitting:
                return
            values[metric] = field.value or ""
            if step_index == 0:
                on_back()
                return
            step_index -= 1
            error.value = ""
            render_step()

        def continue_step(_: ft.ControlEvent, *, confirmed=False) -> None:
            nonlocal step_index, pending, submitting
            if current_field is not field or submitting:
                return
            current_value = field.value or ""
            values[metric] = current_value
            normalized, issue = validate_measurement_value(current_value, metric)
            if issue is None and metric == MeasurementMetric.DIASTOLIC:
                systolic, issue = validate_measurement_value(
                    values[MeasurementMetric.SYSTOLIC], MeasurementMetric.SYSTOLIC
                )
                if issue is None:
                    issue = validate_pressure_pair(systolic, normalized)
            if issue is not None:
                clear_check()
                error.value = issue.message
                error.visible = True
                if express:
                    express(Interaction.CORRECT)
                page.update()
                return
            if normalized is not None and (
                needs_entry_check(normalized) or not current_value.strip().isdecimal()
            ) and not (confirmed and current_value == pending):
                pending = current_value
                error.value = (
                    f"Check the entry against the device display: {normalized} {metric.unit}. "
                    "Edit the value or confirm it to proceed."
                )
                error.visible = confirm.visible = True
                if express:
                    express(Interaction.CLARIFY)
                page.update()
                return
            clear_check()
            error.value = ""
            if step_index < len(metrics) - 1:
                step_index += 1
                render_step()
                return
            error.visible = True
            submitting = True
            try:
                on_submit(
                    MeasurementInput(
                        systolic=values[MeasurementMetric.SYSTOLIC],
                        diastolic=values[MeasurementMetric.DIASTOLIC],
                        heart_rate=values[MeasurementMetric.HEART_RATE],
                    ),
                    error,
                )
            finally:
                submitting = False

        confirm = ft.OutlinedButton(
            "Confirm device reading", visible=False, height=48,
            on_click=lambda e: continue_step(e, confirmed=True),
        )
        clear_check()
        field.on_submit = continue_step
        last = step_index == len(metrics) - 1
        navigation = ft.ButtonStyle(
            side=ft.BorderSide(0, "#00000000"), color=ACCENT,
            padding=ft.padding.symmetric(horizontal=10),
        )
        stage = ft.Column([
            *([] if prompt else [ft.Text(metric.label, size=20, color=TEXT_PRIMARY)]),
            field,
        ], tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        content.controls = [
            ft.Row(
                [
                    ft.OutlinedButton("Back", on_click=go_back, height=48, style=navigation),
                    ft.Text(
                        f"{step_index + 1} / {len(metrics)}",
                        size=14, weight=ft.FontWeight.W_600, color=TEXT_SECONDARY,
                        semantics_label=f"Step {step_index + 1} of {len(metrics)}",
                    ),
                    ft.OutlinedButton(
                        "Cancel", on_click=lambda _: on_cancel(), height=48, style=navigation
                    ),
                ],
                spacing=2, wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Row([
                ft.Container(
                    height=4, expand=True, border_radius=2,
                    bgcolor=ACCENT if i <= step_index else BORDER,
                )
                for i in range(len(metrics))
            ], spacing=6),
            ft.Container(content=stage if reduced() else Reveal(stage, stage=True),
                         padding=ft.padding.only(top=6)),
            error,
            confirm,
            keypad,
            ft.ElevatedButton(
                "Save and compare" if last else "Continue",
                icon=ft.Icons.CHECK if last else ft.Icons.ARROW_FORWARD,
                on_click=continue_step, height=54,
                style=ft.ButtonStyle(
                    bgcolor=ACCENT, color=ft.Colors.ON_PRIMARY, shape=ft.StadiumBorder(),
                    elevation=2, shadow_color="#50147D83",
                    text_style=ft.TextStyle(size=16, weight=ft.FontWeight.W_600),
                ),
            ),
        ]
        if update_page:
            page.update()

    render_step(update_page=False)
    return content if prompt else floating_panel(content)


def build_measurement_result_screen(
    result: MeasurementEvaluationResult,
    on_done: Callable[[], None],
    *, embedded=False, reasoning: ReasoningResult | None = None, prefs=None, routes=None, robot=None, safety=None,
) -> ft.Control:
    from pressora.ui.reading import reading_screen

    return reading_screen(result, on_done, reasoning, prefs, routes, robot, safety)
