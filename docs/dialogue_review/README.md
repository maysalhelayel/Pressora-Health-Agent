# Post-Phase 14 adaptive dialogue investigation

## Finding

The generic error was reproducible with a saved target deviation, a statistical flag and a particular historical dialogue format. A fresh account with equivalent combined evidence offered a check-in. The exception originated in Session.restore when PatientMemory.dialogues loaded older sessions. No workspace application log captured the original exception. The previous UI caught ValueError alongside storage failures and replaced them with the same message.

A read-only diagnostic confirmed schema 8, the default enabled invitation preference and three superseded, unanswered invitations with the legacy format. Each stored question selection lacked one exclusion entry for the later steady follow-up. The current bank and those archives both use version 8.0. Replaying the same choices therefore produced an extra exclusion in the audit even though the selected question and transitions agreed. No existing record was changed.

A separate consent rule also applied. A prior Not now in the same Asia/Amman calendar day suppressed further questions. No active session was available to resume. A later edit to another reading invalidated the original interaction context after the save. The edit cannot explain the original immediate error. Reopening that edited history should not start an old dialogue. The original event was reconstructed from the saved trace and read-only diagnostics, not an original runtime stack log. All browser captures and automated writes used synthetic accounts.

## Execution path

1. MeasurementService.record_with_reasoning validates the reading, evaluates its physician-provided bounds and saves the evaluation with its target snapshot.
2. The history projection supplies eligible earlier observations to Isolation Forest 6.0. The candidate is excluded from training.
3. Forward chaining derives deviation via T03 and flag via A01. C04 combines them as outside_flagged. The selected action is PRESENT_MULTIPLE. The home notice uses the underlying findings. It does not promise a question.
4. Home renders the saved panel independently of the optional invitation. The UI checks account preferences. DialogueService loads scoped session history before building a current verified context. The legacy mismatch raised ValueError here, before policy evaluation or creation of a new session.
5. With compatible history, the service checks the latest reading, target evidence, prior observations, schedule, previous answers and same-day refusal. Policy 13.0 admits a deviation alongside a flag. An isolated flag cannot initiate an automatic invitation.
6. Session.begin ranks eligible questions. No eligible candidate ends the session without a prompt. An eligible candidate starts at permission. Only consent advances to the actual question. A waiting session keeps its question and session ID.
7. The Flet panel renders Start check-in, Resume check-in, manual access, a reason for a paused or outdated check-in, or a retryable load failure. Automatic silence remains intentional for isolated statistical flags.

## Narrow compatibility fix

For an unanswered, cancelled 8.0 session only, replay may drop the single ineligible steady entry marked follow-up only from the **temporary replay**. The complete replay must then equal the original archive. Selected questions, responses, transitions, ownership, current eligibility and timestamps remain checked. A changed selected question still fails. No migration, payload rewrite or blanket exception bypass was added. Other incompatible archives remain blocked. Future question bank changes should carry distinct version identifiers.

The UI logs only the exception class at the invitation boundary. It never includes patient values, answers or raw SQL in that warning. Retry requests an offer for the existing measurement and checks the active screen and session. It does not call the measurement save path.

## Verification matrix

| Scenario | Observed decision | Explanation |
|---|---|---|
| Within bounds, no flag | T02, invitation for experience | Existing ordinary question is eligible |
| Within bounds, isolated flag | C02, no automatic invitation | No independent justification under 13.0 |
| Outside bounds, no flag | C03, invitation for rest | Deviation supports a circumstances question |
| Outside bounds with flag | C04, invitation for rest | Independent deviation survives the flag |
| Repeated deviations | Pattern question eligible | Repeated finding supports the usual-time question, subject to higher-priority eligible questions |
| Automatic invitations enabled | Start check-in shown on eligible C04 | Consent still required |
| Automatic invitations disabled | No automatic session, manual opening offered | Manual request reaches permission before any question |
| Recently answered or skipped | Day-scoped permission and routine answers excluded, skipped rest excluded | Already addressed. A different eligible question can remain |
| Incomplete session | Waiting rest question resumed with same ID | Existing valid session reused |
| Fresh account | T03 offered rest automatically on first outside reading. Manual access also succeeded in the opt-out case | A full model baseline is unnecessary for target evidence |
| Migrated 7 to 8 | C04 invitation and first question succeeded | Legacy cancelled payload remained unchanged |
| Service failure | Retry restored Start check-in with one reading and one session | Injected database exception, no second save |
| Earlier Not now | No invitation, pause explained | Same-day consent restriction |
| History edited after save | No retrospective dialogue | Current evidence changed |
| Altered archived selection | Rejected | Full replay equality still required |

The matrix combines multiple assertions within tests. These counts are not independent clinical observations. The input values are synthetic software fixtures.

## Browser captures

Headless Chrome ran the Flet app at 390 by 920 pixels. The harness invoked the existing UI callbacks on a disposable database. It recreated the legacy exclusion mismatch before and after the fix. The screenshots show [original failure](before.png), [eligible combined finding](after.png), [first question after consent](consent.png), [same-day pause](paused.png), [manual control](manual.png) and [manual consent](manual_offer.png). These are browser checks. Native phone behavior was not assessed.

## Results

[Complete suite](tests.txt) passed 651 tests in 109.93 seconds with zero failures, including 11 new regressions. Dependency verification reported no broken requirements.

## Reproduction

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_dialogue_compatibility.py
.\.venv\Scripts\python.exe -m pytest -q
```

The production changes are confined to pressora/agent/adaptive_interaction.py and pressora/ui/check_in.py. Tests are in tests/test_dialogue_compatibility.py. Medical safety activation, clinical thresholds, ECG and Phase 15 are outside this change.

## Explicit same-day resumption

The Resume Check-ins button appears after a dialogue Not now, on the paused saved panel and on the resting home panel. The entry screen's separate Not now action does not decline a dialogue. Pressing Resume Check-ins on the currently authenticated screen reserves the SQLite writer and checks the displayed decline against the patient's current Asia/Amman day. A stale button cannot lift a subsequent pause. The patient ledger stores the explicit decision under check_in_resumes with the decline session ID, day, timestamp and source. This does not change reminder or invitation settings.

The UI requests a fresh offer for the latest current reading using the usual context and policy checks. Changed, excluded or expired evidence cannot authorize a stale invitation. No automatic offer is issued for an isolated anomaly. With automatic invitations disabled, the existing manual entry remains available. Resuming never submits a consent answer.

Schema 8 retains one dialogue row per measurement. When a new attempt replaces a declined or pause-blocked session, its predecessor is archived verbatim in prior_attempts. The new session has a fresh ID. Patient memory restores each archived attempt separately and validates ownership, terminal state and replay. Same-reading answers and day-scoped exclusions remain available to question selection. Old controls cannot submit requests for the new session.

Run the focused regression suite with `.\.venv\Scripts\python.exe -m pytest -q tests/test_resume_check_ins.py`.

The [full suite](resume_tests.txt) passed 660 tests in 124.27 seconds, including nine resumption regressions. Synthetic Chrome captures at 390 by 920 pixels show the [pause control](resume_control.png), [renewed invitation](resume_invite.png) and [first question after consent](resume_question.png).
