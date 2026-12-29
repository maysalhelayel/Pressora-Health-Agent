"""Presentation contracts driven by real symbolic cases and synthetic reports."""
import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pressora.agent.data_models import EvaluationStatus as Status
from pressora.agent.pattern_recognition import analyze
from pressora.agent.reasoning import ReasoningResult
from pressora.synthetic_anomalies import CONTEXT, fixture
from pressora.synthetic_reasoning import CASES, evaluate
from pressora.ui.companion import Companion
from pressora.ui.expressions import Expression as E, ExpressionController as Controller, Interaction, POSES
from pressora.ui.pattern_screen import build_pattern_screen
from pressora.ui.visual import Preferences


def result(index):
    return ReasoningResult.restore(evaluate(CASES[index])["explanation_trace"])


@pytest.mark.parametrize("state", list(E))
def test_pose_rendering_and_static_alternative(state):
    assert set(POSES) == set(E)
    pose = POSES[state]
    bot = Companion(54)
    bot.express(state)
    assert bot.state == state and bot.halo.bgcolor == pose.light
    assert pose.description in bot.heart.semantics_label
    assert 0 < bot.halo.opacity <= 1
    assert pose.color(True) != pose.color(False)
    assert bot.height == bot.content.width == 54
    assert bot.arcs[0].opacity == int(pose.eyes == "curved")
    bot.dark = bot.reduced = True
    bot.resize(310)
    assert bot.halo.bgcolor == pose.dark
    assert bot.content.width == bot.height == 310
    assert bot.head.animate_rotation.duration == 0
    assert bot.halo.animate.duration == 0
    assert bot.task is None and pose.motion(True).gesture == "still"


@pytest.mark.parametrize("idx,expected", [
    (0, E.INFORMATIVE), (1, E.INFORMATIVE), (2, E.INFORMATIVE), (3, E.LEARNING),
    (4, E.INFORMATIVE), (5, E.INFORMATIVE), (6, E.INFORMATIVE), (7, E.INFORMATIVE),
    (8, E.INFORMATIVE), (9, E.CONCERNED), (10, E.CONCERNED), (11, E.CONCERNED),
    (12, E.IDLE), (13, E.IDLE), (15, E.INFORMATIVE), (16, E.INFORMATIVE), (17, E.HAPPY),
])
def test_real_forward_chaining_decisions_override_completion(idx, expected):
    trace = result(idx)
    original = trace.payload()
    pose = Controller.choose(Interaction.COMPLETE, trace)
    assert pose.state == expected
    assert pose == Controller.choose(Interaction.COMPLETE, trace)
    assert trace.payload() == original


def test_priority_unknown_and_unavailable():
    assert Controller.choose(Interaction.ERROR, result(9)).state == E.SERIOUS
    assert Controller.choose(Interaction.PROCESS, result(9)).state == E.CONCERNED
    assert Controller.choose(Interaction.PROCESS, result(4)).state == E.THINKING
    assert Controller.choose().state == E.IDLE
    trace = result(3)
    unknown = replace(trace, decision=replace(trace.decision, primary="UNKNOWN"))
    assert Controller.choose(result=unknown).state == E.IDLE
    assert Controller.choose(result=replace(trace, trace=[])).state == E.IDLE


@pytest.mark.parametrize("statuses,tone", [
    ([Status.ABOVE_TARGET]*3, E.CONCERNED),
    ([Status.BELOW_TARGET]*3, E.LISTENING),
    ([Status.BELOW_TARGET, Status.ABOVE_TARGET, Status.WITHIN_TARGET], E.INFORMATIVE),
])
def test_deviation_tint_has_no_clinical_classification(statuses, tone):
    values = iter(statuses)
    saved = SimpleNamespace(evaluation_for=lambda m: SimpleNamespace(status=next(values)))
    pose = Controller.choose(result=result(1), evaluation=saved)
    assert pose.state == E.INFORMATIVE
    assert (pose.light, pose.dark) == (POSES[tone].light, POSES[tone].dark)


def test_future_interactions_are_only_presentation_events():
    expected = [E.GREETING, E.ASKING, E.IDLE, E.LISTENING, E.ENCOURAGING,
                E.CONCERNED, E.CONCERNED, E.IDLE, E.HAPPY, E.THINKING, E.SERIOUS, E.INFORMATIVE]
    assert [Controller.choose(event).state for event in Interaction] == expected


def test_sticky_review_keeps_robot_and_theme_during_scaling():
    page = SimpleNamespace(width=320, height=650, update=lambda: None)
    prefs = Preferences(page)
    view = build_pattern_screen(analyze(CONTEXT, fixture(count=3)), lambda: None, prefs)
    bot = view.robot
    assert bot.state == E.LEARNING and bot.height == 54
    for toggle in ("large", "reduced", "dark"):
        view.toggle(toggle)
    assert view.avatar.content is bot and view.scroll_body is not view.companion
    assert bot.halo.bgcolor == POSES[E.LEARNING].dark and bot.reduced
    assert view.companion.controls[1].content.size > 15
    assert Controller.trends(analyze(CONTEXT, fixture())).state == E.INFORMATIVE


def test_mount_is_idempotent_and_disposal_cancels():
    page = Mock()
    bot = Companion()
    bot.page = page
    bot.did_mount()
    bot.sync_task()
    task = bot.task
    page.run_task.assert_called_once()
    old = bot.generation
    bot.reduced = True
    bot.sync_task()
    task.cancel.assert_called_once()
    assert not bot.active(old) and bot.task is None
    bot.reduced = False
    bot.sync_task()
    assert bot.active(bot.generation) and not bot.active(old)
    bot.will_unmount()
    assert bot.task is None and not bot.active(old)


def test_unmount_during_wait_prevents_late_frame(monkeypatch):
    bot = Companion()
    bot.express(E.IDLE)
    bot.page = Mock()
    async def dispose(_):
        bot.will_unmount()
    monkeypatch.setattr(asyncio, "sleep", dispose)
    asyncio.run(bot._idle(bot.generation))
    bot.page.update.assert_not_called()

