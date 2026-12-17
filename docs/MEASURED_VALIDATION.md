# M4–M6 · Measured-data validation

## Evidence from live-nUi5w84W

The VM operator reported successful M1–M3 execution. The agent independently reconstructed all 1,200 ICMP outcomes from sequence numbers, checked the ping summaries, and ran the inference model on each phase. The original report records successful teardown and an unchanged namespace inventory.

| Measured phase | Lost / sent | Loss | 95% Wilson interval |
|---|---:|---:|---:|
| Baseline | 0 / 400 | 0% | 0–0.95% |
| Impaired | 94 / 400 | 23.5% | 19.61–27.90% |
| Recovered | 0 / 400 | 0% | 0–0.95% |

The configured 20% lies inside the impaired interval. These descriptive intervals assume independent packet outcomes. ICMP measures the round trip. The two physical segments have identical exposure. Both receive 94 votes and 0.5 posterior mass each under a uniform single-fault prior. All three estimators abstain on exact localization. The controls also abstain because there were no losses. A healthy-state hypothesis is absent, so the posterior cannot measure whether a fault exists. See [computed ICMP results](results/live-nUi5w84W-icmp.json).

The historical UDP trace and three new controlled trials have been audited. See the [measured pilot findings](PILOT_AUDIT.md) for the independent reconstruction, limitations and proposed study design. The larger study remains on hold.

## Read-only verification

Run these commands from the project root. The audit requires the original run directories.

```bash
bash scripts/check.sh
.venv/bin/python scripts/audit_pilot.py
PYTHONPATH=src .venv/bin/python -m pathlens.measured_verify runs/controlled-nWR69gsh/study
```

## Collection scripts

The historical importer is scripts/import-measured.sh. The controlled pilot script is scripts/controlled.sh. Its default mode only prints the protocol. The explicit live mode creates real isolated topologies. A pilot trial uses 6 control windows and 24 diagnostic batches.

During collection both scripts print a fresh run directory. The importer uses an existing endpoint-copy if present, otherwise it copies unreadable diamond data using sudo tar. Original measurements are left intact. Controlled runs retain root-private raw data plus a user-readable study copy inside a private run directory. The controller stops on the first failure. Keep incomplete runs and report why they failed. Do not silently replace them. If interrupted, inspect owned.json and sudo ip netns list before any manual recovery. Never delete namespaces by wildcard.

## Historical analysis

measured_import.py reconstructs each UDP phase from sender and receiver records. It checks the planned sender schedule, phase tag, endpoint join, duplicates, late and unmatched events. Only baseline and pre-diagnostic block windows assign source ports to upper or lower paths. Post-run controls check stability after prediction. A drift failure prevents scoring.

The recorded policy processes packets in their original order. Alternative policies take the next unused recorded outcome for a requested branch. This offline comparison assumes exchangeable outcomes within each branch, ignores temporal changes and can exhaust a branch. Consumption stops immediately on exhaustion. Compare only shared budget checkpoints. These are dependent replays of one trace, so group_hits.json records individual outcomes without treating them as repeated trials. frozen.json contains branch loss intervals, per-budget rankings and planner timings. A single run cannot establish repeated accuracy, calibration or a causal adaptive advantage.

## Prospective protocol

1. Each trial creates a fresh six-namespace diamond. All veth, routes, forwarding settings and qdiscs are scoped to project namespaces. The controller applies 100% branch blocks separately around a clean window to label 32 UDP ports, with four repeats each. It requires two diverse, consistent branch populations.
2. The controller draws one of three distinguishable classes uniformly, using an intervention RNG independent of the planner. It configures 25% loss on A→L, U→R or D→R. These are representative edges of the shared, upper and lower groups. The candidate model still includes all six links. This experiment evaluates one affected group at a time.
3. Each policy starts from a fresh model. Order is randomized within trial. Uniform alternates groups, random samples uniformly and adaptive maximizes expected binary information gain using the current posterior. The selected group maps to a calibrated port in round-robin order. Eight packets are committed together. Only previously completed batches can influence the next choice. A separate log tag protects each batch against delayed packets from previous batches.
4. The controller archives both endpoint streams and snapshots after 8, 16, 32 and 64 diagnostic probes per policy. One trial uses 192 diagnostic and 768 calibration/control packets. Calibration overhead is substantial and excluded from the diagnostic budget. The trial repeats controls after clearing the fault and requires identical branch assignments. No acceptance rule filters on diagnostic accuracy or the observed impairment rate.
5. After freezing predictions and cleaning up, the controller writes the target ledger. measured_verify.py reconstructs every branch decision and ranking from raw records before measured_score.py opens the scoring ledger. To repeat verification, run the following with the printed study path.

```bash
PYTHONPATH=src .venv/bin/python -m pathlens.measured_verify runs/controlled-XXXXXXXX/study
```

## Interpretation

| Output | Meaning |
|---|---|
| correct | Top-one group hit rate, counting abstentions as misses |
| exact, exact_abstain | Physical-link hit and abstention rates. Identical exposures imply exact ties even with perfect branch evidence |
| group_brier | Sum of squared errors on the three group probabilities. Includes abstentions. Lower is better |
| calibration_decisions_only | Confidence versus observed correctness by 0.2-wide bins among decisions. Interpret with coverage and bin counts |
| mean_top_tie_size | Mean number of links sharing the top score |
| mean_ms | Mean cumulative planning and update time and single snapshot ranking time, excluding network I/O, port mapping and setup |
| paired_bayes | Adaptive minus comparator group accuracy, using paired trial differences with conservative pointwise 95% Hoeffding bounds |

Rates use 95% Wilson intervals across fresh trials. The unit is a topology build, not a packet, batch, policy, prefix or replay. Trials on a shared VM can still be correlated. No correction is made for searching across budgets. Model likelihoods assume known stable paths, independent Bernoulli loss, 0.5% background and 25% conditional impairment. A common path loss contributes votes to every shared edge. Raw voting can therefore tie a degraded branch with the shared group. The grouping sums Bayesian masses, averages identical baseline scores and leaves exact link rankings intact.

## Future experiment boundary

The controller owns intervention choice. The planner and estimator receive only declared paths, local RNG state and previous endpoint observations. The feature extractor exports counts by observed traffic class and branch plus mean observed delay. features.jsonl keeps split_group, policy and budget outside the feature map. For future supervised learning use only the feature map as predictors, join targets offline after collection and split by whole study and trial before preprocessing. Keep all policies, prefixes and replays from one trial together. Never train on a seed, tag, path name of an output directory, target, ledger or diagnostic setting. Future class-comparison experiments can reuse the endpoint join and class counts. Existing live probes have one class and do not establish class discrimination or malicious intent. These are module boundaries within trusted research code, without OS-level isolation. No classifier or frontend is included.
