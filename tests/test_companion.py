"""Session, navigation and write boundaries of the Phase 05A home."""

from datetime import time
from types import SimpleNamespace

import flet as ft
import pytest
from sqlalchemy import select

from pressora.database import initialize_database
from pressora.database.models import Measurement, MeasurementEvaluation, PatternRecord, ScheduleRevisionRecord
from pressora.services.authentication import AuthenticationService
from pressora.services.onboarding import OnboardingService
from pressora.ui.application import PressoraApplication
from pressora.ui.companion import Companion, Expression, InteractionPanel
from pressora.ui.home_screens import HomeScreen


def walk(control):
    yield control
    for child in getattr(control, "controls", ()):
        yield from walk(child)
    if isinstance(getattr(control, "content", None), ft.Control):
        yield from walk(control.content)


def button(screen, label):
    return next(c for c in walk(screen)
                if label in (getattr(c, "text", None), getattr(c, "tooltip", None)))


def click(screen, *labels):
    for label in labels:
        button(screen, label).on_click(None)


@pytest.fixture
def client(tmp_path):
    db = initialize_database(tmp_path / "robot.db")
    storage = {}
    page = SimpleNamespace(
        width=390, update=lambda: None, add=lambda _: None,
        session=SimpleNamespace(set=storage.__setitem__, get=storage.get, clear=storage.clear),
    )
    controller = PressoraApplication(page, db)
    password = "temporary demonstration password"
    user = AuthenticationService(db).register("mira", password)
    controller._login(user.username, password, ft.Text())
    assert not isinstance(controller._switcher.content, HomeScreen)
    controller.show_home()
    assert not isinstance(controller._switcher.content, HomeScreen)
    setup = OnboardingService(db, user.user_id)
    setup.save_personal_information(age=31, sex="Female")
    setup.save_medical_history(conditions=[], medications=[])
    setup.save_health_targets(systolic_min=100, systolic_max=120, diastolic_min=None,
                              diastolic_max=None, heart_rate_min=None, heart_rate_max=None)
    controller._complete_onboarding(setup, 1, [time(8)], ft.Text())
    assert isinstance(controller._switcher.content, HomeScreen)
    controller.logout()
    controller._login(user.username, password, ft.Text())
    try:
        yield controller
    finally:
        db.close()


def field(home):
    return next(c for c in walk(home) if isinstance(c, ft.TextField))


def assert_clean(client):
    with client.database.session_scope() as session:
        for model in (Measurement, MeasurementEvaluation, PatternRecord):
            assert session.scalar(select(model)) is None
        assert len(session.scalars(select(ScheduleRevisionRecord)).all()) == 1


@pytest.mark.parametrize("action", ["Not now", "Cancel"])
def test_entry_and_discard(client, action):
    home = client._switcher.content
    assert isinstance(home, HomeScreen)
    assert home.robot.state == Expression.GREETING
    assert "systolic" in home.words.content.value
    assert field(home).value == ""
    assert all(button(home, str(i)) for i in range(10))
    assert_clean(client)
    click(home, "1", "1", "8", "Continue", "8", action)
    assert home.robot.state == Expression.IDLE
    assert not any(isinstance(c, ft.TextField) for c in walk(home))
    click(home, "Record measurement")
    assert field(home).value == ""
    assert_clean(client)


def test_robot_and_keyboard_input(client):
    home = client._switcher.content
    robot = home.robot
    click(home, "Continue")
    assert robot.state == Expression.CONCERNED
    field(home).value = "118"
    field(home).on_change(None)
    assert robot.state == Expression.LISTENING
    field(home).on_submit(None)
    assert robot.state == Expression.ASKING
    assert "diastolic" in home.words.content.value
    click(home, "8", "0", "Back")
    assert field(home).value == "118"
    click(home, "Continue")
    assert field(home).value == "80"
    click(home, "Continue")
    assert "heart rate" in home.words.content.value
    assert robot.state == Expression.ENCOURAGING
    click(home, "7", "5")
    save = button(home, "Save and compare")
    save.on_click(None)
    assert home.robot is robot and robot.state == Expression.LEARNING
    save.on_click(None)
    with client.database.session_scope() as session:
        reading, = session.scalars(select(Measurement)).all()
        assert (reading.systolic, reading.diastolic, reading.heart_rate) == (118, 80, 75)
    click(home, "Health patterns")
    click(client._switcher.content, "History")
    assert any(isinstance(c, ft.Text) and "118/80" in c.value
               for c in walk(client._switcher.content))


def test_navigation_and_stale_submit(client):
    home = client._switcher.content
    click(home, "Health profile")
    assert button(client._switcher.content, "Edit profile")
    client.show_home()
    home = client._switcher.content
    click(home, "2", "Continue", "1", "Continue", "3")
    save = button(home, "Save and compare")
    click(home, "Sign out")
    save.on_click(None)
    client.show_home()
    assert button(client._switcher.content, "Sign in")
    assert_clean(client)


def test_resize_and_reduced_motion(client):
    home = client._switcher.content
    click(home, "1", "Reduce motion")
    assert home.robot.reduced
    assert home.words.duration == 0
    client.page.width = 1200
    client.page.on_resized(None)
    assert home.robot.height == 310 and field(home).value == "1"
    click(home, "Enable motion")
    assert not home.robot.reduced


def test_visual_states_and_presentation_only_choices():
    robot = Companion()
    for state in Expression:
        robot.express(state)
        assert robot.state == state
    choices = []
    panel = InteractionPanel()
    panel.yes_no(choices.append)
    click(panel, "Yes")
    assert choices == ["Yes"]
    panel.processing()
    assert isinstance(panel.content, ft.ProgressRing)


@pytest.mark.parametrize("systolic,diastolic", [(25, 88), (88, 88)])
def test_inconsistent_pressure_keeps_draft_for_correction(client, systolic, diastolic):
    home = client._switcher.content
    click(home, *str(systolic), "Continue", *str(diastolic), "Continue")
    assert home.robot.state == Expression.CONCERNED
    assert field(home).value == str(diastolic)
    assert any(isinstance(c, ft.Text) and c.visible and "Inconsistent reading" in c.value
               for c in walk(home))
    assert_clean(client)
    click(home, "Back")
    assert field(home).value == str(systolic)
    click(home, "C", "1", "1", "8", "Continue")
    assert field(home).value == str(diastolic)
    click(home, "Continue", "7", "5", "Save and compare")
    with client.database.session_scope() as session:
        saved, = session.scalars(select(Measurement)).all()
        assert (saved.systolic, saved.diastolic, saved.heart_rate) == (118, 88, 75)


def test_edit_diastolic_after_return_from_pulse(client):
    home = client._switcher.content
    click(home, "9", "0", "Continue", "8", "0", "Continue", "7", "5", "Back")
    field(home).value = "90"
    field(home).on_submit(None)
    assert home.robot.state == Expression.CONCERNED
    assert_clean(client)
    field(home).value = "89"
    field(home).on_submit(None)
    assert field(home).value == "75"
    click(home, "Cancel")
    assert_clean(client)


@pytest.mark.parametrize("raw", ["999999", "1e3"])
def test_quality_check_preserves_draft_and_requires_explicit_action(client, raw):
    home = client._switcher.content
    field(home).value = raw
    field(home).on_submit(None)
    assert button(home, "Confirm device reading").visible
    assert field(home).value == raw
    assert_clean(client)
    field(home).on_submit(None)
    assert field(home).value == raw
    click(home, "Confirm device reading", "Back")
    assert field(home).value == raw
    click(home, "C", "1", "2", "0", "Continue")
    assert "diastolic" in home.words.content.value
    assert_clean(client)


def test_verified_extreme_is_saved_without_swapping_or_truncation(client):
    home = client._switcher.content
    click(home, "9", "9", "9", "9", "Continue")
    assert_clean(client)
    click(home, "Confirm device reading", "8", "0", "Continue", "7", "5", "Save and compare")
    with client.database.session_scope() as session:
        row, = session.scalars(select(Measurement)).all()
        assert (row.systolic, row.diastolic, row.heart_rate) == (9999, 80, 75)
    click(home, "Health patterns")
    texts = [c.value for c in walk(client._switcher.content) if isinstance(c, ft.Text)]
    assert "Statistical anomaly check" not in texts
    click(client._switcher.content, "History")
    texts = [c.value for c in walk(client._switcher.content) if isinstance(c, ft.Text)]
    assert any("9999/80" in t and "Check recorded digits" in t for t in texts)


def test_companion_reports_limited_history_with_saved_trace(client):
    from pressora.database.models import ReasoningRecord

    home = client._switcher.content
    robot = home.robot
    click(home, "1", "1", "8", "Continue", "8", "0", "Continue", "7", "5", "Save and compare")
    assert home.robot is robot
    assert home.words.content.value == "Saved. More history needed."
    assert home.review is None and client._switcher.content is home
    assert button(home, "My Reading")
    assert not any(isinstance(c, ft.ExpansionTile) for c in walk(home))
    with client.database.session_scope() as session:
        trace, = session.scalars(select(ReasoningRecord)).all()
        assert trace.payload["decision"]["selected_rule"] == "A03"
        assert trace.measurement_id == trace.payload["scope"]["measurement_id"]


def test_closed_schedule_and_saved_reading_share_no_fact_keys(client):
    from datetime import timedelta
    from pressora.database.models import ReasoningRecord

    with client.database.session_scope() as session:
        revision, = session.scalars(select(ScheduleRevisionRecord)).all()
        revision.effective_at -= timedelta(days=2)
    home = client._switcher.content
    click(home, "1", "1", "8", "Continue", "8", "0", "Continue", "7", "5", "Save and compare")
    with client.database.session_scope() as session:
        stored, = session.scalars(select(ReasoningRecord)).all()
        payload = stored.payload
    assert "profile_schedule" in [f["key"] for f in payload["initial"]]
    assert "H05" in [r["rule"] for r in payload["trace"]]
    click(home, "My Reading")
    labels = [c.value for c in walk(home.review) if isinstance(c, ft.Text)]
    assert not any(t.lstrip().startswith(("{", "[")) for t in labels)
    assert "Moving average" not in " ".join(labels)
    assert payload["decision"]["message"] in labels
    assert "Within your target" in labels and "No target set" in labels
    click(home, "View my trends")
    trends = client._switcher.content
    assert any("closed opportunities" in s.value for s in walk(trends) if isinstance(s, ft.Text))
    click(trends, "History")
    assert any("118/80" in s.value for s in walk(client._switcher.content) if isinstance(s, ft.Text))
    click(client._switcher.content, "New Reading")
    assert field(client._switcher.content).value == ""


def test_history_delete_confirmation_and_refresh(client):
    from pressora.database.models import ReasoningRecord
    from pressora.services.measurements import MeasurementService
    for digit in ("8", "9"):
        client.show_home()
        click(client._switcher.content, "1", "1", digit, "Continue", "8", "0", "Continue",
              "7", "5", "Save and compare")
    client.show_patterns(history=True)
    history = client._switcher.content
    click(history, "Delete reading", "Cancel")
    with client.database.session_scope() as session:
        rows = session.scalars(select(Measurement).order_by(Measurement.id)).all()
        assert len(rows) == 2
        row = rows[-1]
        assert not MeasurementService(client.database, -1).delete_reading(
            row.patient_id, row.id, row.measured_at)
    click(history, "Delete reading", "Delete")
    updated = client._switcher.content
    assert updated is not history
    assert any("118/80" in c.value for c in walk(updated) if isinstance(c, ft.Text))
    with client.database.session_scope() as session:
        for model in (Measurement, MeasurementEvaluation, ReasoningRecord):
            assert len(session.scalars(select(model)).all()) == 1
    click(updated, "Delete reading", "Delete")
    assert any(c.value == "No measurements in this period." for c in walk(client._switcher.content)
               if isinstance(c, ft.Text))


def test_feedback_while_saving_and_after_error(client):
    home = client._switcher.content
    save = home.submit
    def fail(reading, error):
        assert home.robot.state == Expression.THINKING
        assert "saving" in home.words.content.value
        error.value = "Synthetic write failure"
        return None
    home.submit = fail
    click(home, "1", "1", "8", "Continue", "8", "0", "Continue", "7", "5", "Save and compare")
    assert home.robot.state == Expression.SERIOUS
    assert "could not save" in home.words.content.value
    assert_clean(client)
    home.submit = save
    click(home, "C", "7", "5")
    assert home.robot.state == Expression.LISTENING
    assert "heart rate" in home.words.content.value
    click(home, "Save and compare")
    assert home.review is None and home.robot.state == Expression.LEARNING
    click(home, "My Reading")
    assert home.review.robot.state == Expression.LEARNING
    assert "Reading saved" in home.review.message
    assert any("insufficient historical evidence" in c.value
               for c in walk(home.review) if isinstance(c, ft.Text))


def test_verification_and_sticky_theme(client):
    home = client._switcher.content
    click(home, "9", "9", "9", "9", "Continue")
    assert home.robot.state == Expression.CONCERNED
    assert button(home, "Confirm device reading").visible
    click(home, "Confirm device reading", "8", "0", "Continue", "7", "5", "Save and compare")
    assert home.review is None and home.robot.state == Expression.CONCERNED
    assert "check your entry" in home.words.content.value
    click(home, "My Reading")
    assert home.review.robot.state == Expression.CONCERNED
    initial = home.review.robot.halo.bgcolor
    home.review.toggle("dark")
    assert home.review.robot.halo.bgcolor != initial
    assert home.review.robot.state == Expression.CONCERNED


def test_saved_feedback_new_reading_keeps_robot_and_discards_stale_action(client):
    home = client._switcher.content
    robot = home.robot
    click(home, "1", "3", "0", "Continue", "8", "0", "Continue", "7", "5", "Save and compare")
    assert home.review is None and home.robot is robot
    assert home.words.content.value == "Saved. Outside your target."
    old = button(home, "My Reading")
    click(home, "New Reading")
    old.on_click(None)
    assert home.review is None and home.robot is robot and field(home).value == ""


@pytest.mark.parametrize("back", ["Home", "Back to home"])
def test_saved_pose_is_held_until_new_reading(client, back):
    home = client._switcher.content
    click(home, "1", "3", "0", "Continue", "8", "0", "Continue", "7", "5", "Save and compare")
    robot = home.robot
    pose, notice = robot.pose, home.words.content.value
    assert robot.hold_pose and not robot.task
    click(home, "My Reading")
    home.review.toggle("dark")
    click(home, back)
    assert home.review is None and home.robot is robot
    assert robot.pose == pose and robot.halo.bgcolor == pose.dark
    assert home.words.content.value == notice
    client.page.width = 1200
    home.resize()
    click(home, "Reduce motion", "Enable motion")
    assert robot.pose == pose and robot.hold_pose
    click(home, "New Reading")
    assert not robot.hold_pose and robot.state == Expression.GREETING


def test_repeated_deviations_keep_final_face_on_home(client):
    home = client._switcher.content
    click(home, "Reduce motion")
    for i in range(2):
        if i:
            click(home, "New Reading")
        click(home, "1", "3", "0", "Continue", "8", "0", "Continue", "7", "5", "Save and compare")
    notice = "Saved. Repeated target differences."
    assert home.words.content.value == notice
    pose = home.robot.pose
    assert pose.brow and not pose.smile
    home.prompt(0)
    home.idle(True)
    home.robot.express(Expression.GREETING)
    home.resize()
    assert home.robot.pose == pose and home.words.content.value == notice
    assert home.robot.line.opacity == 1 and home.robot.mouth.opacity == 0
    click(home, "New Reading")
    assert home.robot.state == Expression.GREETING


def start_check_in(client):
    home = client._switcher.content
    click(home, *"118", "Continue", *"80", "Continue", *"75", "Save and compare")
    click(home, "Start check-in")
    view = client._switcher.content
    assert view.message == "Was it easy to take this reading?"
    return home, view


def test_dialogue_return_to_result(client):
    home, view = start_check_in(client)
    pose = home.robot.state
    previous = button(view, "No")
    previous.on_click(None)
    previous.on_click(None)
    assert view.message == "Was the device difficult to use?"
    click(view, "Skip question")
    assert "skipped" in view.message
    click(view, "Back to home")
    assert client._switcher.content is home and home.robot.state == pose
    click(home, "My Reading")
    assert home.review is not None


def test_dialogue_resume_and_logout(client):
    home, view = start_check_in(client)
    client.page.width, client.page.height = 320, 680
    for key in ("dark", "large", "reduced"):
        view.toggle(key)
    assert button(view, "Prefer not to answer")
    client.show_home(resting=True)
    click(client._switcher.content, "Resume check-in")
    resumed = client._switcher.content
    assert resumed.message == view.message
    click(view, "No")
    client.logout()
    click(resumed, "Yes")
    client._login("mira", "temporary demonstration password", ft.Text())
    click(client._switcher.content, "Not now")
    click(client._switcher.content, "Resume check-in")
    assert client._switcher.content.message == view.message


def test_synthetic_safety_precedes_check_in_and_gauges(client, monkeypatch):
    from dataclasses import replace
    from pressora.database.base import utc_now
    from pressora.synthetic_safety import RULE, fixture
    from pressora.services import safety
    from pressora.services.dialogue import DialogueService

    # Synthetic release scoped to this disposable account and test process.
    catalog = fixture(replace(RULE, requires=("reading",)))
    today = utc_now().date()
    from datetime import timedelta
    entry = replace(catalog.entries[0], effective=today, review_due=today + timedelta(days=1),
                    source=replace(catalog.entries[0].source, accessed=today))
    approval = replace(catalog.approvals[0], entries=(entry,), approved=today, expires=entry.review_due)
    monkeypatch.setattr(safety, "RELEASE", replace(catalog, entries=(entry,), approvals=(approval,)))
    home = client._switcher.content
    click(home, *"118", "Continue", *"80", "Continue", *"75", "Save and compare")
    assert home.robot.state == Expression.SERIOUS
    assert home.words.content.value == RULE.message
    assert not any(getattr(c, "text", None) == "Start check-in" for c in walk(home))
    uid = client.authenticated_session.current_user.user_id
    with client.database.session_scope() as tx:
        mid = tx.scalar(select(Measurement.id))
    assert not DialogueService(client.database, uid).offer(mid).active
    click(home, "My Reading")
    assert home.review.message == RULE.message
    assert home.review.robot.state == Expression.SERIOUS
    assert any("Synthetic lab" in str(getattr(c, "value", "")) for c in walk(home.review))


def set_reminder_clock(client):
    from datetime import timedelta
    from pressora.agent.measurement_scheduler import ManualClock
    from pressora.synthetic_proactive import NOW
    with client.database.session_scope() as tx:
        revision = tx.scalar(select(ScheduleRevisionRecord))
        revision.effective_at = NOW - timedelta(hours=1)
    clock = ManualClock(NOW)
    client.foreground.service.clock = clock
    return clock


def test_foreground_reminder_and_resume(client):
    from pressora.agent.measurement_scheduler import Event
    clock = set_reminder_clock(client)
    client.prefs.large = client.prefs.dark = True
    client.page.width = 360
    bridge = client.foreground
    home = client._switcher.content
    bridge.activate(False)
    bridge.send(Event.TICK)
    assert not home.reminder
    bridge.activate(True)
    assert home.reminder and home.robot.state == Expression.ENCOURAGING
    stale = button(home, "Take reading")
    click(home, "Remind me in 15 minutes")
    assert "15 minutes" in home.words.content.value
    assert home.robot.state == Expression.IDLE
    clock.advance(minutes=15)
    bridge.send(Event.TICK)
    assert home.reminder
    assert not any(getattr(c, "text", None) == "Remind me in 15 minutes" for c in walk(home))
    stale.on_click(None)
    assert home.reminder
    click(home, "Take reading", "1", "1")
    assert field(home).value == "11"
    assert_clean(client)
    client.logout()
    assert bridge.service is None and bridge.task is None


def test_reminder_waits_for_unfinished_input(client):
    from pressora.agent.measurement_scheduler import Event
    set_reminder_clock(client)
    home = client._switcher.content
    click(home, "1", "1", "8", "Continue", "9")
    client.foreground.send(Event.TICK)
    assert field(home).value == "9" and not home.reminder
    click(home, "Cancel")
    assert home.reminder
    click(home, "Not now")
    assert "dismissed" in home.words.content.value
    assert_clean(client)


def test_reminder_never_interrupts_follow_up(client):
    from pressora.agent.measurement_scheduler import Event
    home, view = start_check_in(client)
    set_reminder_clock(client)
    client.foreground.send(Event.TICK)
    assert client._switcher.content is view
    assert not home.reminder
    click(view, "Skip question", "Back to home")
    client.foreground.send(Event.RESUME)
    assert home.robot.hold_pose and not home.reminder


def test_follow_up_selector_honors_decline(client):
    from pressora.agent.measurement_scheduler import Event
    home = client._switcher.content
    click(home, *"118", "Continue", *"80", "Continue", *"75", "Save and compare")
    client.show_home(resting=True)
    resting = client._switcher.content
    assert resting.robot.state == Expression.ASKING
    click(resting, "Resume check-in")
    click(client._switcher.content, "Not now")
    client.show_home(resting=True)
    client.foreground.send(Event.TICK)
    assert client._switcher.content.robot.state != Expression.ASKING


def test_report_navigation_consent_and_export(client, tmp_path, monkeypatch):
    import asyncio
    client.show_patterns()
    click(client._switcher.content, "My Health Report")
    view = client._switcher.content
    assert view.title == "My Health Report"
    client.page.width, client.page.height = 320, 680
    client.page.run_task = lambda fn: asyncio.run(fn())
    client.page.overlay = []
    view.toggle("large")
    view.toggle("dark")
    view.toggle("reduced")
    choices = [c for c in walk(view) if isinstance(c, ft.Checkbox)]
    assert len(choices) == 5 and not any(c.value for c in choices)
    click(view, "Doctor", "Generate preview")
    assert "Health Monitoring Summary" in view.title
    assert view.robot.state == Expression.LEARNING
    client.page.web = True
    click(view, "Export PDF")
    assert "desktop" in view.message
    client.page.web = False
    monkeypatch.setattr(ft.FilePicker, "save_file", lambda self, **kwargs: None)
    click(view, "Export PDF")
    path = tmp_path / "shared.pdf"
    picker = client.page.overlay[-1]
    asyncio.run(picker.on_result(SimpleNamespace(path=str(path))))
    assert path.read_bytes().startswith(b"%PDF") and view.robot.state == Expression.HAPPY
    click(view, "Export PDF")
    asyncio.run(client.page.overlay[-1].on_result(SimpleNamespace(path=str(path))))
    assert view.robot.state == Expression.SERIOUS
    click(view, "Change options")
    assert view.title == "My Health Report"


def test_report_frozen_across_new_measurement_and_logout(client):
    from pressora.services.reports import ReportService
    from pressora.agent.health_reports import Request
    from pressora.services.measurements import MeasurementService
    from pressora.agent.data_models import MeasurementInput
    uid = client.authenticated_session.current_user.user_id
    service = ReportService(client.database, uid)
    original = service.generate(Request())
    before = service.pdf(original)
    MeasurementService(client.database, uid).record_measurement(MeasurementInput(118, 80, 75))
    assert service.pdf(original) == before
    assert service.generate(Request()).read(original.patient)["eligible"] == 1
    other = AuthenticationService(client.database).register("testother", "test synthetic password")
    with pytest.raises(PermissionError):
        ReportService(client.database, other.user_id).pdf(original)
    client.show_patterns()
    click(client._switcher.content, "My Health Report")
    view = client._switcher.content
    import asyncio
    client.page.run_task = lambda fn: asyncio.run(fn())
    client.logout()
    click(view, "Generate preview")
    assert client._switcher.content is not view


def test_phase12_fault_boundaries(client, monkeypatch):
    import asyncio
    from pressora.agent.measurement_scheduler import Event
    from pressora.services.reports import ReportService
    from pressora.services.measurements import MeasurementService
    from sqlalchemy.exc import OperationalError

    def fail(*args, **kwargs):
        raise RuntimeError("synthetic private detail")

    home = client._switcher.content
    with monkeypatch.context() as patch:
        patch.setattr(client.foreground.service, "send", fail)
        client.foreground.send(Event.TICK)
        assert client._switcher.content is home
    click(home, *"118", "Continue", *"80", "Continue", *"75")
    with monkeypatch.context() as patch:
        patch.setattr(MeasurementService, "record_with_reasoning", fail)
        click(home, "Save and compare")
        assert "could not save" in home.words.content.value
        assert field(home).value == "75"
        assert not any("synthetic private" in str(getattr(c,"value","")) for c in walk(home))
    click(home, "Save and compare")
    client.show_patterns()
    click(client._switcher.content, "My Health Report")
    view = client._switcher.content
    client.page.run_task = lambda fn: asyncio.run(fn())
    with monkeypatch.context() as patch:
        patch.setattr(ReportService, "generate", fail)
        click(view, "Generate preview")
        assert "could not be prepared" in view.message and "private" not in view.message
    click(view, "Generate preview")
    assert "1 eligible" in view.message
    client.page.overlay = []
    monkeypatch.setattr(ft.FilePicker, "save_file", lambda *a, **kw: None)
    monkeypatch.setattr(ReportService, "pdf", fail)
    click(view, "Export PDF")
    asyncio.run(client.page.overlay[-1].on_result(SimpleNamespace(path="unused.pdf")))
    assert "Could not save" in view.message and "private" not in view.message
    def read_error(*args, **kwargs):
        raise OperationalError("sample", {}, RuntimeError("private"))
    monkeypatch.setattr(OnboardingService, "get_state", read_error)
    client.show_home()
    assert client.authenticated_session.current_user is None and not client.foreground.service
