"""Finite, deterministic optional dialogue. No UI or persistence dependencies."""
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

from pressora.agent.question_bank import BANK, VERSION, QUESTIONS, Question
from pressora.agent.reasoning import Action

ENGINE = "8.0"
ZONE = ZoneInfo("Asia/Amman")


class State(StrEnum):
    IDLE = "IDLE"
    INVITING = "INVITING"
    SELECTING = "SELECTING_QUESTION"
    ASKING = "ASKING"
    WAITING = "WAITING_FOR_ANSWER"
    VALIDATING = "VALIDATING_ANSWER"
    PROCESSING = "PROCESSING_ANSWER"
    FOLLOW = "SELECTING_FOLLOW_UP"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"
    ERROR = "ERROR"


S = State
TERMINAL = {S.COMPLETED, S.SKIPPED, S.CANCELLED, S.ERROR}
EDGES = {
    S.IDLE: {S.SELECTING},
    S.SELECTING: {S.INVITING, S.COMPLETED, S.ASKING},
    S.INVITING: {S.VALIDATING, S.CANCELLED},
    S.ASKING: {S.WAITING},
    S.WAITING: {S.VALIDATING, S.CANCELLED},
    S.VALIDATING: {S.PROCESSING, S.ERROR},
    S.PROCESSING: {S.SELECTING, S.FOLLOW, S.SKIPPED, S.CANCELLED, S.COMPLETED},
    S.FOLLOW: {S.ASKING, S.COMPLETED},
}


class AnswerKind(StrEnum):
    ANSWERED = "answered"
    SKIPPED = "skipped"
    DECLINED = "declined"
    UNKNOWN = "unknown"
    NA = "not_applicable"


KINDS = {"skip": AnswerKind.SKIPPED, "later": AnswerKind.DECLINED,
         "private": AnswerKind.DECLINED, "unknown": AnswerKind.UNKNOWN,
         "na": AnswerKind.NA, "finish": AnswerKind.SKIPPED}


@dataclass(frozen=True)
class Context:
    patient: int
    measurement: int
    day: str
    action: str
    findings: tuple[str, ...]
    evidence: dict = field(default_factory=dict)
    previous: tuple[str, ...] = ()
    declined: bool = False


@dataclass(frozen=True)
class Answer:
    question: str
    version: str
    option: str
    kind: str
    timestamp: str
    source: str = "self_report"


@dataclass(frozen=True)
class Request:
    patient: int
    measurement: int
    session: str
    question: str
    version: str
    option: str


def day_of(at):
    if at.utcoffset() is None:
        raise ValueError("An aware time is required.")
    return at.astimezone(ZONE).date().isoformat()


def eligible(q: Question, ctx: Context, answers: list[Answer]):
    if ctx.action not in {action.value for action in Action}:
        return "unknown decision"
    if ctx.declined:
        return "declined today"
    if q.id in ctx.previous or any(a.question == q.id for a in answers):
        return "already addressed"
    facts = set(ctx.findings)
    if facts & {"safety_hold", "blocked", "stale", "unavailable", "mismatch", "no_comparison", "correction"}:
        return "unverified evidence"
    if q.id == "invite":
        return "reserved invitation"
    if q.actions and ctx.action not in q.actions:
        return "different action"
    if q.any_of and not facts.intersection(q.any_of):
        return "missing supporting finding"
    if not facts.issuperset(q.requires) or facts.intersection(q.excludes):
        return "context requirement not met"
    last = answers[-1] if answers and answers[-1].question != "invite" else None
    if last:
        if (last.question, last.option) not in q.after:
            return "different branch"
    elif q.after:
        return "follow-up only"
    return ""


def select(ctx, answers, bank=QUESTIONS):
    excluded, candidates = {}, []
    for q in bank:
        reason = eligible(q, ctx, answers)
        if reason:
            excluded[q.id] = reason
        else:
            candidates.append(q)
    candidates.sort(key=lambda q: (-q.priority, q.id))
    selected = candidates[0] if candidates else None
    return selected, dict(eligible={q.id: q.priority for q in candidates}, excluded=excluded,
                          selected=selected.id if selected else None,
                          rationale=selected.rationale if selected else "No relevant question.",
                          bank_version=VERSION)


@dataclass
class Session:
    id: str
    context: Context
    started: str
    limit: int = 3
    engine: str = ENGINE
    bank: str = VERSION
    state: State = S.IDLE
    current: str = ""
    answers: list[Answer] = field(default_factory=list)
    facts: list[dict] = field(default_factory=list)
    transitions: list[dict] = field(default_factory=list)
    selections: list[dict] = field(default_factory=list)
    reason: str = ""

    def move(self, target, event):
        if target not in EDGES.get(self.state, ()):
            raise ValueError("Invalid dialogue transition.")
        self.transitions.append(dict(before=self.state, event=event, after=target))
        self.state = target
        if target in TERMINAL:
            self.current, self.reason = "", event

    @property
    def active(self):
        return self.state in (S.INVITING, S.WAITING)

    @property
    def question(self):
        return BANK[self.current]

    def request(self, option):
        return Request(self.context.patient, self.context.measurement, self.id,
                       self.current, self.question.version, option)

    def choose(self, invite=False):
        q, report = select(self.context, self.answers)
        self.selections.append(report)
        if not q:
            self.move(S.COMPLETED, "no eligible question")
        elif invite:
            self.current = "invite"
            self.move(S.INVITING, "offer optional check-in")
        else:
            self.current = q.id
            self.move(S.ASKING, q.id)
            self.move(S.WAITING, "options ready")

    @classmethod
    def begin(cls, sid, ctx, now, limit=3):
        if type(limit) is not int or limit < 1 or day_of(now) != ctx.day:
            raise ValueError("Invalid session settings.")
        session = cls(sid, ctx, now.isoformat(), limit)
        session.move(S.SELECTING, "start")
        session.choose(invite=True)
        return session

    def validate(self, request, now):
        if request.patient != self.context.patient:
            raise PermissionError("Wrong account.")
        if not self.active or self.engine != ENGINE or self.bank != VERSION:
            raise ValueError("Inactive dialogue.")
        if self.current not in BANK or (self.current == "invite") != (self.state == S.INVITING):
            raise ValueError("Question and state disagree.")
        if not isinstance(request.option, str) or request != self.request(request.option) or request.option not in self.question.allowed:
            raise ValueError("Invalid or stale answer.")
        latest = self.answers[-1].timestamp if self.answers else self.started
        if day_of(now) != self.context.day or now < datetime.fromisoformat(latest):
            raise ValueError("Expired or out-of-order response.")
        chosen, _ = select(self.context, self.answers)
        if not chosen or (self.current != "invite" and self.current != chosen.id):
            raise ValueError("Question no longer eligible.")

    def accept(self, request, now):
        self.validate(request, now)
        self.move(S.VALIDATING, "current request")
        q, option = self.question, request.option
        kind = KINDS.get(option, AnswerKind.ANSWERED)
        self.move(S.PROCESSING, "validated")
        self.answers.append(Answer(q.id, q.version, option, kind, now.isoformat()))
        if not q.invitation and kind == AnswerKind.ANSWERED:
            self.facts.append(dict(source="self_report", key=q.id, value=option,
                                   validity=q.validity, at=now.isoformat()))
        if option == "finish":
            self.move(S.CANCELLED, "finished by user")
        elif option in ("skip", "later", "private"):
            self.move(S.SKIPPED, option)
        elif q.id == "invite":
            self.move(S.SELECTING, "accepted invitation")
            self.choose()
        elif sum(not BANK[a.question].invitation for a in self.answers) >= self.limit:
            self.move(S.COMPLETED, "question limit")
        else:
            self.move(S.FOLLOW, "reconsider after answer")
            self.choose()

    def payload(self):
        return asdict(self)

    @classmethod
    def restore(cls, data):
        ctx = dict(data["context"])
        for key in ("findings", "previous"):
            ctx[key] = tuple(ctx[key])
        saved = cls(**{**data, "context": Context(**ctx), "state": S(data["state"]),
                       "answers": [Answer(**a) for a in data["answers"]]})
        if saved.bank == VERSION and saved.engine == ENGINE:
            replay = cls.begin(saved.id, saved.context, datetime.fromisoformat(saved.started), saved.limit)
            for answer in saved.answers:
                if not replay.active:
                    raise ValueError("Unexpected answer after termination.")
                replay.accept(replay.request(answer.option), datetime.fromisoformat(answer.timestamp))
            if saved.state == S.CANCELLED and replay.active:
                replay.move(S.CANCELLED, "superseded by new reading")
            # Early 8.0 archives predate the steady follow-up. Only an unanswered,
            # superseded invitation may omit this ineligible question from its audit.
            if (replay != saved and saved.bank == "8.0" and saved.state == S.CANCELLED
                    and not saved.answers and len(replay.selections) == 1
                    and replay.selections[0]["excluded"].get("steady") == "follow-up only"):
                del replay.selections[0]["excluded"]["steady"]
            if replay != saved:
                raise ValueError("Damaged dialogue history.")
        return saved

