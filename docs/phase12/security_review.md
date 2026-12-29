# Local security and privacy review

Scope covers source inspection, synthetic service calls and UI tests. No live patient store, external service, penetration test or certification was involved.

| Boundary | Observed control and evidence | Residual risk |
|---|---|---|
| Login | Restricted ASCII usernames of length 3–30, minimum password length 12, salted Argon2id through PasswordHasher. Malformed stored hashes fail verification. See test_authentication.py and [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). | No independent account ownership proof or rate-limit assessment |
| Identity | Page session holds authenticated ID and username, logout clears context. Services constrain ownership, including archived reports. Case 38 rejects foreign export. | Trusted in-process caller and OS account. A supplied Python identity is no remote authorization protocol. |
| Storage | SQLAlchemy bound values, SQLite foreign keys and transactional writes. Case 40 checks rollback. History and snapshot checks detect mismatches. | Local database and exports lack application-level encryption. A checksum cannot establish authorship or withstand a privileged local rewrite. |
| Diagnostics | Database parameters hidden in SQLAlchemy errors. UI catches operational failures. Source review found no embedded production keys or plaintext account passwords. Synthetic credentials are test-only. | CLI paths, unexpected tracebacks, debug tooling and OS logs still require review before distribution. |
| Disclosure | Structured dialogue permission, report selections, scoped preview and explicit file export. Tests cover collision handling. Synthetic evidence only in this directory. | Saved PDFs can be copied or backed up outside the application. Consent cannot revoke existing copies. |

Priorities before deployment include restricted OS permissions and backup handling, encrypted storage with key management, independent authorization and log review, a retention policy and a tested recovery plan. Package consistency checks do not assess known vulnerabilities.
