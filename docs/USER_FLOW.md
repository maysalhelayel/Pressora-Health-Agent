# User Flow

## Authentication and setup

```mermaid
flowchart TD
    Start([Open Pressora]) --> HasSession{Authenticated client session?}
    HasSession -- No --> Login[Login screen]
    Login -->|Create account| Register[Registration screen]
    Register -->|Valid username and password| Create[Create account with Argon2id hash]
    Create --> Session[Store minimal identity in client session]
    Login -->|Valid credentials| Session
    Login -->|Invalid credentials| LoginError[Show generic error]
    LoginError --> Login
    Session --> Progress{Onboarding complete?}
    Progress -- No --> Step1[Step 1: Personal information]
    Step1 --> Step2[Step 2: Optional conditions and medications]
    Step2 --> Step3[Step 3: Physician-defined targets]
    Step3 -->|Save optional targets| Step4[Step 4: Measurement times]
    Step4 -->|Save progress / sign out| Resume[Persist progress; sign out]
    Resume --> Login
    Step4 -->|At least one unique time selected| Home[Protected home]
    Progress -- Yes --> Home
    Home --> Profile[Read-only health profile]
    Profile --> Home
    Profile -->|Edit profile| Step1
    Step4 -->|Finish edits| Home
    Home -->|Immediate optional entry| Systolic[Step 1: Systolic pressure]
    Systolic -->|Valid structured value| Diastolic[Step 2: Diastolic pressure]
    Diastolic -->|Valid structured value| HeartRate[Step 3: Heart rate]
    HeartRate -->|Validate all and compare patient targets| Result[Target-comparison result]
    Result -->|Back to home| Home
    Systolic -->|Cancel or Not now| Idle[Idle companion]
    Diastolic -->|Cancel or Not now| Idle
    HeartRate -->|Cancel or Not now| Idle
    Idle -->|Record measurement| Systolic
    Home --> Patterns[Health patterns]
    Patterns --> Home
    Home -->|Sign out| Login
```

## Onboarding data behavior

1. **Personal information:** age and a sex selection are required by the
   current profile model. The available choices are Male and Female; the
   service validates the choice as well as the interface.
2. **Medical history:** conditions and medications are optional; users can add
   multiple entries or skip both lists.
3. **Physician-defined targets:** all six fields may remain blank.
   Missing targets do not block access to completed profiles. A measurement
   with neither bound receives `TARGET_NOT_SPECIFIED` for that metric.
4. **Measurement schedule:** users add one or more distinct local times using
   an hour selector and AM/PM selector. Minutes are fixed to `:00`; the user is
   not asked for a separate daily frequency. The stored frequency is derived
   from the number of configured times.

Each step is persisted transactionally and progress resumes after a later
login. The **Edit profile** action reopens the same four steps with saved
values prefilled. Each confirmed step is saved; finishing returns to the home
screen. The application does not send notifications or run a scheduler.

## Protection boundaries

Unauthenticated users cannot reach home/profile through the application
controller. Onboarding services derive the patient's profile scope from the
authenticated user ID. Logging out clears the current Flet client's session.

The measurement prototype compares each value only with the patient's
physician-defined target bounds and stores the result. It does not provide
clinical safety assessment, broader health reasoning, diagnosis, triage,
medication recommendations, or treatment changes.


## Phase 07 reasoning

After submission the robot stays on Home and shows a brief saved message with the selected expression. My Reading opens the full comparison on request. New Reading starts a fresh entry. The scrollable result retains secondary findings and metric comparisons. My Health Trends remains independently accessible. See the [Phase 07 study](PHASE_07_STUDY.md).
