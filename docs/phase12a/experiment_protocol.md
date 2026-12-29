# Frozen evaluation protocol v1

Use independent SeedSequence entropy [partition root, profile index, stream] with streams 0 for profile, 1 for history and 2 for queries. Validation root 12001 (6 profiles), final root 94007 (12). No final queries in selection. All measurements are synthetic. Use history prefixes of 30, 50, 100, 200, 500 and 1000. Query events follow history and never update it. Reuse draws across sizes for matched comparisons. Numerical ties can recur. Event identities are partition, profile, stream and index.

Screen ten one-factor configurations on six validation profiles at n=200 seed 42. Keep the raw production structure for calibration to isolate threshold effects and minimize cost. Screened structural variants are exploratory only. Compare automatic and five percentile offsets and 21 fixed thresholds from .50 to .70 on all validation sizes and seeds 42 and 73. Reuse scores for equivalent offsets. Minimize FPR + FNR + 2 max(0,FPR−.10) + .5 SD(profile FPR), resolving ties in enumeration order. These weights penalize excessive alerts while retaining sensitivity. Record fit costs. No post-test tuning.

Freeze the selected configuration with a protocol digest. Score both policies together on the same final inputs. Primary analysis uses seed 42. Additional seeds 73 and 101 assess variability separately. Cluster bootstrap entire patient profiles 500 times for percentile intervals. Estimate prevalence effects by class reweighting. No clinical inference.

Engineering goals are accuracy ≥85%, precision ≥80%, recall ≥90%, F1 ≥85%, FPR ≤10%. Require all five and no profile recall below 70% for consideration of adoption. No automatic production update. A failure retains production version 6.0. Historical scores and rules remain untouched.
