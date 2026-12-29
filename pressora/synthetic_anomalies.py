"""Reproducible Phase 06 experiments. No account or database access."""

from datetime import UTC, datetime, timedelta
from random import Random

from pressora.agent.anomaly_detection import detect
from pressora.agent.pattern_models import HistoricalAnalysisContext
from pressora.agent.patient_memory import DynamicMemory, MeasurementMemory


START = datetime(2025, 1, 1, tzinfo=UTC)
END = START + timedelta(days=180)
CONTEXT = HistoricalAnalysisContext(1, START, END, END)


def fixture(*, count=64, query=(118, 76, 72), contaminated=False, constant=False):
    """Independent discrete perturbations around a fixed synthetic center."""
    rng = Random(605)
    rows = []

    def append(identifier, hours, values):
        at = START + timedelta(hours=hours)
        rows.append(MeasurementMemory(identifier, *values, at, at))

    for i in range(count):
        values = (118, 76, 72) if constant else (
            118 + rng.randint(-6, 6), 76 + rng.randint(-4, 4), 72 + rng.randint(-5, 5)
        )
        append(i + 1, 24 * i, values)
    append(count + 1, count * 24, query)
    if contaminated:
        append(count + 2, 12, (25, 88, 999999))
        append(count + 3, count * 24 + 1, (88, 88, 1))
    return DynamicMemory(tuple(rows), (), patient_id=1)


if __name__ == "__main__":
    for name, kwargs in [
        ("center", {}), ("center_with_invalid", dict(contaminated=True)),
        ("distant", dict(query=(200, 105, 140))),
        ("distant_with_invalid", dict(query=(200, 105, 140), contaminated=True)),
        ("one_feature", dict(query=(118, 76, 140))),
        ("short", dict(count=29, contaminated=True)),
        ("boundary", dict(count=30)), ("constant", dict(constant=True)),
    ]:
        finding = detect(CONTEXT, fixture(**kwargs))
        print(name, finding.status, finding.observation_count, finding.exclusions,
              finding.prediction, finding.score, finding.decision)
