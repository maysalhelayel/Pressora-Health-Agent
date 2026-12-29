"""Reusable visual tokens and accessible Flet control helpers."""

import flet as ft


BACKGROUND = ft.Colors.SECONDARY_CONTAINER
SURFACE = ft.Colors.SURFACE
TEXT_PRIMARY = ft.Colors.ON_SURFACE
TEXT_SECONDARY = ft.Colors.ON_SURFACE_VARIANT
ACCENT = ACCENT_DARK = ft.Colors.PRIMARY
ACCENT_SOFT = ft.Colors.PRIMARY_CONTAINER
BORDER = ft.Colors.OUTLINE_VARIANT
ERROR = ft.Colors.ERROR
RADIUS, GAP, TOUCH = 24, 12, 48
BODY, CAPTION, TITLE, ICON = 16, 14, 22, 24
PRESS, STEP, HALO, FLOAT = 95, 190, 480, 1900
EASING = ft.AnimationCurve.EASE_IN_OUT
SMALL, WIDE = 360, 820
FOCUS = {ft.ControlState.FOCUSED: ft.BorderSide(2, TEXT_PRIMARY),
         ft.ControlState.DEFAULT: ft.BorderSide(0, "#00000000")}
PANEL_SHADOW = ft.BoxShadow(blur_radius=26, color="#16134C55", offset=ft.Offset(0, 9))
FADE, DRAW = 240, 520
SHADOW = ft.BoxShadow(blur_radius=16, color="#10103642", offset=ft.Offset(0, 5))


def palette(dark=False):
    def pick(light, night):
        return night if dark else light

    return ft.Theme(use_material3=True, color_scheme_seed=pick("#08776F", "#5ED6C4"),
                    color_scheme=ft.ColorScheme(
                        primary=pick("#07736C", "#5ED6C4"),
                        on_primary=pick("#FFFFFF", "#0B2930"),
                        surface=pick("#FFFFFF", "#152E3B"),
                        on_surface=pick("#173B46", "#EDF6F7"),
                        on_surface_variant=pick("#486573", "#B9D3DD"),
                        primary_container=pick("#DCEFEB", "#24434B"),
                        secondary_container=pick("#EFF8F6", "#0C1D29"),
                        outline_variant=pick("#D9E7EA", "#345361"),
                        secondary=pick("#905000", "#FFCA78"),
                        tertiary=pick("#245C9D", "#A5CEFF"),
                    ))


def create_text_field(
    label: str,
    *,
    value: str | None = None,
    hint_text: str | None = None,
    password: bool = False,
    keyboard_type: ft.KeyboardType | None = None,
    expand: bool | int | None = None,
) -> ft.TextField:
    return ft.TextField(
        label=label,
        value=value,
        hint_text=hint_text,
        password=password,
        can_reveal_password=password,
        keyboard_type=keyboard_type,
        filled=True,
        fill_color=SURFACE,
        border_radius=16,
        border_color=BORDER,
        focused_border_color=ACCENT,
        cursor_color=ACCENT,
        text_size=BODY,
        expand=expand,
    )


def create_primary_button(
    text: str,
    on_click,
    *,
    icon: ft.Icons | None = None,
    expand: bool | int | None = None,
) -> ft.ElevatedButton:
    return ft.ElevatedButton(
        text=text,
        icon=icon,
        on_click=on_click,
        height=TOUCH,
        expand=expand,
        style=ft.ButtonStyle(
            bgcolor=ACCENT,
            color=ft.Colors.ON_PRIMARY,
            shape=ft.StadiumBorder(), side=FOCUS, elevation=1,
            text_style=ft.TextStyle(size=BODY, weight=ft.FontWeight.W_600),
        ),
    )


def create_brand_header(*, compact: bool = False) -> ft.Row:
    return ft.Row(
        [
            ft.Container(
                content=ft.Icon(
                    ft.Icons.MONITOR_HEART_OUTLINED,
                    color=ft.Colors.ON_PRIMARY,
                    size=25 if compact else 29,
                ),
                bgcolor=ACCENT,
                border_radius=14,
                padding=10,
            ),
            ft.Column(
                [
                    ft.Text(
                        "Pressora",
                        size=22 if compact else 25,
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    ft.Text(
                        "Personal health, thoughtfully supported",
                        size=12,
                        color=TEXT_SECONDARY,
                    ),
                ],
                spacing=1,
                expand=True,
            ),
        ],
        spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def create_error_text() -> ft.Text:
    return ft.Text(value="", color=ERROR, size=CAPTION, selectable=True)


def create_card(content: ft.Control, *, padding: int = 20) -> ft.Container:
    return ft.Container(
        content=content,
        padding=padding,
        bgcolor=SURFACE, shadow=PANEL_SHADOW,
        border=ft.border.all(1, BORDER),
        border_radius=RADIUS,
    )
