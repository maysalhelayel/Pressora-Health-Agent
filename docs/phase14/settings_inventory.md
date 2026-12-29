# Settings inventory

Open Profile then Settings. The existing username is read-only.

| Control | Scope | Effect |
|---|---|---|
| Personal information | Patient | Edit age and sex |
| Conditions and medications | Patient | Add, update or remove documented entries and notes |
| Physician-defined targets | Patient | Six nullable bounds, checked for ordering |
| Measurement schedule | Patient | Add, edit, enable, disable and remove unique local HH:MM times |
| Theme, text size, motion | Device client storage | Light or dark, 100%, 125% or 200%, motion or reduced motion |
| Automatic invitations | Patient | Suppress optional invitations and proactive follow-ups. Open optional check-in remains a manual action after a new reading |
| In-app measurement reminders | Patient | Suppress reminder presentation while preserving actual opportunity matching |
| Change password and sign out | Account | Verify password changes and require a fresh login |
| Delete account | Account | Require explicit acknowledgement, current password and final submission |
| Privacy and data | Informational | Local storage, report sharing, correction and exclusion controls |

Profile saves archive the prior static context. Conditions and medications are patient documentation. Removing an entry has no treatment meaning. New context is available to future eligible dialogue. Past answers retain their session context. Blank targets mean unspecified. Enter only physician-provided bounds.

Schedule changes take effect at save time. The existing schedule resolver uses successive effective intervals for due times. Earlier closed opportunities remain tied to the prior revision. Changing the enabled set cancels obsolete nonterminal reminders including deferrals. Terminal history is retained. The foreground engine reevaluates on login, resume and ticks. Take reading, Remind me in 15 minutes and Not now remain available. There is no closed-app monitoring. An empty active plan pauses scheduling. The legacy positive frequency field can retain its last value during a pause. The enabled times and effective revision govern actual scheduling.

Preferences do not switch off analysis or reporting. Automatic Invitation Policy 13.0 continues to guard isolated anomaly findings. Safety rules remain disabled. Device choices may survive logout and account deletion and may be shared by people using the same client.
