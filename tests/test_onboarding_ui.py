"""UI validation tests for structured onboarding controls."""

from datetime import time
from types import SimpleNamespace

import flet as ft

from pressora.services.onboarding import OnboardingState, SEX_OPTIONS
from pressora.ui.onboarding_screens import (
    build_personal_step,
    build_schedule_step,
    build_targets_step,
)
from pressora.ui.theme import ERROR


class FakePage:
    def __init__(self) -> None:
        self.update_count = 0

    def update(self) -> None:
        self.update_count += 1


def _walk_controls(control: ft.Control):
    yield control
    for child in getattr(control, "controls", ()):
        yield from _walk_controls(child)
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        yield from _walk_controls(content)


def test_personal_step_uses_a_fixed_sex_selection() -> None:
    page = FakePage()
    continued: list[str] = []
    screen = build_personal_step(
        OnboardingState(1, False, None, None),
        lambda _age, sex, _error: continued.append(sex),
        lambda: None,
    )
    controls = list(_walk_controls(screen))
    dropdowns = [
        control for control in controls if isinstance(control, ft.Dropdown)
    ]
    error = next(
        control
        for control in controls
        if isinstance(control, ft.Text) and control.color == ERROR
    )
    continue_button = next(
        control
        for control in controls
        if isinstance(control, ft.ElevatedButton) and control.text == "Continue"
    )

    assert len(dropdowns) == 1
    assert [option.key for option in dropdowns[0].options] == list(SEX_OPTIONS)
    assert dropdowns[0].value is None

    continue_button.on_click(SimpleNamespace(page=page))
    assert continued == []
    assert error.value == "Choose a sex option from the list."


def test_targets_step_accepts_empty_and_partial_values() -> None:
    page = FakePage()
    continued: list[dict[str, int | None]] = []
    screen = build_targets_step(
        OnboardingState(3, False, None, None),
        lambda values, _error: continued.append(values),
        lambda: None,
        lambda: None,
    )
    controls = list(_walk_controls(screen))
    error = next(
        control
        for control in controls
        if isinstance(control, ft.Text) and control.color == ERROR
    )
    continue_button = next(
        control
        for control in controls
        if isinstance(control, ft.ElevatedButton)
        and control.text == "Save and continue"
    )
    systolic_min = next(
        control
        for control in controls
        if isinstance(control, ft.TextField)
        and control.label == "Minimum systolic"
    )

    continue_button.on_click(SimpleNamespace(page=page))
    assert not error.value
    assert len(continued) == 1
    assert len(continued[0]) == 6
    assert all(value is None for value in continued.pop().values())

    systolic_min.value = "100"
    continue_button.on_click(SimpleNamespace(page=page))
    assert continued[0]["systolic_min"] == 100
    assert continued[0]["diastolic_min"] is None
    assert continued[0]["heart_rate_max"] is None


def test_schedule_uses_hour_and_am_pm_selectors_without_frequency_input() -> None:
    page = FakePage()
    completed: list[tuple[int, list[time]]] = []
    screen = build_schedule_step(
        OnboardingState(4, False, None, None),
        page,  # type: ignore[arg-type]
        lambda frequency, times, _error: completed.append((frequency, times)),
        lambda _frequency, _times, _error: None,
        lambda: None,
        lambda: None,
    )
    controls = list(_walk_controls(screen))
    error = next(
        control
        for control in controls
        if isinstance(control, ft.Text) and control.color == ERROR
    )
    add_time = next(
        control
        for control in controls
        if isinstance(control, ft.TextButton)
        and control.text == "Add a time"
    )
    finish = next(
        control
        for control in controls
        if isinstance(control, ft.ElevatedButton)
        and control.text == "Finish setup"
    )
    hour_fields = [
        control
        for control in controls
        if isinstance(control, ft.Dropdown) and control.label == "Hour"
    ]
    period_fields = [
        control
        for control in controls
        if isinstance(control, ft.Dropdown) and control.label == "AM/PM"
    ]
    assert not any(isinstance(control, ft.TextField) for control in controls)
    assert len(hour_fields) == 1
    assert len(period_fields) == 1
    assert [option.key for option in hour_fields[0].options] == [
        str(hour) for hour in range(1, 13)
    ]
    assert [option.key for option in period_fields[0].options] == ["AM", "PM"]

    finish.on_click(SimpleNamespace(page=page))
    assert completed == []
    assert error.value == "Add at least one measurement time to continue."

    hour_fields[0].value = "8"
    hour_fields[0].on_change(None)
    finish.on_click(SimpleNamespace(page=page))
    assert completed == []
    assert error.value == "Choose both an hour and AM/PM for each time."

    period_fields[0].value = "AM"
    period_fields[0].on_change(None)
    finish.on_click(SimpleNamespace(page=page))
    assert completed == [(1, [time(8, 0)])]

    completed.clear()
    add_time.on_click(None)
    updated_hours = [
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Dropdown) and control.label == "Hour"
    ]
    updated_periods = [
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Dropdown) and control.label == "AM/PM"
    ]
    assert len(updated_hours) == 2
    assert len(updated_periods) == 2
    updated_hours[1].value = "8"
    updated_periods[1].value = "AM"

    finish.on_click(SimpleNamespace(page=page))
    assert completed == []
    assert error.value == "Measurement times must not contain duplicates."

    updated_periods[1].value = "PM"
    updated_periods[1].on_change(None)
    finish.on_click(SimpleNamespace(page=page))
    assert completed == [
        (2, [time(8, 0), time(20, 0)])
    ]
