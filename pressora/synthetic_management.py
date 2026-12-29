"""Integrated management regression checks using disposable synthetic accounts."""
from datetime import time, timedelta
import json
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import insert, text
from sqlalchemy.exc import IntegrityError

from pressora.agent.health_reports import Request
from pressora.agent.measurement_scheduler import Event, ManualClock, S, Trigger
from pressora.agent.patient_memory import PatientMemory
from pressora.database import initialize_database
from pressora.database.base import Base, utc_now
from pressora.database.models import Measurement
from pressora.services.authentication import AuthenticationError, AuthenticationService
from pressora.services.dialogue import DialogueService
from pressora.services.history import History, MeasurementInput, ZONE
from pressora.services.management import Management
from pressora.services.measurements import MeasurementService
from pressora.services.onboarding import PatientEntry
from pressora.services.proactive import ProactiveService
from pressora.services.reports import ReportService
from pressora.synthetic_performance import account
from pressora.ui.visual import Preferences


def scenarios():
    rows = []

    def check(name, actual, expected=True):
        rows.append(dict(scenario=name, expected=expected, actual=actual, passed=actual == expected))

    def blocked(name, error, action):
        try:
            action()
        except error:
            check(name, True)
        else:
            check(name, False)

    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"test.db"
        db = initialize_database(path)
        try:
            uid, pid, secret = account(db)
            other, _, _ = account(db, "second")
            h, m = History(db, uid), Management(db, uid)
            service = MeasurementService(db, uid)
            now = utc_now()

            def memory(method="get_dynamic_memory"):
                with db.session_scope() as tx:
                    return getattr(PatientMemory(tx, uid), method)(pid)

            check("Empty history", h.page() == ([], False))
            with db.session_scope() as tx:
                tx.execute(insert(Measurement), [
                    dict(patient_id=pid, systolic=112+i%10, diastolic=70+i%6, heart_rate=70+i%7,
                         measured_at=now-timedelta(days=i)) for i in range(2, 44)])
            mid = service.record_measurement(MeasurementInput(118,80,75),
                                             measured_at=now-timedelta(days=1)).measurement_id
            last = service.record_measurement(MeasurementInput(116,77,73)).measurement_id
            day = (now-timedelta(days=1)).astimezone(ZONE).date().isoformat()
            page, more = h.page()
            check("Bounded newest page", [len(page),more], [20,True])
            check("Second page disjoint", not {e.original.measurement_id for e in page}.intersection(
                e.original.measurement_id for e in h.page(offset=20)[0]))
            check("Oldest first", h.page(oldest=True)[0][0].original.measured_at == now-timedelta(days=43))
            check("Custom inclusive date", [e.original.measurement_id for e in h.page("Custom",day,day)[0]], [mid])
            check("Seven local dates", len(h.page("7 days")[0]), 7)
            blocked("Invalid calendar input", ValueError, lambda:h.page("One date","2001-02-30"))
            entry, _, traces = h.detail(mid)
            check("Historical detail", entry.values, [118,80,75])
            check("Original evidence", bool(traces))
            foreign = History(db,other)
            blocked("Foreign detail", LookupError, lambda:foreign.detail(mid))
            blocked("Foreign correction", LookupError, lambda:foreign.change(mid,0,"correct",[111,75,70],confirmed=True))
            blocked("Foreign exclusion", LookupError, lambda:foreign.change(mid,0,"excluded",confirmed=True))
            try:
                deleted = MeasurementService(db,other).delete_reading(pid,mid,entry.original.measured_at)
            except (PermissionError, LookupError, ValueError):
                deleted = False
            check("Foreign deletion blocked", not deleted and h.detail(mid)[0].number == 0)
            reports = ReportService(db,uid)
            snapshot = reports.generate(Request(period="All history"))
            old = snapshot.read(pid)
            m.profile("targets",dict(systolic_min=130,systolic_max=140))
            check("New target",memory("get_static_memory").health_targets.systolic_min,130)
            check("Saved target unchanged",h.detail(mid)[0].saved == entry.saved)
            blocked("Unconfirmed correction",ValueError,lambda:h.change(mid,0,"correct",[123,80,75]))
            blocked("Inconsistent correction",ValueError,lambda:h.change(mid,0,"correct",[25,88,75],confirmed=True))
            with patch("pressora.services.history.refresh_patterns",side_effect=RuntimeError):
                blocked("Refresh failure",RuntimeError,lambda:h.change(mid,0,"correct",[121,80,75],confirmed=True))
            check("Revision rolled back",h.detail(mid)[0].number,0)
            result = h.change(mid,0,"correct",[119,80,75],confirmed=True)
            check("Recalculated pattern count",len(result.history),44)
            check("Systolic correction",h.detail(mid)[0].values,[119,80,75])
            check("Reused original bounds",h.detail(mid)[0].evaluated.result.systolic.status.value,"WITHIN_TARGET")
            blocked("Stale revision",ValueError,lambda:h.change(mid,0,"excluded",confirmed=True))
            h.change(mid,1,"correct",[119,80,81],confirmed=True)
            check("Heart rate correction",h.detail(mid)[0].values,[119,80,81])
            check("Revision chain",[r.supersedes for r in h.detail(mid)[1]],[0,1])
            check("Only one current event", [r.heart_rate for r in memory().measurements if r.measurement_id==mid],[81])
            check("Original trace retained and stale",h.detail(mid)[2][0] == (traces[0][0],True))
            check("Original values retained",h.detail(mid)[0].original == entry.original)
            h.change(mid,2,"excluded",confirmed=True)
            dynamic = memory()
            check("Excluded from baseline",len(dynamic.baseline_measurements),43)
            check("Still counts for attendance",len(dynamic.measurements),44)
            latest = h.detail(last)[2]
            check("Old anomaly evidence stale",latest[0][1] and not latest[-1][1])
            forest = next(f.value for f in latest[-1][0].initial if f.key=="forest_evidence")
            forest = json.loads(forest)
            check("Filtered forest training",mid not in forest["training"] and len(forest["training"])>0)
            check("Frozen report",snapshot.read(pid)==old and old["eligible"]==44)
            check("Regenerated report",reports.generate(Request(period="All history")).read(pid)["eligible"],43)
            h.change(mid,3,"non_event",confirmed=True)
            check("Non-event removes attendance",len(memory().measurements),43)
            h.change(mid,4,"restore",confirmed=True)
            check("Restore latest correction",len(memory().baseline_measurements),44)
            m.profile("personal",(42,"Female"))
            check("Age update",memory("get_static_memory").profile.age,42)
            m.profile("history",([PatientEntry("Example condition")],[PatientEntry("Example medication")]))
            static = memory("get_static_memory")
            check("Condition update",static.conditions[0].condition_name,"Example condition")
            check("Medication update",static.medications[0].medication_name,"Example medication")
            prior = memory("schedule_history")
            clock = ManualClock((now.astimezone(ZONE)+timedelta(days=1)).replace(hour=8,minute=0,second=0,microsecond=0))
            proactive = ProactiveService(db,uid,clock=clock)
            due,_ = proactive.send(Event.LOGIN,ready=True)
            check("Due before change",due.trigger == Trigger.DUE)
            m.schedule([(time(8),True),(time(13),True)])
            check("Add slot",len(memory("get_static_memory").schedules),2)
            ledger = memory("proactive")
            check("Obsolete prompt cancelled",any(r["state"]==S.CANCELLED for r in ledger["reminders"].values()))
            m.schedule([(time(9),True),(time(13),False)])
            check("Edit and disable",sum(s.enabled for s in memory("get_static_memory").schedules),1)
            m.schedule([])
            check("Remove all",len(memory("get_static_memory").schedules),0)
            check("Prior schedule retained",list(memory("schedule_history"))[:len(prior)]==list(prior))
            m.options(False,False)
            check("No automatic invitation",not DialogueService(db,uid).offer(last,automatic=True))
            check("Reminder preference",m.preferences()[1],False)
            check("Other patient defaults",list(Management(db,other).preferences()),[True,True])
            store = {}
            page = SimpleNamespace(client_storage=SimpleNamespace(get=store.get,set=store.__setitem__))
            prefs = Preferences(page)
            prefs.dark = prefs.large = prefs.motion["reduced"] = True
            prefs.save()
            check("Dark theme restored",Preferences(page).dark)
            check("Larger type restored",Preferences(page).scale,1.25)
            check("Reduced motion restored",Preferences(page).motion["reduced"])
            db.close()
            db = initialize_database(path)
            m = Management(db,uid)
            check("Restart preferences",list(m.preferences()),[False,False])
            new = token_urlsafe(21)
            blocked("Wrong current password",AuthenticationError,lambda:m.password(new,new,new))
            blocked("Password mismatch",AuthenticationError,lambda:m.password(secret,new,secret))
            m.password(secret,new,new)
            auth = AuthenticationService(db)
            blocked("Prior password rejected",AuthenticationError,lambda:auth.login("research",secret))
            check("New password accepted",auth.login("research",new).user_id,uid)
            blocked("Cancel deletion",ValueError,lambda:m.delete_account(new))
            blocked("Reauthenticate deletion",AuthenticationError,lambda:m.delete_account(secret,confirmed=True))
            with db.session_scope() as tx:
                tx.execute(text("CREATE TRIGGER stop BEFORE DELETE ON users BEGIN SELECT RAISE(ABORT,'test'); END"))
            blocked("Injected deletion failure",IntegrityError,lambda:m.delete_account(new,confirmed=True))
            check("Rollback retains revisions",History(db,uid).detail(mid)[0].number,5)
            with db.session_scope() as tx:
                tx.execute(text("DROP TRIGGER stop"))
            m.delete_account(new,confirmed=True)
            with db.session_scope() as tx:
                check("No owned dependencies",sum(tx.scalar(text(f"SELECT count(*) FROM {t.name} WHERE patient_id=:p"),
                      dict(p=pid)) for t in Base.metadata.sorted_tables if "patient_id" in t.c),0)
            blocked("Deleted login",AuthenticationError,lambda:auth.login("research",new))
            check("Deletion isolation",Management(db,other).preferences()==(True,True))
            check("Identity not recycled",account(db,"research")[0] != uid)
        finally:
            db.close()
    return rows


if __name__ == "__main__":
    print(json.dumps(scenarios(),indent=2))

