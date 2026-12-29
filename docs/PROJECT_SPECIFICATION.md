# Project Specification

## Purpose

Pressora — Intelligent Personal Health Monitoring Agent is a university
project intended to support personal monitoring of blood pressure and heart
rate. The long-term proposal includes patient-specific measurement history,
pattern and anomaly analysis, symbolic reasoning, structured guidance, and
in-app measurement sessions.

Pressora is not a diagnostic or treatment system and does not replace
professional medical advice.

## Phase status

- **Phase 01 — Initialization:** Python project, pinned environment, modular
  scaffold, minimal Flet launch, and smoke tests.
- **Phase 02 — Data foundation:** SQLite/SQLAlchemy schema, scoped repositories,
  Argon2id password utilities, and patient-memory interfaces.
- **Phase 03 — Authentication and onboarding:** username/password account
  creation and sign-in, isolated per-client session state, resumable four-step
  profile setup, and protected home/read-only profile screens.

The early implementation boundaries below are historical. See the [Phase 12 integration study](PHASE_12_STUDY.md) for current behavior, test evidence and open limitations.

## Current technology

- Python 3.12 tested baseline and Flet UI controls.
- SQLite and SQLAlchemy for local relational persistence.
- Argon2id through `argon2-cffi` for password hashing.
- Pandas, NumPy, and scikit-learn are available for future research, but no
  health analysis algorithm is implemented.
- Pytest for automated tests.
- FastAPI is pinned for compatibility with the Flet 0.28.3 web adapter.

## Product and safety constraints

1. Use Python as the primary language; do not hand-author HTML, CSS, or
   JavaScript.
2. Do not call Gemini, OpenAI APIs, or any large language model from the
   application.
3. Do not implement free-text or voice conversations.
4. Authentication uses username and password only; do not request email.
5. Do not request weight, height, or BMI.
6. Health targets are entered only by the patient according to physician
   instructions. Unknown targets remain unspecified.
7. Do not diagnose disease, prescribe medication, or change treatment.
8. Medical safety rules must take priority over personalization and any future
   statistical or machine-learning output.
9. Do not invent medical rules or thresholds, or infer patterns from
   insufficient history.
10. Proactive interactions are limited to the application.
11. The ECG image classifier remains an independent project. Do not modify,
    retrain, move, or delete it.
12. Patient data must be scoped to its authenticated account and must not be
    written to logs.
13. Local SQLite data is not encrypted at rest by this project; no healthcare
    privacy-regulation compliance is claimed.

## Phase 03 implementation boundary

Implemented: account services and session identity, additive onboarding schema
migration, transactional setup/resumption, and basic Flet login, registration,
onboarding, home, and read-only profile screens.

Not implemented: clinical rules, measurement classification, pattern
recognition, anomaly detection, symbolic health reasoning, machine learning,
adaptive interactions, a scheduling/reminder engine, report generation, or ECG
integration. The robot graphic is a visual placeholder, not an operating
agent.

## Future UI direction

The eventual interface should be premium, modern, calm, accessible, responsive,
and visually uncluttered. Smooth transitions, an expressive interactive robot,
and context-dependent controls remain future design goals; Phase 03 is only a
minimal starting interface.


## Phase 07 reasoning

The earlier milestones describe historical scope. Current submission includes comparisons, historical analysis, patient-specific Isolation Forest and deterministic symbolic inference. Clinical safety assessment remains unimplemented. See the [Phase 07 study](PHASE_07_STUDY.md).
