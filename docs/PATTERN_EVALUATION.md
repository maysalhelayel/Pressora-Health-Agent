# Phase 05 evaluation · 2026-12-26

## Method

Run `python -m pressora.synthetic_patterns` in the project environment.
The generator constructs deterministic memory objects and Phase 04 comparison
results in RAM. Each case uses a separate synthetic identity. Dates begin
2025-01-01 UTC. Daily samples use 08:00 unless otherwise stated. The ten-day
analysis period and generation time are fixed. Synthetic systolic bounds
100 and 120, diastolic values 80 and pulse 75 are test fixtures only.
For analysis version 5.1 the high-variability fixture pairs its unchanged
systolic series with diastolic 70 to avoid an unintended equal pair.
The other two targets are unspecified. No database is opened by the demo.

## Observed systolic outputs

| Fixture | n | Slope per day | Population SD | Observation |
| --- | ---: | ---: | ---: | --- |
| Constant 110 | 7 | 0 | 0 | Approximately stable, R² undefined |
| 100 through 112 by 2 | 7 | 2 | 4 | Increasing, R² 1, SMA5 ends at 108 |
| 112 through 100 by −2 | 7 | −2 | 4 | Decreasing, R² 1 |
| Alternating 80 and 140 | 8 | 2.857 | 30 | Weak linear fit |
| Alternating 109 and 111 | 8 | 0.095 | 1 | Weak linear fit |
| 115 at 08:00 and 105 at 20:00 | 8 | −0.952 | 5 | Morning mean higher by 10 on four paired dates |
| 100, 101, 104, 114 at elapsed hours 0, 12, 48, 168 | 4 | 2 | 5.540 | Increasing, no complete SMA5 |
| Empty history | 0 | unavailable | unavailable | No inferred observations |
| One reading | 1 | unavailable | unavailable | One archived target evaluation only |
| 125, 126, 127, 120, 95, 96 | 6 | −7 | 13.849 | Three above, one within, two below, runs of 3 and 2 |

The irregular case produced slope 2.000000000000001 before rounding.
Other tests exercise missing individual metric values, missing evaluations,
days with multiple measurements, independent patient targets and repeated
timestamps. For slots at 08:00 and 08:30, one reading at 08:15 matched once,
giving 1/2 or 50%. Another open slot and a future slot were excluded.
A separate schedule-change test matched both documented opportunities and
excluded an earlier reading. Unknown schedules produced a null percentage.

## Verification scope

The full pytest run returned **119 passed, 0 failed in 17.32 seconds**.
Automated UI tests use simulated Flet sessions and inspect navigation,
access control, empty history, chart count and sign-out. Numerical checks use
known fixture answers, exact counts and approximate floating-point comparisons.
Migration and integration tests use temporary SQLite files.

A separate loopback Chrome headless session rendered the real Flet screen
with the increasing synthetic series using CanvasKit and the light theme.
The initial HTML renderer attempt stopped at the splash screen. The CanvasKit
review led to integer window labels. The revised screen was inspected at
[390 × 830](phase05/mobile.png) and [1100 × 830](phase05/desktop.png).
Wheel scrolling at desktop width exposed [targets, schedule limitations,
history and navigation](phase05/history.png). This isolated screen check
bypassed account navigation. It did not exercise physical touch input,
a native phone, a native desktop window or a screen reader.

These checks establish behavior on constructed cases. No accuracy estimate,
clinical validation, causal inference or generalization claim follows.
