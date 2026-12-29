"""Login and registration screens built only from Flet controls."""

from collections.abc import Callable

import flet as ft

from pressora.ui.companion import Companion
from pressora.ui.theme import (
    ACCENT_SOFT,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    create_brand_header,
    create_card,
    create_error_text,
    create_primary_button,
    create_text_field,
)


def build_login_screen(
    on_login: Callable[[str, str, ft.Text], None],
    on_register: Callable[[], None],
    initial_error: str = "",
) -> ft.Control:
    username = create_text_field("Username", hint_text="Your username")
    password = create_text_field(
        "Password", password=True, hint_text="Your password"
    )
    error = create_error_text()
    error.value = initial_error

    card = create_card(
        ft.Column(
            [
                create_brand_header(),
                Companion(108, reduced=True),
                ft.Text(
                    "Welcome back",
                    size=27,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                ft.Text(
                    "Sign in to continue to your personal health space.",
                    size=14,
                    color=TEXT_SECONDARY,
                ),
                ft.Container(height=8),
                username,
                password,
                error,
                create_primary_button(
                    "Sign in",
                    lambda _: on_login(
                        username.value or "", password.value or "", error
                    ),
                    expand=True,
                ),
                ft.Row(
                    [
                        ft.Text("New to Pressora?", color=TEXT_SECONDARY, size=13),
                        ft.TextButton(
                            "Create an account",
                            on_click=lambda _: on_register(),
                            style=ft.ButtonStyle(color=TEXT_PRIMARY),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=4, wrap=True,
                ),
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.LOCK_OUTLINE, color=TEXT_SECONDARY, size=15
                            ),
                            ft.Text(
                                "Your account stays on this device.",
                                size=13, expand=True,
                                color=TEXT_SECONDARY,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=8,
                    ),
                    bgcolor=ACCENT_SOFT,
                    border_radius=12,
                    padding=12,
                ),
            ],
            spacing=14,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
    )
    return _responsive_panel(card)


def build_registration_screen(
    on_register: Callable[[str, str, str, ft.Text], None],
    on_login: Callable[[], None],
) -> ft.Control:
    username = create_text_field("Username", hint_text="3–30 letters, numbers, . _ -")
    password = create_text_field(
        "Password",
        password=True,
        hint_text="At least 12 characters",
    )
    confirmation = create_text_field("Confirm password", password=True)
    error = create_error_text()

    card = create_card(
        ft.Column(
            [
                create_brand_header(),
                Companion(80, reduced=True),
                ft.Text(
                    "Create your account",
                    size=26,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                ft.Text(
                    "Use a memorable username and a strong passphrase.",
                    size=14,
                    color=TEXT_SECONDARY,
                ),
                username,
                password,
                confirmation,
                error,
                create_primary_button(
                    "Create account",
                    lambda _: on_register(
                        username.value or "",
                        password.value or "",
                        confirmation.value or "",
                        error,
                    ),
                    expand=True,
                ),
                ft.Row(
                    [
                        ft.Text("Already registered?", color=TEXT_SECONDARY, size=13),
                        ft.TextButton(
                            "Back to sign in",
                            on_click=lambda _: on_login(),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=4, wrap=True,
                ),
            ],
            spacing=14,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
    )
    return _responsive_panel(card)


def _responsive_panel(card: ft.Control) -> ft.ResponsiveRow:
    return ft.ResponsiveRow(
        [
            ft.Container(
                content=card,
                col={"xs": 12, "sm": 10, "md": 7, "lg": 6},
            )
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        columns=12,
    )
