"""Serializable contracts for historical observations. All stored instants are ISO 8601."""

from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from math import isfinite
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

VERSION = "6.0"


class Status(StrEnum):
    AVAILABLE = "AVAILABLE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class Settings:
    window: int = 5
    forest_min: int = 30
    forest_trees: int = 100
    forest_seed: int = 42
    trend_min: int = 3
    span_hours: float = 24
    min_r2: float = 0.25
    stable_fraction: float = 0.05
    stats_min: int = 2
    group_days: int = 3
    target_min: int = 1
    opportunity_min: int = 1
    tolerance_minutes: int = 30
    zone: str = "Asia/Amman"
    groups: tuple[tuple[str, int], ...] = (
        ("morning", 6), ("afternoon", 12), ("evening", 18), ("night", 22)
    )

    def __post_init__(self):
        ZoneInfo(self.zone)
        for value, floor in (
            (self.forest_min, 2), (self.forest_trees, 1), (self.forest_seed, 0),
            (self.window, 1), (self.trend_min, 2), (self.stats_min, 1),
            (self.group_days, 2), (self.target_min, 1), (self.opportunity_min, 1),
            (self.tolerance_minutes, 0),
        ):
            if type(value) is not int or value < floor:
                raise ValueError("Invalid observation or time parameter.")
        if self.forest_seed >= 2**32:
            raise ValueError("Invalid random seed.")
        if not isfinite(self.span_hours) or self.span_hours < 0 or not 0 <= self.min_r2 <= 1:
            raise ValueError('Invalid trend criteria.')
        if not 0 <= self.stable_fraction <= 1:
            raise ValueError("Invalid trend criteria.")
        hours = [hour for _, hour in self.groups]
        names = {name for name, _ in self.groups}
        if (len(names) < 2 or len(names) != len(hours) or hours != sorted(set(hours))
                or any(type(h) is not int or not 0 <= h < 24 for h in hours)
                or any(not name.strip() for name in names)):
            raise ValueError("Use distinct group names and ascending start hours.")


@dataclass(frozen=True)
class ScheduleRevision:
    effective_at: datetime
    times: tuple[str, ...]


@dataclass(frozen=True)
class HistoricalAnalysisContext:
    patient_id: int
    start: datetime
    end: datetime
    generated_at: datetime
    settings: Settings = Settings()

    def __post_init__(self):
        if any(t.utcoffset() is None for t in (self.start, self.end, self.generated_at)):
            raise ValueError("Use timezone-aware analysis dates.")
        if self.start >= self.end:
            raise ValueError("Empty analysis period.")


@dataclass(frozen=True)
class Observation:
    patient_id: int
    analysis_type: str
    metric: str
    start: str
    end: str
    observation_count: int
    parameters: dict
    status: Status
    explanation: str
    limitations: list[str]
    algorithm_version: str
    generated_at: str


@dataclass(frozen=True)
class MovingAverageResult(Observation):
    window: int
    points: list[dict]


@dataclass(frozen=True)
class TrendAnalysisResult(Observation):
    duration_days: float
    slope: float | None
    intercept: float | None
    r_squared: float | None
    direction: str | None


@dataclass(frozen=True)
class VariabilityResult(Observation):
    statistics: dict[str, float]


@dataclass(frozen=True)
class TemporalPatternResult(Observation):
    groups: dict[str, dict]
    differences: list[dict]


@dataclass(frozen=True)
class TargetFrequencyResult(Observation):
    counts: dict[str, int]
    frequencies: dict[str, float]
    partial_count: int
    partial_frequency: float | None
    runs: list[dict]


@dataclass(frozen=True)
class AdherenceResult(Observation):
    expected: int
    completed: int
    missed: int
    percentage: float | None
    opportunities: list[dict]


@dataclass(frozen=True)
class AnomalyResult(Observation):
    candidate_id: int | None
    candidate_time: str | None
    training_ids: list[int]
    exclusions: dict[str, int]
    prediction: int | None
    score: float | None
    decision: float | None
    quality_flags: list[str]


@dataclass(frozen=True)
class PatternRecognitionResult(Observation):
    history: list[dict]
    excluded_history: list[dict]
    revisions: list[dict]
    averages: list[MovingAverageResult]
    trends: list[TrendAnalysisResult]
    variability: list[VariabilityResult]
    temporal: list[TemporalPatternResult]
    targets: list[TargetFrequencyResult]
    adherence: AdherenceResult
    anomaly: AnomalyResult | None = None

    def signature(self) -> str:
        """Ignore moving clock metadata while checking all evidence and findings."""
        data = self.payload()
        for group in ("averages", "trends", "variability", "temporal", "targets"):
            for item in data[group]:
                for key in ("generated_at", "start", "end"):
                    item.pop(key, None)
        for item in (data, data["adherence"], data["anomaly"]):
            if item is None:
                continue
            for key in ("generated_at", "start", "end"):
                item.pop(key, None)
        return sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()

    def payload(self):
        return asdict(self)

    @classmethod
    def restore(cls, payload):
        def decode(kind, item):
            return kind(**{**item, "status": Status(item["status"])})

        data = payload.copy()
        data.setdefault("excluded_history", [])  # Older audit snapshots predate filtering.
        for field, kind in (
            ("averages", MovingAverageResult), ("trends", TrendAnalysisResult),
            ("variability", VariabilityResult), ("temporal", TemporalPatternResult),
            ("targets", TargetFrequencyResult),
        ):
            data[field] = [decode(kind, item) for item in data[field]]
        data["adherence"] = decode(AdherenceResult, data["adherence"])
        if data.get("anomaly") is not None:
            data["anomaly"] = decode(AnomalyResult, data["anomaly"])
        return decode(cls, data)
