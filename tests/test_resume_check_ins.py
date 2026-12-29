"""Explicit same-day opt-in after Not now. All accounts are synthetic."""
from datetime import timedelta
from unittest.mock import patch

import pytest

from pressora.agent.adaptive_interaction import State, day_of
from pressora.agent.patient_memory import PatientMemory
from pressora.database.base import utc_now
from pressora.services.dialogue import DialogueService
from pressora.services.history import MeasurementInput
from pressora.services.management import Management
from pressora.synthetic_performance import account
from test_companion import button, click, client, start_check_in, walk
from test_dialogue_compatibility import patient, seed


def decline(p):
    mid = p.record(MeasurementInput(125,75,72)).evaluation.measurement_id
    offer = p.service.offer(mid, automatic=True)
    return p.service.answer(offer.request("later"))


def test_resume_same_reading_keeps_history_and_requires_consent(patient):
    p = patient
    old = decline(p)
    assert p.service.pause_id() == old.id
    mid = p.service.resume_check_ins(old.id)
    assert mid == old.context.measurement
    offer = p.service.offer(mid, automatic=True)
    assert offer.state == State.INVITING and offer.id != old.id and not offer.answers
    again = DialogueService(p.db,p.uid)
    assert again.pause_id() is None
    assert again.pending().id == offer.id
    with pytest.raises(ValueError):
        again.resume(old.id)
    question = again.answer(offer.request("yes"))
    assert question.current == "rest"
    with p.db.session_scope() as tx:
        memory = PatientMemory(tx,p.uid)
        prior, live = memory.dialogues(p.pid)
        assert prior == old and live == question
        event, = memory.proactive(p.pid)["check_in_resumes"]
        assert event["decline"] == old.id and event["source"] == "patient"
        assert event["day"] == day_of(utc_now())


def test_resume_uses_latest_and_replaces_pause_only_session(patient):
    p = patient
    old = decline(p)
    mid = p.record(MeasurementInput(118,75,72)).evaluation.measurement_id
    blocked = p.service.offer(mid, automatic=True)
    assert blocked.context.declined and not blocked.active
    assert p.service.resume_check_ins(old.id) == mid
    offer = p.service.offer(mid, automatic=True)
    assert offer.current == "invite" and offer.context.measurement == mid
    with p.db.session_scope() as tx:
        assert PatientMemory(tx,p.uid).dialogues(p.pid) == (old, blocked, offer)


def test_later_again_and_duplicate_or_foreign_click(patient):
    p = patient
    old = decline(p)
    uid,_,_ = account(p.db,"second")
    with pytest.raises(ValueError):
        DialogueService(p.db,uid).resume_check_ins(old.id)
    mid = p.service.resume_check_ins(old.id)
    with pytest.raises(ValueError):
        p.service.resume_check_ins(old.id)
    item = p.service.offer(mid, automatic=True)
    second = p.service.answer(item.request("later"))
    with pytest.raises(ValueError):
        p.service.resume_check_ins(old.id)
    assert p.service.pause_id() == second.id
    p.service.resume_check_ins(second.id)
    assert p.service.offer(mid,automatic=True).current == "invite"
    with p.db.session_scope() as tx:
        assert PatientMemory(tx,p.uid).dialogues(p.pid)[:2] == (old,second)


def test_pause_expires_and_failure_rolls_back(patient):
    p = patient
    old = decline(p)
    with patch.object(PatientMemory,"get_dynamic_memory",side_effect=RuntimeError):
        with pytest.raises(RuntimeError):
            p.service.resume_check_ins(old.id)
    assert p.service.pause_id() == old.id
    with patch("pressora.services.dialogue.utc_now",return_value=utc_now()+timedelta(days=1)):
        assert p.service.pause_id() is None
        with pytest.raises(ValueError):
            p.service.resume_check_ins(old.id)


def test_resume_preserves_answered_questions(patient):
    p = patient
    mid = p.record(MeasurementInput(125,75,72)).evaluation.measurement_id
    item = p.service.offer(mid,automatic=True)
    rest = p.service.answer(item.request("yes"))
    movement = p.service.answer(rest.request("no"))
    assert movement.current == "movement"
    closed = p.service.answer(movement.request("later"))
    p.service.resume_check_ins(closed.id)
    new = p.service.offer(mid,automatic=True)
    assert new.selections[0]["excluded"]["rest"] == "already addressed"
    assert new.current == "invite" and not new.answers


def test_resume_preserves_isolated_flag_guard(patient):
    p = patient
    seed(p)
    old = decline(p)
    p.manage.profile("targets",dict(systolic_min=100,systolic_max=120,diastolic_min=60,
                                     diastolic_max=90,heart_rate_min=60,heart_rate_max=150))
    result = p.record(MeasurementInput(118,76,140))
    assert result.reasoning.decision.selected_rule == "C02"
    mid = p.service.resume_check_ins(old.id)
    assert mid == result.evaluation.measurement_id
    assert p.service.offer(mid,automatic=True) is None
    assert p.service.pending() is None


def test_pause_control_and_explicit_start(client):
    home = client._switcher.content
    click(home,*"125","Continue",*"75","Continue",*"72","Save and compare")
    pose = home.robot.state
    click(home.panel.content,"Not now","Resume Check-ins")
    assert client._switcher.content is home and home.robot.state == pose
    assert button(home,"Start check-in")
    click(home,"Start check-in")
    assert client._switcher.content.message == "Were you resting before taking this reading?"


def test_pause_inside_question_and_manual_preference(client):
    home,view = start_check_in(client)
    click(view,"Not now")
    assert client._switcher.content is home
    uid = client.authenticated_session.current_user.user_id
    manager = Management(client.database,uid)
    manager.options(False,False)
    click(home,"Resume Check-ins")
    assert manager.preferences() == (False,False)
    assert not any(getattr(c,"text",None) == "Start check-in" for c in walk(home))
    click(home,"Open optional check-in")
    assert button(home,"Start check-in")


def test_logged_out_control_cannot_resume(client):
    home = client._switcher.content
    uid = client.authenticated_session.current_user.user_id
    service = DialogueService(client.database,uid)
    click(home,*"125","Continue",*"75","Continue",*"72","Save and compare")
    click(home.panel.content,"Not now")
    pause = service.pause_id()
    client.logout()
    click(home,"Resume Check-ins")
    assert pause and service.pause_id() == pause

