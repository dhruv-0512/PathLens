# V6 exploratory offline protocol

Fixed before fixture checks. Synthetic only. Stage B remains on hold.
No changes to historical studies or their decision rules.

| Role | Inclusive sessions | Condition |
|---|---|---|
| Train | 1000–1039 | ID |
| Development | 1040–1049 | ID |
| Held out | 1050–1069 | ID |
| Held out | 1070–1089 | Weak |
| Held out | 1090–1109 | Burst |
| Held out | 1110–1129 | Route mix |

Use two draws per session, seeds 900000 + 2 × (session − 1000)
plus draw index 0 or 1. This excludes loss_patterns and loss_evaluation
sessions 0–77 and seeds 73000–73155. Never reuse historical data for fitting
or selection. Each draw pairs all five patterns via common uniforms in
canonical cell order. Take the first eighth of each full cell for short
budget (192 versus 1536 outcomes overall). Keep both draws, every pattern
and both budgets together for splitting, folds and paired session bootstrap.
Never join sibling outcomes to predict a row.

## Observable targets and conditions

Targets describe generating loss profiles, even when sampling masks the
effect. Baseline has no elevated cells, both_paths elevates all, lower_only
elevates the lower path, bulk and application elevate just that kind on
both paths. No intent, cause or duplicate QoS class.

- ID uses independent 0.005 background and 0.20 elevated probabilities,
  256 outcomes per cell.
- Weak changes only the elevated probability to 0.045, unseen in fitting.
- Burst uses ID marginals. Within each cell start with a fresh uniform,
  then retain the previous uniform with probability 0.8, otherwise refresh.
  Independence-based detector significance may be unreliable here.
- Route mix uses ID probabilities with 448 upper probes and 64 lower probes,
  reversed for bulk and application. Short counts are 56 and 8 accordingly.
  Apply this allocation to every label to avoid encoding the target.

## Analysis boundary

Use scripts.loss_patterns.features only, upper then lower, each in probe,
bulk, application order. Exclude counts, order, condition, IDs, seeds,
budget and target from predictors. Fit transformations and models solely
on training groups per budget. Tune on development only and freeze before
stage 6. Give the unchanged statistical detector the same endpoint rows
(36-test adjustment, unresolved allowed). Report by condition and budget,
including denominators, coverage, all-eligible accuracy and accuracy among
decisions. No claims about real traffic or independent paired observations.

Stage 4 checks only train/development fixtures and split manifests. From root run
`.venv/bin/python -B -m unittest discover -s tests -p test_ml_v6.py`.
For an offline fixture iterate `pathlens.ml_v6.trials("train", [1000])`
from the checkout. No saved datasets or dashboard integration.

Unit tests also exercise all four generator branches with isolated seed 42,
outside the V6 and historical loss experiment ranges. This fixture supplies
no training, calibration or comparison data.

## Stage 5 model and evaluation rules

From the checkout use pathlens.ml_v6.models.train(budget) separately for
short and full. Keep the returned suite fixed for evaluation. Pass a
nonempty list of trials for one condition and budget to suite.predict.
Use calibrated=False for raw model decisions. Statistical always retains
its own unresolved outcomes. Calibration and unavailable dictionaries
record development counts, cutoffs and missing dependencies.

The historical centroid fit supplies train-only population standardization
(unit scale for constants) for all learned models. Statistical uses original
rows. Multinomial logistic regression uses deterministic standard-library
max-shifted softmax, zero initialization, 150 full-batch mean cross-entropy
updates at step 0.25 and L2 gradient coefficient 0.001 excluding intercepts.
No random sampling or additional workers.

Optional random forest requires scikit-learn, NumPy and threadpoolctl.
XGBoost requires those packages plus xgboost for its sklearn interface.
Both use 100 trees, depth limit 6, seed 900000, one worker and native
thread limits of one during fitting and prediction. XGBoost uses CPU
histograms and multiclass probabilities. Missing adapters are omitted
and recorded, never replaced.

Rank development confidence by negative standardized centroid distance
or maximum class probability. Accept at or above the kth highest score
where k is the development detector decision count. Reject all if k is
zero. Keep ties and report actual coverage even when it differs from the
target. Never rematch on evaluation data.

Use evaluation.metrics(truth, predictions) in identical trial order.
Confusion rows are true labels and columns include unresolved. Abstentions
reduce all-case accuracy and class recall. Precision uses predicted counts.
Macro F1 averages five class scores with zero for absent classes. Empty
samples and undefined ratios yield None. Selective accuracy and error
use decisions only. evaluation.common_decisions(truth, left, right)
restricts both reports to the intersection of decided rows. Report this
separately from development coverage calibration.
