# Phase 08 study and completion report

Pressora is an educational prototype. The check-in collects optional self-reports after a saved reading. It cannot assess medical safety or determine causes. No answer changes a measurement, target, medication list, condition, adherence calculation, analytical baseline or existing reasoning decision.

## How to use it

Save a valid reading. The robot retains its result expression and brief notice. My Reading and New Reading remain available. If a question qualifies, choose Start check-in or Not now. Answer one question at a time. Skip question ends the branch, Finish interaction cancels it, and Not now declines further invitations for the local day. After an ordinary check-in, Back to home returns to the saved result. To recover an interrupted check-in, open Home in resting mode, for example by deferring the keypad after login, then choose Resume check-in. Recovery never opens a question automatically.

## Model and design choices

Adaptive guided interaction here means choosing from a finite bank using the current patient's recorded situation and previous choices. Context awareness means using relevant information about a situation to adapt behavior, as discussed by [Dey, Understanding and Using Context (2001)](https://www.cs.columbia.edu/~coms6998-11/papers/dey-context-01.pdf). The same saved decision can lead to different paths after the first answer.

The computational model is a finite state machine with data guards. The algorithm filters, ranks and reselects questions. Techniques include explicit consent, deterministic tie-breaking, temporal filtering and transactional validation. The architecture separates domain policy, application service, patient memory and presentation. The state transition table and repository pattern organize the implementation. Flet is the UI framework, SQLAlchemy is the persistence library and SQLite is the database engine. No training takes place in dialogue.

A fixed questionnaire is easy to administer uniformly but asks irrelevant questions unless it adds branching. A generative language model could handle open-ended responses but would require additional controls for output validity, privacy and reproducibility. A closed bank gives reproducible paths and auditable omissions at the cost of limited vocabulary, coverage and nuance. This comparison is architectural. No comparative user study was conducted.

## Control model

For fixed context and registers, M = (Q, Σ, δ, q0, F). Q contains the twelve states below, Σ contains start, selection outcomes, presentation, submission, validation, processing and supersession events. q0 is IDLE. F contains COMPLETED, SKIPPED, CANCELLED and ERROR. The partial transition function δ checks EDGES and the session command guards. The session also carries identifiers, timestamps, a question counter derived from answers and an evidence snapshot, making the implementation an extended state machine. See the [W3C state machine recommendation](https://www.w3.org/TR/scxml/) for event and guard terminology. Pressora implements its own Python table.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> SELECTING_QUESTION
    SELECTING_QUESTION --> INVITING
    SELECTING_QUESTION --> COMPLETED
    SELECTING_QUESTION --> ASKING
    INVITING --> VALIDATING_ANSWER
    INVITING --> CANCELLED
    ASKING --> WAITING_FOR_ANSWER
    WAITING_FOR_ANSWER --> VALIDATING_ANSWER
    WAITING_FOR_ANSWER --> CANCELLED
    VALIDATING_ANSWER --> PROCESSING_ANSWER
    VALIDATING_ANSWER --> ERROR
    PROCESSING_ANSWER --> SELECTING_QUESTION
    PROCESSING_ANSWER --> SELECTING_FOLLOW_UP
    PROCESSING_ANSWER --> CANCELLED
    PROCESSING_ANSWER --> SKIPPED
    PROCESSING_ANSWER --> COMPLETED
    SELECTING_FOLLOW_UP --> ASKING
    SELECTING_FOLLOW_UP --> COMPLETED
```

ERROR is reserved for an unrecoverable validation failure. Invalid requests are rejected before mutation. A failed write rolls back and leaves the previous question available for retry. Only invitation and waiting states accept answers. Repetition exclusion, the finite bank and a configurable default of three substantive questions bound traversal. The general invitation and medication permission do not consume that budget.

## Decision inputs and selection

DialogueService reads the most recent consistent, same-day reading only if it is the latest reading overall. It verifies the stored reasoning payload digest, scope, versions, timing, measurement, current target evaluation, documented medications and available eligible-history snapshot. It uses the existing forward-chaining action and conclusion keys, plus profile context. The digest checks accidental changes and does not authenticate the database. No inference rule among the 29 production rules is changed or rerun by an answer. Selection consumes the previous answer directly. Explicit substantive choices become timestamped self_report facts. Unknown, skipped, declined and not applicable retain distinct statuses without producing affirmative or negative facts.

```text
Check ownership, evidence, local date and context revision.
For each versioned definition
    Reject stale, blocked, previously addressed or incompatible candidates.
    Require supporting facts, action and the exact parent question and answer.
    Record each exclusion or eligible priority.
Sort candidates by descending priority, then ascending question ID.
If empty, finish. Otherwise record the winner and its rationale.
Ask permission before presenting the first winner.
Validate the active request and persist its choice with the next state.
Stop on an exit or the limit. Otherwise repeat selection on the new branch.
```

This is rule-based traversal of allowed parent-answer pairs. Only the winning branch is followed. A verification action ranks first at 100. Checking leads to device confirmation, keeping ends the check-in. No choice bypasses mandatory pre-save validation. A statistical flag or target difference without repeated differences can prompt rest at 85. Yes ends that branch. No or Not sure leads to movement, then only Yes leads to the steady-device question. Documented medication plus repetition or a time pattern enables permission at 80. Only permission followed by Yes to today's routine enables timing. Permission refusal ends immediately. History at 70 requires repetition, a time pattern, rise or fall and excludes limited history. Routine at 60 requires an enabled schedule and schedule finding. Experience at 50 can apply even with missing targets. Difficulty follows No to experience or routine. Limited evidence alone yields no question. Independent valid findings can still justify an experience question. All findings remain in the original decision.

## Question inventory and evaluations

Engine and bank version 8.0. The table lists allowed internal IDs. The save panel exposes Start check-in and Not now. The generic invitation also supports finish in the engine. The [full experiment ledger](phase08/scenarios.json) records initial context, expected and observed questions and state sequences, answers, expression states, facts, selections, end reason and verdict per case. The generic invitation is represented in the states and answers. Expression lists cover dialogue events only. A saved pose remains unchanged before opt-in. Empty lists mean no dialogue expression was requested.

| ID | Priority | Prompt | Answer IDs | Scope |
|---|---:|---|---|---|
| invite | 0 | Would you like a short check-in? | yes, later, finish | reading |
| verify | 100 | Would you like to check the numbers you entered? | check, keep, later, skip, finish | reading |
| device | 100 | Do these numbers match your device display? | yes, no, unknown, private, skip, finish, later | reading |
| rest | 85 | Were you resting before taking this reading? | yes, no, unknown, private, skip, finish, later | reading |
| movement | 90 | Were you moving while taking this reading? | yes, no, unknown, private, skip, finish, later | reading |
| med_permission | 80 | May I ask about your usual medication routine? | yes, later, finish | day |
| med_today | 80 | Have you taken your usual scheduled medication today? | yes, no, unknown, private, na, skip, finish, later | day |
| med_time | 80 | Was it taken at your usual time? | yes, no, unknown, private, na, skip, finish, later | day |
| pattern | 70 | Was this reading taken at your usual time? | yes, no, unknown, private, skip, finish, later | reading |
| routine | 60 | Was it easy to follow your measurement schedule today? | yes, no, unknown, private, skip, finish, later | day |
| experience | 50 | Was it easy to take this reading? | yes, no, unknown, private, skip, finish, later | reading |
| steady | 70 | Was it difficult to keep the device steady? | yes, no, unknown, private, skip, finish, later | reading |
| difficulty | 70 | Was the device difficult to use? | yes, no, unknown, private, skip, finish, later | reading |

## Synthetic results

| Case | Actual question IDs after invitation | Result |
|---|---|---|
| Relevant question | experience | Pass (COMPLETED) |
| No eligible question | None | Pass (COMPLETED) |
| Rest confirmed | rest | Pass (COMPLETED) |
| Different branch after no | rest / movement | Pass (COMPLETED) |
| Documented medication | med_permission / med_today / med_time | Pass (COMPLETED) |
| No documented medication | pattern | Pass (COMPLETED) |
| Missing targets | experience / difficulty | Pass (COMPLETED) |
| Insufficient history | None | Pass (COMPLETED) |
| Statistical flag | rest / movement / steady | Pass (COMPLETED) |
| Multiple findings | rest | Pass (COMPLETED) |
| Check the device | verify / device | Pass (COMPLETED) |
| Keep the reading | verify | Pass (COMPLETED) |
| Decline invitation | None | Pass (SKIPPED) |
| Skip question | experience | Pass (SKIPPED) |
| Unknown answer | experience | Pass (COMPLETED) |
| Invalid answer identifier | experience | Pass (WAITING_FOR_ANSWER) |
| Duplicate submission | experience | Pass (WAITING_FOR_ANSWER) |
| Repetition prevention | pattern | Pass (COMPLETED) |
| Maximum length | rest | Pass (COMPLETED) |
| Expired previous answer | med_permission / med_today | Pass (COMPLETED) |
| Interrupted session | rest / movement | Pass (COMPLETED) |
| Cross-patient rejection | experience | Pass (WAITING_FOR_ANSWER) |
| Invalid transition | experience | Pass (WAITING_FOR_ANSWER) |
| Persistence rollback | experience | Pass (WAITING_FOR_ANSWER) |
| Priority tie | rest | Pass (COMPLETED) |
| Finish interaction | experience | Pass (CANCELLED) |
| Medication permission declined | med_permission | Pass (SKIPPED) |
| Schedule routine | routine / difficulty | Pass (COMPLETED) |
| Private response | experience | Pass (SKIPPED) |

The 29 deterministic cases use synthetic contexts. Waiting states are expected for rejection and rollback probes. The tie probe equalizes two compatible priorities and reverses their order. The rollback probe uses an isolated SQLite constraint failure. Integration tests additionally inject a failed dialogue write and race two submissions. These results measure conformance to specified examples, with no estimate of clinical accuracy, usability or population performance.

## Memory, recovery and cost

Migration 5 adds dialogue_sessions. Each row uses a random session ID, a unique patient and measurement pair, and a composite reference to that patient's reading. Explicit deletion of a reading cascades to its check-in. The JSON payload stores context, evidence references, selected rule, eligible IDs, versioned answers, derived facts, selection reports, transitions and termination reason. PatientMemory exposes owned sessions in dynamic memory. Traces remain available for audit and study outside the patient interface.

Reading-specific circumstances stay with their reading. Day-specific questions use the Asia/Amman calendar day. Prior responses can suppress a question only in scope and at or before the current reading. A skipped or private question is suppressed for the day. Prior answers never establish a new medication fact for another reading. A newer offer cancels open older sessions. Expired or changed contexts cannot resume and can remain stored in their prior incomplete state. Navigation, logout and shutdown leave committed progress intact. No automatic completion or negative inference follows interruption.

SQLite BEGIN IMMEDIATE serializes writers before checking the active question. A request must match patient, measurement, session, question, version, option and time. UI locks and screen identity checks suppress repeated or detached callbacks. The measurement commit precedes the optional interaction. A dialogue failure cannot undo it.

With Q definitions, A session answers, P prior exclusions and K findings, selection costs O(Q(A + P + K) + Q log Q) for bounded definition sizes. Each report retains O(Q) entries plus reasons. Each command also loads patient history and stored dialogue payloads, checks evidence and rewrites the session snapshot. This work grows with history size, including embedded history IDs. Large histories may delay other writers. No latency benchmark or multi-server concurrency claim is made.

## Rendered evidence

These are captures of the running Flet web application with a disposable synthetic account. The harness invoked Flet callbacks and captured the browser surface. The [sampled screen recording](phase08/motion.png) is an animated PNG with fixed playback intervals. It documents visible changes without measuring animation timing or physical touch input.

- [Invitation and insufficient history](phase08/invite.png), [first question](phase08/question.png), [difficulty after No](phase08/difficulty.png), [skip](phase08/skip.png), [return to result](phase08/returned.png).
- [Rest question](phase08/rest.png), [completion](phase08/done.png), [repeated differences](phase08/repeat.png), [permission](phase08/consent.png).
- [Dark mode](phase08/med.png), [320 by 680 with increased text and reduced motion](phase08/small.png), [timing](phase08/timing.png), [completion](phase08/ended.png), [later branch](phase08/alternate.png).

The existing controller uses Asking for ordinary prompts, Encouraging for permission, Concerned for clarification, Thinking during submission, Idle for a skip, Informative for completion and Serious for failure. Medication answers receive no reward or criticism. The sticky robot, vertical scrolling choices and navigation reuse Review. No user emotion is inferred.

## Reproduction from the project root

```powershell
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pressora.synthetic_dialogue
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

The original suite passed all 260 tests in 52.22 seconds. The updated suite passed all 299 tests in 134.59 seconds with no failures. pip check found no broken requirements. All 29 synthetic cases passed. The two suite timings were collected under different workloads.

## File inventory

New modules include pressora/agent/question_bank.py, pressora/services/dialogue.py, pressora/ui/check_in.py and pressora/synthetic_dialogue.py. New tests are in tests/test_dialogue.py. This study and docs/phase08 contain the report and synthetic artifacts.

Changed files include pressora/agent/adaptive_interaction.py, pressora/agent/patient_memory.py, pressora/database/models.py, pressora/database/migrations.py, pressora/ui/application.py, pressora/ui/home_screens.py, tests/test_companion.py, tests/test_migrations.py, README.md and the architecture, database design, patient memory, development and testing documents.

## Limits and defense questions

A fixed timezone, predefined English choices, a single active profile per account in the UI, and self-report uncertainty limit interpretation. Device accuracy and answer truth are unverified. The existing save notice and decision remain independent of the optional invitation. Future verified safety messages must have their own presentation path before optional selection and outside its question limit. No triage, ECG, proactive scheduling or Phase 09 logic is included.

- Why distinguish absence of a response from a negative answer?
- Which guard prevents an earlier patient's request from advancing a session?
- How would a change to priority or validity affect reproducibility?
- Why can a limited-history reading still support an experience question?
- Which assumptions would need validation before a usability study?
