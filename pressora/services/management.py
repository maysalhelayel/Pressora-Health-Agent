"""Authenticated local settings and record administration. No medical decisions."""
from dataclasses import asdict
from datetime import time
import json

from sqlalchemy import delete, text

from pressora.agent.measurement_scheduler import END, S, move
from pressora.agent.patient_memory import PatientMemory
from pressora.database.base import utc_now
from pressora.database.models import (MeasurementSchedule, PatientOptions, PatientProfile,
                                      ProfileArchive, User)
from pressora.database.repositories import (MeasurementScheduleRepository, UserRepository,
    HealthConditionRepository, MedicationRepository, PatientProfileRepository, HealthTargetsRepository)
from pressora.security.passwords import verify_password
from pressora.services.authentication import AuthenticationError, AuthenticationService
from pressora.services.history import owner
from pressora.services.onboarding import OnboardingService, SEX_OPTIONS


class Management:
    def __init__(self, database, uid):
        self.database, self.uid = database, uid

    def preferences(self):
        with self.database.session_scope() as db:
            options = db.get(PatientOptions, owner(db,self.uid).id)
            return (options.invitations,options.reminders) if options else (True,True)

    def options(self, invitations, reminders):
        if any(type(v) is not bool for v in (invitations,reminders)):
            raise ValueError("Choose both preferences.")
        with self.database.session_scope() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            pid = owner(db,self.uid).id
            db.merge(PatientOptions(patient_id=pid,invitations=invitations,reminders=reminders))

    def profile(self, section, values):
        with self.database.session_scope() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            profile = owner(db,self.uid)
            pid = profile.id
            memory = PatientMemory(db,self.uid)
            static = memory.get_static_memory(pid)
            db.add(ProfileArchive(patient_id=pid,context=json.loads(json.dumps(asdict(static),default=str))))
            if section == "personal":
                age, sex = values
                if sex not in SEX_OPTIONS or type(age) is not int or age < 0:
                    raise ValueError("Check age and sex.")
                PatientProfileRepository(db,self.uid).update(pid,age=age,sex=sex)
            elif section == "history":
                for cls, entries in zip((HealthConditionRepository,MedicationRepository),values,strict=True):
                    repo = cls(db,self.uid)
                    OnboardingService._replace_entries(repo,repo.list_for_patient(pid),entries,pid)
            elif section == "targets":
                HealthTargetsRepository(db,self.uid).set_for_patient(pid,**values)
            else:
                raise ValueError("Unknown section.")

    def schedule(self, slots):
        clocks = [t for t,_ in slots]
        if any(not isinstance(t,time) or t.second or t.microsecond or type(on) is not bool
               for t,on in slots):
            raise ValueError("Use local times with whole minutes.")
        OnboardingService._validate_schedule(None,clocks,require_exact_count=False)
        with self.database.session_scope() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            profile = owner(db,self.uid)
            pid = profile.id
            repo = MeasurementScheduleRepository(db,self.uid)
            old = sorted(s.scheduled_time for s in repo.list_for_patient(pid) if s.enabled)
            active = sorted(t for t,on in slots if on)
            db.execute(delete(MeasurementSchedule).where(MeasurementSchedule.patient_id==pid))
            db.add_all([MeasurementSchedule(patient_id=pid,scheduled_time=t,enabled=on) for t,on in slots])
            # The v7 profile requires a positive frequency. An empty revision pauses the plan.
            if active:
                profile.required_daily_frequency = len(active)
            db.flush()
            repo.snapshot(pid)
            if old != active:
                memory = PatientMemory(db,self.uid)
                ledger = memory.proactive(pid)
                for r in ledger.get("reminders",{}).values():
                    if r["state"] not in END:
                        move(r,S.CANCELLED,utc_now().isoformat(),"schedule replaced")
                memory.save_proactive(pid,ledger)

    def _verified(self, db, password):
        user = db.get(User,self.uid)
        if not user or not password or not verify_password(password,user.password_hash):
            raise AuthenticationError("Check your current password.")

    def password(self, current, new, confirmation):
        with self.database.session_scope() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            self._verified(db,current)
            if new != confirmation:
                raise AuthenticationError("The new passwords do not match.")
            AuthenticationService._validate_password(new)
            if new == current:
                raise AuthenticationError("Choose a different password.")
            UserRepository(db).update(self.uid,password=new)

    def delete_account(self, password, *, confirmed=False):
        if confirmed is not True:
            raise ValueError("Confirm permanent account deletion.")
        with self.database.session_scope() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            if db.scalar(text("PRAGMA foreign_keys")) != 1:
                raise RuntimeError("Deletion unavailable.")
            self._verified(db,password)
            db.execute(delete(PatientProfile).where(PatientProfile.user_id==self.uid))
            db.execute(delete(User).where(User.id==self.uid))
            if db.execute(text("PRAGMA foreign_key_check")).first():
                raise RuntimeError("Deletion integrity check failed.")

