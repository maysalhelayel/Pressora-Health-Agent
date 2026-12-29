# Isolation review

The production path is Profile → ECGScreen → local classifier → private inference worker. It has no call into agent reasoning, report generation or patient memory. The UI reuses the Review shell with a fixed informational robot pose. Both labels use identical neutral visual treatment. Profile access requires an authenticated account and completed onboarding. No sixth item was added to the bottom navigation.

The ECG worker receives encoded bytes only. It neither receives an account identifier nor loads the application database. The ECG verifier imports research utilities solely for offline measurements. The production service never calls the verifier.

The real-inference isolation regression uses a disposable authenticated account with existing measurements, a fitted forest, reasoning and a pattern snapshot. It fixes report time, uses a test page without a running foreground timer and compares all SQLAlchemy tables, static and dynamic memory, regenerated report content and robot state before and after successful real predictions and an intentionally failed decode in the worker. This includes target bounds, evaluation rows, reasoning facts, rule decisions, anomaly scores, dialogue sessions, safety records and reminder state. Separate tests inject delayed UI completions across logout, navigation, cancellation and an account switch. They check removal of the picker and cleared controls.

Temporary data remains in application and browser memory during selection and analysis. No app-managed image file, result table or report attachment is created. The original selected file stays where the user put it. The application cannot guarantee erasure of browser caches, OS memory pages or local source copies. Avoid collecting debug logs of picker messages. A disconnected browser may retain a session until Flet releases it. No clinical safety rules are activated.

See [integration evidence](integration_scenarios.json) and [synthetic regressions](synthetic.json).
