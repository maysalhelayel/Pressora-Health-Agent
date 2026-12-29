# Pressora Phase 07A design and verification

## What changed

The previous comparison screen led with a technical explanation and listed rule identifiers in each measurement block. [Earlier screen](phase07/combined.png). **My Reading** opens with the saved decision and compatible findings, followed by separate cards for top pressure, bottom pressure and pulse. Saving is acknowledged in the sticky dialogue. No expression or gauge classifies medical safety.

The former Health patterns page stacked all metric reports and used reading order for moving-average charts. **My Health Trends** displays one raw series at a time. The chart retains a text list of reading values and timestamps. History uses the existing patient-scoped records, including excluded readings and quality notes.

The supplied mobile concept informed the companion, cards, arcs, segmented selectors and five destinations. The implementation replaces the decorative notification and menu icons with working text, motion and theme controls. It retains the existing robot artwork. Explanations take precedence over fitting every card above the fold. No new clinical or conversational capabilities were added.

## Structure and visual tokens

- `pressora/ui/visual.py` supplies per-client preferences, safe-area review layout, buttons, cards, headings, navigation and details. The header, compact robot and bottom bar are siblings of the expanding scroll column. Only that column scrolls. The available page height is refreshed on resize. The robot uses the existing Companion geometry with its own mount lifecycle and the saved response expression.
- Home opens the existing resting companion. New Reading begins the original keypad session. Trends opens authenticated analysis, History shows the record list, and Profile uses the existing profile route. On compact screens the central label shortens to New. Login still opens the numeric keypad immediately.
- Mobile uses stacked cards. Tablet and desktop use responsive columns inside a centered 960 logical pixel limit. The compact robot is 54 pixels, standard 80 and wide 98. Very narrow large-text cards stack the name and gauge.
- `theme.py` defines Material 3 color roles shared with the other screens. The two themes use backgrounds #F4F8FA and #0F1C26, surfaces #FFFFFF and #192D38, main text #173B46 and #EDF6F7, and accent text #07736C and #5ED6C4. Darker light-mode teal improves contrast. Cards use a 20 pixel radius, 12 pixel gaps and a low-opacity shadow.
- Body text defaults to 16 logical pixels. The review toolbar switches text to 125%. Values start at 40 pixels and shrink for long strings. Text, icon and status accompany comparison colors. Touch controls use 44 pixels or more, with native button focus and explicit focus borders for selectors and navigation. The chart has a timestamped text list. Theme, review text size and reduced motion persist as three Flet client-storage booleans. They are device preferences shared by local accounts. No patient evidence is written there.
- Markers rotate over 520 ms. Cards appear from 78% opacity over 240 ms. Flet handles chart interpolation, theme changes, selection feedback, route fades and expandable tile motion. The robot floats and blinks using its existing loop. Unmounting or enabling reduced motion cancels that loop. Reduced motion also suppresses custom fades, marker rotation and keypad scaling. Native platform transitions may still run.

## Visual measurement mapping

For the reading v and each explicitly present endpoint, compute a = minimum and b = maximum of that set. Let m = max(1, (b − a)/4). Map a value x to u = (x − a + m)/(b − a + 2m). The semicircle runs left to right from angle π through 2π. The marker rotates πu from the left. Every value, including a confirmed extreme, belongs to the display domain. The margins are purely graphical. They have no clinical meaning and are never labeled as targets.

Two specified limits draw an interval. One limit draws a tick. No limits suppress the arc and show “No target set.” A compressed interval can appear as a single mark at extreme scales. The exact numeric reading, unit, comparison and archived limits remain readable. Teal means a configured comparison was satisfied, amber indicates above, blue indicates below and neutral text indicates missing bounds. No universal range is used.

## Historical view and data separation

`pattern_screen.py` consumes the authenticated PatternService report. It uses eligible readings only and skips missing values per metric. All is the initial view. Seven and thirty days include the anchor date and the preceding six or twenty-nine calendar dates in the report zone. Live reports use today's local date when opened, even if the persisted report retained an older timestamp. Explicit reports use their end time. The report end remains exclusive. The filter never retrains a model or writes a revised baseline.

The horizontal coordinate is elapsed hours since the first displayed observation. The line connects actual dots with straight segments. Only dots are samples. There is no smoothing, imputation or extrapolation. The axis endpoints and the timestamped list preserve context. Close or simultaneous observations can overlap visually, so the list is the definitive alternative. A shaded band requires two distinct current target bounds. The label explicitly distinguishes the current reference from archived comparisons. One-sided limits remain textual. The historical analysis still uses archived evaluations.

The full-history section has its own dates. It reports metric-specific direction, range, repeated deviations and time differences where supported. The statistical comparison uses all three measurements. Earlier eligible observations and the configured forest minimum govern its separate progress indicator. Count alone cannot guarantee sufficient variation. Schedule progress consumes completed, expected and percentage from the existing closed-window calculation. With no closed opportunities there is no percentage.

The scientific analysis belongs in the academic report. The application shows the comparison, concise findings and chart values. Technical evidence, rule traces and model parameters remain stored for research. Screenshots of expanded details below document the earlier design only.

## Integration finding

A synthetic account with closed schedule windows exposed a pre-existing collision. The static schedule and H05's derived conclusion both used the key `schedule`. The interpreter correctly rejected the two different values and the transaction rolled back. The input adapter now names the static list `profile_schedule`. H05 retains its original key, conditions, priority and action. No algorithm, production rule, model setting, clinical interpretation, database schema or historical row was changed. Old traces retain the former input key. Replaying an old reading can therefore create a distinct evidence signature.

## File inventory

New files include `pressora/ui/visual.py`, `pressora/ui/reading.py`, `tests/test_mobile_reviews.py`, this study and the rendered PNGs under `docs/phase07a/`.

Modified UI files under `pressora/ui/` include `application.py`, `theme.py`, `home_screens.py`, `pattern_screen.py`, `measurement_screens.py`, `measurement_controls.py`, `companion.py` and `onboarding_screens.py`. Other changes are `pressora/agent/reasoning_evidence.py`, `tests/test_companion.py`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT_LOG.md` and `docs/TESTING_LOG.md`.


## Actual verification

The full suite passed 216 tests in 67.67 seconds with zero failures. All 193 earlier tests were retained and 23 added. Dependency verification found no broken requirements. The isolated reasoning experiment passed all 18 cases with the same 29 production rules.

Automated checks cover scoped traces, closed-window saving, eligibility, time spacing and local calendar boundaries, historic versus current targets, selector state, navigation, sticky layout geometry, full and partial gauge math, extreme values, empty states, per-module progress, detail disclosure, preference storage, reduced motion and contrast. Computed main, secondary, accent and comparison text contrast against the two review surfaces and on-primary text against the primary fill met 4.5 to 1 for both palettes.

These PNGs are actual Flet 0.28.3 CanvasKit renders from headless Chrome on localhost with temporary synthetic SQLite data. The supplied image was a design reference. Controller callbacks drove login, entry, theme and sizing. Flet scroll commands moved the body. Browser pointer events expanded the scientific sections, selected Heart rate and 7 days, and revealed the point tooltip.

|Viewport and state|My Reading|My Health Trends|
|---|---|---|
|390 x 844 light|[Reading](phase07a/reading.png)|[Trends](phase07a/trends.png)|
|390 x 844 dark|[Reading](phase07a/reading_dark.png)|[Trends](phase07a/trends_dark.png)|
|390 x 844 dark 125%|[Reading](phase07a/reading_large.png)|[Trends](phase07a/trends_large.png)|
|320 x 650 light|[Reading](phase07a/reading_small_light.png)|[Trends](phase07a/trends_small_light.png)|
|320 x 650 light 125%|[Reading](phase07a/reading_small_large_light.png)|[Trends](phase07a/trends_small_large_light.png)|
|320 x 650 dark 125%|[Reading](phase07a/reading_small.png)|[Trends](phase07a/trends_small.png)|
|1120 x 930 light|[Reading](phase07a/reading_desktop.png)|[Trends](phase07a/trends_desktop.png)|
|1120 x 930 dark|[Reading](phase07a/reading_desktop_dark.png)|[Trends](phase07a/trends_desktop_dark.png)|
|1120 x 930 dark 125%|[Reading](phase07a/reading_desktop_large_dark.png)|[Trends](phase07a/trends_desktop_large_dark.png)|
|During scrolling|[Reading](phase07a/reading_scroll.png)|[Trends](phase07a/trends_scroll.png)|
|End of scrolling|[Reading](phase07a/reading_end.png)|[Trends](phase07a/trends_end.png)|
|Expanded technical details|[Reading](phase07a/reading_expanded.png)|[Trends](phase07a/trends_expanded.png)|

- [Empty chart](phase07a/no_data.png)
- [Single observed point](phase07a/empty.png)
- [Separate readiness indicators](phase07a/learning.png)
- [Limited history and mixed targets](phase07a/limited.png)
- [Partial and missing targets](phase07a/partial.png)
- [Seven days of pulse readings](phase07a/pulse.png)
- [Individual point interaction](phase07a/tooltip.png)
- [360 pixel viewport](phase07a/medium.png)
- [430 pixel viewport](phase07a/wide.png)
- [Tablet viewport](phase07a/tablet.png)

The mixed example uses 118/80/75. The complete target example uses 200/105/140 with intentionally wide synthetic limits. Its full review contained 40 sessions, 2 excluded pressure pairs and 37 earlier eligible observations. The model flagged the candidate while all three readings met their configured targets. The schedule panel displayed 5 of 7 closed opportunities (71.4%). These inputs are software fixtures only.

The checks do not certify WCAG conformance. Physical phones, screen readers, device-specific cutouts, browser zoom extremes, complete keyboard traversal and animation frame rates remain unverified. Native chart hit testing can select the nearest sample where timestamps cluster. The built-in large-text setting applies to review views. Existing entry and account screens retain their own type sizes and platform scaling. Client preference persistence depends on local storage remaining available.

## Sequential browser captures

A separate synthetic reading was used for pointer-driven theme and disclosure transitions. Frames show rendered states in chronological order. Capture intervals are variable. The gauge capture missed the moving marker, so these sequences document toolbar, navigation color and detail transitions only.

Theme frames [1](phase07a/theme0.png) / [2](phase07a/theme1.png) / [3](phase07a/theme2.png)

Tile frames [1](phase07a/tile0.png) / [2](phase07a/tile1.png) / [3](phase07a/tile2.png) / [4](phase07a/tile3.png) / [5](phase07a/tile4.png) / [6](phase07a/tile5.png)
