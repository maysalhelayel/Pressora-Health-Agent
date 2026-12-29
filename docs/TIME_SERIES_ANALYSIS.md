# Time series analysis

## Evidence and preprocessing

The repository selects the signed-in profile and applies the half-open range
[start, end) to measured_at. Date inputs must be timezone aware. The service
rejects future ends. Stored UTC time and measurement ID define a total order.
Ingestion time, evaluation time and schedule time never replace measured_at.
Blood pressure stays in mmHg, heart rate in bpm. No imputation, clipping,
interpolation, resampling or removal of unusual valid values occurs.
Current storage requires complete sessions. The numerical series builder also
skips an absent value independently when given a partial in-memory row.
Missing entire sessions remain gaps. Missing evaluations break deviation runs.

Before constructing measurement series, exclude sessions whose systolic
value is less than or equal to diastolic, including their pulse values.
Retain them in flagged history. They interrupt consecutive comparison runs.
The adherence match uses timestamps independently. See PATIENT_MEMORY.md.

Repeated timestamps contribute separately. Equal weight per observation can
overrepresent dense sampling. The chart uses complete window number for its
horizontal axis. The regression uses elapsed time even across long gaps.

## Observation windows

For ordered values y and window w, SMA(i) = sum(y[i-w+1..i]) / w for i >= w-1
with zero-based indices. Label each point with the last reading's time. A
running total adds the newest observation and subtracts the outgoing one.
There are max(0,n-w+1) points. Seven daily values 100,102,104,106,108,110,112
give 104,106,108 for w=5. Five measurements may span minutes or months.
A single complete window is displayed numerically without a connecting line.

## Date groups

Convert UTC with ZoneInfo. The application assumes Asia/Amman because profiles
do not store a time zone. Override Settings.zone for another IANA location.
The default local start hours are morning 06, afternoon 12, evening 18 and
night 22. Night wraps through midnight. Days follow the local calendar.
Custom groups must have unique names and strictly ascending integer hours.

Group counts and descriptive summaries are displayed even for sparse groups.
A difference compares pooled means after both groups span three distinct dates.
For recurrence, first average all readings per group per local date. Intersect
dates. Require at least three shared dates and the same strict direction on
every paired date. A tie suppresses recurrence. Pooling can weight dates
differently from paired comparisons. Neither comparison identifies a cause.

## Schedule opportunities

Read effective UTC revisions of enabled local times, including the most recent
revision before the requested start. The known interval ends at the next
revision or cutoff. Draft schedules have no active slots. Earlier undocumented
periods are explicitly excluded. Local times skipped by daylight saving are
omitted. Repeated clock times use the first occurrence. A single configured
zone is assumed for the whole period, so travel cannot be reconstructed.

```text
for each revision intersected with the analysis period
    enumerate unique daily slots whose due times fall inside it
    keep only slots with due + tolerance strictly before cutoff
for each retained slot in time order
    discard readings earlier than max(period start, revision start, due - tolerance)
    consume earliest unused reading through due + tolerance if available
    otherwise record a missed opportunity
```

A slot belongs to the revision at its due time. Its grace period may cross a
later edit. No reading precedes its applicable revision or falls outside the
query. The cutoff is the earlier of end and generation. Future and open slots
are excluded, including readings in still-open windows that have no closed
match. Tolerance is inclusive. With ordered closing times, assigning the
earliest eligible observation leaves later observations for later slots.
The method maximizes count under these ordered windows, without optimizing
distance to the scheduled time.

## Cost

For n sessions sorting takes O(n log n). Running sums, evaluation scanning
and one-feature regression are O(n) after ordering. Median sorting costs up to
O(n log n). For g groups the current pairwise daily comparison costs O(gn)
plus group selection O(gn). For r revisions and s generated candidate slots
enumeration costs O(s + r log r) with bounded daily slots. Matching scans
sorted readings and slots once. Output and temporary arrays use O(n + s + r +
g²) space. Full history snapshots can accumulate quadratic storage when saved
after every new reading.
