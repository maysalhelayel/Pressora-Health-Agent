"""Adapt owned reading data and existing symbolic evidence without refitting models."""
from datetime import datetime

from pressora.agent.health_knowledge_base import RELEASE, Tier
from pressora.agent.reasoning import Action, Evidence as Status, Scope, ENGINE_VERSION, RULE_VERSION
from pressora.agent.safety import Evidence, Observation, evaluate


def assess(memory, patient, mid, trace, now, dynamic=None):
    scope = Scope(patient, mid)
    if trace.scope != scope or any(f.scope != scope for f in trace.initial):
        raise PermissionError("Wrong reasoning scope.")
    if trace.algorithm_version != ENGINE_VERSION or trace.rule_version != RULE_VERSION:
        raise ValueError("Outdated reasoning contract.")
    if dynamic is None:
        dynamic = memory.get_dynamic_memory(patient, include_patterns=False, include_reasoning=False)
    if not dynamic or dynamic.patient_id != patient:
        raise PermissionError("Missing owned evidence.")
    current = next((r for r in dynamic.measurements if r.measurement_id == mid), None)
    if current is None:
        raise LookupError("Missing reading.")

    generated = datetime.fromisoformat(trace.timestamp)
    if generated.utcoffset() is None or not current.measured_at <= generated <= now:
        raise ValueError("Invalid reasoning timestamp.")

    def observation(r):
        return Observation(Scope(patient, r.measurement_id), r.measured_at,
                           (r.systolic, r.diastolic, r.heart_rate))

    def keys(status):
        return tuple(f.key for f in trace.initial if f.status == status)

    flags = {step.conclusion.key for step in trace.trace}
    flags.update(f.key for f in trace.initial if f.status == Status.AVAILABLE and f.value == "yes")
    flags.add("reading")
    ordinary = [Tier.ROUTINE]
    if trace.decision.primary in (Action.VERIFY, Action.CORRECT):
        flags.add("verification")
        ordinary.append(Tier.VERIFY)
    if "comparison" in flags:
        ordinary.append(Tier.TARGET)
    if "analysis" in flags or "flag" in flags:
        ordinary.append(Tier.STATISTICS)
    evidence = Evidence(
        scope, observation(current), tuple(sorted(flags)),
        tuple(observation(r) for r in dynamic.measurements if r.measurement_id != mid),
        invalid=keys(Status.INVALID), insufficient=keys(Status.INSUFFICIENT), stale=keys(Status.OUTDATED),
        references=tuple(f"{f.source}/{f.key}/{f.status.value}" for f in trace.initial)
                   + (f"reasoning/{trace.timestamp}/{trace.decision.selected_rule}",))
    return evaluate(RELEASE, evidence, now, ordinary)

