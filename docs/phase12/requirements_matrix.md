# Requirements traceability

Paths are relative to pressora/ and tests/ respectively. Numbers identify [executed cases](integration_scenarios.json). All numbered cases passed. V means implemented and verified within the tested scope. P means implemented but partially verified. Pending and Deferred indicate no operational claim.

| Requirement | Implementation and technique | Automated evidence | Cases or run | Status and boundary |
|---|---|---|---|---|
| Registration, login and profile recovery | services, security/passwords.py, Argon2id and scoped identity | test_authentication.py, test_onboarding.py | 1,2,39 | V local login |
| Memory and isolation | agent/patient_memory.py, database/connection.py, scoped transactions | test_database.py, test_migrations.py, test_integration.py | 38–40 | V application boundary |
| Numeric and relational validation | agent/perception.py, services/measurements.py, correction before write | test_consistency.py, test_measurement_ui.py | 7–9 | V device quality unknown |
| Physician targets | agent/measurement_evaluation.py, inclusive optional bounds | test_measurement_evaluation.py | 3–6 | V user-entered limits |
| Time series and historical validity | agent/pattern_recognition.py, reasoning_evidence.py, filtered chronological evidence | test_patterns.py, test_pattern_integration.py | 9–18,23 | V synthetic windows |
| Statistical novelty | agent/anomaly_detection.py, earlier-only Isolation Forest | test_anomaly_detection.py | 19–22,41 | V software, limited discrimination |
| Symbolic inference | agent/production_rules.py, reasoning.py, forward chaining | test_reasoning.py, test_integration.py | 24,25,41 | V 29 rule gates |
| Robot, correction and responsive reviews | ui/application.py, state-dependent expressions | test_companion.py, test_mobile_reviews.py, test_expressions.py | 7,8,34 and screenshots | P device accessibility outstanding |
| Consent and adaptive interaction | services/dialogue.py, agent/adaptive_interaction.py, bounded state machine | test_dialogue.py | 26–29,42,43 | V scripted answers |
| Safety governance | agent/safety.py, health_knowledge_base.py, release and priority gates | test_safety.py | 34,35 | V blocked production rule |
| Clinical approval and validation | knowledge review | no clinical trial | none | Pending |
| Reminders and conflicts | services/proactive.py, agent/measurement_scheduler.py, due windows | test_proactive.py | 30–33,44 | V open app only |
| Preview, consent, export | agent/health_reports.py, services/report_pdf.py, frozen snapshot | test_reports.py | 36–38,43 and workflow.pdf | P OS picker not exercised manually |
| Recovery and evidence integrity | services/measurements.py, agent/reasoning.py, rollback and replay | test_integration.py | 39,40 | V simulated failures |
| Load and reproducibility | synthetic_performance.py, synthetic_verification.py | test_integration.py | 5 sizes and 11 checks | P single host |
| ECG and subsequent phases | outside integration scope | none | none | Deferred |
