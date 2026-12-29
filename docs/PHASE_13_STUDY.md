# Phase 13 · Final UI and interactive robot

Pressora's presentation remains an event-driven Flet client. Visual states communicate validated application events. Expressions, animation and layout are UI techniques. They perform no emotion recognition, audio capture, statistical learning or medical classification. The underlying analysis, physician target comparisons, transaction contracts, report calculations, scheduling state machine and clinical release gates remain in place.

[Design system](phase13/design_system.md) · [Expression inventory](phase13/expression_inventory.md) · [Accessibility review](phase13/accessibility_review.md) · [Anomaly policy](phase13/anomaly_guardrails.md) · [49 interaction cases](phase13/interaction_scenarios.json) · [Timing evidence](phase13/performance.json)

## Presentation architecture

```mermaid
flowchart TD
    E[Login, buttons, reminder and lifecycle events] --> C[PressoraApplication and foreground bridge]
    C --> S[Patient-scoped application services]
    S --> D[Verified decisions, safety and report snapshots]
    D --> P[ExpressionController]
    D --> G[Automatic invitation policy 13.0]
    G --> Q[Optional dialogue and reminder eligibility]
    P --> V[Companion pose and motion]
    C --> H[Home and Review shells]
    V --> H
    Q --> H
    T[Theme and local preferences] --> H
```

The persistent HomeScreen keeps the robot and the active entry panel in the scrollable middle area. Fixed navigation shares the five existing destinations with Review. The theme switch is available during entry. The text-size and motion controls on reviews persist through the existing three presentation preference keys. On small screens the lower actions may require vertical scrolling. Short landscape height reduces character size and aligns the prompt with the top of the keypad. Authentication uses a static native greeting, labeled fields and password visibility controls.

The 56-unit circular keys use press, hover and release feedback. Stage changes reveal the next field. Corrections retain previously entered values. The final submission enters THINKING for real work, then holds the result pose and displays a short message. My Reading is an explicit action. Target cards precede the historical summary. A missing target has a numeric value and text label without an invented arc. Trends show one metric, units, date endpoints and a text list. Report selection separates optional sharing from generation. Desktop PDF cancellation now explicitly retains the preview.

## Expression selection and animation

![All native robot poses](phase13/screenshots/expressions.png)

The expression inventory records geometry, arm angles, gesture duration, gaze, mouth and halo colors. Native stacks, gradients, iconography and canvas paths preserve the original identity. Added highlights, low-opacity facial lighting, softer arm shadows and a raised chest emblem improve separation. The pose controller checks scoped safety guidance before ordinary events. Errors, corrections and independent verification have dedicated states. A saved pose locks until new entry, even through review navigation. The held state has no background loop.

Mounted companions own one cancellable task. Pause, navigation, logout, disposal and reduced motion invalidate generations. Resume checks the current pose. The loop checks its generation and pose timestamp after suspension. Opening gestures, glances, tilt, gentle float and opacity changes have separate timing. Decorative idle waits vary from 1.52 to 2.12 seconds. A blink becomes eligible after 2.6–5.4 seconds and is sampled at a subsequent tick. Still and curved-eye poses skip blinking. This randomness never enters clinical or analytical decisions. Static colors, shapes, wording and accessible descriptions preserve meaning without motion.

## Work scheduling and recovery

Installed Flet 0.28.3 dispatches ordinary synchronous event handlers through Page.run_thread. Submission and history analysis keep service calls and transaction ownership within that worker. The interface publishes a real processing state before expensive work. The entry closure and nonblocking save lock reject concurrent submits. A view-identity predicate and session token guard late results. The trends loading view is replaced only if still current. A database write already committed remains durable even if the user navigates away.

Reports retain asyncio.to_thread for preview generation, PDF rendering and file writes. The current-user, current-view, snapshot and action-lock checks protect publication. Selecting another view does not forcibly terminate a running database transaction, CPU fit or file write. The active-page reminder monitor pauses separately. Empty periods, insufficient history, missing targets, invalid input, unavailable data and successful storage retain distinct messages. Service errors use recoverable UI text.

## Analytical boundary

Isolation Forest 6.0 and its automatic offset remain unchanged. The [Phase 12A limitations](phase12a/limitations.md) still apply. The added automatic-invitation gate prevents a statistical flag alone from presenting a check-in or reviving a pending FOLLOW trigger. Independently supported cases can still enter the existing consent process. No production reasoning rules, consented question definitions or historical results were rewritten. Professional reports retain statistical evidence. A held-out synthetic reading in the browser showed the informational expression and no optional invitation. Its target cards remained accessible.

## Verification

The original 538 tests passed in 196.73 s. A focused run identified a fourth preference key and the implementation was corrected to reuse the existing large-text key. The next 56 focused checks passed. The first expanded full run produced 570 passes and one failure. A foreground pause before mounting accessed an absent screen. That lookup now tolerates an unmounted application. The final run passed 571 tests in 131.93 seconds with zero failures. [Statement coverage](phase13/coverage.txt) was 88% with 873 missed of 7,036 statements. Dependency verification passed.

[Recorded synthetic outputs](phase13/evaluation.json) include 18/18 reasoning, 29/29 dialogue, 34/34 proactive, 30/30 reports, 22/22 safety, 44/44 integration and 11/11 numerical checks. Ten pattern and eight anomaly examples exited successfully without built-in pass counts. The application benchmark completed five sizes without recorded failures. The separate Phase 12A replay in a new temporary directory reproduced the frozen selection file byte-for-byte, including cutoff .59, and the original and candidate held-out counts. This was a reproducibility check only.

The scenario register combines browser captures, sampled transitions and automated assertions. A local Flet ASGI preview and headless Chrome rendered CanvasKit against temporary accounts. The harness invoked application callbacks, used a fixed 2030 reminder clock and real submission times, and took screenshots through the browser. The longer-history run seeded synthetic rows and submitted a new reading. The expression collection uses the production Companion in an isolated gallery. Visual review covered representative screenshots. There were no participants or satisfaction surveys.

### Actual visual evidence

| Task | Light | Dark |
|---|---|---|
| Login and registration | [Sign in](phase13/screenshots/login.png) · [Register](phase13/screenshots/registration.png) | [Sign in](phase13/screenshots/dark_login.png) · [Register](phase13/screenshots/dark_registration.png) |
| Resting home | [Home](phase13/screenshots/light_home.png) | [Home](phase13/screenshots/home.png) |
| Scheduled reminder | [Due](phase13/screenshots/reminder.png) | [Due](phase13/screenshots/dark_reminder.png) |
| Entry and correction | [Keypad](phase13/screenshots/keypad.png) · [Correction](phase13/screenshots/correction.png) | [Keypad](phase13/screenshots/dark_keypad.png) · [Correction](phase13/screenshots/dark_correction.png) |
| Result | [Saved](phase13/screenshots/saved.png) · [Review](phase13/screenshots/results.png) | [Saved](phase13/screenshots/dark_saved.png) · [Review](phase13/screenshots/dark_results.png) |
| Guided choices | [Question](phase13/screenshots/question.png) · [Branch](phase13/screenshots/branch.png) | [Question](phase13/screenshots/dark_question.png) |
| Trends | [Series](phase13/screenshots/series.png) | [Sparse series](phase13/screenshots/dark_trends.png) |
| Reports | [Selection](phase13/screenshots/light_options.png) · [Preview](phase13/screenshots/light_preview.png) | [Selection](phase13/screenshots/options.png) · [Preview](phase13/screenshots/preview.png) |
| Existing history and profile | [History](phase13/screenshots/history.png) · [Profile](phase13/screenshots/light_profile.png) | [History](phase13/screenshots/dark_history.png) · [Profile](phase13/screenshots/profile.png) |

[Thinking during analysis](phase13/screenshots/analysis_frame.png) · [Statistical difference](phase13/screenshots/statistical.png) · [Missing target](phase13/screenshots/evidence.png) · [Small phone](phase13/screenshots/entry_320_bottom.png) · [Double text](phase13/screenshots/double_chart.png) · [Desktop](phase13/screenshots/entry_1440.png)

### Motion samples

[Greeting](phase13/motion/greeting.png) · [Idle](phase13/motion/idle.png) · [Measurement step](phase13/motion/step.png) · [Analysis](phase13/motion/analysis.png) · [Save](phase13/motion/saving.png) · [Dialogue](phase13/motion/dialogue.png) · [Reminder](phase13/motion/reminder.png) · [Navigation](phase13/motion/navigation.png) · [Preview](phase13/motion/preview.png) · [Reduced motion](phase13/motion/reduced.png)

The PNG sequences use captured frames and measured intervals with an end hold. Ten unchanged reduced-motion samples collapsed to one static PNG. The idle sample encoded 27 frames from 34 browser captures across 7.41 s. Sampling can miss short gestures. No display frame rate, GPU use or battery consumption is inferred.

## Performance

Windows 11, 12 logical processors, Python 3.12.2 and Flet 0.28.3. One before and one during-refinement browser run used a fresh synthetic database each. Values measure controller time through updates, excluding browser startup and final paint. Preview completion was polled every 20 ms. Different host load, cold imports and concurrent tests prevent attribution to UI changes.

| Callback or operation | Before ms | During refinement ms |
|---|---:|---:|
| Initial application construction | 175 | 137 |
| Login and initial route | 498 | 312 |
| First submission | 1994 | 232 |
| Trends navigation and analysis | 414 | 107 |
| Report navigation | 143 | 41 |
| Generate one-reading preview | 132 | 51 |

[Service-level results](phase13/application_performance.json) used one warmup and three samples. At 10,000 readings median submission was 1,308 ms, patterns including the forest 592 ms, forest alone 202 ms, report generation 1,909 ms and PDF rendering 6,672 ms. [Prior benchmark](phase12a/application_performance.json) measured 1,285, 623, 189, 1,809 and 5,416 ms respectively. Long exports remain expensive. Concurrent browser capture during live analysis showed the processing pose. No artificial wait or simulated progress was added to the product.

## Change inventory and limitations

Modified Python modules under pressora/ui include application, auth_screens, check_in, companion, expressions, home_screens, measurement_controls, measurement_screens, onboarding_screens, pattern_screen, proactive, reading, reports, theme and visual. The two service modules are dialogue and proactive. Added tests/test_final_interface.py, this study and the phase13 evidence folder. Updated architecture, UI, development and testing documentation and README. No schema, real patient data or production model changes.

The accessibility review identifies partial scaling, hardware and assistive-technology gaps. Browser capture did not exercise a native picker. Automated tests simulated picker results and generated actual temporary PDF bytes. The development preview does not establish mobile deployment readiness. There is no voice input, external notification service, ECG integration, active clinical classification or Phase 14 functionality.

## Reproduction from the project root

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m pressora.app
& $python -m pytest -q tests/test_final_interface.py
& $python -m coverage run --source=pressora -m pytest -q
& $python -m coverage report
& $python -m pip check
foreach ($name in 'patterns','anomalies','reasoning','dialogue','proactive','reports','safety','integration','verification','performance') {
    & $python -m "pressora.synthetic_$name"
}
```

Close the interactive app before running tests. Use the [Phase 12A reproduction commands](PHASE_12A_STUDY.md) for offline experiment replay in fresh output storage.

## University defense questions

1. **How do expressions convey agent state?** A presentation controller maps validated events to predefined poses and handles priority explicitly.
2. **Why lock the saved pose?** A delayed blink, navigation callback or timer must not silently replace the final reading response.
3. **Why gate invitations separately from model scores?** A noisy descriptive signal can remain available without creating unwarranted follow-up pressure.
4. **How is a double save prevented?** A submission guard, nonblocking lock and session identity check protect the existing transaction.
5. **What does responsive evidence establish?** It demonstrates rendered layouts and reachable actions in sampled browser dimensions. Native device behavior requires separate testing.
