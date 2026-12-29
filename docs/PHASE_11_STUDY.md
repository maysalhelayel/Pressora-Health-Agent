# Phase 11 study and completion report

## Using the reports

Open **My Health Trends → My Health Report**. Choose Patient or Doctor, choose the date window and select optional information. Generate the preview, review each measurement tab and scroll to Export PDF. On the desktop application choose a new filename. Existing files are protected from overwrite. Changing options creates a fresh preview.

[Patient example, two A4 pages](phase11/patient.pdf) · [Professional example, six A4 pages](phase11/doctor.pdf)

Both files contain synthetic data. They describe 48 recorded sessions, including two inconsistent pressure pairs excluded from analysis. Of the 46 eligible systolic measurements, 31 were within the archived range and 15 above it. The later observation was held out from its 45 earlier training examples. The professional example has a fictitious name, profile and medication. The patient example omits them. These exercises do not establish effectiveness or medical safety. All medical rules remain disabled pending qualified clinical review.

## Architecture and methods

The report service is a read-only application component. The domain module resolves dates, checks scope, validates evidence, builds descriptive statistics and chart series, selects compatible findings and serializes a snapshot. Shared English templates feed the Flet preview and ReportLab document renderer. The statistical methods are inherited from pattern recognition. The selection algorithm filters and sorts evidence. Template substitution and snapshot hashing are techniques. Flet is the UI framework. SQLAlchemy and ReportLab are libraries. SQLite is the local database.

```mermaid
flowchart TD
    A[Authenticated selection and consent] --> B[Scoped SQLite read transaction]
    B --> C[Period and evidence checks]
    C --> D[Existing historical analysis and Isolation Forest]
    C --> E[Existing forward chaining through latest eligible reading]
    D --> F[Statistics, chart data and ranked findings]
    E --> F
    F --> G[Versioned immutable snapshot]
    G --> H[Shared templates]
    H --> I[Interactive preview]
    H --> J[Desktop PDF after save request]
```

The request runs off the Flet event loop using asyncio.to_thread. A lock excludes concurrent generation and export on the same view. The service loads the authenticated profile, reading and comparison records, schedule revisions, reminder ledger and optional dialogue sessions. It closes the read transaction before analytical work. No archived full-history analytical result is reused. A second pass through the existing reasoning adapter generates the latest eligible reading's compatible rule findings without storing another reasoning result. Its evidence ends at that reading. The main descriptive analysis and adherence use the entire selected period, including closed opportunities after that reading. The report preserves both timestamps.

### Periods and evidence validity

- The 7, 30 and 90 day choices include today and the preceding local calendar dates in Asia/Amman. Custom dates are inclusive, with end before start and future dates rejected. The internal interval starts at local midnight and ends exclusively at the earlier of the following midnight or one microsecond after generation. All history starts on the earliest known measurement or schedule revision date.
- Ownership checks apply to the profile, dynamic memory, comparisons, dialogue and reminder ledger. The service uses the account's existing first-profile convention. Duplicate measurement identifiers fail generation. Only positive integers within existing storage limits enter the numerical analysis. Historical pressure pairs with systolic less than or equal to diastolic are counted separately and excluded from analytical series.
- The archived comparison must be unique, have matching owner, reading, evaluation time and method version, and match a fresh evaluation using its own saved limits. Missing or unverified comparisons remain unavailable. A saved comparison with no limits is separately counted as no target. Current targets are labeled in the professional report and never substituted for archived targets.
- A single constant, complete archived range can shade the interactive chart. Missing or changing bounds prevent the band. Each point uses elapsed time from the first observation. Connecting lines are visual aids. PDF scatter plots contain recorded points only. Counts and labels accompany the distribution bars. No universal ranges are added.
- Schedule adherence uses the original one-use chronological matcher, current revision history and inclusive 30-minute tolerance. Only closed windows are counted. A recorded session can match a schedule even if excluded from numerical statistics. Dismissed reminders and medication answers never determine measurement completion. Reminder counts summarize ledger transitions during the window.
- Self-reported circumstances require consent, the correct patient, a matching eligible measurement and values, a versioned predefined answer and a timestamp within the reporting interval at or after the reading. Skips, unknowns and medication questions are excluded. Current profile data is explicitly labeled. No retrospective profile is inferred.

## Mathematical conventions

For eligible values x₁ through xₙ, report the latest value in timestamp and ID order, minimum, maximum, arithmetic mean Σxᵢ/n and median of the sorted values. The even median averages the two central values. At n = 1 the four location and range endpoints equal the sole observation. At n = 0 they are unavailable. Population standard deviation σ = √(Σ(xᵢ − mean)²/n) requires n ≥ 2 by the existing variability policy. See [NIST measures of location](https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm) and the [Python statistics reference](https://docs.python.org/3/library/statistics.html).

The latest simple moving average is the sum of the last five observations divided by five, with no padding. For elapsed days t, ordinary least squares uses b = Σ(tᵢ − mean(t))(xᵢ − mean(x))/Σ(tᵢ − mean(t))². At least three readings, two distinct timestamps and 24 hours of span are needed. Approximate stability uses |b| times duration ≤ 0.05 times the observed range. For other fits R² below 0.25 means weak evidence. A constant series has no reported R². Stability has no clinical interpretation.

Each local time group needs three distinct dates for comparisons. Reported differences subtract the two group means. Evidence also retains paired dates and recurrence from the existing algorithm. Comparison frequency is category count divided by validated archived comparisons for that metric. One-sided counts overlap categories. A repeated deviation requires at least two consecutive readings in the same direction against identical bounds. Missing evidence or inconsistent pressure breaks a run.

Measurement adherence equals 100 times matched divided by closed scheduled opportunities. The percentage is unavailable with no closed times. The Isolation Forest uses three measurements, 100 trees, seed 42, automatic contamination and a minimum of 30 strictly earlier eligible sessions in the selected interval. The latest eligible observation is held out. Same-time exclusions, training IDs, candidate ID, score, status and method parameters are retained. A prediction of −1 supports descriptive difference wording only. Lack of variation can prevent scoring.

## Selection and template generation

```text
Resolve local dates and collect owned evidence at generation time
Reject mismatched scope and validate historical comparison snapshots
Analyze eligible observations and schedule opportunities for the selected period
Recompute rule findings through the last eligible observation
For each supported metric
    Derive actual chart points, statistics and historical comparison counts
    Emit each supported trend, repeated deviation, time contrast and range
Add applicable held-out comparison, insufficiency and routine findings
Sort by ascending priority and stable identifier
Freeze versioned evidence, consent and rendered wording
Preview and export from the same checked snapshot
```

Each finding records its ID, period, evidence key, priority, eligibility condition, explanation, limitation, template and text. The evidence key refers to the corresponding metric or session result in the snapshot. The order is personal difference (10), repeated deviation (20), trend (30), time comparison (40), schedule (45), spread (50) and insufficient comparison evidence (60). The longest run supplies the repeated-deviation sentence. All run data remain in the snapshot. The mobile preview exposes three observations first and expands the rest. Both PDFs include compatible findings. The professional report adds rule IDs, secondary explanations, current targets, optional details and an eligible reading table with historical limits.

The template system chooses a sentence and fills validated slots, for example “You recorded 1 eligible reading during this period.” The plural form uses “readings”. The system handles the empty case separately and never supplies a missing statistical value as zero. It uses no language model. For language generation background see Reiter and Dale, [Building applied natural language generation systems](https://www.cambridge.org/core/journals/natural-language-engineering/article/abs/building-applied-natural-language-generation-systems/FEB374A3FF652F06D8567A6FAB2EF36E).

## Snapshot, consent and privacy

Snapshot 11.0 contains a patient scope and a SHA-256 identifier over canonical JSON. It records the format, dates, generation time, consent, measurement and comparison references, method and template versions, training membership, status fields and selected text. Each read checks the identifier and returns a new decoded copy. The hash checks consistency and provides no encryption or authentication. New readings or deletions do not update an open preview. Regenerate to see changes. There is no persistent report store, database migration or automatic PDF file. Schema version 7 is unchanged.

All five optional groups start unchecked. The profile has no patient-name field. A report-only name is supplied explicitly and the account username is never substituted. Only selected age and sex, condition names, medication names and relevant answers enter the optional sections. The professional format always includes measurement dates, archived comparisons and current reference targets. Even unnamed reports can identify someone indirectly. The database and exported files rely on local access controls. The application provides no additional at-rest encryption for these reports. Keep copies private. Nothing is automatically sent to another person or external service.

## Rendering and export

My Health Trends opens the report selector without adding a bottom-navigation item. Existing Review controls retain the sticky robot, scrollable body, theme, text size and motion preferences. The robot is informative at introduction, thinking during processing, learning when the statistical comparison is unavailable, happy only after export success and serious on an error. Large professional histories are previewed ten rows at a time.

The local ReportLab renderer uses A4, fixed page margins, a repeated date and period header, private footer and page number, vector point and bar charts, wrapped paragraphs and repeated table headers. It renders bytes in memory. The Flet 0.28.3 desktop file picker returns a path. An exclusive create prevents accidental overwrite and write failures attempt to remove the incomplete new file. This environment provides preview on the web and mobile layouts. Native mobile save and browser downloads are unsupported. The file picker callback was exercised with a simulated selection and real filesystem writes. The OS dialog itself was not interactively verified. Built-in PDF fonts target English and Western text. Complex scripts and non-Latin names may not render reliably.

## Runtime and storage

Let N be the number of loaded measurements, E comparison records, D enumerated schedule opportunities, F findings and H reminder transitions. Filtering and indexing take O(N + E + H) before sorting. Measurement sorting, medians and chronological matching use O(N log N + D) with bounded daily slots, plus schedule revision sorting. Selecting findings costs O(F log F). The existing forest adds fitting and scoring costs and can run twice because the forward-chaining engine validates its own evidence. JSON encoding, chart points and PDF output grow with the evidence. An in-memory snapshot avoids repeated database writes. Loading a long history, drawing many points and laying out a large PDF can still take time.

A separate in-memory benchmark ran four professional builds per size. The median of the final three builds was 8.64 ms for seven readings and 185.52 ms for 1,001 readings. The first seven-reading run took 3,040.64 ms including imports. A single PDF render took 40.47 ms for four pages and 1,210.93 ms for 32 pages respectively. These timings exclude account collection, browser rendering and disk writes.

## Actual verification

The original suite passed 389 tests in 204.74 seconds. The updated suite passed all 436 tests in 53.85 seconds with zero failures. Timings reflect different workloads and do not establish a speed improvement. Dependency verification found no broken requirements. All 30 synthetic reporting cases passed.

[Full synthetic experiment ledger](phase11/scenarios.json) · [Timing samples](phase11/timing.json)

| Scenario | Expected | Observed | Verdict |
|---|---|---|---|
| Empty | 0 | 0 | Pass |
| Single | 107 | 107 | Pass |
| Multiple | 106 | 106 | Pass |
| Increasing | INCREASING | INCREASING | Pass |
| Decreasing | DECREASING | DECREASING | Pass |
| Stable | APPROXIMATELY_STABLE | APPROXIMATELY_STABLE | Pass |
| Weak | WEAK_LINEAR_FIT | WEAK_LINEAR_FIT | Pass |
| Variability | 30 | 30.0 | Pass |
| Morning and evening | 10 | 10 | Pass |
| Repeated deviations | 3 | 3 | Pass |
| Missing targets | 7 | 7 | Pass |
| Partial targets | 7 | 7 | Pass |
| Changed targets | 3 | 3 | Pass |
| Inconsistent excluded | [2, 4] | [2, 4] | Pass |
| Insufficient baseline | None | None | Pass |
| Personal statistical flag | -1 | -1 | Pass |
| Compatible findings | True | True | Pass |
| No opportunities | None | None | Pass |
| Completed opportunities | 7 | 7 | Pass |
| Dismissal is separate | [1, 0] | [1, 0] | Pass |
| Date range | 3 | 3 | Pass |
| Future excluded | 1 | 1 | Pass |
| Cross-patient isolation | rejected | rejected | Pass |
| Identity consent | True | True | Pass |
| Identity excluded | [] | [] | Pass |
| Shared metrics | True | True | Pass |
| Medical rules disabled | True | True | Pass |
| PDF generation | True | True | Pass |
| Large history | 1001 | 1001 | Pass |
| Reproducible snapshot | True | True | Pass |

### Browser and PDF evidence

The following are actual Flet browser captures using an isolated account. Screen tests used 40 recent synthetic readings. The PDF examples use a separate reproducible 48-session fixture.

- [Period and consent](phase11/period.png), [doctor options](phase11/options.png), [empty state](phase11/empty.png)
- [Patient report](phase11/patient.png), [patterns](phase11/patterns.png), [export options](phase11/export.png)
- [Dark doctor preview](phase11/doctor.png), [320 px enlarged text](phase11/large.png), [scrolled details](phase11/details.png)

All eight example PDF pages were rasterized with PyMuPDF for visual inspection. Text blocks remained within the checked page margins. No clipping or overlap was observed. The [first table page](phase11/doctor4.png) and [continuation](phase11/doctor5.png) show repeated column headers. The illustrations verify the sample layouts only.

## Reproduction from the project root

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pressora.app
.\.venv\Scripts\python.exe -m pressora.synthetic_reports
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

## File inventory and limitations

The domain implementation replaces the placeholder in pressora/agent/health_reports.py. New modules are pressora/agent/report_text.py, pressora/services/reports.py, pressora/services/report_pdf.py, pressora/ui/reports.py and pressora/synthetic_reports.py. The integration modifies pressora/ui/application.py and pressora/ui/pattern_screen.py. Tests are in tests/test_reports.py and tests/test_companion.py. Other changes include requirements.txt, README.md, architecture, development and testing documentation, this study and docs/phase11 artifacts. ReportLab is the runtime addition. pypdf supports the automated tests. PyMuPDF was used separately for visual inspection.

These tests demonstrate software behavior. No diagnostic accuracy, clinical safety, patient comprehension or mobile-device certification follows from them. The current approved knowledge inventory contains no active medical rules. No synthetic approval is imported into reporting. No ECG or Phase 12 behavior is included.

## University defense questions

1. Why can two reports generated at different times legitimately have different identifiers?
2. How does an archived limit prevent a current target change from rewriting history?
3. Why are the comparison and adherence denominators different?
4. Why might a 7-day report lack a model result even with years of account history?
5. How does template selection preserve compatible findings and reveal limitations?
6. Which privacy risks remain when a report excludes a name?
