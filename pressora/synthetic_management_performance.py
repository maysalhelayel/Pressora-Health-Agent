"""Service measurements in dedicated disposable stores, never the configured patient file."""
from datetime import timedelta, time
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import perf_counter

from sqlalchemy import insert, text
from pressora.database import initialize_database
from pressora.database.base import utc_now
from pressora.database.models import Measurement
from pressora.services.history import History, MeasurementInput, ZONE
from pressora.services.management import Management
from pressora.services.measurements import MeasurementService
from pressora.services.patterns import PatternService
from pressora.synthetic_performance import account, peak


def benchmark(size):
    result = dict(size=size, milliseconds={})

    def measure(key, task):
        start = perf_counter()
        value = task()
        result["milliseconds"][key] = round(1000*(perf_counter()-start),3)
        return value

    with TemporaryDirectory() as tmp:
        db = initialize_database(Path(tmp)/"benchmark.db")
        try:
            uid,pid,secret = account(db)
            now = utc_now()
            with db.session_scope() as tx:
                result["journal"] = tx.scalar(text("PRAGMA journal_mode"))
                tx.execute(insert(Measurement),[
                    dict(patient_id=pid,measured_at=now-timedelta(hours=i),
                         systolic=112+i%11,diastolic=74+i%5,heart_rate=69+i%9) for i in range(1,size)])
            mid = MeasurementService(db,uid).record_measurement(MeasurementInput(118,80,75)).measurement_id
            h,m = History(db,uid), Management(db,uid)
            rows,more = measure("first",h.page)
            page,_ = measure("next",lambda:h.page(offset=20))
            assert len(rows)==20 and more and page
            result["page_lengths"] = [len(rows),len(page)]
            today = now.astimezone(ZONE).date().isoformat()
            measure("filtered",lambda:h.page("One date",today))
            measure("detail",lambda:h.detail(mid))
            refreshed = measure("correct_including_refresh",lambda:h.change(mid,0,"correct",[119,80,75],confirmed=True))
            assert len(refreshed.history)==size
            measure("pattern_review",PatternService(db,uid).review)
            measure("settings",m.preferences)
            measure("schedule",lambda:m.schedule([(time(11),True)]))
            measure("delete_account",lambda:m.delete_account(secret,confirmed=True))
            with db.session_scope() as tx:
                assert not tx.scalar(text("SELECT count(*) FROM measurements"))
            result["peak_kib"] = peak()
        finally:
            db.close()
    return result


if __name__ == "__main__":
    print(json.dumps(dict(platform=platform.platform(),cpu=platform.processor(),
                          python=platform.python_version(),runs=[benchmark(n) for n in (30,100,1000,5000,10000)]),indent=2))

