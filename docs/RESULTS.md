# Simulation study · v0.3.0

All numbers here come from synthetic records. No Linux network measurements entered these scores. The frozen command sequence is in [benchmark.sh](../scripts/benchmark.sh). The run produced 1,305 trial directories and 668,160 generated observations. Each trial used 512 draws. Smaller budgets are prefixes. Replay recovered every stored ranking and final class comparison without opening the fault ledger. Trials within a seed share randomness across strategies or scenarios.

## M4–M6 · Can the measurements distinguish individual edges?

[Diamond development](results/dev.json) used seeds 1–5. At 512 observations every method abstained on every schedule. Each serial pair has identical exposure. More packets on those same routes cannot identify which of the two links failed. A Bayesian posterior split evenly between two candidates still has a multiclass Brier score of 0.5 when one of them is the true link.

[Held-out validation](results/validation.json) used seeds 10000–10099 and simulated additional trusted attachment points. Each trial has one fault drawn uniformly, conditional loss 25%, baseline 0.5% and route uncertainty 10%. These match the estimator. Accuracy includes abstentions as misses.

| Probes | Cyclic Bayesian | Random Bayesian | Adaptive Bayesian |
|---:|---:|---:|---:|
| 32 | 62% | 74% | 93% |
| 64 | 82% | 93% | 100% |
| 128 | 98% | 100% | 100% |
| 256 | 100% | 100% | 100% |
| 512 | 100% | 100% | 100% |

![Single-fault validation](results/validation.svg)

At 32 probes adaptive planning improved observed accuracy by 31 percentage points over cyclic scheduling and 19 points over random. The conservative paired 95% Hoeffding intervals were [3.8, 58.2] and [−8.2, 46.2] points respectively. The random comparison remains inconclusive under this bound. Intervals are pointwise across budgets. Brier scores at 32 were 0.0724 adaptive, 0.2883 random and 0.2868 cyclic. Do not infer universal calibration from an in-model simulation.

At 512 the cyclic naive, voting and Bayesian methods achieved 3%, 100% and 100%. Naive scoring abstained 96% of the time because all links on a single worst path can receive the same score. Adaptive voting reached 94%. Additional optimization has a cost. Mean cumulative planner time at 512 was 26.10 ms adaptive, 0.53 ms random and 0.28 ms cyclic on this VM, excluding inference updates. [Development profile](results/profile.txt) includes profiler overhead and uses the smaller diamond.

[Stress test](results/stress.json) used seeds 20000–20029, two faults, 3% conditional loss per fault and 40% path uncertainty. At 512 probes adaptive Bayesian top-one found either fault in 23/30 trials, cyclic in 22/30, random in 21/30. This does not demonstrate recovery of both faults. Categorical Brier and calibration are withheld because the single-edge model is misspecified.

## M7–M8 · Which differences are observable?

[Control study](results/controls.json) used seeds 30000–30099 with 512 samples per scenario. There were 0/100 discrepancy alarms each under clean and shared degradation. Each 95% Wilson upper bound was 3.70%. Benign QoS and selective degradation both raised alarms in 100/100 trials. They share the same generative law and matched draws. The alarm cannot establish intent.

| Probe recognition | Alarms out of 100 | 95% Wilson interval |
|---:|---:|---:|
| 0% | 0 | 0–3.7% |
| 25% | 3 | 1.0–8.5% |
| 50% | 16 | 10.1–24.4% |
| 75% | 67 | 57.3–75.4% |
| 100% | 100 | 96.3–100% |

![Recognition experiment](results/controls.svg)

The detector missed most runs at moderate recognition. These probabilities describe an abstract Bernoulli simulation with synthetic application samples. No traffic classifier or actual application was measured.

## Reproducibility incident

The first development replay detected that vote score dictionaries in earlier budget snapshots still pointed at mutable counts. That run was rejected before validation and retained locally under runs/rejected-vote-snapshot. The corrected predictor copies its scores. Regression tests check immutable snapshots and multi-budget replay. Only the corrected study is included here.
