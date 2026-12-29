# Phase 10 study and completion report

Pressora can offer a scheduled reading while the patient is signed in and the application is active. **Closing Pressora stops reminders.** No external notification service, clinical monitoring, medication instruction or emergency classification is involved. The release still contains zero active medical rules.

## Behavior and scientific framing

A reactive interaction starts with a patient action such as selecting My Reading. A proactive interaction can begin when a time condition becomes true without another patient request. Autonomy here is bounded by existing schedules, patient choices, the current screen and a deterministic policy. For theoretical background see Wooldridge and Jennings, [Intelligent Agents: Theory and Practice](https://www.cs.ox.ac.uk/people/michael.wooldridge/pubs/ker95/ker95-html.html), 1995.

The reminder lifecycle is a finite state computational model with registers for time, identifiers and counts. The algorithms are chronological one-use matching, predicate filtering and minimum-priority selection. Cooldowns, deduplication and foreground checks are techniques. A central dispatcher with separate domain, persistence and presentation layers is the architecture. Asynchronous programming is the concurrency paradigm. Flet, SQLAlchemy and SQLite provide the existing runtime and storage. Polling uses no model training.

## Architecture

```mermaid
flowchart TD
    Clock[System or manual UTC clock] --> Service
    UI[Login, lifecycle, responses, save, dialogue] --> Bridge[Flet foreground bridge]
    Timer[Single cancellable timer] --> Bridge
    Bridge --> Service[ProactiveService]
    Memory[Owned schedule revisions, readings, dialogue] --> Service
    Service --> Resolve[Existing adherence matcher]
    Service --> Context[Validated Phase 08 and 09 context]
    Resolve --> Dispatch[Typed event dispatcher]
    Context --> Dispatch
    Dispatch --> State[Reminder reconciliation]
    State --> Triggers[Eligibility and exclusions]
    Triggers --> Priority[Safety precedence and stable selection]
    Priority --> Audit[Transactional patient ledger]
    Audit --> Panel[Home robot and floating panel]
```

The dispatcher receives USER_LOGGED_IN, APPLICATION_RESUMED, SCHEDULE_UPDATED, CLOCK_TICK, MEASUREMENT_SAVED, REMINDER_ACCEPTED, REMINDER_DEFERRED, REMINDER_DISMISSED, DIALOGUE_COMPLETED, DIALOGUE_DECLINED and USER_LOGGED_OUT. Reminder due is a derived trigger evaluated in this cycle. A response changes the ledger without recursively emitting another presentation. Schedule edits use the existing onboarding completion path. Subsequent ticks also reread revisions.

## Time and matching

All storage and comparisons use aware timestamps. Schedule times use the existing Asia/Amman zone. ManualClock supports direct advancement, including backwards tests. The service resolves the authenticated profile and reads only revisions effective at the current instant. The revision effective instant and UTC due instant form the opportunity key within a patient's ledger.

The existing adherence implementation reports only closed opportunities. For scheduling, resolve projects that same matcher to a horizon of one day plus the configured tolerance and one microsecond. Only readings at or before the real evaluation instant enter it. Projected matches are used internally for planning. They do not modify historical reports or mark open windows missed. The first known schedule revision sets the planning start. Shorter period-specific reports can have a different boundary at their start.

Matching uses the earliest eligible unused observation in the inclusive 30-minute interval on either side of each due time, respecting revision start. A reading cannot satisfy two overlapping opportunities. As in existing adherence, a stored observation records the act of measurement independently of statistical baseline eligibility. Historical consistency filtering for analytics remains unchanged. No schedule means no scheduled trigger. A newer revision suppresses outstanding offers from earlier revisions. Midnight and multiple daily times use the same local calendar conversion as adherence.

## Trigger inventory and policy

Version 10.0 applies to the following identifiers. Smaller priority numbers win. Equal priorities use the lexical opportunity or context key.

| Priority | Identifier | Required evidence | Suppression |
|---:|---|---|---|
| 0 | deferred | Requested time reached with original slot still open and unmatched | One explicit additional presentation only |
| 1 | scheduled | Current revision, due reached, window still open, no match | Once per slot |
| 2 | follow_up | Same-day validated pending Phase 08 invitation | Once per invitation on resting Home |
| 3 | closed | Unmatched recently closed slot with no earlier reminder record | Once per slot within 15 minutes of closing on resting Home |
| 4 | limited | Validated limited history without a competing invitation or recent refusal | Once per local day on resting Home |
| 5 | education | Released, eligible educational message from the safety layer | Once per local day on resting Home |

Policy defaults are a 30-second interval, a five-minute cooldown, three presentations per signed-in session and at most two per opportunity. A requested reoffer bypasses the cooldown and session cap, and still counts toward the session total. The requested delay is fixed at 15 minutes. A second deferral is unavailable. The cooldown, interval, session cap, one-or-two presentation cap and closed-note recency can be configured in Policy. These are interaction choices with no clinical significance.

The existing seven-tier controller places verified urgent guidance and verified information ahead of routine interaction. Scheduled triggers compete within the routine layer. The adapter reuses the validated reasoning and safety path. An active result, error, ongoing entry, correction, submission or check-in blocks routine presentation. Unselected due opportunities stay eligible only while their conditions hold. The next boundary recomputes eligibility. The application never opens a questionnaire automatically. Medication consent, the question cap, patient ownership and previous declines remain governed by Phase 08.

## Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Due
    Due --> Presented
    Presented --> Deferred
    Deferred --> Due
    Presented --> Accepted
    Presented --> Dismissed
    Accepted --> Completed
    Dismissed --> Completed
    Deferred --> Completed
    Presented --> Completed
    Due --> Completed
    Accepted --> Expired
    Dismissed --> Expired
    Deferred --> Expired
    Presented --> Expired
    Due --> Expired
    Due --> Cancelled
    Deferred --> Cancelled
    Presented --> Cancelled
    Accepted --> Cancelled
    Dismissed --> Cancelled
```

Pending is initialized when an unmatched opportunity first becomes due. Completed requires a matched measurement ID. Accepted and dismissed end prompting, while the slot remains eligible for a later measurement. Expired means the window closed. Cancelled means the schedule superseded the opportunity. Completed, expired and cancelled are terminal. Only adherence determines a missed opportunity. Deferral beyond the closing instant yields expiry on the next check after closing. An already presented unanswered prompt is suppressed after navigation or restart to avoid replay. A persisted deferral can return on a new session within its window. With no pending state the app considers current opportunities and at most a recent informational note, avoiding a backlog.

```text
For each foreground event
    Resolve the owned profile and reserve the SQLite writer
    Read the clock, schedule revisions, observations and context
    Project the existing matcher with observations restricted to now
    Reject stale time or a duplicate session/time/event/key tuple
    Reconcile matches, superseded slots and expired windows
    If responding, verify presentation ownership and apply one guarded transition
    Otherwise derive candidates and apply safety, UI, cooldown and count guards
    Choose the minimum (priority, key) or no action
    Persist decision, explanations and updated state in the same transaction
    Recheck the active page and render only the current decision
```

## Foreground implementation and limits

The page starts one Flet run_task monitor on authenticated Home. The coroutine sleeps between polls and offloads synchronous checks with asyncio.to_thread. Each poll completes before the next sleep. See [Python coroutines and tasks](https://docs.python.org/3/library/asyncio-task.html) for cancellation and thread delegation. Page lifecycle show and resume, connection and Home return reevaluate immediately. Inactive, pause, hide, detach and disconnect stop polling. Logout and page close cancel the task and detach its account. A generation guard rejects old callbacks. A page-local lock serializes timer and response handling. Synchronous user actions can wait for a database transaction. Cancellation cannot forcibly interrupt a running worker.

Lifecycle signals vary by client. If visibility changes are missing, the connected page can remain logically active until disconnect. Home return and login provide a fallback. Without a task runner, only explicit events run. A recorded presentation means selected for rendering on an active page. A crash or disconnect between commit and display can suppress an unseen offer. There is no delivery receipt, offline delivery or exact timing guarantee. Backward clock movement suppresses decisions until the stored high-water timestamp is reached. A large erroneous forward jump can therefore require clock correction and administrative review.

## Persistence, explanation and limitations

Migration 7 adds proactive_memory with a single patient-profile foreign key as primary key and one JSON ledger. PatientMemory checks account ownership and embedded patient identity. BEGIN IMMEDIATE serializes competing SQLite writers. Reminder rows store revision and due instants, creation, presentation, requested time, count, session, response, selected action, match reference, transitions and terminal reason. The audit records trigger version, candidates, priority, contextual references, exclusions and selection. Consecutive identical tick decisions are collapsed. The ledger retains historical references after individual reading deletion. No historical measurement or profile information is rewritten. A failed reminder transaction rolls back independently of an already committed measurement. Back up before upgrading. An older app can ignore the additive table. Full rollback requires restoring a verified backup and reconciling later changes.

The Foreground bridge uses Encouraging for the scheduled offer, Idle for dismissal or deferral, Asking for optional check-in, Informative for notes and Serious for an action write failure. Measurement processing and the held saved pose continue through the existing controller. An untouched keypad can yield to a scheduled offer. Take reading opens the original sequential entry. The home screen scrolls on small displays. Review navigation and the existing dialogue robot remain unchanged.

## Performance

For R revisions, D enumerated daily slots and N observations, the matcher sorts revisions and observations and advances one observation cursor. With a bounded number of daily times the projection costs O(R log R + N log N + D). Candidate selection is linear in candidate count. Ledger reconciliation scans prior rows, and membership checks in the seen list cost linear time in prior offers per candidate. Storage and JSON rewrite cost grow with retained interactions. The service also loads account history and can validate an existing reasoning snapshot. Long histories and writer contention may increase latency.

A local microbenchmark used 21 single calls per size during development, two daily times and one synthetic observation per day. Median resolver time was 1.241 ms for 30 days and 63 projected slots, and 12.732 ms for 365 days and 733 slots. These timings exclude SQLite, the UI and reasoning validation. No real-time guarantee follows.

## Evaluation and actual captures

The baseline passed 343 tests in 97.75 seconds. The updated suite passed all 389 tests in 121.13 seconds with zero failures. Dependency verification found no broken requirements. All 34 proactive, 29 dialogue and 22 safety scenarios passed. Timings are from separate runs.

[Full synthetic evidence](phase10/scenarios.json) includes the starting clock, typed events, candidate traces, recorded transitions and expected and observed outcomes. Pure cases use synthetic in-memory ledgers. Ownership, logout and rollback probes use temporary SQLite profiles. Scheduler cancellation uses an isolated coroutine. Infrastructure probes have no patient-facing action. The safety fixture is isolated from the production catalog. The results measure software behavior only.

| Scenario | Expected trigger | Actual trigger | Expected action | Actual action | Outcome | Verdict |
|---|---|---|---|---|---|---|
| Scheduled due | scheduled | scheduled | offer reading | offer reading | presented | Pass |
| Upcoming | None | None | None | None | None | Pass |
| Completed suppression | None | None | None | None | None | Pass |
| Multiple times | scheduled | scheduled | offer reading | offer reading | presented | Pass |
| Accept | scheduled | scheduled | offer reading | offer reading | accepted | Pass |
| Defer | scheduled | scheduled | offer reading | offer reading | deferred | Pass |
| Deferred due | deferred | deferred | offer reading | offer reading | presented | Pass |
| Dismiss | scheduled | scheduled | offer reading | offer reading | dismissed | Pass |
| Duplicate suppression | None | None | None | None | presented | Pass |
| Closed | closed | closed | show schedule note | show schedule note | None | Pass |
| No schedule | None | None | None | None | None | Pass |
| Revision | None | None | None | None | cancelled | Pass |
| Midnight | scheduled | scheduled | offer reading | offer reading | presented | Pass |
| Resume | scheduled | scheduled | offer reading | offer reading | presented | Pass |
| Expired | None | None | None | None | expired | Pass |
| Measurement protection | None | None | None | None | due | Pass |
| Dialogue protection | None | None | None | None | due | Pass |
| Follow-up | follow_up | follow_up | offer check-in | offer check-in | None | Pass |
| Declined follow-up | None | None | None | None | None | Pass |
| Competing triggers | scheduled | scheduled | offer reading | offer reading | presented | Pass |
| Safety takes priority | None | None | None | None | due | Pass |
| Pending rule disabled | scheduled | scheduled | offer reading | offer reading | presented | Pass |
| Patient isolation | None | None | None | None | isolated | Pass |
| Logout cleanup | None | None | None | None | stopped | Pass |
| Scheduler cancellation | None | None | None | None | cancelled task | Pass |
| Database failure | None | None | None | None | rolled back | Pass |
| Clock reversal | None | None | None | None | presented | Pass |
| Deferral beyond close | None | None | None | None | expired | Pass |
| Repeated event | None | None | None | None | presented | Pass |
| No eligible action | None | None | None | None | None | Pass |
| Limited history | limited | limited | explain history | explain history | None | Pass |
| Synthetic education | education | education | show education | show education | None | Pass |
| Matched after acceptance | None | None | None | None | completed | Pass |
| Exact closing instant | scheduled | scheduled | offer reading | offer reading | presented | Pass |

Actual Flet browser captures use a disposable synthetic account, an injected clock and native Flet callbacks. The clips are sampled animated PNGs with fixed playback intervals. The fifteen-minute wait was advanced synthetically.

- [Light reminder](phase10/reminder.png), [deferral](phase10/deferred.png), [requested reminder](phase10/again.png), [dismissal](phase10/dismissed.png)
- [Dark mode and enlarged text at 360 by 740](phase10/dark.png), [Take reading](phase10/take.png), [optional check-in](phase10/follow.png)
- [Deferral and dismissal recording](phase10/motion.png), [entry transition recording](phase10/entry.png)

Browser checks do not establish physical phone behavior, screen-reader usability or continuous foreground detection.

## Reproduction

```powershell
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pressora.synthetic_proactive
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

## File inventory

New modules are pressora/services/proactive.py, pressora/ui/proactive.py and pressora/synthetic_proactive.py. New tests are in tests/test_proactive.py. This study and docs/phase10 contain the evaluation and browser evidence.

Changed modules are pressora/agent/measurement_scheduler.py, pressora/agent/patient_memory.py, pressora/database/models.py, pressora/database/migrations.py, pressora/services/dialogue.py, pressora/ui/application.py, pressora/ui/home_screens.py and pressora/ui/check_in.py. Tests changed in tests/test_migrations.py and tests/test_companion.py. README and the architecture, patient memory, database design, development and testing documents were updated.

## University defense questions

1. Why is a scheduled offer proactive even without a learned model?
2. Why must accepting an offer and completing a measurement be separate transitions?
3. How can overlapping windows lead to double counting without a one-use matcher?
4. Why does a deferral keep the original window?
5. How would a clock rollback affect deduplication and usability?
6. How would you scale ledger persistence while preserving transactional ownership?
7. What evidence would be needed to claim a person saw an in-app message?
