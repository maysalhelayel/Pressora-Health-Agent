"""Versioned, presentation-independent check-in definitions."""
from dataclasses import dataclass
from typing import Literal

from pressora.agent.reasoning import Action

VERSION = "8.0"
OPTIONS = {
    "yes": "Yes", "no": "No", "unknown": "Not sure", "private": "Prefer not to answer",
    "later": "Not now", "skip": "Skip question", "finish": "Finish interaction",
    "check": "Check my reading", "keep": "Keep my reading", "na": "Not applicable",
}
STANDARD = ("yes", "no", "unknown", "private")
INVITE = ("yes", "later")


@dataclass(frozen=True)
class Question:
    id: str
    category: str
    text: str
    priority: int
    rationale: str
    options: tuple[str, ...] = STANDARD
    any_of: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    excludes: tuple[str, ...] = ()
    actions: tuple[Action, ...] = ()
    after: tuple[tuple[str, str], ...] = ()
    validity: Literal["reading", "day"] = "reading"
    expression: str = "question"
    invitation: bool = False
    version: str = VERSION

    @property
    def allowed(self):
        exits = ("finish",) if self.invitation else ("skip", "finish", "later")
        return self.options + tuple(option for option in exits if option not in self.options)


QUESTIONS = (
    Question("invite", "permission", "Would you like a short check-in?", 0,
             "An optional question is available.", INVITE, invitation=True, expression="follow_up"),
    Question("verify", "verification", "Would you like to check the numbers you entered?", 100,
             "The saved decision requests verification.", ("check", "keep", "later"),
             actions=(Action.VERIFY,), expression="clarify"),
    Question("device", "verification", "Do these numbers match your device display?", 100,
             "You chose to check the saved numbers.", after=(("verify", "check"),)),
    Question("rest", "circumstances", "Were you resting before taking this reading?", 85,
             "Record the circumstances of a target difference or statistical flag.", any_of=("flag", "deviation"), excludes=("repeated",)),
    Question("movement", "circumstances", "Were you moving while taking this reading?", 90,
             "Clarify the reported circumstances.", after=(("rest", "no"), ("rest", "unknown"))),
    Question("med_permission", "permission", "May I ask about your usual medication routine?", 80,
             "Medication is documented and the history includes repeated differences.",
             INVITE, any_of=("repeated", "time_pattern"), requires=("medications",),
             validity="day", invitation=True, expression="follow_up"),
    Question("med_today", "medication", "Have you taken your usual scheduled medication today?", 80,
             "You agreed to describe today's routine.", STANDARD+("na",), requires=("medications",),
             after=(("med_permission", "yes"),), validity="day"),
    Question("med_time", "medication", "Was it taken at your usual time?", 80,
             "You reported taking it today.", STANDARD+("na",), requires=("medications",),
             after=(("med_today", "yes"),), validity="day"),
    Question("pattern", "history", "Was this reading taken at your usual time?", 70,
             "The history includes a repeated difference or a time pattern.",
             any_of=("repeated", "time_pattern", "rise", "fall"), excludes=("limited",)),
    Question("routine", "routine", "Was it easy to follow your measurement schedule today?", 60,
             "A documented schedule has closed opportunities.", requires=("schedule", "schedule_result"),
             validity="day"),
    Question("experience", "experience", "Was it easy to take this reading?", 50,
             "Record how this measurement went.", any_of=("within", "deviation", "target_gap", "partial"),
             excludes=("flag", "verification"), validity="reading"),
    Question("steady", "experience", "Was it difficult to keep the device steady?", 70,
             "Clarify the reported movement during this reading.", after=(("movement", "yes"),)),
    Question("difficulty", "experience", "Was the device difficult to use?", 70,
             "You mentioned difficulty taking this reading.",
             after=(("experience", "no"), ("routine", "no"))),
)
BANK = {q.id: q for q in QUESTIONS}

