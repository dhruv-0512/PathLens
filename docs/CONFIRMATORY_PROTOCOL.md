# Balanced confirmatory protocol · proposal 1

**Design only. No trial scheduled or launched.** Stage A [qualified fixed-exposure endpoint loss measurement](STAGE_A_RESULTS.md). A new controller, offline integration tests, frozen analysis and explicit live authorization are required before collection. The three-policy pilot script cannot implement this design. Do not use pilot or Stage A observations as confirmatory samples.

[Order templates and power calculations](results/stage-a/design.json) · [Offline design checker](../scripts/confirmatory_design.py)

## Primary question

Does minimum-coverage joint information planning change the probability that Bayesian V2 correctly localizes the affected group at 64 diagnostic packets, compared with uniform scheduling? The primary contrast is coverage_v1 minus uniform, two-sided alpha 0.05. Use a paired binary outcome for each fresh faulted topology. Correct group = 1. Wrong group, healthy decision on a fault, missing coverage, tie or abstention = 0. Average upper, lower and shared differences equally. Report exact-link ambiguity separately. Do not award link-level credit for a group hit.

## Balanced units

- Proposed 12 independently scheduled session blocks, each with four conditions crossed with ten policy orders, for 480 fresh builds. Each condition has 120 builds. The primary population is 360 faulted builds. The other 120 healthy controls estimate false alarms. Record VM state, kernel, tools, source digest, CPU contention and before/after namespace inventories by session. If possible use distinct VM restarts and multiple days. Identical hardware limits external validity.
- Conditions are healthy, upper U→R, lower D→R and shared A→L. Only faulted conditions receive 25% netem loss. Keep actual observed rates. This is a nominal-intervention comparison. Do not filter low-loss builds or recalibrate the estimator to 21.88%. A later 5/10/50% sensitivity study needs a separate plan.
- Five policies run sequentially in each build under the same condition. Cyclic shifts of the index row (0,1,4,2,3) and its reverse yield ten orders. Every policy occupies each position twice and every ordered pair occurs twice in adjacent positions within each condition and block. Use one private random permutation of the 40 condition/order cells per session. Do not condition the public planner seed on the intervention. Before collection, commit hashes of fresh independent order, endpoint and policy seed streams. Reserve the intervention key for evaluation. Use distinct port schedules for every build. Controller timing, kernel draws and ECMP assignment cannot be perfectly reproduced by Python seeds.
- Calibrate with 32 flows × four sends in each of six control windows as in Stage A. Freeze labels using only clean baseline and pre-blocks. Each policy starts fresh and takes eight batches of eight probes. Checkpoints are 8, 16, 32 and 64. A policy selects the entire next batch before seeing its outcomes. Cycle through calibrated ports within branch. Use matched payload and timing plans across policies. Evidence and posterior state never carry over across policies. Total planned sends are 768 controls plus 320 diagnostic per build, or 522,240 sends. Contemporaneous kernel loss realizations differ among policies.
- Archive start/end readbacks and counters separately for all three egresses, including healthy. Record schedule lag, queue residuals, tags, raw logs and recovery. Monitor sender lag independently of the outcomes. A lagged packet remains in analysis. Do not interpret receive timing as network latency. Use shorter-batch control instrumentation to confirm the receiver remains open through planned sends before live launch.

## Freeze algorithms by implementation

| Policy | Rule |
|---|---|
| uniform | Alternate branches, four packets per branch per batch |
| random | Independent uniform branch draws |
| adaptive | Original single-probe information gain repeated eight times with fixed posterior |
| joint_v1 | Maximize exact mutual information over nine splits of eight probes |
| coverage_v1 | Same joint criterion with at least one observation per branch per batch |

Use the existing planner model and batch tie rules in src/pathlens/batch_planning.py and measured.py. The planner uses the single-fault Model. Bayes V2 is an independent estimator on the resulting measurements. Substituting a four-state planner changes the intervention and requires a new protocol. All six estimators see identical ordered observations within a policy.

| Estimator | Role and frozen settings |
|---|---|
| bayes_v2 | Primary. Healthy mass 0.5, each fault 1/6. Healthy rate 0.005, affected rate 0.25. Detect fault only when total fault mass exceeds healthy mass outside tolerance. Require both paths observed, at least one loss and a unique conditional group winner for localization. |
| bayes | Original uniform single-fault posterior, grouped by exposure, with zero-loss abstention |
| path_rate_v1 | Branch threshold 0.1275. Both high means shared. Both low, threshold boundary, missing branch or no losses means abstain. |
| weighted_ls_v1 | Minimize send-count-weighted squared branch rate error against the three fixed templates. Missing coverage, no loss and ties abstain. |
| naive, vote | Original worst-path and positive-only voting controls. Preserve structural ties. |

Freeze exact tolerances and source digests before data collection. Do not treat baseline abstentions as true healthy detections. V2 has an explicit healthy class. Its 0.5 prior differs from the design's 0.25 healthy fraction. Report calibration for the study mixture, plus a separately labeled sensitivity analysis weighting healthy to 0.5 and each fault to 1/6.

## Scoring, uncertainty and reproducibility

1. Blind the predictors to labels, queue evidence, controller metadata, trial identifiers, post-controls and filenames. Preserve original logs and independent hashes. Verify each policy action from its preceding endpoint history, freeze predictions, and only then join the evaluation ledger. Check that removing ground truth leaves predictions unchanged. Test complete-block balance and reject duplicate/missing schedule cells before analysis.
2. Report paired wins, losses, ties, both-miss counts, group hit rates, own-decision coverage, conditional accuracy and the equally weighted primary difference. Use a two-sided exact McNemar test under independent, exchangeable discordant pairs. Report a paired 95% interval by resampling complete sessions with replacement and recomputing the equally weighted effect (50,000 bootstrap draws, fixed analysis seed 783401). Include session-level effects and a session sign-flip sensitivity test under symmetry. With only 12 sessions, emphasize uncertainty and refrain from strong superiority claims if cluster-sensitive analysis disagrees.
3. Secondary tests at 64 are V2 joint, greedy and random versus uniform, plus V2 versus V1, path-rate and weighted least squares under uniform scheduling. Apply Holm adjustment to those six two-sided comparisons as one family. Earlier budgets, group breakdowns, negative controls and timing curves are descriptive. Keep all prefixes together. For healthy and faulted builds report detection errors and undecided counts separately, Wilson intervals on rates and session sensitivity. For V2 report full four-state Brier, binary detection Brier and five equal-width reliability bins with counts, including abstentions. Report group probabilities conditional on a true fault separately. Estimate uncertainty by build/session, never treating three components from one posterior as independent samples.
4. Report CPU and wall times separately for planning, estimator updates, rankings, capture, readbacks and cleanup. Include per-policy branch counts, onset of first loss, schedule lag and control traffic overhead. Use per-estimator timers for method-level costs. Report missing or invalid measurements by assigned cell, preserving all attempted runs.
5. Stop on failed cleanup or a violated ownership boundary. Technical failures include missing raw logs, duplicate/mismatched IDs, inconsistent schedule, queue readback failure, unstable labels, failed clean controls or incomplete capture. Adjudicate using the prespecified integrity checks without seeing performance. Extra non-probe counters alone require review against byte bounds. Keep failed records immutable. Resolve technical failures and document any replacement under a fresh ID before seeing scores. Report complete-case results plus worst/best-case missing-pair bounds. No optional stopping for accuracy or significance.

## Power and launch gate

For 360 independent fault pairs and a ten-percentage-point difference, sum two-sided exact McNemar rejection probabilities over the binomial discordance count. Conditional win probability is 0.5 + 0.1/(2d), where d is the assumed discordance. Power is 99.0%, 96.5%, 88.4% or 83.8% for d of 0.20, 0.25, 0.35 or 0.40 respectively. These are planning scenarios. They do not account for session effects, technical exclusions or unequal discordance by group. Reassess cluster sensitivity and sample size before freezing. The prior three-trial pilot cannot supply trustworthy discordance estimates.

The order template is verified offline. No intervention draw, live namespace setup or benchmark is performed by the checker. Before launch, test the separate controller with synthetic fixtures, independent scoring and interruption recovery, then obtain authorization for the frozen design.

## Stage 5 statistical hold

The endpoint and tests above remain candidates. This section governs interpretation
of the offline report and supersedes any implied selection above. Collection and
publication remain on hold. The synthetic report always marks its decision
inconclusive. Its status describes data availability or explicit limitations.
Earlier prefixes and alternative likelihoods are descriptive even where the
legacy field name is primary. The six secondary comparisons form a separate
family. Their pooled McNemar and Holm values, like the primary pooled p and
individual Wilson intervals, ignore clustering. Missing members suppress the
entire Holm adjustment. No secondary result rescues an inconclusive primary.

Before collection, independently approve and bind every field below in both
STATISTICS in confirmatory_session.py (currently unset) and the external
stage-b-v2 freeze under statistics. Missing, extra, unsupported or inconsistent
values stop preflight before reservation. This gate does not authorize collection.
A measured decision implementation and independent review are still required.

| Field | Choices requiring explicit approval |
|---|---|
| endpoint | Only v2_coverage_minus_uniform_equal_fault_64 is implemented as a candidate. A pooled target or another budget needs a revised protocol and code. |
| exclusions | require_all demands all 480 verified builds and minimum 12. verified_whole_builds retains intact builds after blinded technical review. Never remove individual policies or abstentions. |
| population | complete_sessions uses all 30 fault pairs per retained session. available_pairs includes sessions with any verified fault pair and recomputes each fault denominator across those sessions. |
| minimum_sessions | Specify an integer from 2 through 12 for the chosen population. Two is a computational floor only. Justify adequacy independently. |
| missing_strata | inconclusive if a fault lacks replication across sessions. Imputation or dropping a group requires redesign. |
| method | session_sign_flip requires independent sessions and joint sign symmetry conditional on retained counts. session_percentile requires representative independent clusters and adequate tail support. Both use the proposed two-sided 5% diagnostic level. |
| disagreement | inconclusive for conflicting directions (including zero), conflicting test or interval signals, insufficient sessions or unavailable required uncertainty. No fallback to a favorable test. |
| secondary | descriptive or pooled_holm_sensitivity. Cluster-adjusted confirmatory secondary testing requires a new freeze. |

The available-pair sign flip multiplies all net wins in one session by the
same sign, using fixed inverse fault totals and exact integer comparisons.
The bootstrap recomputes those totals on every draw. Any undefined draw
suppresses that interval. Complete-session uncertainty is reported separately.
With one session only point estimates and diagnostics remain available.
The 360-pair bounds assign every missing difference minus one or plus one.
They address the planned balanced population. Complete sessions can select
a different population, and neither resampling nor exclusions resolve
outcome-dependent loss. Inspect fault counts, absent and partial session IDs,
leave-one-session-out effects and bounds alongside disagreement flags.

### Reproducible illustrative stress test

Call scripts.confirmatory_statistics.simulate with trials=1000, seed=783401,
discordance=.4, effect=.1, minimum_sessions=8 and alpha=.05, varying the three
arguments below. These are synthetic assumptions only. Each pair copies a
common session draw with probability sqrt(correlation), otherwise drawing
independently. Wins and losses have probabilities (discordance ± effect)/2.
Drop applies to nonwins and win_drop to wins. A single missing pair removes
the session in this simulation. Rejections count exact two-sided session flips
over all trials, with ineligible trials contributing zero.

| correlation | drop | win_drop | eligible | rejections |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 1000 | 763 |
| .05 | 0 | 0 | 1000 | 409 |
| .05 | .02 | .02 | 319 | 91 |
| .05 | .02 | .04 | 157 | 34 |

These Monte Carlo counts illustrate sensitivity to dependence and selection.
They do not establish study power or justify a session minimum.
