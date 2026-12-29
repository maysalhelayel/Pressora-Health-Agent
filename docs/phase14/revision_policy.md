# Revision and evidence policy

| Action | Values used for current analysis | Schedule event | History |
|---|---|---|---|
| Original | Eligible original values | One | Original comparison |
| Correct | Latest validated values | Same event and time | Original and before/after chain |
| Exclude | None | Still one genuine observation | Reversible |
| Event did not happen | None | None | Reversible |
| Restore | Last entered values subject to eligibility | One | New revision |
| Confirm permanent reading deletion | None | None | Removes the reading and dependent rows |

Revision numbers begin at one. A patient and reading identify the chain. The greatest number is authoritative. Each entry identifies the predecessor, action, state, time and before/after values. Optimistic concurrency means an outdated form cannot replace a newer change. Correction goes through review and confirmation. Internally inconsistent pressures fail validation. No statistical threshold rejects unusual readings. Validation cannot establish medical safety.

New targets apply to future measurements. Existing saved target bounds are reused to evaluate a correction, including one-sided and unspecified bounds. Missing original evidence is never replaced by today's target. Repeated comparisons use captured bounds and the existing configuration checks. Corrected findings are newly generated with the current profile available as context. They are not an exact simulation of all settings at the time of recording. Original decisions and answers remain archived. Changed history cannot authorize an automatic replay.

Statistical exclusion preserves a genuine opportunity match. A nonexistent event changes current adherence. The historical schedule revision remains available and each eligible event can match once. Prior exported PDFs remain independent. Report previews are timestamped in-memory snapshots. Regenerate after a change to obtain current results. Pressora has no persistent report registry or control over exported copies.

Permanent single-reading deletion is separate from this reversible workflow. Prior summaries or derived evidence preserved elsewhere and copies outside the application can still contain historical information. Use account deletion for removal of all application-managed patient records.
