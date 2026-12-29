"""Native Flet controls for the measurement session."""

from collections.abc import Callable

import flet as ft

from pressora.agent.data_models import MeasurementMetric
from pressora.ui.theme import (
    ACCENT, ACCENT_DARK, ACCENT_SOFT, BACKGROUND, BORDER, TEXT_PRIMARY, TEXT_SECONDARY, FOCUS, PRESS, STEP, PANEL_SHADOW,
)


class Reveal(ft.Container):
    """Slide a newly mounted panel or stage into place."""

    def __init__(self, content: ft.Control, *, stage: bool = False):
        duration = STEP if stage else 300
        motion = ft.Animation(duration, ft.AnimationCurve.EASE_OUT_CUBIC)
        super().__init__(
            content=content,
            opacity=0,
            offset=ft.Offset(0.04, 0) if stage else ft.Offset(0, 0.045),
            animate_offset=motion,
            animate_opacity=motion,
        )

    def did_mount(self):
        self.opacity = 1
        self.offset = ft.Offset(0, 0)
        self.update()


def floating_panel(body: ft.Control) -> ft.Container:
    from pressora.ui.companion import Companion

    companion = Companion(96, reduced=True)
    panel = glass_card(body)
    return ft.Container(
        alignment=ft.alignment.top_center,
        padding=ft.padding.only(bottom=26),
        content=Reveal(ft.Column(
            [companion, panel], tight=True, spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )),
    )


def glass_card(body):
    return ft.Container(
        content=body,
        width=398,
        padding=ft.padding.symmetric(horizontal=16, vertical=14),
        border_radius=34,
        border=ft.border.all(1, BORDER),
        bgcolor=ft.Colors.SURFACE,
        shadow=PANEL_SHADOW,
    )


def measurement_display(metric: MeasurementMetric, value: str) -> ft.TextField:
    return ft.TextField(
        label=f"{metric.label} ({metric.unit})",
        label_style=ft.TextStyle(size=15, color=TEXT_SECONDARY),
        value=value,
        text_align=ft.TextAlign.CENTER,
        text_size=44,
        text_style=ft.TextStyle(weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
        suffix_text=metric.unit,
        suffix_style=ft.TextStyle(size=15, color=ACCENT_DARK),
        keyboard_type=ft.KeyboardType.NUMBER,
        cursor_color=ACCENT,
        filled=True,
        bgcolor=BACKGROUND,
        border_radius=22,
        border_color=BORDER,
        focused_border_color=ACCENT,
        content_padding=ft.padding.symmetric(horizontal=14, vertical=12),
    )


def circular_key(key: str, enter: Callable[[str], None], reduced=lambda: False) -> ft.ElevatedButton:
    special = not key.isdigit()
    hovered = False

    def hover(event):
        nonlocal hovered
        hovered = event.data == "true"
        button.scale = 1.035 if hovered and not reduced() else 1
        button.update()

    def click(_):
        button.scale = 1 if reduced() else 0.93
        enter(key)

    def release(_):
        if button.scale == 0.93:
            button.scale = 1.035 if hovered else 1
            button.update()

    button = ft.ElevatedButton(
        text=key if key != "Backspace" else None,
        content=ft.Icon(ft.Icons.BACKSPACE_OUTLINED, size=22, color=ACCENT_DARK)
        if key == "Backspace" else None,
        tooltip={"C": "Clear reading", "Backspace": "Delete last digit"}.get(key),
        height=56, width=56,
        scale=1,
        animate_scale=ft.Animation(0 if reduced() else PRESS, ft.AnimationCurve.EASE_OUT),
        on_hover=hover, on_click=click, on_animation_end=release,
        style=ft.ButtonStyle(
            shape=ft.CircleBorder(), side=FOCUS, padding=0,
            color=ACCENT_DARK if special else TEXT_PRIMARY,
            bgcolor=ACCENT_SOFT if special else BACKGROUND,
            overlay_color={
                ft.ControlState.PRESSED: "#35147D83",
                ft.ControlState.HOVERED: "#16147D83",
                ft.ControlState.FOCUSED: "#28147D83",
            },
            elevation={ft.ControlState.DEFAULT: 2, ft.ControlState.PRESSED: 0},
            surface_tint_color="#00000000", shadow_color="#40183247",
            text_style=ft.TextStyle(size=22 if special else 25, weight=ft.FontWeight.W_500),
            animation_duration=0 if reduced() else PRESS,
        ),
    )
    return button


def numeric_keypad(enter: Callable[[str], None], reduced=lambda: False) -> ft.Column:
    rows = ("123", "456", "789", ("C", "0", "Backspace"))
    return ft.Column([
        ft.Row(
            [circular_key(key, enter, reduced) for key in keys],
            alignment=ft.MainAxisAlignment.SPACE_EVENLY, spacing=0,
        )
        for keys in rows
    ], tight=True, spacing=8)
