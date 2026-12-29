# Algorithm and method inventory

Costs describe individual steps, excluding database reads, object construction and rendering unless specified. Let n denote observations, d local days, w window size, r rules, a maximum antecedents, f facts, q eligible questions, t trees and m training rows per tree.

| Source under pressora/agent unless indicated | Category and transformation | Cost and limitations |
|---|---|---|
| perception, measurement_evaluation | Predicates check positive integers and ordered pressures. Inclusive lower and upper comparisons produce separate metric states. Missing bounds supply no evidence. | O(1) per triple, no device authentication |
| patient_memory, reasoning_evidence | Filtering technique partitions raw sessions and validates archived evidence against source identity, versions, values and time. | O(n) scan plus ordering O(n log n), O(n) memory. Integrity depends on trusted storage. |
| pattern_recognition | Statistical methods include full trailing SMA = sum/window, population dispersion, range, median, elapsed-day least squares and paired day group means. | Direct windows O(nw), median O(n log n), simple fit O(n), grouping O(n) plus day ordering. [Equations and defaults](../STATISTICAL_METHODS.md). |
| pattern_recognition, measurement_scheduler | Count comparable target deviations and contiguous runs across matching target definitions. Match recording opportunities in local time. | Ordered run scan O(n). Comparing each opportunity with all readings can cost O(dn). Missing opportunities have no percentage. |
| anomaly_detection | Unsupervised computational model. Randomly partition three features. Shorter normalized path length raises the isolation score, approximately 2 raised to minus mean path length divided by the expected random search depth c(m). | Data preparation at least O(n), typical fit O(t m log m) after subsampling, single prediction O(t log m), tree storage O(tm). Library overhead and full matrix handling remain. |
| production_rules, reasoning | Forward chaining algorithm over explicit facts. Eligible conclusions expand working memory to a fixed point. Priority and stable ID resolve ordering. | With keyed lookup, a sweep costs O(ra) plus candidate ordering. At most r novel single-rule conclusions, working facts O(f+r). Trace storage extra. |
| adaptive_interaction, question_bank | Deterministic finite-state model, eligibility, consent, ranked next question and replay. | Candidate sorting O(q log q) per step plus evidence retrieval. Bounded turns. |
| safety, measurement_scheduler | Release gates and ordered arbitration, schedule revision and occurrence matching. | Linear candidate scan for minimum rank. History and schedule reconstruction can dominate. |
| health_reports, report_text, services/report_pdf.py | Immutable snapshot design pattern, deterministic templates, paginated table layout. | At least linear in emitted content, plus analysis and pagination. Chunk size 300 limits repeated table splitting. |

Architecture combines event-driven services, persistent memory and knowledge-based decisions. Programming paradigms include imperative handlers, object-oriented services and declarative rules. Flet is the UI framework. SQLAlchemy provides ORM and transactions, SQLite the database engine, NumPy and scikit-learn numerical libraries and ReportLab the PDF library. These dependencies do not constitute additional reasoning algorithms.


## Phase 12A anomaly evaluation

Isolation Forest remains unchanged. Offline threshold search uses training-only robust scaling trials, validation loss, empirical score percentiles, paired classification counts and whole-profile bootstrap intervals. These are evaluation techniques. No additional production learner was introduced. See the [study](../PHASE_12A_STUDY.md).
