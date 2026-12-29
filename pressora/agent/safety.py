"""Guarded evaluation of released predicates. No numeric medical cutoffs."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from pressora.agent.data_models import MeasurementInput
from pressora.agent.health_knowledge_base import Catalog, Tier
from pressora.agent.perception import validate_measurement_input
from pressora.agent.reasoning import Scope


@dataclass(frozen=True)
class Observation:
    scope: Scope
    at: datetime
    values: tuple[int, int, int]

    def valid(self):
        return (len(self.values) == 3 and all(type(v) is int for v in self.values)
                and validate_measurement_input(MeasurementInput(*self.values)).is_valid)


@dataclass(frozen=True)
class Evidence:
    owner: Scope
    reading: Observation
    facts: tuple[str, ...]
    history: tuple[Observation, ...] = ()
    valid_until: datetime | None = None
    invalid: tuple[str, ...] = ()
    insufficient: tuple[str, ...] = ()
    stale: tuple[str, ...] = ()
    references: tuple[str, ...] = ()


@dataclass(frozen=True)
class Outcome:
    rule: str
    version: str
    knowledge: tuple
    sources: tuple
    priority: Tier
    active: bool
    reason: str
    explanation: str
    message: str
    citation: str
    approval: str

    @property
    def executed(self):
        return self.active and not self.reason


@dataclass(frozen=True)
class Report:
    scope: Scope
    timestamp: str
    references: tuple
    included: tuple
    excluded: tuple
    order: tuple
    outcomes: tuple[Outcome, ...]

    @property
    def messages(self):
        return tuple(item for item in self.outcomes if item.executed)

    @property
    def lead(self):
        if self.messages and self.order and self.messages[0].priority == self.order[0]:
            return self.messages[0]
        return None

    @property
    def urgent(self):
        return any(item.priority == Tier.URGENT for item in self.messages)

    def payload(self):
        record = asdict(self)
        record["primary_message"] = self.lead.message if self.lead else ""
        for item, row in zip(self.outcomes, record["outcomes"]):
            row["outcome"] = "executed" if item.executed else "excluded"
            row["evidence_status"] = ("verified" if item.executed else
                                      "not evaluated" if not item.active else item.reason)
        return record


def prioritize(tiers, order=tuple(Tier)):
    if (len(order) != len(Tier) or set(order) != set(Tier)
            or tuple(order[:2]) != (Tier.URGENT, Tier.INFORMATION)):
        raise ValueError("Verified safety must remain first.")
    return tuple(t for t in order if t in tiers)


def evidence_reason(rule, data, now, count):
    row = data.reading
    if data.owner != row.scope or not data.owner.patient_id or not data.owner.measurement_id:
        return "ownership mismatch"
    if row.at.utcoffset() is None or row.at > now:
        return "invalid time"
    if rule.max_age_seconds is not None and (now - row.at).total_seconds() >= rule.max_age_seconds:
        return "stale"
    if not row.valid():
        return "invalid measurement"
    if data.valid_until is not None and (data.valid_until.utcoffset() is None or now >= data.valid_until):
        return "stale"
    facts = set(data.facts)
    if ({"consistent", "inconsistent"} <= facts or {"outlier", "unflagged"} <= facts
            or {"all_within", "outside"} <= facts):
        return "contradictory"
    if facts.intersection({"blocked", "mismatch", "inconsistent", "correction"}):
        return "invalid"
    if "stale" in facts:
        return "stale"
    needed = set(rule.requires)
    for keys, reason in ((data.invalid, "invalid"), (data.stale, "stale"),
                         (data.insufficient, "insufficient")):
        if (needed | set(rule.excludes)).intersection(keys):
            return reason
    if facts.intersection(rule.excludes):
        return "excluded"
    if not needed <= facts:
        return "missing"
    if count < rule.min_history:
        return "insufficient"
    return ""


def evaluate(catalog: Catalog, data: Evidence, now: datetime, ordinary=(), order=tuple(Tier)):
    if now.utcoffset() is None:
        raise ValueError("An aware evaluation time is required.")
    if set(ordinary) & {Tier.URGENT, Tier.INFORMATION}:
        raise ValueError("Ordinary findings cannot assert a safety result.")
    today = now.astimezone(timezone.utc).date()
    included, excluded, seen = [], [], set()
    for row in data.history:
        mid = row.scope.measurement_id
        if row.scope.patient_id != data.owner.patient_id:
            excluded.append((None, "foreign"))
        elif (not mid or mid == data.owner.measurement_id or mid in seen or not row.valid()
              or row.at.utcoffset() is None or data.reading.at.utcoffset() is None
              or row.at >= data.reading.at):
            excluded.append((mid, "ineligible history"))
        else:
            seen.add(mid)
            included.append(mid)
    results = []
    for rule in catalog.rules:
        entries = catalog.resolve(rule)
        gate = catalog.gate(rule, today)
        reason = gate or evidence_reason(rule, data, now, len(included))
        citation = " / ".join(f"{k.source.organization} — {k.source.title}" for k in entries)
        results.append(Outcome(rule.id, rule.version, rule.references,
                               tuple(k.source.id for k in entries), rule.priority, not gate,
                               reason, rule.explanation, "" if reason else rule.message,
                               "" if reason else citation, rule.status.value))
    tiers = prioritize(set(ordinary) | {r.priority for r in results if r.executed}, order)
    results.sort(key=lambda r: (order.index(r.priority), r.rule))
    return Report(data.owner, now.isoformat(), data.references, tuple(included),
                  tuple(excluded), tiers, tuple(results))

