| ID | Priority | Prompt | Answer IDs | Scope |
|---|---:|---|---|---|
| invite | 0 | Would you like a short check-in? | yes, later, finish | reading |
| verify | 100 | Would you like to check the numbers you entered? | check, keep, later, skip, finish | reading |
| device | 100 | Do these numbers match your device display? | yes, no, unknown, private, skip, finish, later | reading |
| rest | 85 | Were you resting before taking this reading? | yes, no, unknown, private, skip, finish, later | reading |
| movement | 90 | Were you moving while taking this reading? | yes, no, unknown, private, skip, finish, later | reading |
| med_permission | 80 | May I ask about your usual medication routine? | yes, later, finish | day |
| med_today | 80 | Have you taken your usual scheduled medication today? | yes, no, unknown, private, na, skip, finish, later | day |
| med_time | 80 | Was it taken at your usual time? | yes, no, unknown, private, na, skip, finish, later | day |
| pattern | 70 | Was this reading taken at your usual time? | yes, no, unknown, private, skip, finish, later | reading |
| routine | 60 | Was it easy to follow your measurement schedule today? | yes, no, unknown, private, skip, finish, later | day |
| experience | 50 | Was it easy to take this reading? | yes, no, unknown, private, skip, finish, later | reading |
| steady | 70 | Was it difficult to keep the device steady? | yes, no, unknown, private, skip, finish, later | reading |
| difficulty | 70 | Was the device difficult to use? | yes, no, unknown, private, skip, finish, later | reading |

## Synthetic results

| Case | Actual question IDs after invitation | Result |
|---|---|---|
| Relevant question | experience | Pass (COMPLETED) |
| No eligible question | None | Pass (COMPLETED) |
| Rest confirmed | rest | Pass (COMPLETED) |
| Different branch after no | rest / movement | Pass (COMPLETED) |
| Documented medication | med_permission / med_today / med_time | Pass (COMPLETED) |
| No documented medication | pattern | Pass (COMPLETED) |
| Missing targets | experience / difficulty | Pass (COMPLETED) |
| Insufficient history | None | Pass (COMPLETED) |
| Statistical flag | rest / movement / steady | Pass (COMPLETED) |
| Multiple findings | rest | Pass (COMPLETED) |
| Check the device | verify / device | Pass (COMPLETED) |
| Keep the reading | verify | Pass (COMPLETED) |
| Decline invitation | None | Pass (SKIPPED) |
| Skip question | experience | Pass (SKIPPED) |
| Unknown answer | experience | Pass (COMPLETED) |
| Invalid answer identifier | experience | Pass (WAITING_FOR_ANSWER) |
| Duplicate submission | experience | Pass (WAITING_FOR_ANSWER) |
| Repetition prevention | pattern | Pass (COMPLETED) |
| Maximum length | rest | Pass (COMPLETED) |
| Expired previous answer | med_permission / med_today | Pass (COMPLETED) |
| Interrupted session | rest / movement | Pass (COMPLETED) |
| Cross-patient rejection | experience | Pass (WAITING_FOR_ANSWER) |
| Invalid transition | experience | Pass (WAITING_FOR_ANSWER) |
| Persistence rollback | experience | Pass (WAITING_FOR_ANSWER) |
| Priority tie | rest | Pass (COMPLETED) |
| Finish interaction | experience | Pass (CANCELLED) |
| Medication permission declined | med_permission | Pass (SKIPPED) |
| Schedule routine | routine / difficulty | Pass (COMPLETED) |
| Private response | experience | Pass (SKIPPED) |
