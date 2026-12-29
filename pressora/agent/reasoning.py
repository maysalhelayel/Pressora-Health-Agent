"""Finite, monotone forward chaining over scoped evidence. No UI or storage imports."""

from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import sha256
import json
from typing import Iterable

ENGINE_VERSION = "7.0"
RULE_VERSION = "7.0.1"
LIMIT = "Clinical safety assessment has not been implemented."


class Action(StrEnum):
    RECORD = "ACKNOWLEDGE_RECORDING"
    VERIFY = "VERIFY_MEASUREMENT"
    CORRECT = "CORRECT_INPUT"
    COMPARE = "EXPLAIN_TARGETS"
    HISTORY = "PRESENT_HISTORY"
    ANOMALY = "EXPLAIN_STATISTICAL_FLAG"
    LIMITED = "EXPLAIN_INSUFFICIENT_DATA"
    MULTIPLE = "PRESENT_MULTIPLE"
    REVIEW = "REVIEW_INFORMATION"


class Evidence(StrEnum):
    AVAILABLE = "AVAILABLE"
    UNKNOWN = "UNKNOWN"
    MISSING = "UNAVAILABLE"
    INSUFFICIENT = "INSUFFICIENT_DATA"
    OUTDATED = "OUTDATED"
    INVALID = "INVALID"


@dataclass(frozen=True)
class Scope:
    patient_id: int
    measurement_id: int | None


@dataclass(frozen=True)
class Fact:
    scope: Scope
    key: str
    value: str
    source: str
    status: Evidence = Evidence.AVAILABLE


EXCLUSIVE = (
    frozenset(("inconsistent", "consistent")),
    frozenset(("outlier", "unflagged")),
    frozenset(("all_within", "outside", "missing_target")),
)


class WorkingMemory:
    def __init__(self, scope: Scope, facts: Iterable[Fact]):
        self.scope = scope
        self.facts: dict[str, Fact] = {}
        for fact in facts:
            self.add(fact)

    def add(self, fact: Fact) -> bool:
        if fact.scope != self.scope:
            raise PermissionError("Evidence scope mismatch.")
        previous = self.facts.get(fact.key)
        if previous:
            if (previous.value, previous.status) != (fact.value, fact.status):
                raise ValueError(f"Contradictory fact: {fact.key}")
            return False
        if fact.value == "yes" and fact.status == Evidence.AVAILABLE:
            for group in EXCLUSIVE:
                if fact.key not in group:
                    continue
                for other in sorted(group & self.facts.keys()):
                    # Different metrics may independently be unspecified and outside.
                    if {other, fact.key} == {"outside", "missing_target"}:
                        continue
                    other_fact = self.facts[other]
                    if other_fact.value == "yes" and other_fact.status == Evidence.AVAILABLE:
                        raise ValueError(f"Contradictory predicates: {other}, {fact.key}")
        self.facts[fact.key] = fact
        return True


@dataclass(frozen=True)
class Condition:
    key: str
    expected: str = "yes"
    status: Evidence = Evidence.AVAILABLE

    def matches(self, memory: WorkingMemory) -> bool:
        fact = memory.facts.get(self.key)
        return bool(fact and fact.status == self.status and fact.value == self.expected)


@dataclass(frozen=True)
class Conclusion:
    key: str
    value: str = "yes"


@dataclass(frozen=True)
class Rule:
    identifier: str
    name: str
    description: str
    conditions: tuple[Condition, ...]
    conclusion: Conclusion
    priority: int
    template: str
    action: Action | None = None
    version: str = RULE_VERSION

    @property
    def required_facts(self):
        return tuple(c.key for c in self.conditions)


@dataclass(frozen=True)
class Firing:
    rule: str
    version: str
    priority: int
    premises: list[str]
    conclusion: Fact
    explanation: str
    agenda: list[str]


@dataclass(frozen=True)
class Decision:
    primary: Action
    selected_rule: str
    message: str
    secondary: list[str]


@dataclass(frozen=True)
class ReasoningResult:
    scope: Scope
    timestamp: str
    initial: list[Fact]
    trace: list[Firing]
    decision: Decision
    missing: list[str]
    limitations: list[str]
    algorithm_version: str = ENGINE_VERSION
    rule_version: str = RULE_VERSION

    def payload(self):
        return asdict(self)

    @classmethod
    def verified(cls, row, scope, now):
        """Validate the archived digest and the separately stored clock metadata."""
        data = row.payload
        if not isinstance(data, dict):
            raise ValueError("Invalid decision payload.")
        stable = {k: v for k, v in data.items() if k != "timestamp"}
        signature = sha256(json.dumps(stable, sort_keys=True, allow_nan=False).encode()).hexdigest()
        if signature != row.signature:
            raise ValueError("Invalid decision digest.")
        result = cls.restore(data)
        if result.scope != scope:
            raise PermissionError("Stored decision ownership mismatch.")
        if (datetime.fromisoformat(result.timestamp) != row.generated_at or row.generated_at > now
                or result.algorithm_version != ENGINE_VERSION or result.rule_version != RULE_VERSION):
            raise ValueError("Outdated decision.")
        return result

    @classmethod
    def restore(cls, data):
        scope = Scope(**data["scope"])

        def unpack(item):
            if Scope(**item["scope"]) != scope:
                raise PermissionError("Stored trace scope mismatch.")
            return Fact(scope, item["key"], item["value"], item["source"], Evidence(item["status"]))

        decision = data["decision"]
        return cls(scope, data["timestamp"], [unpack(f) for f in data["initial"]],
                   [Firing(**{**f, "conclusion": unpack(f["conclusion"])}) for f in data["trace"]],
                   Decision(**{**decision, "primary": Action(decision["primary"])}),
                   data["missing"], data["limitations"], data["algorithm_version"], data["rule_version"])


def rank(rule: Rule):
    return -rule.priority, rule.identifier


def select_decision(fired: list[Rule]) -> Decision:
    options = sorted((r for r in fired if r.action), key=rank)
    if not options:
        return Decision(Action.REVIEW, "fallback", "Review the recorded information.", [])
    first = options[0]
    # Combined messages already explain their direct premises. Keep every rule in the trace.
    secondary = list(dict.fromkeys(
        r.template for r in options[1:]
        if r.action != Action.RECORD and r.conclusion.key not in first.required_facts
    ))
    return Decision(first.action, first.identifier, first.template, secondary)


def infer(scope: Scope, facts: Iterable[Fact], rules: Iterable[Rule], at: datetime) -> ReasoningResult:
    if at.utcoffset() is None:
        raise ValueError("Reasoning requires an aware timestamp.")
    ordered = sorted(rules, key=rank)
    if len({r.identifier for r in ordered}) != len(ordered):
        raise ValueError("Rule identifiers must be unique.")
    memory = WorkingMemory(scope, facts)
    initial = sorted(memory.facts.values(), key=lambda f: f.key)
    trace, fired = [], []
    while True:
        agenda = []
        for rule in ordered:
            if not all(c.matches(memory) for c in rule.conditions):
                continue
            old = memory.facts.get(rule.conclusion.key)
            if old is None:
                agenda.append(rule)
            elif old.value != rule.conclusion.value or old.status != Evidence.AVAILABLE:
                raise ValueError(f"Conflicting conclusion from {rule.identifier}: {old.key}")
        if not agenda:
            break
        selected = agenda[0]
        derived = Fact(scope, selected.conclusion.key, selected.conclusion.value, selected.identifier)
        memory.add(derived)
        fired.append(selected)
        trace.append(Firing(selected.identifier, selected.version, selected.priority,
                            list(selected.required_facts), derived, selected.template,
                            [r.identifier for r in agenda]))
    return ReasoningResult(
        scope, at.isoformat(), initial, trace, select_decision(fired),
        [f"{f.key}: {f.status}" for f in initial if f.status != Evidence.AVAILABLE],
        [LIMIT, "Associations do not establish cause. Device accuracy is unverified."],
    )
