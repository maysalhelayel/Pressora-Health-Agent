# Shared Flet design system

The same controls use Material scheme roles in both modes. Native Flet containers, shapes, canvas and controls render the interface. No external asset service or animation library supplies the robot.

| Role | Light | Dark |
|---|---|---|
| Background | #EFF8F6 | #0C1D29 |
| Card | #FFFFFF | #152E3B |
| Text | #173B46 | #EDF6F7 |
| Secondary text | #486573 | #B9D3DD |
| Accent | #07736C | #5ED6C4 |
| On accent | #FFFFFF | #0B2930 |

theme.py owns palette, 16-unit body and 14-unit caption defaults, 24-unit card radius, 12-unit gap, 48-unit touch target, 24-unit icon default, shadow, focus border, key timing (95 ms), stage timing (190 ms), fade (240 ms), halo color (480 ms), chart drawing (520 ms) and float timing (1900 ms). Specific illustration geometry and individual gestures belong to Companion and POSES. The measurement panel retains its own 34-unit radius and 56-unit circular keys. Registration and profile share the theme surface, fields and primary action helpers. Inputs retain visible labels and password visibility controls.

visual.py provides the review shell, headings, cards, action buttons, preference storage, reveal transitions and shared bottom navigation. Home uses a bounded scrolling viewport between the brand bar and navigation. Entry switches to two columns at 820 logical pixels. Width is capped at 910 for the home content and 960 for reviews. Short landscape screens reduce the character and top padding. Review headers and footers remain outside the middle scroll region. The companion message joins the scrolling content below 480 height or at double text size.

The five destinations preserve the existing routes. The central action starts entry when resting and returns to the top while entering a reading. The saved pose stays frozen until a new entry or explicit navigation. Scheduled prompts preserve Take reading, 15-minute deferral and Not now. The chart's expanded data list supplies individual date, time, value and unit. Report preview keeps consent controls separate from rendering. Export cancellation retains the preview.
