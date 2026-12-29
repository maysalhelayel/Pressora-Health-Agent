# Expression inventory

[Rendered Flet collection](screenshots/expressions.png). Numeric pose data were read from POSES. Eye position is horizontal offset in eye widths. Thoughtful eyes also look up 0.16 eye heights. Mouth is nominal smile width in design units, with zero meaning a neutral line. Tilt and arm angles are radians. Lift is relative to body height. Halo values are light and dark with opacity. Gesture durations are in milliseconds. Face transitions use 240 ms by default.

| State | Eyes / openness / gaze / brow | Mouth | Tilt / lift | Arms | Halo / intensity | Gesture / ms | Event and persistence |
|---|---|---:|---|---|---|---|---|
| GREETING | curved / 1 / 0 / 0 | 31 | -0.065 / -0.015 | (0.44, -1.5) | #BCEEE5 / #236E71 / 0.92 | wave / 720 | Entry start, one wave then hold until input |
| IDLE | open / 0.72 / 0 / 0 | 17 | 0 / 0 | (0.38, -0.38) | #CDEBE8 / #24525B / 0.76 | float / 2000 | Waiting or skipped, until the next event |
| ASKING | curious / 1 / 0.1 / 0.08 | 19 | 0.105 / 0 | (0.45, -0.95) | #CBE9FA / #285F85 / 0.9 | invite / 620 | Next question, one invitation then wait |
| LISTENING | focused / 0.91 / 0 / 0 | 14 | -0.02 / 0.005 | (0.48, -0.48) | #B8DCF5 / #25587B / 0.9 | nod / 600 | Structured input, nod once then wait |
| THINKING | thoughtful / 0.74 / 0.45 / -0.09 | 0 | -0.09 / 0 | (0.38, 0.58) | #DCCDF8 / #584B80 / 0.94 | pulse / 1800 | While work is pending |
| HAPPY | curved / 1 / 0 / 0 | 40 | 0.035 / -0.024 | (0.85, -0.85) | #B8EBD4 / #246453 / 0.97 | rise / 560 | Completed action, hold result |
| ENCOURAGING | open / 0.87 / 0 / 0 | 33 | -0.05 / -0.008 | (1.05, -1.05) | #BCEEE5 / #246C69 / 0.85 | nod / 680 | Next step or due reminder, until action |
| CONCERNED | concerned / 0.84 / 0 / -0.32 | 13 | 0.075 / 0 | (0.35, -0.35) | #F7DDA8 / #805F34 / 0.95 | still / 0 | Correction or verification, until input or held save |
| SERIOUS | focused / 0.66 / 0 / 0 | 0 | 0 / 0 | (0.28, -0.28) | #A9C0D2 / #394F67 / 0.84 | still / 0 | Application error or approved urgent event, until recovery |
| INFORMATIVE | open / 0.94 / 0 / 0 | 21 | -0.035 / 0 | (1.18, -0.38) | #C0E9ED / #236775 / 0.92 | explain / 750 | Review or compatible facts, until navigation |
| LEARNING | curious / 0.93 / -0.18 / 0.12 | 24 | -0.105 / 0.004 | (0.52, -0.57) | #E2D7FA / #574E80 / 0.94 | breathe / 2100 | Insufficient history, until review changes or next entry |

Priority is contextual. A held result blocks incidental events until new entry. For a new decision, matching approved safety evidence takes precedence, followed by error or correction, verification, actual processing, then the result or interaction mapping. Wrong safety scope is rejected. Unavailable evidence falls back to idle and insufficient evidence to LEARNING. Review of repeated target differences can use an amber informative variant. A statistical flag alone never selects that variant. No medical rules are enabled.

Reduced motion stops decorative tasks and zeros transition durations, lift and gestures while keeping static pose distinctions. Saved results use the transition into the pose and then stop the loop, including success poses. LISTENING means waiting for structured input. LEARNING communicates missing history only.
