"""Local benchmark. Never open the application's default database."""
from datetime import UTC, datetime, time, timedelta
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
from secrets import token_urlsafe
from statistics import mean, median
from tempfile import TemporaryDirectory
from time import perf_counter

from sqlalchemy import insert, select

from pressora.agent.adaptive_interaction import Context, select as choose
from pressora.agent.anomaly_detection import detect
from pressora.agent.data_models import MeasurementInput
from pressora.agent.health_reports import Kind, Request
from pressora.agent.measurement_scheduler import ManualClock, Event
from pressora.agent.pattern_models import HistoricalAnalysisContext
from pressora.agent.patient_memory import PatientMemory
from pressora.agent.pattern_recognition import analyze
from pressora.agent.perception import validate_measurement_input
from pressora.agent.production_rules import RULES
from pressora.agent.reasoning import infer
from pressora.database import initialize_database
from pressora.database.models import Measurement, ScheduleRevisionRecord
from pressora.services.authentication import AuthenticationService
from pressora.services.measurements import MeasurementService
from pressora.services.onboarding import OnboardingService, PatientEntry
from pressora.services.proactive import ProactiveService
from pressora.services.reports import ReportService

AT = datetime(2025, 6, 10, 5, tzinfo=UTC)


def account(db, name="research", bounds=(100, 120, None, None, None, None), medication=False):
    auth = AuthenticationService(db)
    secret = token_urlsafe(20)
    user = auth.register(name, secret)
    setup = OnboardingService(db, user.user_id)
    setup.save_personal_information(age=41, sex="Female")
    setup.save_medical_history(conditions=[], medications=[PatientEntry("Example")] if medication else [])
    setup.save_health_targets(**dict(zip(("systolic_min", "systolic_max", "diastolic_min",
                              "diastolic_max", "heart_rate_min", "heart_rate_max"), bounds)))
    setup.complete_onboarding(required_daily_frequency=1, scheduled_times=[time(8)])
    pid = setup.get_state().memory.profile.patient_id
    return user.user_id, pid, secret


def peak():
    if os.name != "nt":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    import ctypes
    class Counters(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("faults", ctypes.c_ulong),
                    ("high", ctypes.c_size_t), ("rest", ctypes.c_size_t * 7)]
    c = Counters()
    c.size = ctypes.sizeof(c)
    if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(c), c.size):
        return c.high // 1024


def benchmark(size, db):
    uid, pid, password = account(db)
    start = AT - timedelta(hours=size)
    with db.session_scope() as tx:
        tx.scalar(select(ScheduleRevisionRecord)).effective_at = start
        tx.execute(insert(Measurement), [
            dict(patient_id=pid, measured_at=start+timedelta(hours=i),
                 systolic=112+i%11, diastolic=76+i%5, heart_rate=70+i%9) for i in range(size-1)])
    sample = MeasurementInput(118, 80, 75)
    service = MeasurementService(db, uid)
    reports = ReportService(db, uid)
    times, errors = {}, []

    def measure(key, fn, cleanup=None):
        values = []
        result = None
        for i in range(4):
            begin = perf_counter()
            try:
                result = fn()
                ms = 1000*(perf_counter()-begin)
                if cleanup:
                    cleanup(result)
                if i:
                    values.append(round(ms, 4))
            except Exception as exc:
                errors.append([key, type(exc).__name__])
                break
        if values:
            times[key] = dict(mean=round(mean(values), 4), median=median(values),
                              p95=max(values), maximum=max(values), samples=values)
        return result

    def login():
        user = AuthenticationService(db).login("research", password)
        return OnboardingService(db, user.user_id).get_state()

    measure("login_profile", login)
    measure("validation", lambda: validate_measurement_input(sample))
    measure("submission", lambda: service.record_with_reasoning(sample, measured_at=AT),
            lambda r: service.delete_reading(pid, r.evaluation.measurement_id, AT))
    trace = service.record_with_reasoning(sample, measured_at=AT).reasoning
    with db.session_scope() as tx:
        memory = PatientMemory(tx, uid)
        dynamic = memory.get_dynamic_memory(pid, include_patterns=False, include_reasoning=False)
        revisions = memory.schedule_history(pid)
    end = AT + timedelta(seconds=1)
    ctx = HistoricalAnalysisContext(pid, start, end, end)
    measure("patterns_including_forest", lambda: analyze(ctx, dynamic, revisions))
    measure("forest", lambda: detect(ctx, dynamic))
    measure("chaining", lambda: infer(trace.scope, trace.initial, RULES, AT))
    context = Context(pid, size, "2025-06-10", trace.decision.primary,
                      tuple(f.conclusion.key for f in trace.trace))
    measure("question", lambda: choose(context, []))
    clock = ManualClock(end)
    scheduler = ProactiveService(db, uid, clock)
    def tick():
        clock.advance(seconds=30)
        return scheduler.send(Event.TICK, ready=True)
    measure("reminder", tick)
    report = measure("report", lambda: reports.generate(Request(Kind.DOCTOR, "All history")))
    if report:
        measure("pdf", lambda: reports.pdf(report))
    return dict(n=size, milliseconds=times, peak_process_kib=peak(), failures=errors)


if __name__ == "__main__":
    output = dict(platform=platform.platform(), cpu=platform.processor(), logical_cpus=os.cpu_count(),
                  python=platform.python_version(), versions={k: version(k) for k in
                  ("scikit-learn", "numpy", "reportlab", "sqlalchemy", "flet")},
                  repeats=3, warmup=1, timeout=None, sizes=[])
    for size in (30, 100, 1000, 5000, 10000):
        with TemporaryDirectory() as tmp:
            db = initialize_database(Path(tmp)/"synthetic.db")
            try:
                output["sizes"].append(benchmark(size, db))
            finally:
                db.close()
        print(json.dumps(output), flush=True)

