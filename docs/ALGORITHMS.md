# Algorithms, Paradigms, Techniques, Patterns, and Libraries

## Phase 04: implemented

### AI paradigm

- **Symbolic AI:** target bounds and comparison outcomes are explicit symbols
  and deterministic rules. No learned model, probabilistic inference, LLM, or
  forward-chaining engine is used.

### Algorithm

- **Ordered target comparison:** for each measurement independently, check for
  a missing target, a value below the available minimum, a value above the
  available maximum, a value inside a complete inclusive range, or satisfaction
  of the only available bound. Rule ordering and exact conditions are specified
  in `SYMBOLIC_RULES.md`.
- **Structural input validation:** parse numeric input, reject missing,
  non-numeric, boolean, non-finite, zero, and negative values, then enforce
  whole-number and SQLite integer-storage constraints. Require systolic to
  exceed diastolic after normalization. No physiological
  plausibility limits are applied.

Ordinary conditional comparisons are not forward chaining. Each measurement
gets exactly one applicable comparison rule; there are no derived facts or
multi-rule inference cycles.

### Techniques and design patterns

- **Template-based explanation:** deterministic text is built from the
  measurement, the patient's target bounds, the comparison, and the rule ID.
- **Target snapshotting:** the bounds used for a result are stored alongside
  that result, so later profile edits do not rewrite historical explanations.
- **Repository Pattern:** database operations remain separate from UI, service,
  and agent logic; patient data methods are account-scoped.
- **Atomic transaction:** measurement and its evaluation are committed or rolled
  back together.
- **Layered architecture:** the Flet interface calls a service; perception
  validates input and builds context; a pure evaluator compares target bounds.

### Libraries and data stores

- **Flet:** Python UI controls for the prototype, with no manually written
  HTML, CSS, or JavaScript.
- **SQLAlchemy:** ORM and transaction handling.
- **SQLite:** local persistence.
- **Python `dataclasses`, `enum`, `decimal`, and `datetime`:** typed immutable
  domain data, stable status identifiers, numeric validation, and timestamps.

## Phase 05 taxonomy

| Category | Role |
| --- | --- |
| Paradigm | Phase 04 symbolic comparison supplies saved facts. Phase 05 uses descriptive statistics and a supervised linear estimator on historical observations. |
| Algorithms | Running sums, ordinary least squares, equal-status run scanning and earliest-deadline schedule matching. |
| Statistical methods | Population summaries, grouped means, paired date comparisons and descriptive regression. |
| Metrics | Slope per day, R-squared, dispersion, count, proportion, signed difference and completion percentage. |
| Techniques | UTC normalization, local-time grouping, minimum evidence requirements and fixed historical target snapshots. |
| Libraries | scikit-learn LinearRegression, Python statistics and zoneinfo, tzdata, SQLAlchemy, Flet. SQLite stores the results. |

See [methods](STATISTICAL_METHODS.md) and [time series](TIME_SERIES_ANALYSIS.md)
for formulas and complexity. Fitting a line makes no medical prediction.

## Phase 06

Unsupervised learning is the paradigm. Isolation Forest is the algorithm.
Earlier-session holdout and account-specific filtering are techniques.
Mean isolation depth, isolation score and decision margin are metrics.
Scikit-learn implements the estimator and NumPy supplies the matrix.
See [Phase 06 study notes](PHASE_06_STUDY.md) for mathematical details,
training rules, reproducible tests and limits.

## Outside Phase 06

- Forward chaining or the central reasoning/controller module.
- Clinical safety assessment, diagnosis, triage, treatment guidance, and
  verified medical knowledge.
- Adaptive questioning, reports, proactive scheduling, or ECG integration.

The comparison states describe only correspondence to patient-entered
physician targets. They are not labels for normality, health, or safety. The
future Health Knowledge Base and Medical Safety modules must rely on verified,
authoritative medical sources and take priority over these comparisons and any
future personalized or learned outputs.


## Phase 07 reasoning

Forward chaining now runs after measurement evaluation. The interpreter computes closure over positive ground facts and ranks enabled productions by priority and ID. See the [Phase 07 study](PHASE_07_STUDY.md).
