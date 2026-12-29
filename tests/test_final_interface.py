"""Phase 13 interaction contracts with disposable profiles only."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import flet as ft
import pytest

from test_companion import button, click, client, field, walk
from pressora.agent.adaptive_interaction import ENGINE, VERSION, State
from pressora.services.dialogue import automatic_invitation, INVITATION_POLICY
from pressora.services.proactive import follow_up_id
from pressora.ui.application import PatternService
from pressora.ui.companion import Companion
from pressora.ui.expressions import Expression, ExpressionController, Interaction, POSES
from pressora.ui.theme import palette, TOUCH
from pressora.ui.visual import Review, Preferences
from pressora.synthetic_integration import run


@pytest.mark.parametrize("state", list(Expression))
def test_pose_reduced_and_held(state):
    bot = Companion()
    for pose in POSES.values():
        bot.apply(pose)
    bot.show_result(POSES[state])
    bot.react(Interaction.LOGIN)
    assert bot.state == state and bot.hold_pose and bot.task is None
    bot.reduced = True
    bot.resize(108)
    assert bot.state == state and bot.halo.animate.duration == 0
    assert bot.heart.semantics_label.endswith(POSES[state].description)


def test_pause_resume_and_disposal():
    bot = Companion()
    bot.page = Mock()
    bot.did_mount()
    old = bot.generation
    bot.pause(True)
    assert not bot.active(old)
    bot.pause(False)
    bot.sync_task()
    assert bot.page.run_task.call_count == 2
    bot.will_unmount()
    bot.apply(POSES[Expression.IDLE])
    assert bot.task is None and not bot.active(bot.generation)


@pytest.mark.parametrize("width", [320,360,390,430,768,1024,1440])
def test_responsive_entry_and_navigation(client, width):
    home = client._switcher.content
    client.page.width = width
    client.page.height = 680
    home.resize()
    assert home.viewport.scroll == ft.ScrollMode.AUTO
    assert home.viewport in home.frame.controls[:-1]
    assert home.layout.controls[0].col == (6 if width >= 820 else 12)
    assert all(button(home,k).width >= TOUCH for k in "1234567890")
    click(home,"1","Toggle theme","Reduce motion")
    assert field(home).value == "1"
    assert home.robot.dark and home.robot.reduced and home.words.duration == 0


def test_text_scale_and_theme(client):
    client.show_patterns()
    view = client._switcher.content
    assert isinstance(view, Review)
    client.page.width, client.page.height = 320, 680
    for scale in (1.25, 2, 1):
        view.toggle("large")
        assert view.prefs.scale == scale
        if scale == 2:
            assert view.companion in view.scroll_body.controls
    assert palette(True).color_scheme.primary != palette(False).color_scheme.primary
    data = {}
    p = SimpleNamespace(client_storage=SimpleNamespace(get=data.get, set=data.__setitem__))
    prefs = Preferences(p)
    prefs.double = prefs.large = True
    prefs.save()
    assert Preferences(p).scale == 2 and len(data) == 3


@pytest.mark.parametrize("keys,allowed",[
    ("flag",False), ("within flag within_flagged",False), ("flag partial target_gap",False),
    ("flag schedule",False), ("flag schedule schedule_result",True), ("flag verification",True),
    ("flag deviation outside_flagged",True), ("flag repeated",True), ("within",True)])
def test_offer_and_proactive_boundaries(keys,allowed):
    facts = SimpleNamespace(findings=tuple(keys.split()))
    pending = SimpleNamespace(context=facts, engine=ENGINE, bank=VERSION,
                              state=State.INVITING, id="pending")
    assert INVITATION_POLICY == "13.0"
    assert automatic_invitation(facts.findings) is allowed
    assert bool(follow_up_id([pending],facts)) is allowed
    pending.state = State.SKIPPED
    assert not follow_up_id([pending],facts)


def test_priority_and_combined_flag():
    case = run(41)
    assert case["passed"] and case["expression"] == "INFORMATIVE"
    assert {"within","flag","within_flagged"} <= set(case["derived_facts"])
    safety = SimpleNamespace(lead=True,urgent=True)
    assert ExpressionController.choose(Interaction.PROCESS, safety=safety).state == Expression.SERIOUS


def test_racing_submission_and_logout(client):
    home = client._switcher.content
    click(home,"1","1","8","Continue","8","0","Continue","7","5")
    save = button(home,"Save and compare").on_click
    started, release = Event(), Event()
    calls = []

    def worker(*args):
        calls.append(1)
        started.set()
        assert release.wait(15)
        return None

    home.submit = worker
    with ThreadPoolExecutor(1) as pool:
        job = pool.submit(save,None)
        assert started.wait(10)
        assert home.busy and home.panel.content.disabled and home.robot.state == Expression.THINKING
        save(None)
        client.logout()
        release.set()
        job.result()
    assert len(calls) == 1 and not home.busy and home.robot.paused
    assert button(client._switcher.content,"Sign in")


def test_navigation_during_analysis(client,monkeypatch):
    original = PatternService.review

    def review(service):
        active = client._switcher.content
        assert active.robot.state == Expression.THINKING
        assert any(isinstance(c,ft.ProgressBar) for c in walk(active))
        client.show_profile()
        return original(service)

    monkeypatch.setattr(PatternService,"review",review)
    client.show_patterns()
    assert button(client._switcher.content,"Edit profile")


def test_cancel_export_keeps_preview(client,monkeypatch):
    client.show_patterns()
    click(client._switcher.content,"My Health Report")
    view = client._switcher.content
    client.page.run_task = lambda fn: asyncio.run(fn())
    client.page.overlay = []
    client.page.web = False
    monkeypatch.setattr(ft.FilePicker,"save_file",lambda *a,**kw:None)
    click(view,"Generate preview","Export PDF")
    asyncio.run(client.page.overlay[-1].on_result(SimpleNamespace(path=None)))
    assert "canceled" in view.message and button(view,"Export PDF")
    assert not client.page.overlay

