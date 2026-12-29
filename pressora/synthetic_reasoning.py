"""Deterministic, isolated Phase 07 rule acceptance cases. No database access."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime

from pressora.agent.production_rules import RULES
from pressora.agent.reasoning import Action, Evidence, Fact, Scope, infer

AT = datetime(2025, 4, 7, 12, tzinfo=UTC)
SCOPE = Scope(1, 101)


@dataclass(frozen=True)
class Case:
    name: str
    inputs: str
    expected_rules: str
    expected_facts: str
    action: Action | None


BASE = "consistent comparison analysis "
CASES = (
    Case("Within targets", BASE+"all_within", "G01 G02 T02", "comparable usable within", Action.COMPARE),
    Case("Outside target", BASE+"outside", "G01 G02 T03", "comparable usable deviation", Action.COMPARE),
    Case("Missing target", BASE+"missing_target", "G01 G02 T01", "comparable usable target_gap", Action.COMPARE),
    Case("Insufficient anomaly history", BASE+"limited", "G01 G02 A03", "comparable usable limited", Action.LIMITED),
    Case("Within and flagged", BASE+"all_within outlier", "G01 G02 A01 T02 C02",
         "comparable usable flag within within_flagged", Action.MULTIPLE),
    Case("Outside without flag", BASE+"outside unflagged", "G01 G02 T03 A02 C03",
         "comparable usable deviation no_flag outside_unflagged", Action.MULTIPLE),
    Case("Repeated deviations", BASE+"outside run", "G01 G02 T03 H01 C01",
         "comparable usable deviation repeated review_run", Action.REVIEW),
    Case("Increasing trend", BASE+"increasing", "G01 G02 H02", "comparable usable rise", Action.HISTORY),
    Case("Compatible findings", BASE+"increasing recurring adherence_available", "G01 G02 H02 H04 C06 H05",
         "comparable usable rise time_pattern combined_time schedule", Action.MULTIPLE),
    Case("Competing actions", BASE+"check_digits outside outlier", "I02 G01 G02 A01 T03 C04",
         "verification comparable usable flag deviation outside_flagged", Action.VERIFY),
    Case("Inconsistent input", "inconsistent", "I01", "correction", Action.CORRECT),
    Case("Verification required", "check_digits", "I02", "verification", Action.VERIFY),
    Case("Outdated analysis", "consistent comparison old outlier", "I04 G01", "stale comparable", Action.REVIEW),
    Case("Wrong candidate ID", "consistent comparison mismatch outlier", "I03 G01", "blocked comparable", Action.REVIEW),
    Case("Other patient", "foreign", "", "", None),
    Case("Multi-step activation", BASE+"outside increasing run", "G01 G02 T03 H01 C01 H02 C05",
         "comparable usable deviation repeated review_run rise combined_history", Action.MULTIPLE),
    Case("Duplicate facts", BASE+"all_within all_within", "G01 G02 T02", "comparable usable within", Action.COMPARE),
    Case("Termination", "recorded", "S01", "acknowledged", Action.RECORD),
)


def evaluate(case):
    special = {
        "limited": Fact(SCOPE, "forest", "limited", "synthetic", Evidence.INSUFFICIENT),
        "old": Fact(SCOPE, "analysis", "old", "synthetic", Evidence.OUTDATED),
        "mismatch": Fact(SCOPE, "analysis", "invalid", "synthetic", Evidence.INVALID),
        "foreign": Fact(Scope(2, 101), "recorded", "yes", "synthetic"),
    }
    inputs = [special.get(k, Fact(SCOPE, k, "yes", "synthetic")) for k in case.inputs.split()]
    try:
        result = infer(SCOPE, inputs, RULES, AT)
        fired = [step.rule for step in result.trace]
        conclusions = [step.conclusion.key for step in result.trace]
        action = result.decision.primary
        trace = result.payload()
    except PermissionError as exc:
        fired, conclusions, action = [], [], None
        trace = {"rejection": str(exc)}
    return dict(scenario=case.name, initial_facts=[vars(f) | {"scope": vars(f.scope)} for f in inputs],
                expected_rules=case.expected_rules.split(), actual_rules=fired,
                expected_conclusions=case.expected_facts.split(), actual_conclusions=conclusions,
                expected_action=case.action, selected_action=action, explanation_trace=trace,
                passed=(fired == case.expected_rules.split() and conclusions == case.expected_facts.split()
                        and action == case.action))


if __name__ == "__main__":
    reports = [evaluate(case) for case in CASES]
    print(json.dumps(reports, indent=2))
    raise SystemExit(0 if all(report["passed"] for report in reports) else 1)
