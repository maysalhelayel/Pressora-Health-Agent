"""Version-controlled knowledge and release records. No patient data or runtime editor."""
from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Topic(StrEnum):
    BP = "blood pressure"
    PULSE = "heart rate"
    QUALITY = "measurement preparation"
    MEDICATION = "medication safety"
    EDUCATION = "cardiovascular education"
    LIMITATIONS = "measurement limitations"
    ADVICE = "professional advice"
    URGENT = "urgent guidance"


class Status(StrEnum):
    VERIFIED = "verified"
    PENDING = "pending review"
    EXPIRED = "expired"
    REJECTED = "rejected"


class Tier(StrEnum):
    URGENT = "urgent guidance"
    INFORMATION = "safety information"
    VERIFY = "measurement verification"
    TARGET = "target comparison"
    STATISTICS = "statistics"
    EDUCATION = "education"
    ROUTINE = "interaction"


@dataclass(frozen=True)
class Source:
    id: str
    organization: str
    title: str
    reference: str
    updated: date | None
    accessed: date
    available: bool = True


@dataclass(frozen=True)
class Entry:
    id: str
    version: str
    topic: Topic
    plain: str
    technical: str
    source: Source
    population: str
    limitations: str
    status: Status
    reviewer: str
    effective: date | None
    review_due: date


@dataclass(frozen=True)
class Rule:
    id: str
    version: str
    requires: tuple[str, ...]
    excludes: tuple[str, ...]
    references: tuple[tuple[str, str], ...]
    status: Status
    priority: Tier
    message: str
    explanation: str
    min_history: int = 0
    engine: str = "9.0"
    max_age_seconds: int | None = None


@dataclass(frozen=True)
class Approval:
    rule: Rule
    entries: tuple[Entry, ...]
    reviewer: str
    approved: date
    expires: date


@dataclass(frozen=True)
class Catalog:
    entries: tuple[Entry, ...]
    rules: tuple[Rule, ...]
    approvals: tuple[Approval, ...] = ()
    enabled: tuple[tuple[str, str], ...] = ()
    reviewers: tuple[str, ...] = ()

    def __post_init__(self):
        for values in (self.entries, self.rules):
            if len({v.id for v in values}) != len(values):
                raise ValueError("Only one revision per identifier can be released.")

    def resolve(self, rule):
        index = {(k.id, k.version): k for k in self.entries}
        return tuple(index[key] for key in rule.references if key in index)

    def gate(self, rule, today):
        if rule not in self.rules or rule.engine != "9.0":
            return "incompatible version"
        entries = self.resolve(rule)
        if not entries or len(entries) != len(rule.references):
            return "missing source"
        for k in entries:
            s = k.source
            if not s.available:
                return "unavailable source"
            if (not all(x.strip() for x in (s.id, s.organization, s.title, s.reference, k.id,
                    k.version, k.plain, k.technical, k.population, k.limitations))
                    or s.accessed > today or (s.updated and s.updated > s.accessed)):
                return "invalid source"
            if k.status == Status.EXPIRED or today >= k.review_due:
                return "expired source"
            if (k.status != Status.VERIFIED or not k.effective or k.effective > today
                    or not k.reviewer or k.reviewer not in self.reviewers):
                return "unreviewed knowledge"
        if rule.status != Status.VERIFIED:
            return "unapproved rule"
        if (not rule.requires or rule.min_history < 0 or not rule.message.strip()
                or (rule.max_age_seconds is not None and rule.max_age_seconds <= 0)
                or not rule.explanation.strip() or not rule.id or not rule.version
                or rule.priority not in (Tier.URGENT, Tier.INFORMATION, Tier.EDUCATION)):
            return "invalid definition"
        if not any(a.rule == rule and a.entries == entries and a.reviewer
                   and a.reviewer in self.reviewers and a.approved <= today < a.expires
                   and all(k.source.accessed <= a.approved for k in entries)
                   for a in self.approvals):
            return "no current approval"
        if (rule.id, rule.version) not in self.enabled:
            return "disabled"
        return ""


CDC = Source("CDC-BP", "Centers for Disease Control and Prevention",
             "Measuring Your Blood Pressure", "https://www.cdc.gov/high-blood-pressure/measure/index.html",
             date(2026, 10, 13), date(2026, 12, 28))
PREPARATION = Entry(
    "K01", "1", Topic.QUALITY, "How you sit can affect a blood pressure reading.",
    "The CDC describes seated posture and arm support during cuff measurement.",
    CDC, "People measuring seated blood pressure", "Does not establish device accuracy or clinical risk.",
    Status.PENDING, "Clinical reviewer required", None, date(2027, 6, 28))
QUALITY = Rule("Q01", "1", ("reading",), ("verification", "blocked"),
               (("K01", "1"),), Status.PENDING, Tier.EDUCATION, PREPARATION.plain,
               "The topic is preparation for a seated cuff measurement.")
RELEASE = Catalog((PREPARATION,), (QUALITY,))

