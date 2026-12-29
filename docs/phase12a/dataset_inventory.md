# Synthetic event inventory

The [frozen protocol](experiment_protocol.md) defines roots, IDs, seeds and grouping. A profile has one ordered training stream and one later probe stream. No real records are accessed. Earlier observations occupy indices 0 through n−1. Probes start at time n. Their three numeric coordinates are the only model inputs. Phase follows a 14-step sine with amplitude 0.45 on the third standardized coordinate. The same innovations reappear at different history sizes within a profile. This paired design does not create independent patients.

| Partition | Profiles | History | Evaluation |
|---|---:|---|---|
| Historical reproduction | 1 | 64 discrete uniform, seed 605 | 40, seed 1212 |
| Structural screen | 6 validation | 200 each | Same 168 probes per profile per configuration |
| Calibration | Same 6 | Nested 30, 50, 100, 200, 500, 1000 | 6,048 cases per model seed |
| Held out | 12 new profiles | Same sizes, independent draws | 12,096 cases per model seed |

Each profile draws integer centers from [122,150), [58,78), [62,91) in feature order. Base scale (4,3,4) is multiplied by 1 or 1.65. These numbers specify software generators only. Draws use standard normal, uniform ±1.732 or unit exponential minus one. Coordinate two mixes coordinate one with independent noise at nominal correlation 0.15, 0.55 or 0.85. Rounding and interventions change the empirical correlations. Some histories repeat the first vector every fifth row starting at index one. Others add five scale units to coordinate one every fortieth observation. No outlier trimming. A positivity and pressure-order assertion guards generated rows.

| Probe indices | Label | Mechanism before rounding |
|---|---|---|
| 0–63 | Unshifted | Base draws |
| 64–83 | Unshifted edge | Set one rotating coordinate to ±1.6 |
| 84–119 | Shifted | Add ±2 or ±5 to one coordinate, 12 probes per metric |
| 120–131 | Shifted | Add same signed amount to all three |
| 132–143 | Shifted | Set first and third to opposing 0.7 times signed amount |
| 144–155 | Shifted | Set first and second to opposing 0.65 times signed amount |
| 156–167 | Shifted | Increasing first-coordinate drift from 1/3 to 4 |

Signs alternate and magnitudes cycle 2,2,5,5. The sign and magnitude summaries exclude drift. Labels describe interventions. A shifted event may land near the center and an ordinary event may lie outside the observed range. Edge probes deliberately count as ordinary by design. Drift probes test pointwise response against fixed history. They do not establish collective detection.

[Held-out rows](heldout_evaluation.json) include centers, stream identifiers, sample counts, labels, raw scores and paired predictions. Use dataset(part, patient, n) to regenerate inputs by index. Seeds differ by partition and stream. Equal rounded triples are allowed across distinct events. Shape and history stress are coupled by the six-profile design, preventing separate causal attribution.
