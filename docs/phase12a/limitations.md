# Decision boundaries and open limitations

- Production 6.0 retains an excessive flag rate in synthetic experiments. The experimental cutoff lost too much recall. Neither policy met all objectives.
- Twelve held-out profiles cover six generator designs twice. History stress, distribution and correlation are partially confounded. Intervals resample whole profiles and cannot establish external validity.
- Each history is fixed during probing. Repeated events can be correlated. Real collection gaps, device errors and rolling feedback are unmodeled.
- The original 40 cases share one history. Their labels and those in the new experiment are generation recipes. Their metrics cannot establish health outcomes.
- Reweighting assumes class-conditional score distributions remain stable. Positive predictive value at low synthetic prevalence is poor.
- Only a bounded one-factor screen was run. No exhaustive optimum is claimed. Static score cutoffs cannot separate heavily overlapping distributions.
- Environment, library versions and floating-point behavior influence replay. Seven timed samples per condition give a noisy p95. Peak process working set is cumulative.
- Clinical review remains outstanding. Existing consent and repetition guards constrain interactions. No prospective study assessed alert fatigue.
- A follow-up study should independently vary stress and shape, use more independent profiles, and evaluate calibration against fresh chronological cohorts. Further tuning would retire these held-out cases into development data.
