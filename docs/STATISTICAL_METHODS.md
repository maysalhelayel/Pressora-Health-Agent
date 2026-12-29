# Statistical methods and engineering defaults

The choices below define a reproducible software demonstration. They have
no clinical validation. Every setting is stored alongside the observations.

| Setting | Default | Reason |
| --- | --- | --- |
| window | 5 observations | Small trailing summary between the tested alternatives 3 and 7 |
| trend_min | 3 observations | Avoid fitting only two points by default |
| span_hours | 24 | Require a full elapsed day to reduce very short-span fits |
| stable_fraction | 0.05 | Treat fitted change small relative to observed spread as approximately flat |
| min_r2 | 0.25 | Suppress directional labels for weak linear fit |
| stats_min | 2 | Avoid reporting dispersion from a single observation |
| group_days | 3 | Require repeated dates beyond a single pair |
| target_min | 1 archived evaluation | One observation supports a frequency count, never a streak |
| opportunity_min | 1 closed opportunity | A nonzero denominator permits a descriptive fraction |
| tolerance_minutes | 30 on each side | Explicit symmetric allowance for recording time differences |

## Ordinary least squares

Use scikit-learn LinearRegression with elapsed days xᵢ = (tᵢ - t₀) / 86400
when timestamps are expressed in seconds. Center y on the first observation
before fitting and restore the offset in the intercept to reduce loss of
precision with large integer values.

- Slope b = Σ((xᵢ − x̄)(yᵢ − ȳ)) / Σ((xᵢ − x̄)²), in metric units per day.
- Intercept a = ȳ − b x̄, fitted level at the first observed time.
- R² = 1 − Σ(yᵢ − a − b xᵢ)² / Σ(yᵢ − ȳ)². Constant values give a null R².
- Duration D = max(x) − min(x). Require D > 0, the configured span and count.
- If |b|D ≤ stable_fraction × (max(y) − min(y)), label APPROXIMATELY_STABLE.
  Otherwise a fit below min_r2 gives WEAK_LINEAR_FIT. Remaining fits are
  INCREASING or DECREASING according to the sign of b.

The stability rule is relative to each observed series. Extreme readings can
change its range. R² describes in-sample fit. Autocorrelation, sparse dates,
duplicate observations, measurement error and selection bias limit inference.
There is no significance testing, projected outcome, diagnosis or clinical
safety judgment.

## Descriptive summaries

Mean = Σyᵢ/n. Median is the middle sorted value or the midpoint of the central
pair. Range = maximum − minimum. Population SD = √(Σ(yᵢ − ȳ)²/n). The complete
set of observed readings in the window is the descriptive population. No
unbiased estimate of a wider population variance is intended. Group SD uses
the same convention. Singleton group SD of zero has no reliability implication.
Signed differences use mean(left) − mean(right).

## Target comparisons and adherence

Status frequency = saved count for that status / number of saved evaluations.
Unspecified targets have their own category. Missing evaluations are excluded
from the denominator. The one-bound fraction overlaps other statuses, including
deviations. Count a run only for at least two consecutive ABOVE_TARGET or
BELOW_TARGET evaluations with identical status and bounds. Gaps in elapsed
time do not break consecutive recorded evaluations. A changed snapshot does.
No current target lookup or reinterpretation occurs.

With E fully closed expected opportunities and C one-to-one matches,
missed = E − C and adherence = 100 × C/E. Below the configured minimum the
percentage is null. This measures recorded sessions relative to documented
slots. Unrecorded behavior and reasons for missing data are unknown.
