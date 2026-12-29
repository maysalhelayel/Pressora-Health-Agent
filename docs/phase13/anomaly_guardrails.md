# Statistical finding interaction policy 13.0

The Phase 12A held-out false-positive rate was 47.72% with the retained configuration. The experimental .59 cutoff missed 53.72% of injected shifts. See [Phase 12A](../PHASE_12A_STUDY.md). Neither number describes medical risk.

## Changed boundary

Previously the question bank allowed a rest question from a flag alone. Saving could create an inviting session, and a matching pending session could feed the proactive FOLLOW trigger. This was possible even when consent had not yet been given for substantive questions.

The new INVITATION_POLICY in services/dialogue.py governs automated offers. The screen requests automatic mode. After rebuilding verified context and before writing a new session, the service returns no offer when flag is present without independent justification. The UI also filters existing unaccepted invitations. services/proactive.follow_up_id applies the same predicate before returning a pending ID. This handles previously stored invitations without modifying their records. Consent-based WAITING sessions remain resumable. Explicit service requests retain the previous bank contract.

| Context with flag | Automated invitation |
|---|---|
| Flag alone, within bounds, partial or missing target alone | Suppressed |
| I02 verification or T03 deviation | May proceed |
| H01 repeated, H02 rise, H03 fall, H04 recurring time pattern | May proceed |
| H05 coverage | Requires verified schedule_result and an enabled schedule |

May proceed means the original consent, freshness, priority, repetition, permission and eligibility checks still apply. It does not force a prompt. Approved safety guidance takes precedence. Active reminders continue to require an appropriate interaction boundary.

## Preserved semantics

The question bank and dialogue engine remain 8.0. The new version describes initiation policy only. Question ranking, answers, session replay and stored analytical content are unchanged. No production inference rules were edited. A01–A04 continue to distinguish a statistical flag, no flag, insufficient and unavailable data. C02 preserves within-target plus flagged. C03 and C04 preserve target differences. Separate gauges display actual bounds and missing targets before the reading summary. An isolated flag uses informational presentation and calm copy. No statistical result activates medical logic or emergency colors. Professional report evidence and score conventions are retained.

[Observed flag](screenshots/statistical.png) · [Comparison summary](screenshots/evidence.png) · [Regression checks](../../tests/test_final_interface.py). Clinical release remains disabled. This policy reduces unsolicited interaction without correcting false positives in model output.
