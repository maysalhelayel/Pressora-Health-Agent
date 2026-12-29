# History architecture

The Flet History route resolves the signed-in user and completed profile. The History service looks up ownership again inside each read or write. A supplied measurement ID alone cannot select an account. The list query requests 21 rows, displays 20 and uses the extra row to enable Next. Date filters use inclusive Asia/Amman calendar dates converted to half-open timestamp intervals. Timestamp and ID determine stable order. The default is newest first. Page offsets can shift if another client inserts a reading.

List cards load evaluations and revision heads for the page and extract the first stored decision message in SQLite. Details fetch the individual revision chain and verify scoped reasoning payloads. An unavailable comparison stays unavailable. Expansion panels distinguish historical and recalculated findings. The timeline preserves originals even when an event disappears from current analytics.

## Write path

1. Check confirmation, reserve the SQLite writer with BEGIN IMMEDIATE and verify ownership and expected revision.
2. Validate all three supplied numbers with the existing perception module. Append one revision. Never change the timestamp.
3. Project the latest values into patient memory. Rebuild the current pattern snapshot, including filtered Isolation Forest inputs. Recompute reasoning at the edited and latest eligible endpoints. Each endpoint sees strictly earlier training observations and its own candidate.
4. Commit together or roll back the revision and dependent writes. A stale editor must reopen the record. Flet synchronous callbacks run on worker threads. A view lock prevents duplicate submission, progress replaces the form during refresh and the view checks active identity before displaying results. This does not make the SQLite writer concurrent.

The pattern cache checks the latest revision ID, saved values, target evaluations and schedule evidence. Reasoning includes a cutoff-scoped revision reference. Current memory compares trace generation time with the latest relevant change through its observation time, including changes before the requested start. History retains earlier findings as superseded. Intermediate affected traces are invalidated without eagerly replaying every historical decision. This limits writes and avoids reopening dialogues. Schedule and profile data retain their own histories.

## Schema 8

The migration creates reading_revisions, patient_options, profile_archives and account_sequence in a versioned transaction. The last table holds numeric high-water marks initialized from existing user and patient IDs to limit identity reuse. No passwords are archived. Existing readings, comparisons, analyses and schedule revisions stay in place. Absence of a revision means original data. Absence of preferences means both optional interactions enabled.

Before first launch close writers, make a consistent SQLite backup and verify restore on a separate copy. Protect backups as patient data. Rollback requires stopping the application and restoring the complete pre-upgrade backup with the earlier build. Changes after that backup would be lost. An old build cannot interpret revision overlays. Tests exercise fresh initialization, a populated synthetic version 7 layout, failure during the version stamp, retry and repeat initialization.
