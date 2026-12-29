# Historical observations · Phase 05

## Running a review

Sign in, complete profile setup and select **Health patterns**. The development
preview uses the complete known history through the current instant. Empty
accounts get an explicit message and an empty one-day query period if no
schedule history exists. No synthetic records are inserted. For a narrower
review in application code use the authenticated identity.

```python
from datetime import UTC, datetime
from pressora.agent.pattern_models import Settings
from pressora.services.patterns import PatternService

user = authenticated_session.require_user()
result = PatternService(database, user.user_id).review(
    start=datetime(2025, 1, 1, tzinfo=UTC),
    end=datetime(2025, 2, 1, tzinfo=UTC),
    settings=Settings(window=3, zone="Asia/Amman"),
)
for fit in result.trends:
    print(fit.metric, fit.status, fit.explanation)
```

## Contract and trace

HistoricalAnalysisContext identifies the patient, start, exclusive end,
generation instant and Settings. All outputs carry those identifiers and
parameters, method, metric or session scope, count, status, limitations,
algorithm version and a deterministic explanation. History contains source
IDs, UTC instants, values, evaluation bounds, rule versions and saved statuses.
Revision times are stored separately. Result lists follow MeasurementMetric
order, with explicit metric identifiers for consumers.

| Field | Typed finding |
| --- | --- |
| averages | MovingAverageResult with trailing timestamped points |
| trends | TrendAnalysisResult with duration, coefficients, fit and direction |
| variability | VariabilityResult with descriptive statistics |
| temporal | TemporalPatternResult with groups, differences and paired-day evidence |
| targets | TargetFrequencyResult with status totals, fractions, partial coverage and runs |
| adherence | AdherenceResult with closed opportunities and assigned measurement IDs |

The aggregate is AVAILABLE when any method has a finding. Inspect each method's
own status before use. INSUFFICIENT_DATA means a method needs more evidence.
NOT_APPLICABLE means no active schedule can be established. Zero closed slots
cannot yield a percentage. Raw counts may still be present.

Phase 06 adds an anomaly field for the latest eligible session. Its own
status is authoritative even when other methods have enough data. Historical
results without this field are audit-only. See [Phase 06](PHASE_06_STUDY.md).

## Processing order

```text
resolve account profile and reject missing ownership
read measurements, their saved evaluations and dated schedules
sort by UTC timestamp then ID
for each metric
    select observed values with timestamps
    compute complete averages, trend, population and local summaries
    scan archived evaluations including gaps that break runs
match closed opportunities to unused sessions
store one snapshot per account profile and input signature
return the typed saved snapshot and explain its limitations
```

The service runs synchronously on request. Host-local SQLite, growing snapshots
and a preview rendering every reading limit scale. No background worker,
reminders, forecasts, reasoning, diagnosis or therapy logic
is present. See [time handling](TIME_SERIES_ANALYSIS.md),
[statistics](STATISTICAL_METHODS.md), [storage](DATABASE_DESIGN.md) and
[evaluation](PATTERN_EVALUATION.md).


## Phase 07 reasoning

Submission recomputes a separate report through the current measurement, independent of the page cache. The forest uses strictly earlier eligible rows. Other observations at the candidate time are excluded. See the [Phase 07 study](PHASE_07_STUDY.md).
