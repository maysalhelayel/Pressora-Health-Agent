# Privacy and storage review

## Boundaries and findings

- The local SQLite database and exported PDFs are **unencrypted**. Argon2id hashes protect password verification only. Pressora uses the existing argon2 PasswordHasher with Type.ID. See [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
- Application sessions supply the user ID. Services resolve the patient's profile inside the transaction. Tests cover foreign reads, correction, exclusion and deletion. Application scoping cannot prevent direct file access by a local account with sufficient permissions.
- The Windows metadata check found six inherited allow entries on the existing database, including three with modify rights and three with full control. No ACL changes were made. Group membership and effective access were not independently audited. Restrict the data directory, backups and export location to intended OS accounts.
- The inspected UI and service paths do not deliberately log passwords or report payloads. The database initialization command can print a path. Keep SQL parameter logging disabled. OS crash dumps, framework diagnostics and third-party logs were outside this check.
- Report rendering uses an in-memory buffer. Local save opens a new file exclusively and avoids overwriting an existing export. Review consent and destination before saving. Browser downloads, device copies, print spools, cloud sync and external backups remain outside application control. No automatic backup or deletion of exported reports is provided.
- Disposable databases used DELETE journaling. Journal files, free pages and backups can retain data. If WAL is enabled elsewhere, committed changes can reside in the WAL. Use a consistent SQLite backup and avoid copying just the main file while open. See [SQLite WAL documentation](https://www.sqlite.org/wal.html).

## Account lifecycle

Password changes verify the current password, apply existing validation, check confirmation and reject reuse of the current password. Successful password changes and account deletion stop foreground work, clear overlays and sign out matching application clients sharing the database object. Other processes are outside this in-process registry. Identity counters reduce stale-session risks after re-registration.

Deletion requires an acknowledgement and fresh password verification. One write transaction checks foreign keys, deletes the user's profiles and dependent rows, deletes the user and runs foreign_key_check. The synthetic failure test aborts the final user deletion after dependent deletes and checks revision recovery. Logical deletion cannot guarantee forensic erasure. Client display preferences, aggregate identity counters, backups and external reports can remain.

## Encryption decision pending approval

A possible future design uses [SQLCipher](https://www.zetetic.net/sqlcipher/) with an independently generated database key protected by [Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) under the intended OS identity. Store only protected key material separately from the database. Evaluate driver packaging, platform equivalents, account sharing, key rotation, backup recovery and an atomic, verified migration on disposable copies first. Device-level protection alone would still require patient authorization in the application. PDF protection needs a separate export policy. No encryption dependency, key or migration was introduced. Approval is required before implementing that architecture.
