"""Scoped history, immutable revisions and transactional refresh."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text

from pressora.agent.data_models import MeasurementInput
from pressora.agent.patient_memory import PatientMemory, _measurement_memory, _measurement_evaluation_memory
from pressora.agent.perception import validate_measurement_input
from pressora.agent.reasoning import ReasoningResult, Scope
from pressora.agent.revisions import comparison, latest
from pressora.database.base import utc_now
from pressora.database.models import Measurement, MeasurementEvaluation, ReadingRevision, ReasoningRecord
from pressora.database.repositories import PatientProfileRepository
from pressora.services.patterns import refresh_patterns
from pressora.services.reasoning import reason_in_session

ZONE = ZoneInfo("Asia/Amman")
LIMIT = 20


def owner(db, uid):
    profile = next(iter(PatientProfileRepository(db, uid).list_for_user()), None)
    if not profile:
        raise PermissionError("Profile unavailable.")
    return profile


def dates(period, first="", last="", today=None):
    today = today or utc_now().astimezone(ZONE).date()
    if period == "All":
        return None, None
    if period in ("7 days", "30 days", "90 days"):
        end = today
        start = end - timedelta(days=int(period.split()[0])-1)
    elif period in ("Custom", "One date"):
        start = date.fromisoformat(first)
        end = start if period == "One date" else date.fromisoformat(last)
    else:
        raise ValueError("Unknown date filter.")
    if start > end or end > today:
        raise ValueError("Choose an ordered date range through today.")
    return datetime.combine(start,time.min,ZONE), datetime.combine(end+timedelta(days=1),time.min,ZONE)


@dataclass(frozen=True)
class Entry:
    original: object
    revision: object
    saved: object
    evaluated: object
    summary: str

    @property
    def number(self):
        return self.revision.number if self.revision else 0

    @property
    def state(self):
        return self.revision.state if self.revision else "active"

    @property
    def values(self):
        r = self.original
        return self.revision.values_after if self.revision else [r.systolic, r.diastolic, r.heart_rate]


class History:
    def __init__(self, database, uid):
        self.database, self.uid = database, uid

    def page(self, period="All", first="", last="", oldest=False, offset=0):
        start, end = dates(period, first, last)
        if offset < 0:
            raise ValueError("Invalid page.")
        with self.database.session_scope() as db:
            db.execute(text("BEGIN"))
            pid = owner(db,self.uid).id
            q = select(Measurement).where(Measurement.patient_id == pid)
            if start:
                q = q.where(Measurement.measured_at >= start, Measurement.measured_at < end)
            order = (Measurement.measured_at, Measurement.id)
            if not oldest:
                order = tuple(k.desc() for k in order)
            rows = list(db.scalars(q.order_by(*order).offset(offset).limit(LIMIT+1)))
            return self._entries(db,pid,rows[:LIMIT]), len(rows)>LIMIT

    def _entries(self, db, pid, rows):
        ids = [r.id for r in rows]
        rev = latest(db,pid,ids)
        static = PatientMemory(db,self.uid).get_static_memory(pid) if rev else None
        saved = {r.measurement_id:_measurement_evaluation_memory(r) for r in db.scalars(
            select(MeasurementEvaluation).where(MeasurementEvaluation.patient_id==pid,
                                                MeasurementEvaluation.measurement_id.in_(ids)))}
        summaries = {}
        for mid, message in db.execute(select(ReasoningRecord.measurement_id,
                func.json_extract(ReasoningRecord.payload, "$.decision.message")).where(
                ReasoningRecord.patient_id==pid, ReasoningRecord.measurement_id.in_(ids))
                .order_by(ReasoningRecord.id)):
            summaries.setdefault(mid,message)
        return [Entry(_measurement_memory(r), rev.get(r.id), saved.get(r.id),
                      comparison(saved.get(r.id),rev.get(r.id),static),summaries.get(r.id)) for r in rows]

    def detail(self, mid):
        with self.database.session_scope() as db:
            db.execute(text("BEGIN"))
            pid = owner(db,self.uid).id
            row = self._owned(db,pid,mid)
            revisions = list(db.scalars(select(ReadingRevision).where(ReadingRevision.patient_id==pid,
                ReadingRevision.measurement_id==mid).order_by(ReadingRevision.number)))
            traces = list(db.scalars(select(ReasoningRecord).where(ReasoningRecord.patient_id==pid,
                ReasoningRecord.measurement_id==mid).order_by(ReasoningRecord.id)))
            changed = db.scalar(select(func.max(ReadingRevision.changed_at)).join(Measurement,
                Measurement.id==ReadingRevision.measurement_id).where(ReadingRevision.patient_id==pid,
                Measurement.measured_at <= row.measured_at))
            findings = []
            for trace in traces:
                try:
                    result = ReasoningResult.verified(trace,Scope(pid,mid),utc_now())
                except (ValueError, KeyError, TypeError, PermissionError):
                    continue
                findings.append((result,bool(changed and trace.generated_at < changed)))
            return self._entries(db,pid,[row])[0], revisions, findings

    @staticmethod
    def _owned(db,pid,mid):
        row = db.scalar(select(Measurement).where(Measurement.patient_id==pid,Measurement.id==mid))
        if not row:
            raise LookupError("Reading unavailable.")
        return row

    def change(self, mid, expected, action, values=None, *, confirmed=False):
        if confirmed is not True or action not in {"correct","restore","excluded","non_event"}:
            raise ValueError("Confirm the requested change.")
        with self.database.session_scope() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            pid = owner(db,self.uid).id
            base = self._owned(db,pid,mid)
            entry, = self._entries(db,pid,[base])
            if expected != entry.number or base.measured_at > utc_now():
                raise ValueError("Reload this reading before changing it.")
            after = entry.values
            if action == "correct":
                check = validate_measurement_input(MeasurementInput(*values))
                if not check.is_valid:
                    raise ValueError(check.message)
                v = check.measurement
                after = [v.systolic,v.diastolic,v.heart_rate]
                if entry.state != "active" or after == entry.values:
                    raise ValueError("Restore the reading first or enter a different value.")
            elif action == "restore" and entry.state == "active" or action == entry.state:
                raise ValueError("The reading already has that status.")
            state = "active" if action in ("correct","restore") else action
            db.add(ReadingRevision(patient_id=pid,measurement_id=mid,number=expected+1,
                   supersedes=expected,before=entry.values,values_after=after,action=action,state=state))
            db.flush()
            memory = PatientMemory(db,self.uid)
            now = utc_now()
            history = memory.get_dynamic_memory(pid,end=now,include_patterns=False,include_reasoning=False)
            result = refresh_patterns(memory,pid,history,now)
            # Recompute the edited reading at its own cutoff and the current eligible endpoint.
            if history.baseline_measurements:
                last = max(history.baseline_measurements,key=lambda r:(r.measured_at,r.measurement_id))
                for row in history.baseline_measurements:
                    if row.measurement_id in (mid,last.measurement_id):
                        reason_in_session(memory,pid,row.measurement_id,history=history)
            return result

