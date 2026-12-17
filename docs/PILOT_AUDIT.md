# M4–M6 measured pilot audit

**Decision — hold the larger study.** The published scores reproduce. The pilot verified data collection and exposed a weak comparison design. It cannot rank the three schedules reliably. None of the original estimators, priors, schedule choices, thresholds or pilot outputs have been changed.

## Scope and evidence

The audit read runs/controlled-nWR69gsh/study (including the sender and receiver copies for all three trials), runs/replay-9PgWOcS7/result and runs/live-nUi5w84W/endpoint-copy. The corresponding root-private originals could not be compared against the copies from this session. The pre-audit SHA-256 inventory covers 228 accessible files. This establishes preservation since the audit started, not provenance before it.

[Independent audit code](../scripts/audit_pilot.py) uses only the standard library. It joins by packet ID and tag, validates source, port, size and monotonic time, derives path labels from complete blocks, checks the ECMP routes, reconstructs decisions from direct likelihood products, and computes information gain using the joint outcome distribution. It checks every stored budget, group hits, Wilson intervals and Brier scores. The project verifier separately reconstructs schedules, features, predictions and the full report. Neither command below starts a network lab or writes to the run directories.

```bash
.venv/bin/python scripts/audit_pilot.py
PYTHONPATH=src .venv/bin/python -m pathlens.measured_verify runs/controlled-nWR69gsh/study
sha256sum -c --quiet docs/results/pilot-original.sha256
```

[Batch-level evidence](results/pilot-audit.json) includes the joint information of every upper/lower split at the observed posterior. Timing metrics come from the original files. Replay cannot recover the original CPU scheduling conditions.

## Trial reconstruction

Each trial sent 768 control and 192 diagnostic packets. There were 2,880 sends and 2,077 receives across 90 windows. The 803 absent packets comprise 768 expected complete-block losses and 35 diagnostic losses. No duplicates, unmatched records, negative delays or events above one second were found. The largest observed delay was 12.21 ms. Unobserved late arrivals beyond the receiver window and kernel/socket drops are still possible.

| Trial | Recorded target | Execution order | Upper/lower ports | Received / 960 | Loss on targeted branch | Other branch |
|---|---|---|---:|---:|---:|---:|
| 0000 | U→R | random, uniform, adaptive | 14 / 18 | 686 | 18/64 (28.1%) | 0/128 |
| 0001 | D→R | uniform, random, adaptive | 18 / 14 | 696 | 8/63 (12.7%) | 0/129 |
| 0002 | D→R | adaptive, uniform, random | 16 / 16 | 695 | 9/78 (11.5%) | 0/114 |

The independent intervention stream at seed 918271 yielded upper, lower, lower. No shared intervention occurred. Three independent uniform draws cover all three groups only 6/27 of the time. The missing group is consistent with the protocol and prevents any estimate of shared-fault sensitivity.

### Calibration and injection

All six clean windows were lossless. Each of the 96 trial-specific port assignments had four repeats per block, lost all four on exactly one branch and retained the same label after diagnosis. L had two equal-weight next hops. Both branch routers routed toward R. The controller targeted the appropriate namespace and tor egress for both recorded physical edges. Cleanup flags were true. A port's exact path between control windows was not observed.

Loss was confined to the expected branch, but the **25% setting was not independently recorded by the kernel in this pilot**. The controller checked command success without saving tc readbacks. Lower loss was unusually low. Excluding adaptive allocations, the two lower trials lost 7/62 and 8/65 under uniform plus random scheduling. Under independent 25% Bernoulli loss at these fixed allocations, the pooled probability of at most 15/127 is about 0.000178. This is an exploratory, post-hoc diagnostic. The branch and comparison were selected after inspection, and there are only two lower trials. It does not establish a kernel fault. Retain both trials. Before scaling, verify queue readbacks and compare independent fixed-exposure checks on all three egresses. Queue counters may include ARP and other non-probe traffic.

### Separate historical replay

The older trace had 32 ports (18 upper, 14 lower), 2,240 sends and 1,552 receives across seven windows. The impaired phase lost 48/180 upper packets (26.67%, Wilson 95% interval 20.74–33.57%) and 0/140 lower (0–2.67%). Pre/post assignments matched. The recorded, uniform, random and adaptive replays consumed 320, 281, 319 and 142 observations respectively. The Bayesian group choice was upper at every saved checkpoint. All historical group-hit entries matched. FIFO exhaustion limits common comparisons to the saved budgets through 128. These are dependent transformations of one trace, not additional online trials. The ICMP replay also matches the archived [ICMP results](results/live-nUi5w84W-icmp.json).

## Scoring and fairness

| Probe budget | Uniform Bayesian hits | Random Bayesian hits | Adaptive Bayesian hits |
|---:|---:|---:|---:|
| 8 | 2/3 | 0/3 | 1/3 |
| 16 | 3/3 | 3/3 | 2/3 |
| 32 | 3/3 | 3/3 | 2/3 |
| 64 | 3/3 | 3/3 | 2/3 |

Every Bayesian miss was an abstention. At 64, per-policy Wilson 95% intervals are 43.9–100% for either 3/3 result and 20.8–93.9% for 2/3. With one discordant pair, the two-sided exact McNemar p-value for adaptive versus uniform is 1. An accuracy of 0/3 has a 0–56.1% Wilson interval. Prefixes are not independent trials.

**Both baselines abstained at all 36 policy/trial/budget checkpoints per method.** For loss counts U and D, raw votes in (shared, upper, lower) order are (U+D, U, D). With positive losses on one path the shared group and that path tie. When both paths lose packets, shared wins. With no loss, the gate abstains. The naive method awards a point to each group traversed by each worst-rate path. A single worst branch always ties shared. Equal positive rates across paths give shared two points. Neither baseline can uniquely select an individual branch on this graph. Averaging two identical member scores per group leaves this intact. A different tie-breaker could change reported accuracy arbitrarily.

All estimators saw identical records within a policy, and the scorer applied the declared abstention convention. This is a valid check of those heuristics but a weak comparison of localization capability. Bayesian inference uses successes, a specified loss law and an informative assumption of exactly one fault. Adaptive scheduling also optimizes that model's objective. Retain these heuristics as negative controls. For a stronger prespecified comparison, add a path-rate least-squares fit against the three distinct expected loss vectors, with explicit handling of unobserved paths and ties. Also compare a simple fixed-rate threshold rule trained only on separate calibration data. Give each estimator identical diagnostic records and disclose parameter knowledge. Do not tune or rescore this pilot around those alternatives.

**Exact-link abstention is justified under the six-link candidate space.** The upper and lower paths yield identical exposure columns within {entry, exit}, {lu, ur} and {ld, dr}. The injection controller only actuates one representative per pair. Restricting the estimator to those three known locations would import privileged knowledge. A path-group decision therefore cannot validate exact physical localization. Additional independent observation paths are needed.

## Adaptive decisions and calibration

| Trial | Upper counts in successive eight-packet batches | Upper loss | Lower loss | Bayesian decision at 64 |
|---|---|---:|---:|---|
| 0000 | 2, 0, 0, 0, 0, 0, 0, 0 | 0/2 | 0/62 | Abstained |
| 0001 | 7, 8, 8, 8, 8, 8, 8, 8 | 0/63 | 1/1 | Lower |
| 0002 | 3, 0, 8, 8, 8, 8, 8, 8 | 0/51 | 1/13 | Lower |

Trial 0000 saw two successful upper probes. At the configured loss rate this has probability 0.75² = 56.25%. After the first eight successes the next-probe gains were 0.04834 nats upper and 0.08645 lower. Successes on lower excluded both lower and shared under the one-fault model. The final upper probability was 0.9999999324, yet the zero-loss gate withheld a decision. This is model confidence conditional on a fault existing. It is not evidence of an observed upper loss. A healthy hypothesis would allow another explanation.

Each batch repeats a one-step gain computation with no feedback inside the batch. Every observed adaptive choice maximized that one-step objective within numerical tolerance. Enumerating the nine possible allocations using the two binomial loss counts showed that 19/24 batches also maximized joint information at their actual starting posterior. The three first batches should split 4/4 for joint information. The second batches of 0000 and 0002 would favor 1/7 and 2/6 respectively. This calculation does not reveal the outcomes of unchosen probes. Later concentration follows the model even under joint optimization. A coverage constraint or a utility rewarding observed detection would be a separate experimental policy.

At 64, group Brier scores were 2.81e−8 uniform, 2.30e−8 random and 3.93e−13 adaptive. Brier evaluates the full posterior, including the abstention. Decision calibration omits abstentions and has only two adaptive decisions. The small scores cannot establish calibration. Mean cumulative planner times were 0.044, 0.116 and 1.265 ms respectively. The shared timing columns in the report measure the entire session's update/ranking work and cannot be interpreted as separate runtimes for each estimator.

## Integrity and fixes

No direct target leakage into the estimator or planner was found. The pre-block labels are intervention-assisted calibration. They identify paths, not the subsequent fault. Post-controls only check stability. Independent replay rebuilt predictions before reading the trial ledgers. The estimator receives branch, kind and loss, and feature aggregation also uses delay. The generator uses separate policy and intervention streams. The threat model assumes trusted controllers. The scoring seed and ledger on disk make targets recoverable to anyone with directory access. Exclude them, trial identifiers and run metadata from future ML predictors. Keep all windows and replay variants from a trial together.

No published scoring error was found. The former verifier could accept a substituted source port within the same branch, skipped intervention-seed validation and overwrote existing outputs. Replay now verifies round-robin ports, phase order, timestamps, checkpoints, seeds and recorded interventions. Default verification compares existing artifacts read-only. Creation requires --write-new and refuses replacement. Future schema 2 trials require queue configuration checks before, during and after injection, with tc statistics saved separately for evaluation after predictions freeze. These queue checks were tested with fixtures only. No new live trial was launched. The original no-loss rule, rankings and one-step planner remain unchanged.

## Proposed confirmatory design — not launched

1. First qualify the new queue readback on the VM, including shared egress. Use separate fixed-exposure engineering runs with identical packet counts per path, stable calibration and endpoint/control accounting. Investigate the lower discrepancy before freezing settings. Prespecify technical invalidation conditions and retain all failed attempts. Never discard a trial for poor accuracy or unusual diagnostic loss alone.
2. Freeze code, measurement budget, schedule, endpoints and analysis before new observations. Use new seeds. Randomize complete blocks crossing three fault groups with all six policy orders. Each block has 18 fresh topology builds. The current independent-draw controller **does not implement this blocking**. Do not substitute a longer run of the pilot script. Spread blocks over VM sessions, record session IDs, and assess temporal dependence.
3. Primary endpoint is adaptive minus uniform Bayesian group hit probability at 64 probes, abstentions counted as misses, two-sided alpha 0.05. Pair within topology. Report group-specific rates and equally weighted differences with stratified paired intervals. Use an exact paired test under discordant-pair exchangeability, and a blocked permutation or session-cluster sensitivity analysis if independence is doubtful. Control secondary claims across policies, estimators and budgets with Holm adjustment. Report coverage, accuracy conditional on a decision, Brier, calibration counts, branch exposure, processing time and control cost.
4. An illustrative independent-pairs plan uses 216 trials (12 blocks, 72 per group). For a 10-point difference and 25% discordance, discordant counts follow Binomial(216, .25) and conditional wins follow Binomial(discordant, .70). Summing exact two-sided McNemar rejection probabilities gives approximately 82% power. These are planning assumptions, not pilot estimates. Recalculate for plausible discordance, clustering, exclusions and the chosen primary effect before approval. Three pilot trials cannot determine power or support policy superiority.
5. Treat a healthy-state estimator, joint-batch information planner, exploration floor and stronger baselines as separately versioned future comparisons. Include independent clean trials for false alarms and model calibration. Do not fold these controls into the three-group primary accuracy metric.
