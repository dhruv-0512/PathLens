# ML robustness V7 protocol · frozen before held-out scoring

**Status:** synthetic offline experiment. Stage B live collection remains on
hold. This protocol does not use, overwrite, or tune against the V6 held-out
sessions or `runs/ml-full.json`. Its session and seed ranges are new.

## Question and estimands

Estimate all-case accuracy, balanced accuracy, macro precision, macro recall,
macro F1, coverage and abstention for endpoint-only localization over the five
synthetic profiles: baseline, both paths, lower only, bulk, and application.
The primary generalization comparison is the paired held-out difference
`multi_intensity - id_only` for each supervised learner, feature pipeline,
budget, condition and metric. Each test session is one bootstrap cluster. The
statistical detector is a shared baseline. The hybrid is compared with that
detector. Comparisons are descriptive with cluster intervals; no winner is
selected after viewing the test data.

## Locked splits and randomization

Sessions are exclusive and carry two draws each. For session `s`, draw seeds
are `1700000 + 2*(s-2000)` and the next integer.

| Split | Sessions | Use |
|---|---|---|
| ID-only training | 2000–2053 (54) | Elevated .20, background .005, independent losses |
| Multi-intensity training | 2054–2107 (54) | Balanced 3×3×2 grid below, three sessions per cell |
| ID-only development | 2108–2125 (18) | Confidence cutoff for ID-only models only |
| Mixed development | 2126–2143 (18) | One session per grid cell; cutoff for robust models and hybrid only |
| Held-out ID iid | 2144–2163 (20) | Elevated .20, background .005, rho=0 |
| Held-out weak iid | 2164–2183 (20) | Elevated .045, background .005, rho=0 |
| Held-out moderate iid | 2184–2203 (20) | Elevated .10, background .005, rho=0 |
| Held-out background shift | 2204–2223 (20) | Elevated .10, background .02, rho=0 |
| Held-out weak correlated | 2224–2243 (20) | Elevated .045, background .005, rho=.8 |
| Held-out ID correlated | 2244–2263 (20) | Elevated .20, background .005, rho=.8 |

The multi-intensity factorial grid is elevated probability {.045,.10,.20},
background probability {.001,.005,.01}, and within-cell uniform-draw retention
rho {0,.8}. Its 18 cells each occur three times. Mixed development uses one
session in each cell. Session allocation, label order, two seeds, and both
budgets are fixed before evaluation. Ranges do not overlap V6 sessions 1000–1129
or the older loss-pattern and security seeds.

## Synthetic generator and measurement budgets

Each draw creates five paired endpoint profiles from common uniform streams:
baseline has no elevated cells; both_paths elevates every cell; lower_only
elevates lower-path cells; bulk elevates bulk cells; application elevates
application cells. Each of the six path × traffic cells has 256 transmissions
at full budget. Short budget uses the first 32 per cell (192 total); full uses
all 256 per cell (1,536 total). Each session therefore contributes ten
labelled cases per budget. All classes and conditions have equal support.

For a cell, uniforms follow `u[t]=u[t-1]` with probability rho and otherwise
refresh independently from Uniform(0,1); loss occurs when `u[t]` is below the
cell's background or elevated probability. This gives the specified marginal
loss probability while introducing temporal dependence at rho=.8. Conditions
are observable profile labels only and imply no intent.

## Training regimens and feature transforms

ID-only and multi-intensity models each train on 54 sessions, two draws,
five profiles and one budget (540 rows per budget). Robust training has equal
session count; only the intensity/background/correlation support differs.
Fit each budget and regimen separately.

Both feature pipelines use only six endpoint loss counts and exposures:

- `rate_z`: empirical cell loss rate followed by train-only centering and
  scaling by the train-only population standard deviation (unit scale for a
  constant column). This reproduces the V6 preprocessing contract.
- `anscombe_z`: transform each binomial rate as
  `2 asin(sqrt((k+3/8)/(n+3/4)))`, then apply the same train-only centering and
  scaling. The Anscombe transform approximately stabilizes binomial variance;
  its effect is tested as an ablation, not presumed to help.

The transform and scale are fitted on training sessions only and frozen for
development and test. Counts, order, labels, session IDs, seeds, generator
condition, correlation and budget are not classifier inputs. The statistical
detector receives the endpoint rows and their counts, as its prespecified
binomial tests require.

Compare nearest class centroid, multinomial logistic regression, random
forest, XGBoost and the fixed V6 statistical detector. Tree dependencies and
versions are recorded; unavailable implementations are reported as
unavailable, never replaced. Each learned model has raw predictions and a
calibrated-abstention variant. The cutoff is the development score quantile
that targets the statistical detector's development decision count. Ties may
change actual coverage. This is a coverage-matching rule, not a claim that
posterior scores are calibrated probabilities.

## Hybrid rule

The hybrid uses the multi-intensity `anscombe_z` logistic model and the
statistical detector. If the statistical detector returns a class, keep that
class. If it is unresolved, use the logistic prediction only when it passes
the same mixed-development cutoff; otherwise abstain. It never overrides a
statistical class with a contradictory ML label. Count statistical decisions,
ML fallback decisions, unresolved outputs and detector/ML disagreements.
Every input is derived from trusted endpoint measurements; no internal
network state or intervention label reaches inference. The hybrid is not
forced to outperform either component.

## Evaluation, intervals and timing

For each model output, retain a 5×6 confusion matrix per held-out session
(five actual profiles by five predicted profiles plus unresolved). Aggregate
metrics are recomputed from these counts: accuracy, balanced accuracy, macro
precision, macro recall, macro F1, per-class precision/recall/F1, coverage,
abstention, selective accuracy and selective error. Abstention counts as an
all-case error and as a class-recall miss; selective metrics use decisions
only.

Compute percentile 95% intervals using 2,000 bootstrap resamples of the 20
whole sessions within each condition. Recompute each nonlinear metric from
the summed resampled confusion matrices. Use common resample indices for
paired regimen differences and the hybrid-minus-statistical comparison.
Record the bootstrap seed and preserve every per-session confusion matrix.
These intervals condition on fitted models and this generator. They do not
capture new training samples, model selection, real-network variability or
multiple-comparison error. Treat the many model/condition contrasts as
exploratory; do not make a confirmatory superiority claim from interval
overlap or non-overlap.

Measure model fit wall/CPU time and prediction wall/CPU time per case;
separately report endpoint statistical-detector and hybrid routing overhead.
Timing is descriptive and environment-specific. It excludes generation and
bootstrap time.

## Freeze and integrity

Before scoring held-out sessions, hash this protocol and the generator,
transform, model and evaluation sources into the artifact metadata. Validate
all splits, conditions, dimensions, class supports and seed disjointness
before yielding any test cases. Make predictions from endpoint rows before
joining held-out labels for scoring. Write the result with exclusive creation
to `runs/ml-robust-v1.json`; if it exists, stop rather than overwrite it.
Include canonical payload checksum, source digests, runtime versions,
unavailable models, aggregate and per-session confusion matrices.

## Limitations fixed in advance

This is an artificial five-profile endpoint experiment. It does not model
arbitrary background processes, nonstationary routing, changing paths within
a session, malicious intent, or real deployment prevalence. The 20 test
sessions per condition offer limited tail resolution. The V6 statistical
detector assumes independent Bernoulli trials, so its correlated-condition
results deliberately test a misspecified baseline. The robust generator
distribution and hybrid thresholds are finite design choices, not universal
solutions to domain shift.
