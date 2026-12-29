"""Post-14 check-in regressions using only disposable synthetic accounts."""
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import OperationalError

from pressora.agent.adaptive_interaction import Session, State
from pressora.database import initialize_database
from pressora.database.base import utc_now
from pressora.database.models import DialogueRecord, Measurement
from pressora.services.dialogue import DialogueService, automatic_invitation
from pressora.services.history import MeasurementInput
from pressora.services.management import Management
from pressora.services.measurements import MeasurementService
from pressora.synthetic_anomalies import fixture
from pressora.synthetic_performance import account
from pressora.ui.check_in import invitation
from pressora.ui.expressions import saved_notice
from pressora.ui.visual import Preferences
from test_companion import click, button


@pytest.fixture
def patient(tmp_path):
    db = initialize_database(tmp_path/"dialogue.db")
    try:
        uid, pid, _ = account(db, bounds=(100,120,60,90,60,90))
        yield SimpleNamespace(db=db,uid=uid,pid=pid,service=DialogueService(db,uid),
                              manage=Management(db,uid),record=MeasurementService(db,uid).record_with_reasoning)
    finally:
        db.close()


def seed(p):
    rows = fixture().measurements[:-1]
    end = utc_now()
    with p.db.session_scope() as tx:
        tx.execute(insert(Measurement), [
            dict(patient_id=p.pid, systolic=r.systolic,diastolic=r.diastolic,heart_rate=r.heart_rate,
                 measured_at=end-timedelta(minutes=len(rows)-i)) for i,r in enumerate(rows)])


@pytest.mark.parametrize("outside,flag", [(False,False),(False,True),(True,False),(True,True)])
def test_target_and_forest(patient,outside,flag):
    p = patient
    seed(p)
    p.manage.options(True,True)
    p.manage.profile("targets",dict(systolic_min=100,systolic_max=117 if outside else 120,
                                     diastolic_min=60,diastolic_max=90,heart_rate_min=60,heart_rate_max=150))
    result = p.record(MeasurementInput(118,76,140 if flag else 72))
    keys = {s.conclusion.key for s in result.reasoning.trace}
    item = p.service.offer(result.evaluation.measurement_id,automatic=True)
    assert result.reasoning.decision.selected_rule == {
        (False, False): "T02", (False, True): "C02",
        (True, False): "C03", (True, True): "C04",
    }[outside, flag]
    assert ("deviation" in keys) == outside
    assert ("flag" in keys) == flag
    assert ("no_flag" in keys) != flag
    if flag and not outside:
        assert item is None and not automatic_invitation(keys)
    else:
        assert item.state == State.INVITING and not item.answers
        assert item.selections[0]["selected"] == ("rest" if outside else "experience")
        assert p.service.answer(item.request("yes")).state == State.WAITING


def archive(p):
    old = p.service.offer(p.record(MeasurementInput(114,75,72)).evaluation.measurement_id)
    p.service.offer(p.record(MeasurementInput(113,75,72)).evaluation.measurement_id)
    with p.db.session_scope() as tx:
        row = tx.get(DialogueRecord,old.id)
        payload = deepcopy(row.payload)
        assert payload["state"] == "CANCELLED"
        assert payload["selections"][0]["excluded"].pop("steady") == "follow-up only"
        row.payload = payload
    return old.id, deepcopy(payload)


def test_upgrade_legacy_replay_and_consent(patient):
    p = patient
    sid, original = archive(p)
    with p.db.engine.begin() as tx:
        for table in ("reading_revisions","patient_options","profile_archives","account_sequence"):
            tx.execute(text("DROP TABLE "+table))
        tx.execute(text("DELETE FROM schema_migrations WHERE version=8"))
    p.db.initialize()
    seed(p)
    result = p.record(MeasurementInput(155,96,105))
    assert saved_notice(result.reasoning) == "Saved. Outside target and unusual for you."
    item = p.service.offer(result.evaluation.measurement_id,automatic=True)
    assert item.state == State.INVITING and item.current == "invite"
    first = p.service.answer(item.request("yes"))
    assert first.current == "rest"
    assert p.service.pending().id == first.id
    assert p.service.offer(result.evaluation.measurement_id,automatic=True).current == "rest"
    with p.db.session_scope() as tx:
        assert tx.scalar(text("SELECT max(version) FROM schema_migrations")) == 8
        assert tx.get(DialogueRecord,sid).payload == original
    assert Session.restore(original).selections == original["selections"]
    damaged = deepcopy(original)
    damaged["selections"][0]["selected"] = "rest"
    with pytest.raises(ValueError,match="Damaged"):
        Session.restore(damaged)


def test_decline_after_legacy_archive(patient):
    p = patient
    archive(p)
    seed(p)
    item = p.service.offer(p.record(MeasurementInput(155,96,105)).evaluation.measurement_id,automatic=True)
    p.service.answer(item.request("later"))
    result = p.record(MeasurementInput(157,97,106))
    item = p.service.offer(result.evaluation.measurement_id,automatic=True)
    assert {"deviation","repeated","flag"}.issubset(item.context.findings)
    assert item.context.declined and not item.active
    assert item.selections[0]["excluded"]["pattern"] == "declined today"
    assert "paused for today" in render(p,result)[0].value


def test_repeated_and_previously_skipped(patient):
    p = patient
    seed(p)
    item = p.service.offer(p.record(MeasurementInput(155,96,105)).evaluation.measurement_id,automatic=True)
    first = p.service.answer(item.request("yes"))
    p.service.answer(first.request("skip"))
    result = p.record(MeasurementInput(157,97,106))
    item = p.service.offer(result.evaluation.measurement_id,automatic=True)
    assert "repeated" in item.context.findings
    assert item.selections[0]["excluded"]["rest"] == "already addressed"
    assert item.selections[0]["selected"] == "pattern"
    p.service.answer(p.service.answer(item.request("yes")).request("yes"))
    assert not p.service.offer(result.evaluation.measurement_id,automatic=True).active


def render(p,result):
    home = SimpleNamespace(session_number=1,review=None)
    app = SimpleNamespace(prefs=Preferences(),page=Mock(),_switcher=SimpleNamespace(content=home))
    return invitation(app,home,lambda:True,p.service,result.evaluation.measurement_id)


def test_fresh_and_manual(patient):
    p = patient
    p.manage.options(False,True)
    result = p.record(MeasurementInput(125,75,72))
    assert not p.service.offer(result.evaluation.measurement_id,automatic=True)
    panel, = render(p,result)
    click(panel,"Open optional check-in")
    assert button(panel,"Start check-in")
    assert p.service.pending().current == "invite"


def test_ui_retry_without_duplicate(patient,monkeypatch,caplog):
    p = patient
    result = p.record(MeasurementInput(125,75,72))
    original = p.service.offer
    with monkeypatch.context() as patch:
        patch.setattr(p.service,"offer",Mock(side_effect=OperationalError("private query",{},Exception())))
        panel, = render(p,result)
    assert "private query" not in caplog.text
    click(panel,"Retry check-in")
    assert button(panel,"Start check-in")
    assert original(result.evaluation.measurement_id,automatic=True).current == "invite"
    with p.db.session_scope() as tx:
        assert len(tx.scalars(select(Measurement)).all()) == 1
        assert len(tx.scalars(select(DialogueRecord)).all()) == 1



def test_day_scoped_permission_and_repetition(patient):
    from pressora.services.onboarding import PatientEntry
    p = patient
    p.manage.profile("history", ([],[PatientEntry("Synthetic record")]))
    seed(p)
    p.record(MeasurementInput(155,96,105))
    result = p.record(MeasurementInput(157,97,106))
    item = p.service.offer(result.evaluation.measurement_id,automatic=True)
    permission = p.service.answer(item.request("yes"))
    assert permission.current == "med_permission"
    question = p.service.answer(permission.request("yes"))
    assert question.current == "med_today"
    p.service.answer(question.request("no"))
    latest = p.record(MeasurementInput(156,98,107))
    offer = p.service.offer(latest.evaluation.measurement_id,automatic=True)
    assert offer.selections[0]["excluded"]["med_today"] == "already addressed"
    assert offer.selections[0]["excluded"]["med_permission"] == "already addressed"
    assert offer.selections[0]["selected"] == "pattern"


def test_edited_history_stays_closed(patient):
    from pressora.services.history import History
    p = patient
    before = p.record(MeasurementInput(114,75,72))
    result = p.record(MeasurementInput(125,75,72))
    History(p.db,p.uid).change(before.evaluation.measurement_id,0,"correct",[112,75,72],confirmed=True)
    assert "information changed" in render(p,result)[0].value
    assert p.service.pending() is None
