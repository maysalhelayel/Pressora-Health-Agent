"""Phase 14 integration and transaction boundaries."""
from unittest.mock import Mock

import pytest
from sqlalchemy import event, inspect, text

from pressora.database import initialize_database
from pressora.services.management import Management
from pressora.synthetic_management import scenarios
from pressora.synthetic_performance import account
from test_companion import client


@pytest.fixture(scope="module")
def results():
    return scenarios()


@pytest.mark.parametrize("index",range(64))
def test_workflow(results,index):
    assert results[index]["passed"], results[index]


def test_migration_atomicity(tmp_path):
    db = initialize_database(tmp_path/"upgrade.db")
    uid, _, _ = account(db)
    tables = {"reading_revisions","patient_options","profile_archives","account_sequence"}
    with db.engine.begin() as connection:
        for table in tables:
            connection.execute(text("DROP TABLE " + table))
        connection.execute(text("DELETE FROM schema_migrations WHERE version=8"))

    def fail(conn, cursor, statement, *args):
        if "schema_migrations (version) VALUES (8)" in statement:
            raise RuntimeError("Injected migration failure")

    event.listen(db.engine,"before_cursor_execute",fail)
    try:
        with pytest.raises(RuntimeError, match="Injected"):
            db.initialize()
        assert tables.isdisjoint(inspect(db.engine).get_table_names())
        event.remove(db.engine,"before_cursor_execute",fail)
        db.initialize()
        db.initialize()
        assert Management(db,uid).preferences() == (True,True)
        assert tables.issubset(inspect(db.engine).get_table_names())
    finally:
        db.close()


def test_end_session_cancels_work(client):
    user = client.authenticated_session.current_user
    client.foreground.stop = Mock()
    client.page.overlay = [object()]
    client.end_account_sessions(user,"Session ended.")
    assert not client.page.overlay
    assert client.authenticated_session.current_user is None
    client.foreground.stop.assert_called()



def test_manual_choice(client):
    from test_companion import click, button
    uid = client.authenticated_session.current_user.user_id
    Management(client.database,uid).options(False,False)
    client.show_home()
    home = client._switcher.content
    click(home,*"118","Continue",*"80","Continue",*"75","Save and compare","Open optional check-in")
    assert button(home,"Start check-in")


def test_reminder_opt_out(client):
    from datetime import timedelta
    from pressora.agent.measurement_scheduler import Event, ManualClock, Trigger
    from pressora.database.base import utc_now
    from pressora.services.history import ZONE
    from pressora.services.proactive import ProactiveService
    uid = client.authenticated_session.current_user.user_id
    Management(client.database,uid).options(True,False)
    now = utc_now().astimezone(ZONE) + timedelta(days=1)
    clock = ManualClock(now.replace(hour=8,minute=0,second=0,microsecond=0))
    result,_ = ProactiveService(client.database,uid,clock=clock).send(Event.LOGIN,ready=True)
    assert result is None
    Management(client.database,uid).options(True,True)
    result,_ = ProactiveService(client.database,uid,clock=clock).send(Event.LOGIN,ready=True)
    assert result.trigger == Trigger.DUE


def test_window_after_revised_reading(client):
    import json
    from datetime import timedelta
    from pressora.agent.patient_memory import PatientMemory
    from pressora.database.base import utc_now
    from pressora.services.history import History, MeasurementInput
    from pressora.services.measurements import MeasurementService
    from pressora.services.reasoning import ReasoningService

    uid = client.authenticated_session.current_user.user_id
    service = MeasurementService(client.database,uid)
    h = History(client.database,uid)
    at = utc_now()-timedelta(hours=1)
    earlier = service.record_measurement(MeasurementInput(119,80,70),measured_at=at-timedelta(days=1))
    last = service.record_measurement(MeasurementInput(117,79,72),measured_at=at)
    h.change(earlier.measurement_id,0,"correct",[118,81,71],confirmed=True)
    with client.database.session_scope() as tx:
        dynamic = PatientMemory(tx,uid).get_dynamic_memory(last.patient_id,start=at)
        trace, = dynamic.reasoning_results
        history = json.loads(next(f.value for f in trace.initial if f.key=="eligible_history"))
        assert [item["systolic"] for item in history] == [118]
    edited = h.detail(earlier.measurement_id)[2][-1][0]
    assert next(f.value for f in edited.initial if f.key=="eligible_history") == "[]"
    h.change(earlier.measurement_id,1,"excluded",confirmed=True)
    with pytest.raises(ValueError, match="Excluded"):
        ReasoningService(client.database,uid).review(earlier.measurement_id)
