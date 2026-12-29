"""Acceptance cases and generic production system invariants."""

from dataclasses import replace

import pytest

from pressora.agent.production_rules import RULES
from pressora.agent.reasoning import (
    Action, Condition, Conclusion, Evidence, Fact, ReasoningResult, Scope, WorkingMemory, infer,
)
from pressora.synthetic_reasoning import AT, CASES, SCOPE, evaluate


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_synthetic_acceptance(case):
    report = evaluate(case)
    assert report["passed"], report


def facts(*keys):
    return [Fact(SCOPE, k, "yes", "test") for k in keys]


def test_equal_priority_order_and_determinism():
    inputs = facts("consistent", "comparison", "analysis", "increasing", "decreasing")
    a = infer(SCOPE, inputs, RULES, AT)
    b = infer(SCOPE, reversed(inputs), reversed(RULES), AT)
    assert a == b == ReasoningResult.restore(a.payload())
    assert a.trace[-2].agenda == ["H02", "H03"]
    assert a.decision.selected_rule == "H02"
    assert a.decision.secondary == [a.trace[-1].explanation]


def test_cycle_terminates_and_duplicate_heads_do_not_fire():
    first = replace(RULES[0], conditions=(Condition("seed"),), conclusion=Conclusion("derived"))
    second = replace(first, identifier="back", conclusion=Conclusion("seed"),
                     conditions=(Condition("derived"),))
    duplicate = replace(first, identifier="same")
    result = infer(SCOPE, facts("seed"), [first, second, duplicate], AT)
    assert len(result.trace) == 1
    assert result.trace[0].conclusion.key == "derived"
    with pytest.raises(ValueError, match="unique"):
        infer(SCOPE, [], [first, first], AT)


def test_explicit_conflict_rejection():
    with pytest.raises(ValueError, match="Contradictory"):
        WorkingMemory(SCOPE, facts("outlier", "unflagged"))
    with pytest.raises(ValueError, match="Contradictory"):
        WorkingMemory(SCOPE, [*facts("known"), Fact(SCOPE, "known", "no", "other")])
    conflict = replace(RULES[0], identifier="opposite", conclusion=Conclusion("correction", "no"))
    with pytest.raises(ValueError, match="Conflicting"):
        infer(SCOPE, facts("inconsistent"), [RULES[0], conflict], AT)


def test_status_sensitive_conditions_and_no_assumed_evidence():
    unknown = Fact(SCOPE, "forest", "limited", "test", Evidence.UNKNOWN)
    assert not Condition("forest", "limited").matches(WorkingMemory(SCOPE, [unknown]))
    assert not Condition("outlier").matches(WorkingMemory(SCOPE, []))
    result = infer(SCOPE, [unknown], RULES, AT)
    assert not result.trace and result.missing == ["forest: UNKNOWN"]
    assert result.decision.primary == Action.REVIEW


def test_same_patient_wrong_measurement_rejected():
    with pytest.raises(PermissionError):
        infer(Scope(1, 123), facts("recorded"), RULES, AT)


def test_trace_exposes_dependencies_and_secondary_findings():
    result = infer(SCOPE, facts("consistent", "comparison", "analysis", "outside", "run",
                                "increasing", "adherence_available"), RULES, AT)
    assert result.decision.selected_rule == "C05"
    assert result.trace[-2].premises == ["review_run", "rise"]
    assert result.trace[-2].agenda[0] == "C05"
    assert result.trace[-1].rule == "H05"
    assert result.trace[-1].explanation in result.decision.secondary
    assert result.timestamp and result.algorithm_version and result.rule_version and result.limitations
    assert all(step.version and step.explanation for step in result.trace)
    assert all(f.source for f in result.initial)


def test_missing_anomaly_is_explicit():
    missing = Fact(SCOPE, "forest", "missing", "model", Evidence.MISSING)
    result = infer(SCOPE, [*facts("consistent", "comparison", "analysis"), missing], RULES, AT)
    assert result.decision.selected_rule == "A04"
    assert "forest: UNAVAILABLE" in result.missing
