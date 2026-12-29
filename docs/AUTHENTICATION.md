# Authentication

## Scope

Phase 03 implements local username/password registration and login services,
but not a production identity system. There is no email field, remote
authentication provider, password reset, or login/registration API.

## Account rules

- Usernames are trimmed, case-normalized, and limited to 3–30 ASCII letters,
  numbers, periods, underscores, or hyphens. The first character must be a
  letter or number.
- Passwords must contain at least 12 characters and at least one non-whitespace
  character. The password is neither stripped nor truncated before hashing.
- Passwords are hashed with Argon2id through `argon2-cffi`. Only the encoded
  hash is stored in the `users` table.
- Login errors use the same message for an unknown username and an incorrect
  password.
- Services return a minimal `AuthenticatedUser` identity containing only the
  user ID and username, never the ORM record or password hash.

## Session isolation and protected screens

The authenticated identity is stored in the current Flet client's
`page.session`. Each client has its own session store; the UI controller checks
that identity before showing home or profile content. Logout clears that
client's session. Session memory is not a persistent “remember me” mechanism:
authentication should be expected again in a new client session.

```mermaid
sequenceDiagram
    actor Patient
    participant UI as Flet UI
    participant Auth as AuthenticationService
    participant DB as UserRepository / SQLite
    participant Session as Client page.session

    Patient->>UI: Enter username and password
    UI->>Auth: login(username, password)
    Auth->>DB: Find normalized username
    DB-->>Auth: User row with Argon2id hash
    Auth->>Auth: Verify password
    Auth-->>UI: Minimal authenticated identity
    UI->>Session: Store identity for this client
    UI-->>Patient: Show onboarding or protected home
```

Registration follows the same boundary: validate fields, hash the password,
create the user transactionally, store only the returned public identity in
the client session, then begin onboarding.

## Security limitations

- No plaintext password is stored or logged. UI errors do not echo credential
  values.
- Database access is local SQLite. The database file is not encrypted at rest
  by this project.
- No rate limiting, lockout policy, password reset, session expiry policy,
  remote transport policy, or multi-device session management is implemented.
- Password length requirements do not establish overall production security.
- No healthcare privacy-regulation compliance is claimed.

Use synthetic data during development and protect the local database file with
operating-system access controls.
