"""Smoke tests for the initial development environment and Flet entry point."""

import importlib
from datetime import time
from types import SimpleNamespace

import flet as ft

from pressora.database import initialize_database
from pressora.services.onboarding import OnboardingService
from pressora.ui.application import PressoraApplication


def test_required_dependencies_are_importable() -> None:
    """Verify that each direct runtime and test dependency is installed."""
    for module_name in (
        "argon2",
        "flet",
        "numpy",
        "pandas",
        "sklearn",
        "sqlalchemy",
    ):
        importlib.import_module(module_name)


def test_flet_authentication_onboarding_and_protected_screens_build(
    tmp_path,
) -> None:
    """Build the major Flet screens without launching a desktop window."""

    class TestSessionStorage:
        def __init__(self) -> None:
            self.values: dict[str, object] = {}

        def get(self, key: str) -> object | None:
            return self.values.get(key)

        def set(self, key: str, value: object) -> None:
            self.values[key] = value

        def clear(self) -> None:
            self.values.clear()

    class TestPage:
        def __init__(self) -> None:
            self.title = ""
            self.theme = None
            self.theme_mode = None
            self.bgcolor = None
            self.on_resize = None
            self.session = TestSessionStorage()
            self.controls: list[ft.Control] = []
            self.update_count = 0

        def add(self, *controls: ft.Control) -> None:
            self.controls.extend(controls)

        def update(self) -> None:
            self.update_count += 1

    page = TestPage()
    database = initialize_database(tmp_path / "ui-smoke-test.db")
    try:
        app = PressoraApplication(page, database)  # type: ignore[arg-type]

        assert page.title == "Pressora"
        assert len(page.controls) == 1
        assert isinstance(app._switcher.content, ft.ResponsiveRow)

        app.show_registration()
        assert isinstance(app._switcher.content, ft.ResponsiveRow)
        app._register(
            "smoke.user",
            "a long smoke test passphrase",
            "a long smoke test passphrase",
            ft.Text(),
        )
        assert app.authenticated_session.current_user is not None

        service = OnboardingService(
            database,
            app.authenticated_session.require_user().user_id,
        )
        app._save_personal(
            service,
            "31",
            "Female",
            ft.Text(),
        )
        app._save_history(service, [], [], ft.Text())
        app._save_targets(
            service,
            {
                "systolic_min": 100,
                "systolic_max": 120,
                "diastolic_min": None,
                "diastolic_max": None,
                "heart_rate_min": None,
                "heart_rate_max": None,
            },
            ft.Text(),
        )
        app._complete_onboarding(
            service, 1, [time(8, 0)], ft.Text()
        )
        assert isinstance(app._switcher.content, ft.ResponsiveRow)
        home_controls = list(_walk_controls(app._switcher.content))
        assert any(isinstance(c, ft.TextField) for c in home_controls)
        for step, (label, value) in enumerate(
            (
                ("Systolic blood pressure (mmHg)", "120"),
                ("Diastolic blood pressure (mmHg)", "80"),
                ("Heart rate (bpm)", "72"),
            )
        ):
            entry_controls = list(_walk_controls(app._switcher.content))
            field = next(
                control
                for control in entry_controls
                if isinstance(control, ft.TextField) and control.label == label
            )
            field.value = value
            continue_button = next(
                control
                for control in entry_controls
                if isinstance(control, ft.ElevatedButton)
                and control.text
                == ("Save and compare" if step == 2 else "Continue")
            )
            continue_button.on_click(SimpleNamespace(page=page))
        assert app._switcher.content.review is None
        next(c for c in _walk_controls(app._switcher.content)
             if getattr(c, "text", None) == "My Reading").on_click(None)
        result_controls = list(_walk_controls(app._switcher.content))
        result_text = {
            control.value
            for control in result_controls
            if isinstance(control, ft.Text)
        }
        assert "My Reading" in result_text
        assert any(
            "Clinical safety assessment has not been implemented." in text
            for text in result_text
        )
        app.show_profile()
        assert isinstance(app._switcher.content, ft.ResponsiveRow)
        profile_controls = list(_walk_controls(app._switcher.content))
        profile_content = next(
            control
            for control in profile_controls
            if isinstance(control, ft.Column)
            and control.scroll == ft.ScrollMode.AUTO
        )
        assert profile_content.scroll == ft.ScrollMode.AUTO
        profile_header = next(
            control
            for control in profile_controls
            if isinstance(control, ft.ResponsiveRow)
            and len(control.controls) == 2
            and any(
                isinstance(child, ft.TextButton) and child.text == "Sign out"
                for child in _walk_controls(control)
            )
        )
        assert [
            container.col for container in profile_header.controls
        ] == [{"xs": 12, "md": 8}, {"xs": 12, "md": 4}]
        profile_actions = next(
            control
            for control in profile_controls
            if isinstance(control, ft.ResponsiveRow)
            and len(control.controls) == 2
            and any(
                isinstance(item, ft.OutlinedButton)
                and item.text == "Edit profile"
                for item in _walk_controls(control)
            )
        )
        assert [
            container.col for container in profile_actions.controls
        ] == [{"xs": 12, "sm": 6}, {"xs": 12, "sm": 6}]
        profile_text = {
            control.value
            for control in profile_controls
            if isinstance(control, ft.Text)
        }
        assert "Minimum: 100 mmHg" in profile_text
        assert "Maximum: 120 mmHg" in profile_text
        assert "Minimum: Not specified" in profile_text
        assert "Maximum: Not specified" in profile_text
        assert "Not specified mmHg" not in profile_text
        edit_button = next(
            control
            for control in profile_controls
            if isinstance(control, ft.OutlinedButton)
            and control.text == "Edit profile"
        )
        edit_button.on_click(None)

        edit_controls = list(_walk_controls(app._switcher.content))
        age_field = next(
            control
            for control in edit_controls
            if isinstance(control, ft.TextField) and control.label == "Age"
        )
        sex_dropdown = next(
            control
            for control in edit_controls
            if isinstance(control, ft.Dropdown) and control.label == "Sex"
        )
        assert age_field.value == "31"
        assert sex_dropdown.value == "Female"

        age_field.value = "32"
        sex_dropdown.value = "Male"
        continue_button = next(
            control
            for control in edit_controls
            if isinstance(control, ft.ElevatedButton)
            and control.text == "Continue"
        )
        continue_button.on_click(SimpleNamespace(page=page))
        updated_state = service.get_state()
        assert updated_state.memory is not None
        assert updated_state.memory.profile.age == 32
        assert updated_state.memory.profile.sex == "Male"

        app.logout()
        assert app.authenticated_session.current_user is None
    finally:
        database.close()


def _walk_controls(control: ft.Control):
    yield control
    for child in getattr(control, "controls", ()):
        yield from _walk_controls(child)
    for attribute in ("content", "title", "subtitle", "leading", "trailing"):
        child = getattr(control, attribute, None)
        if isinstance(child, ft.Control):
            yield from _walk_controls(child)
