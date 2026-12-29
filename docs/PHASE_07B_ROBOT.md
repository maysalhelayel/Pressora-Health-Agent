# Phase 07B · Pressora robot

## Scope and interpretation

The robot shows what Pressora is doing and how to read the current interaction. The application receives structured events and validated results. It never senses how a person feels. Affective computing can include modeling or recognizing emotional states. This project uses authored visual expressions only. There is no camera, microphone, patient emotion model, psychological inference or new machine learning algorithm. A smile acknowledges the interaction. A concerned face invites verification. Neither assesses medical safety.

Previously the nine poses mainly varied eye height, mouth scale and tilt against a fixed background. The current eleven poses coordinate eyes, brows, mouth, head, arms, posture and local light. The existing white shell, antenna, navy display, heart and turquoise eyes retain their original geometry. The written brief supplied the palette. No separate Phase 07B reference image accompanied it. The earlier mobile layout and the earlier explicit removal of scientific details remain in effect. Chart values are still expandable. No new route was added.

## Architecture

1. The measurement UI sends typed Interaction events for prompts, input, validation and saving. The existing agent owns the evaluation, analytical report and reasoning trace.
2. ExpressionController.choose resolves an event and optional ReasoningResult into one immutable Pose. The reading screen checks patient and measurement scope before selecting it. The trends adapter consumes the authenticated report. There is no lookup by the robot, no historical inference and no parsing of narrative text.
3. A pose contains the expression ID, eye style, openness, gaze, inner brow angle, smile width, tilt, lift, arm rotations, both colors, intensity, gesture, duration, transition and accessible label. Pose.motion supplies a static alternative. The renderer uses Flet controls, transformations and native canvas paths.
4. Entry prompts and the sticky dialogue remain separate from the visual policy. My Reading displays the primary decision and compatible secondary messages in the existing summary. Health patterns in stored messages is presented as My Health Trends. The robot never rewrites a decision. No change to thresholds, model parameters, rules, persistence, authentication or the schema was necessary.

### State transition model

```mermaid
stateDiagram-v2
    [*] --> GREETING : authenticated entry
    GREETING --> IDLE : Not now
    IDLE --> GREETING : start
    GREETING --> LISTENING : enter digits
    LISTENING --> ASKING : next pressure prompt
    ASKING --> LISTENING : enter digits
    LISTENING --> ENCOURAGING : pulse prompt
    ENCOURAGING --> LISTENING : enter digits
    LISTENING --> CONCERNED : correction or verification
    CONCERNED --> LISTENING : edit
    LISTENING --> THINKING : validated submit
    THINKING --> SERIOUS : save failed
    SERIOUS --> LISTENING : retry entry
    THINKING --> HAPPY : storage acknowledged
    HAPPY --> INFORMATIVE : findings
    HAPPY --> LEARNING : insufficient history
    HAPPY --> CONCERNED : verify
    HAPPY --> IDLE : unavailable evidence
```

The diagram represents logical events. After saving, the [home companion](phase07b/saved_home.png) shows the selected pose and a brief message. HAPPY is reserved for a plain acknowledgment. My Reading opens only on request. No celebratory frame or delay is forced. THINKING starts just before the actual service call. A fast call can complete before the client draws a frame.

### Priority and examples

The ordered selection policy first resolves application errors or corrections, then verification, then active processing. A validated primary action outranks ordinary completion. Secondary evidence can prevent a bare acknowledgment from winning. Unknown actions, invalid or missing analysis and unmatched fallback actions resolve to IDLE. The ordered entry point is where a future independently verified policy could take precedence. There are no clinical classification branches.

|Input|Visible response|
|---|---|
|Login, pressure prompt, pulse prompt|GREETING, ASKING, ENCOURAGING respectively|
|Digit entered, entry deferred|LISTENING or IDLE|
|Invalid pressure pair, transcription check, CORRECT_INPUT or VERIFY_MEASUREMENT|CONCERNED with a visible correction or verification message|
|Failed submission|SERIOUS with failure text and preserved entry|
|ACKNOWLEDGE_RECORDING alone|HAPPY for the successful save|
|EXPLAIN_TARGETS|INFORMATIVE. A single direction of deviation takes the amber or blue tone from the saved metric statuses. Mixed directions retain cyan.|
|No physician targets|INFORMATIVE for a primary target gap. A higher-ranked lack of historical evidence can instead select LEARNING. Both messages remain visible.|
|PRESENT_HISTORY, EXPLAIN_STATISTICAL_FLAG or PRESENT_MULTIPLE|INFORMATIVE. No statistical flag is interpreted as danger or safety.|
|REVIEW_INFORMATION|INFORMATIVE for supported reviews such as C01. Invalid or unavailable analysis is neutral.|
|EXPLAIN_INSUFFICIENT_DATA|LEARNING for A03. A04 means unavailable and remains neutral.|
|My Health Trends|LEARNING for an insufficient personal comparison, INFORMATIVE for available findings, otherwise IDLE.|

For example, C02 joins a within-target comparison with a statistical flag. The robot uses the explanatory hand pose and cyan halo while the card reports both facts. I02 takes priority even if a compatible composite finding also fires. LEARNING means that more observations are needed. It never signifies background model training. Future question, waiting, answer, follow-up, clarification, skip and completion events are mapped as presentation inputs only. No questionnaire or dialogue selection runs.

## Expression inventory

|State|Face and body|Light|Dark|Opacity|Gesture timing|
|---|---|---|---|---:|---:|
|GREETING|Curved eyes, smile, lifted body and wave|#BCEEE5|#236E71|.92|720 ms|
|IDLE|Relaxed eyes and slow float|#DCE7ED|#304D60|.76|about 2 s per half-cycle|
|ASKING|Unequal eye openings, tilt, inviting arm|#CBE9FA|#285F85|.90|620 ms|
|LISTENING|Focused eyes, forward head scale, nod|#B8DCF5|#25587B|.90|600 ms|
|THINKING|Upward side gaze, bent arm, pulse|#DCCDF8|#584B80|.94|1800 ms|
|HAPPY|Curved eyes, broad smile and rise|#B8EBD4|#246453|.97|560 ms|
|ENCOURAGING|Warm smile, open arms and nod|#BCEEE5|#246C69|.85|680 ms|
|CONCERNED|Raised inner brows, slight tilt, steady body|#F7DDA8|#805F34|.95|Static posture|
|SERIOUS|Focused eyes and straight mouth|#A9C0D2|#394F67|.84|Static posture|
|INFORMATIVE|Open eyes and explanatory arm|#C0E9ED|#236775|.92|750 ms|
|LEARNING|Curious gaze, gentle tilt and breathing|#E2D7FA|#574E80|.94|2100 ms|

## Motion, accessibility and resource use

The character scales from a 280-unit drawing. Rounded canvas strokes form curved eyes and smiles. Opacity crossfades between eye shapes and between the smile and straight mouth. Most facial changes use 240 ms, head movement 340 ms, and the halo fill and rim 480 ms. A radial highlight and translucent shadow sit behind the body. Only this local area changes with expression. Explicit dark equivalents follow the existing device preference.

Arm rotation uses a shoulder-relative pivot. The mounted component owns at most one asynchronous task. It animates the starting gesture once per state change, waits between key poses and lets the client interpolate. After each sleep it checks the lifecycle generation and state timestamp. The ordinary float cycle is about 3.8 seconds. The blink interval alternates about 3.8 and 5.7 seconds plus gesture and scheduling time. Curved eyes skip blinking. A quick state change may replace a gesture before it starts. Repeated digits do not restart the same pose. Scrolling keeps the same sticky component.

Reduced motion cancels the loop, neutralizes arm and lift movement and sets transition durations to zero. The static face, halo, text and accessible description remain. Disposal cancels the task. The description is attached to the native heart icon because a standalone Semantics wrapper produced a gray placeholder in this Flet browser build. The sticky area continues to reserve space above the scrollable body. Toolbar text scaling and the fixed footer are unchanged.

The controller scans the short firing trace and at most three saved metric statuses. The renderer retains a fixed number of controls independent of patient history. There is no Python frame timer or model call for animation. Tests check task reuse, cancellation and suppression of late updates. CPU, battery, network traffic, physical screen readers and exact frame rates have not been benchmarked. Native easing, physical touch and animation timing on actual smartphones remain unverified.

## Rendered evidence

All PNGs are real Flet 0.28.3 CanvasKit output captured through headless Chrome on localhost. A temporary SQLite database and synthetic account isolated the run. Controller callbacks drove the workflows. The galleries show the same Companion class in a temporary pose sampler, including HAPPY and THINKING. They are separate from production navigation.

[Light gallery](phase07b/light.png) · [Dark gallery](phase07b/dark.png) · [Animated browser capture](phase07b/motion.png)

The animated PNG packages 70 original browser frames at 145 ms per frame for demonstration, with 64 distinct frame files. It plays once. The timing is illustrative. The sequence shows face and halo interpolation, gesture and posture changes. For viewers that display only the first frame, compare [wave start](phase07b/frame000.png), [wave return](phase07b/frame003.png), [focused eyes](phase07b/frame012.png), [raised eyebrows](phase07b/frame022.png), [wide smile](phase07b/frame042.png) and [learning](phase07b/frame059.png).

|Workflow|Actual capture|
|---|---|
|Login and numeric entry|[Greeting](phase07b/greeting.png), [listening](phase07b/listening.png), [asking](phase07b/asking.png), [encouraging](phase07b/encouraging.png)|
|Deferral and validation|[Idle](phase07b/idle.png), [required input](phase07b/concerned.png)|
|Processing and error handling|[Actual synthetic save in progress](phase07b/thinking.png), [injected failed write response](phase07b/serious.png)|
|118/80/75 with limited history and missing pulse target|[Learning](phase07b/learning.png), [trends](phase07b/trends.png)|
|320 by 680 at 125% review text, dark theme and reduced motion|[Before scroll](phase07b/small.png), [after scroll](phase07b/scroll.png)|
|200/105/140 under deliberately wide synthetic limits|[Combined target agreement and statistical flag](phase07b/combined.png)|

These fixture values are software test inputs. The smaller viewport shows a stable companion and bottom bar while the scroll position changes. The capture does not establish compliance with accessibility standards.

## Verification and file inventory

The pre-change suite passed 218 tests in 41.98 seconds. The updated suite passed 256 tests in 33.88 seconds, with zero failures. This includes 36 tests in the new expression module and two new integration cases. The runtime difference is not a performance comparison. All 18 synthetic reasoning cases passed with the original 29 rules. Dependency verification found no broken requirements.

```powershell
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pressora.synthetic_reasoning
.\.venv\Scripts\python.exe -m pip check
```

New files include `pressora/ui/expressions.py`, `tests/test_expressions.py`, this report and the captured files in `docs/phase07b/`.

Modified files include `pressora/ui/companion.py`, `pressora/ui/home_screens.py`, `pressora/ui/measurement_screens.py`, `pressora/ui/reading.py`, `pressora/ui/pattern_screen.py`, `pressora/ui/visual.py`, `tests/test_companion.py`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT_LOG.md` and `docs/TESTING_LOG.md`. No new runtime dependency or database migration is required.

