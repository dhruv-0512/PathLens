# ML generalization experiment · V1 results

**Evidence:** synthetic, offline, generated after freezing
[the V1 protocol](ML_ROBUSTNESS_PROTOCOL.md). No Stage B or live-network
collection ran. This evaluates observable loss profiles, not malicious intent.
The historical [`runs/ml-full.json`](../runs/ml-full.json) artifact is unchanged.

## Reproduction and integrity

The held-out artifact is [`runs/ml-robust-v1.json`](../runs/ml-robust-v1.json),
schema `tomonet.synthetic.ml_robust.v1`. It contains 120 disjoint evaluation
sessions: 20 per condition, two independent seeded draws per session, five
balanced classes and both budgets. That is 200 cases per condition and budget,
or 2,400 total test cases. The dashboard projects 25,616 aggregate rows and
preserves 20 session-level 5×6 confusion matrices for every method/configuration
and condition/budget. The dashboard exposes aggregate rows; it does not export
session matrices.

The report SHA-256 is
`de58b2353f4af3ecc62962237a5ac37055b9c2b3b806f42baa891bbc0bb0ee7e`.
The frozen source digest is
`b5fa22d8213dc84e1d50fbb5fafab12990a72751bace5d922ec74fa920e16736`.
The protocol digest is
`3003dc3e6e51eeb6e6da4c5404032fe29a22593d2430a6663535e8c2d7d4c0a6`.
The dashboard rechecks the artifact checksum, source files, protocol digest,
confusion totals, per-session reconstruction and metric identities.

To verify the locked splits without generating test predictions, run
`PYTHONPATH=src .venv/bin/python -m scripts.benchmark_ml_robust --preflight`.
The final run command was `PYTHONPATH=src .venv/bin/python -m
scripts.benchmark_ml_robust`; output creation is exclusive, so the existing
artifact cannot be silently replaced. A rerun requires a new output path and
must be identified as another run rather than replacing this evidence.

## Main findings

The V6 failure mechanism reproduced. At full budget on weak IID loss, the
ID-only centroid, logistic, random forest and XGBoost models all scored 20%
accuracy with `rate_z`, while the statistical detector scored 78%. Their
training data contains only 20% elevated loss; weak test impairment is 4.5%.
At this budget the weak rates are estimated more precisely, so the learned
boundary consistently maps those vectors to the baseline region. This is the
same support mismatch diagnosed in [the V6 audit](ML_GENERALIZATION_ANALYSIS.md).

Training across the intended intensity/background/correlation grid substantially
changed held-out weak IID accuracy. The table shows the fixed, V6-compatible
`rate_z` feature pipeline, raw decisions (without abstention calibration), and
the specified hybrid. It is an all-case accuracy comparison; unresolved
statistical decisions and model abstentions count as errors.

| Budget | Statistical | Centroid · multi | Logistic · multi | Random forest · multi | XGBoost · multi | Hybrid |
|---|---:|---:|---:|---:|---:|---:|
| Short · 192 transmissions | 33.5% | 37.5% | 60.5% | 70.5% | 67.5% | 37.0% |
| Full · 1,536 transmissions | 78.0% | 24.0% | 91.5% | 100.0% | 100.0% | 83.0% |

These figures do **not** establish that the full-budget centroid got worse
because of the budget: it is 86.5% with `anscombe_z` on the same weak IID
evaluation. Its 24.0% score is an interaction between model geometry and the
rate-only standardized feature representation. The original V6 symptom is
still clearly corrected by robust support for logistic regression, forests
and boosted trees; improvement is not universal across every learner/feature
pair.

For the same weak IID condition, paired multi-intensity minus ID-only accuracy
differences were positive for every learner/feature pair at full budget.
`rate_z` deltas were +4 points for centroid (95% session CI +2 to +6), +71.5
for logistic (+66.5 to +76), +80 for random forest (80 to 80), and +80 for
XGBoost (80 to 80). At short budget, `rate_z` deltas were +17, +38.5, +32.5,
and +30 points respectively; the intervals are in the artifact. Zero-width
intervals occur when every sampled session has the same paired score. They
describe these fixed fits and generator sessions, not retraining uncertainty.

## Robustness by test condition

Raw accuracy for the rate-only supervised models and hybrid, plus the fixed
statistical detector. `MI` means multi-intensity training; `H` uses its
prespecified Anscombe-logistic fallback. All numbers are measured from the
artifact, not reconstructed or selected after looking for a winning model.

| Budget | Condition | Statistical | MI centroid | MI logistic | MI RF | MI XGBoost | Hybrid |
|---|---|---:|---:|---:|---:|---:|---:|
| Short | ID IID | 67.0% | 100.0% | 100.0% | 94.0% | 92.0% | 72.0% |
| Short | Weak IID | 33.5% | 37.5% | 60.5% | 70.5% | 67.5% | 37.0% |
| Short | Moderate IID | 58.5% | 92.5% | 97.5% | 94.0% | 89.5% | 68.0% |
| Short | Background shift | 57.5% | 87.5% | 89.0% | 76.0% | 72.5% | 66.0% |
| Short | Weak correlated | 27.0% | 35.5% | 38.5% | 43.5% | 42.5% | 32.0% |
| Short | ID correlated | 59.5% | 82.5% | 85.0% | 89.5% | 86.5% | 67.0% |
| Full | ID IID | 100.0% | 100.0% | 100.0% | 99.5% | 99.5% | 100.0% |
| Full | Weak IID | 78.0% | 24.0% | 91.5% | 100.0% | 100.0% | 83.0% |
| Full | Moderate IID | 100.0% | 100.0% | 100.0% | 100.0% | 99.5% | 100.0% |
| Full | Background shift | 59.5% | 99.5% | 100.0% | 62.5% | 68.5% | 60.5% |
| Full | Weak correlated | 59.5% | 40.0% | 61.5% | 72.0% | 73.0% | 65.5% |
| Full | ID correlated | 83.0% | 100.0% | 100.0% | 96.5% | 95.5% | 87.5% |

The weak IID full-budget distinction is statistically visible in the endpoint
counts by design. Each elevated cell yields an expected 11.52 losses at 4.5%,
versus 1.28 at 0.5% background (256 probes). At short budget those means are
1.44 and 0.16 (32 probes); the signal is therefore much noisier. With rho=.8,
repeated packet outcomes reduce effective sample size further. More probes
help only when the model has support for the observed signal range; V6 did not.

Here are actual full-budget weak-IID confusion matrices. Rows and columns use
`baseline, both_paths, lower_only, bulk, application, unresolved` in that
order. Each row has 40 cases. They illustrate why accuracy alone misses the
statistical detector's difficulty separating bulk and application profiles.

**Statistical detector (78%, 95% session CI 73–83%; recall 100%, 100%, 100%,
35%, 55%):**

```text
[[40, 0, 0,  0,  0, 0],
 [ 0,40, 0,  0,  0, 0],
 [ 0, 0,40,  0,  0, 0],
 [ 0,12, 9, 14,  0, 5],
 [ 2, 5, 6,  0, 22, 5]]
```

**Multi-intensity logistic regression, rate_z (91.5%; recall 100%, 95%,
87.5%, 90%, 85%):**

```text
[[40, 0, 0,  0,  0, 0],
 [ 0,38, 1,  0,  1, 0],
 [ 4, 0,36,  0,  0, 0],
 [ 5, 0, 0, 35,  0, 0],
 [ 6, 0, 0,  0, 34, 0]]
```

**Hybrid (83%; recall 100%, 100%, 100%, 47.5%, 67.5%):**

```text
[[40, 0, 0,  0,  0, 0],
 [ 0,40, 0,  0,  0, 0],
 [ 0, 0,40,  0,  0, 0],
 [ 0,12, 9, 19,  0, 0],
 [ 2, 5, 6,  0, 27, 0]]
```

The full report retains matrices for every learner, transform, regime, policy,
budget, condition and session. The dashboard lets readers filter and inspect
those aggregate confusion counts and per-class intervals.

This table is deliberately not a leaderboard: the methods have different
decision mechanisms and the hybrid delegates most decisions to the statistical
detector. The matched comparison for the original failure is the *weak IID*
condition: full-budget ID-only models score 20% on all four learners with
`rate_z`, while multi-intensity training scores 24% centroid, 91.5% logistic,
and 100% for both tree methods. For the multi-intensity centroid alone,
`anscombe_z` raises weak-IID accuracy to 86.5%. Robust support improves the
weak-IID result for all learners, though the centroid's `rate_z` pipeline shows
only a small gain. This is evidence against claiming a universal gain from
training-regime changes without reporting the feature/model interaction.

Correlation is a major challenge. The generator's rho=.8 process has the same
marginal loss rates, but fewer effectively independent observations. For a
simple AR-style Bernoulli process, the rough effective sample size is
`n(1-rho)/(1+rho)`: 256 becomes about 28 independent observations per cell;
32 becomes about 3.6. The weak-correlated results fall accordingly. This
formula is an interpretation aid, not the exact test's sampling distribution.

## Feature and abstention analyses

At full weak IID, the multi-intensity raw scores were:

| Model | `rate_z` | `anscombe_z` |
|---|---:|---:|
| Nearest centroid | 24.0% | 86.5% |
| Logistic regression | 91.5% | 100.0% |
| Random forest | 100.0% | 100.0% |
| XGBoost | 100.0% | 100.0% |

The Anscombe transform `2 asin(sqrt((k+3/8)/(n+3/4)))` is a binomial
variance-stabilizing transform. Here it also changes the coordinate geometry
after train-only standardization, so a better result cannot be attributed to
variance stabilization alone. The transform is an ablation and is not
universally better: for example, full-budget background-shift logistic is
100% with `rate_z` and 91% with `anscombe_z`.

Calibration is a development-only confidence cutoff chosen to approximate the
statistical detector's development decision count. It is **not** probability
calibration. On full weak IID, calibrated coverage was 83.5% for centroid
(`anscombe_z`), 99% for logistic (`anscombe_z`), 100% for RF, and 99% for
XGBoost; raw coverage was 100% for each. Calibration sometimes improves
selective precision but lowers all-case accuracy because abstentions count as
errors. It must be read alongside coverage and selective accuracy. The saved
artifact has raw and calibrated metrics, all confusion matrices, per-class
recall and intervals for every tested representation.

## Hybrid detector

The hybrid preserves every non-abstaining statistical label. It uses the
multi-intensity Anscombe logistic model only if the endpoint statistical
detector abstains and the ML confidence exceeds its mixed-development cutoff;
otherwise it abstains too. It never sees an injected-condition field, class
label, route state, session number or seed. This reduces opportunities to
override correct statistical decisions with an ML error, but it cannot repair
wrong statistical decisions that are already emitted.

Against the statistical detector, paired full-budget accuracy differences were
+5 points on weak IID (95% session CI +2.5 to +8), +6 on weak correlated (+2.5
to +9.5), zero on moderate IID, and +1 on background shift (0 to +2.5). At
short budget differences were +3.5 on weak IID (+1 to +6.5), +5 on weak
correlated (+2.5 to +7.5), +9.5 on moderate IID (+6 to +13.5), and +8.5 on
background shift (+4.5 to +13). These paired intervals use the same resampled
sessions for both methods. They are conditional on this fitted hybrid,
generator, threshold and finite design. In particular, the weak correlated
hybrid's gain is modest in absolute accuracy (65.5% versus 59.5% full budget)
and should not be represented as a general deployment guarantee.

## Uncertainty, runtime and limitations

Each 95% interval resamples the 20 held-out sessions as clusters, preserving
the five paired labels and two draws within each session. Every nonlinear
metric is recomputed from summed confusion counts. Paired deltas resample the
same session indices for both sides. These intervals do not include
training-sample uncertainty, feature/model selection uncertainty, multiple
comparison correction, or real-network variability. There are only 20 clusters
per condition; the tails and rare failures are weakly resolved.

On this VM in the full weak-IID condition, descriptive prediction costs were
about 1,981 μs/case for the existing statistical tests, 4.8 μs/case model
prediction for centroid, 18.6 for logistic, 67.4 for random forest and 33.9
for XGBoost. Endpoint feature extraction was about 753 μs/case in this Python
implementation. Hybrid total was about 1,996 μs/case (statistical detector,
logistic scoring and routing). These are single-run software timings, not
controlled hardware benchmarks; they exclude report generation and bootstrap.
For the full-budget multi-intensity fit (540 labeled training cases), the
recorded model-fit wall times were about 1.28 s for logistic regression,
256 ms for random forest, 132 ms for XGBoost and 9.8 ms for centroid. Building
the 540 Anscombe feature vectors took about 408 ms. These are single observed
fit times; do not compare small differences as stable performance rankings.

The synthetic classes are five fixed loss profiles, all class-balanced. The
experiment does not represent arbitrary faults, real topology changes,
transport interactions, real traffic composition, deployment prevalence or
adversarial adaptation. Temporal correlation is stationary and defined by a
simple copy/refresh process. The statistical detector's independent-trial
tests are knowingly misspecified for rho=.8 controls. Results therefore
support only a narrow conclusion: multi-intensity endpoint training helps
generalize to weak IID impairment for several supervised pipelines in this
generator, while correlated loss and background shifts remain consequential.
Observable packet loss does not identify motive.
