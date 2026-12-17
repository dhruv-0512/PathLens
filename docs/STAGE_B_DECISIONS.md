# Stage B proposed analysis decisions

**Proposal for independent review. This document does not authorize collection.**
The statistical freeze fields remain unset in `scripts/confirmatory_session.py`.

## Primary estimand and decision

Use the prespecified endpoint `v2_coverage_minus_uniform_equal_fault_64`.
For each faulted build, pair the V2 group-hit outcome under `coverage_v1` with
the outcome under `uniform`; wrong group, abstention, tie, missing coverage or
healthy classification on a fault is a miss. Compute the mean paired
difference within each assigned fault group, then average the three group
means with equal weight. The target is the 360 planned fault assignments,
not whichever groups happen to remain after exclusions.

Treat each of the 12 independently scheduled sessions as one cluster. For
session `s`, calculate its equal-fault average paired difference `d_s`. Use a
two-sided exact sign-flip test of the 12 session effects at alpha 0.05, and a
95% percentile bootstrap interval that resamples whole sessions with
replacement (50,000 draws; fixed seed 783401). Declare evidence for a positive
effect only when the estimate is positive, the sign-flip p-value is at most
0.05, and the interval's lower bound is above zero. If test and interval
disagree, report the result as inconclusive. Publish all session effects and
leave-one-session-out estimates with the decision.

The sign-flip test assumes independent sessions and joint sign symmetry of
session effects under the null. The bootstrap with 12 clusters has limited tail
resolution and is a sensitivity check, not a guarantee of nominal coverage.
Before any freeze, an independent statistician should assess these assumptions
and simulate type-I error and power under plausible session correlation and
heterogeneous fault effects. Do not use build-level McNemar as the primary
test because it treats builds from the same session as independent.

## Missing sessions and exclusions

Proposed conservative freeze values:

```text
exclusions=require_all
population=complete_sessions
minimum_sessions=12
missing_strata=inconclusive
method=session_sign_flip
disagreement=inconclusive
secondary=descriptive
```

Require all 480 scheduled builds and all 12 sessions for the primary
confirmatory decision. Adjudicate technical failures from integrity evidence
while blinded to policy outcomes. Exclude a whole build only under those
prespecified checks; never drop an individual policy result, abstention or
unfavorable outcome. Preserve every assigned attempt and its reason. Any
proposed replacement needs independent approval, a fresh identifier and a
revised freeze before collection; it does not erase the failed assignment.

If any primary pair or session is missing, retain verified available-pair
estimates as descriptive and mark the confirmatory decision inconclusive.
Also report worst-case bounds over the 360 assigned fault builds: for each
missing paired difference use [-1, +1], calculate bounds within each fault
group using its planned denominator of 120, and average the three group bounds
equally. Show counts by fault group and session. Do not impute missing outcomes
or claim that complete-session filtering fixes outcome-dependent missingness.

This all-480 rule is intentionally strict. It is not a claim that 12 sessions
provide adequate power. If the VM cannot reliably complete the design, revise
the sample-size and attrition plan before the study is frozen.

## Secondary outcomes and multiplicity

Keep the six proposed secondary contrasts descriptive for this study. The
current pooled tests and Holm adjustment do not account for session clustering,
so they should not support confirmatory claims. A future confirmatory secondary
family needs a separately reviewed cluster-aware test plan and a new freeze.
Report calibration, detection, fault-group effects, ambiguity, timing and
method comparisons with their denominators and session-level variation.

## Human approval still required

An independent reviewer must approve or replace these proposals before the
statistical freeze is created. The review must explicitly decide:

- Whether equal-fault weighting is the target estimand and whether the planned
  12-session design can support its intended precision.
- Whether session independence and sign symmetry are plausible, and what
  simulation results are required for operating characteristics.
- Whether the all-480 completion rule is feasible, and how blinded technical
  adjudication and any replacement proposal will be governed.
- Whether secondary analyses remain descriptive or receive a separate
  cluster-aware multiplicity plan.

Independent custody of fresh seeds, the analysis freeze and the attempt
registry, infrastructure qualification, and separate collection and
publication authorization remain additional gates documented in
`STAGE_B_RECOVERY.md`.
