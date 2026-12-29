"""Flet smoke tests for the measurement prototype screens."""

from datetime import datetime, time, timezone
from types import SimpleNamespace

import flet as ft
import pytest

from pressora import app
from pressora.agent.patient_memory import PatientMemory
from pressora.database import initialize_database
from pressora.database.repositories import PatientProfileRepository
from pressora.services.authentication import AuthenticationService
from pressora.services.onboarding import OnboardingService

from pressora.agent.data_models import (
    EvaluationStatus,
    MeasurementEvaluationResult,
    MeasurementMetric,
    MetricEvaluation,
    RuleTrace,
    TargetCompleteness,
    TargetRange,
)
from pressora.agent.measurement_evaluation import RULE_VERSION
from pressora.ui.home_screens import HomeScreen
from pressora.ui.measurement_screens import (
    build_measurement_entry_screen,
    build_measurement_result_screen,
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


def _find(
    screen: ft.Control,
    control_type: type[ft.Control],
    *,
    label: str | None = None,
    text: str | None = None,
) -> ft.Control:
    for control in _walk_controls(screen):
        if not isinstance(control, control_type):
            continue
        if label is not None and getattr(control, "label", None) != label:
            continue
        if text is not None and getattr(control, "text", None) != text:
            continue
        return control
    raise AssertionError(f"Could not find {control_type.__name__}.")


def test_home_opens_directly_and_can_resume_after_deferral():
    home = HomeScreen(FakePage(), "example", lambda *_: None, lambda: None,
                      lambda: None, lambda: None, {"reduced": False})
    assert _find(home, ft.TextField).value == ""
    _find(home, ft.TextButton, text="Not now").on_click(None)
    _find(home, ft.ElevatedButton, text="Record measurement").on_click(None)
    assert _find(home, ft.TextField).value == ""


def test_measurement_wizard_validates_steps_and_submits_three_values() -> None:
    page = FakePage()
    submitted = []
    screen = build_measurement_entry_screen(
        page,
        lambda measurement, error: submitted.append((measurement, error.value)),
        lambda: None,
        lambda: None,
    )

    systolic = _find(
        screen, ft.TextField, label="Systolic blood pressure (mmHg)"
    )
    systolic.value = "120"
    _find(screen, ft.ElevatedButton, text="Continue").on_click(
        SimpleNamespace(page=page)
    )
    diastolic = _find(screen, ft.TextField, label="Diastolic blood pressure (mmHg)")
    diastolic.value = "80"
    _find(screen, ft.ElevatedButton, text="Continue").on_click(
        SimpleNamespace(page=page)
    )
    heart_rate = _find(screen, ft.TextField, label="Heart rate (bpm)")
    heart_rate.value = "not numeric"
    _find(screen, ft.ElevatedButton, text="Save and compare").on_click(
        SimpleNamespace(page=page)
    )

    assert submitted == []
    error = next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Text) and control.color == ERROR
    )
    assert "must be numeric" in error.value

    heart_rate.value = "72"
    _find(screen, ft.ElevatedButton, text="Save and compare").on_click(
        SimpleNamespace(page=page)
    )

    assert len(submitted) == 1
    measurement, error_message = submitted[0]
    assert (measurement.systolic, measurement.diastolic, measurement.heart_rate) == (
        "120",
        "80",
        "72",
    )
    assert error_message == ""


def test_measurement_wizard_back_and_cancel_actions() -> None:
    page = FakePage()
    actions: list[str] = []
    submitted = []
    screen = build_measurement_entry_screen(
        page,
        lambda measurement, error: submitted.append((measurement, error.value)),
        lambda: actions.append("back"),
        lambda: actions.append("cancel"),
    )

    _find(screen, ft.OutlinedButton, text="Cancel").on_click(None)
    assert actions == ["cancel"]

    systolic = _find(
        screen, ft.TextField, label="Systolic blood pressure (mmHg)"
    )
    systolic.value = "120"
    _find(screen, ft.ElevatedButton, text="Continue").on_click(
        SimpleNamespace(page=page)
    )
    _find(screen, ft.OutlinedButton, text="Back").on_click(
        SimpleNamespace(page=page)
    )
    assert (
        _find(screen, ft.TextField, label="Systolic blood pressure (mmHg)").value
        == "120"
    )


def test_result_screen_shows_comparison_without_rule_trace() -> None:
    metrics = {
        metric: MetricEvaluation(
            metric=metric,
            value=value,
            target=target,
            status=status,
            rule_identifier=rule,
            explanation=explanation,
            target_complete=target.is_complete,
        )
        for metric, value, target, status, rule, explanation in (
            (
                MeasurementMetric.SYSTOLIC,
                120,
                TargetRange(110, 130),
                EvaluationStatus.WITHIN_TARGET,
                "TARGET_WITHIN_RANGE",
                "Systolic comparison explanation.",
            ),
            (
                MeasurementMetric.DIASTOLIC,
                80,
                TargetRange(),
                EvaluationStatus.TARGET_NOT_SPECIFIED,
                "TARGET_MISSING",
                "Diastolic comparison explanation.",
            ),
            (
                MeasurementMetric.HEART_RATE,
                72,
                TargetRange(maximum=100),
                EvaluationStatus.WITHIN_SPECIFIED_BOUND,
                "TARGET_WITHIN_AVAILABLE_BOUND",
                "Heart rate comparison explanation.",
            ),
        )
    }
    result = MeasurementEvaluationResult(
        patient_id=1,
        systolic=metrics[MeasurementMetric.SYSTOLIC],
        diastolic=metrics[MeasurementMetric.DIASTOLIC],
        heart_rate=metrics[MeasurementMetric.HEART_RATE],
        applied_rules=tuple(
            RuleTrace(metric, item.rule_identifier, "comparison", item.explanation)
            for metric, item in metrics.items()
        ),
        target_completeness=TargetCompleteness(
            systolic=True,
            diastolic=False,
            heart_rate=False,
        ),
        evaluated_at=datetime.now(timezone.utc),
        rule_version=RULE_VERSION,
        measurement_id=12,
    )
    screen = build_measurement_result_screen(result, lambda: None)
    rendered_text = {
        control.value
        for control in _walk_controls(screen)
        if isinstance(control, ft.Text)
    }

    assert "Within your target" in rendered_text
    assert not any(t.startswith("Applied rule:") for t in rendered_text)
    assert any(
        "Clinical safety assessment has not been implemented." in text
        for text in rendered_text
    )
    assert not any(
        text.casefold().startswith(("status: safe", "status: normal", "status: critical"))
        for text in rendered_text
    )


@pytest.mark.parametrize("with_systolic", [True, False])
def test_authenticated_measurement_flow(tmp_path, monkeypatch, with_systolic):
    database = initialize_database(tmp_path / "synthetic.db")
    monkeypatch.setattr(app, "_get_default_database", lambda: database)
    try:
        password = "synthetic test passphrase"
        user = AuthenticationService(database).register("phase04", password)
        setup = OnboardingService(database, user.user_id)
        setup.save_personal_information(age=40, sex="Female")
        setup.save_medical_history(conditions=[], medications=[])
        setup.save_health_targets(
            systolic_min=100 if with_systolic else None,
            systolic_max=120 if with_systolic else None,
            diastolic_min=None,
            diastolic_max=None,
            heart_rate_min=None,
            heart_rate_max=None,
        )
        setup.complete_onboarding(
            required_daily_frequency=1, scheduled_times=[time(8)]
        )
        storage = {}
        roots = []
        page = SimpleNamespace(
            add=roots.append,
            update=lambda: None,
            session=SimpleNamespace(
                set=storage.__setitem__, get=storage.get, clear=storage.clear
            ),
        )
        app.main(page)
        root = roots[0]
        assert root.content.scroll == ft.ScrollMode.AUTO

        def click(text):
            _find(root, ft.ElevatedButton, text=text).on_click(SimpleNamespace(page=page))

        _find(root, ft.TextField, label="Username").value = user.username
        _find(root, ft.TextField, label="Password").value = password
        click("Sign in")
        assert _find(root, ft.ElevatedButton, text="1")
        for label, value, action in [
            ("Systolic blood pressure (mmHg)", "118", "Continue"),
            ("Diastolic blood pressure (mmHg)", "80", "Continue"),
            ("Heart rate (bpm)", "75", "Save and compare"),
        ]:
            _find(root, ft.TextField, label=label).value = value
            click(action)

        click("My Reading")
        texts = [c.value for c in _walk_controls(root) if isinstance(c, ft.Text)]
        missing = "TARGET_NOT_SPECIFIED"
        expected = ["WITHIN_TARGET" if with_systolic else missing, missing, missing]
        assert texts.count("No target set") == expected.count(missing)
        assert ("Within your target" in texts) == with_systolic
        assert not any(t.startswith("Status:") for t in texts)
        with database.session_scope() as session:
            profile, = PatientProfileRepository(session, user.user_id).list_for_user()
            memory = PatientMemory(session, user.user_id).get_dynamic_memory(profile.id)
            reading, = memory.measurements
            saved, = memory.measurement_evaluations
            result = saved.result
            assert reading.measurement_id == result.measurement_id
            assert (reading.systolic, reading.diastolic, reading.heart_rate) == (118, 80, 75)
            metrics = [result.systolic, result.diastolic, result.heart_rate]
            assert [m.status.value for m in metrics] == expected
            for metric in metrics:
                assert metric.explanation and metric.explanation not in texts
                assert f"Applied rule: {metric.rule_identifier}" not in texts
        click("Back to home")
        assert _find(root, ft.ElevatedButton, text="My Reading")
        _find(root, ft.TextButton, text="New Reading").on_click(None)
        assert _find(root, ft.TextField).value == ""
    finally:
        database.close()


def test_circular_keypad_edits_validates_and_preserves_readings() -> None:
    submitted = []
    screen = build_measurement_entry_screen(
        FakePage(),
        lambda reading, _: submitted.append(reading),
        lambda: None,
        lambda: None,
    )

    def press(text):
        _find(screen, ft.ElevatedButton, text=text).on_click(None)

    keys = [
        control for control in _walk_controls(screen)
        if isinstance(control, ft.ElevatedButton) and control.width == control.height
    ]
    assert [button.text for button in keys] == [*"123456789", "C", "0", None]
    assert all(button.width >= 48 for button in keys)
    assert all(
        isinstance(button.style.shape[ft.ControlState.DEFAULT], ft.CircleBorder)
        for button in keys
    )
    press("0")
    press("Continue")
    error = next(
        c for c in _walk_controls(screen) if isinstance(c, ft.Text) and c.color == ERROR
    )
    assert error.value and not submitted
    press("C")
    assert not error.value
    assert _find(screen, ft.TextField).value == ""
    for digit in "119":
        press(digit)
    keys[-1].on_click(None)
    assert _find(screen, ft.TextField).value == "11"
    press("8")
    press("Continue")
    press("8")
    _find(screen, ft.OutlinedButton, text="Back").on_click(None)
    assert _find(screen, ft.TextField).value == "118"
    press("Continue")
    assert _find(screen, ft.TextField).value == "8"
    press("0")
    press("Continue")
    press("7")
    press("5")
    press("Save and compare")
    reading, = submitted
    assert (reading.systolic, reading.diastolic, reading.heart_rate) == ("118", "80", "75")
