# V6 weak-impairment generalization analysis

**Scope:** offline synthetic evidence in `runs/ml-full.json` and its pinned
V6 generator, feature, model and scoring code. No live measurements are used.
The original benchmark and its results are preserved. Weak impairment is an
observable generating profile, not evidence of malicious intent.

## Findings

The full-budget weak result is reproducible. The benchmark's canonical
payload checksum and V6 source digest validate. Re-training the frozen V6
models on sessions 1000–1039 and re-evaluating sessions 1070–1089 reproduces
all five stored raw confusion matrices exactly. Stored accuracy also equals
the confusion diagonal divided by 200 eligible cases. Each of the five true
classes has 40 cases at each condition and budget, so class imbalance is not
the cause.

At the full budget, each raw supervised model predicts `baseline` for all 200
weak-condition cases. It gets the 40 baseline examples right and all 160
impaired profiles wrong: 40/200 = 20%. Its macro F1 is 0.0667. This is a
confirmed prediction collapse, not a scoring defect. At short budget, the
models do not collapse as completely: raw random forest reaches 45%, XGBoost
50%, logistic regression 26%, and centroid 23%. Their class recalls remain
uneven and many impairment examples are assigned to baseline.

The statistical detector's full-budget weak confusion diagonal is
19 + 40 + 40 + 24 + 40 = 163/200 = 81.5%, with 96% coverage. Its per-class
recalls are application 47.5%, baseline 100%, both paths 100%, bulk 60%, and
lower only 100%. At short budget its accuracy is 34% and coverage 92.5%.
More samples give its endpoint hypothesis tests more power; it is not
estimating a five-way decision boundary from ID-only examples.

## Confirmed mechanism: unseen impairment intensity

V6 trains and calibrates only on ID data: background loss probability 0.005
and elevated loss probability 0.20. The weak held-out condition uses 0.005
background and 0.045 elevated loss, a condition absent from training and
development. For a full cell with 256 observations, these rates imply about
1.28 background losses, 11.52 weak elevated losses, and 51.2 ID elevated
losses on average. At the short budget there are only 32 observations per
cell: the corresponding means are 0.16, 1.44 and 6.4 losses.

V6 exposes six matched cell loss rates and standardizes each using training
means and population standard deviations. That scaling is fitted without
held-out data and is not leakage. It does not teach a classifier that the
same impairment class can occur at intermediate intensities. The class
prototypes and logistic/tree decision regions were learned near 0.005 or
0.20. For one affected cell, the simple equal-distance midpoint between
those rates is 0.1025; weak observations near 0.045 lie on the baseline side.
With multiple affected cells, the weak vector still lies much closer to the
baseline prototype than to the ID-intensity class prototype. The exact
learned boundaries are multidimensional, but the observed prediction
collapse confirms their consequence.

At short budget, binomial noise sometimes moves a feature across a learned
boundary, producing occasional correct impairment labels and many wrong
labels. At full budget, estimates concentrate around the weak generating
rates. Lower variance therefore makes the model's *misspecified* decision
more consistent: it selects baseline for every case. More observations did
not damage the measurements; they exposed the training-support mismatch.

Empirical full-budget feature means confirm the shift. For each class's
affected cells, the V6 training means are approximately 0.195–0.206, while
the weak evaluation means are approximately 0.043–0.047. Unaffected cells
remain near 0.005 in both splits. This matches the generator's target
probabilities within finite-sample variation.

## Calibration, overlap and uncertainty

Calibration in V6 chooses a confidence cutoff on ID development data to
approximately match the statistical detector's decision count. It does not
calibrate probabilities or learn weak-condition behavior. On shifted weak
data, centroid abstains on 8.5% at full budget, logistic on 40.5%, and random
forest on 57%; these rejections mostly replace incorrect nonbaseline labels
with `unresolved`, while baseline predictions persist. The full-budget
XGBoost cutoff accepts all cases because development scores tie at or above
the cutoff. Abstentions count as errors in overall accuracy, appropriately;
selective accuracy alone would hide their reduced coverage.

All five classes have equal support, but their observed weak features overlap
the ID-trained decision regions differently. Baseline features match the
training baseline. Weak `both_paths`, `bulk`, `application`, and `lower_only`
features are intermediate signals, not draws from the ID class distributions.
At full budget, the classes remain measurable as elevated endpoint loss, but
the supervised classifiers map these low-intensity profiles to the nearest
known baseline region. The statistical detector can accumulate evidence
against the fixed background null without requiring a training example at
the precise elevated rate.

The accuracy intervals are whole-session bootstrap intervals conditional on
the fitted models, using 20 held-out sessions per condition and 1,000 draws.
For the all-baseline predictions, each session contains the same two
baseline cases, so the bootstrap interval is zero-width at 20%. That
correctly describes variation in this fixed fitted model's observed session
scores; it does not describe model-refit or future-distribution uncertainty.
The artifact does not preserve session confusion matrices, so macro-F1
intervals cannot be reconstructed.

## Leakage, implementation and scoring audit

- V6 training sessions (1000–1039), development sessions (1040–1049), and
  held-out sessions (1050–1129) are disjoint. Their seed range
  900000–900259 is distinct from the previous loss-pattern and security
  fixtures.
- Feature extraction uses only endpoint loss rates. The model code does not
  receive labels, session IDs, condition names, seeds, or test metadata at
  prediction time. Development labels are used for the stated confidence
  cutoff; held-out labels enter scoring only.
- The generator pairs patterns using common random numbers for variance
  reduction, and both budgets are nested prefixes. These produce dependence
  among observations and budgets. Sessions, not individual packets, are the
  bootstrap units.
- Accuracy is correct diagonal count divided by all eligible cases;
  abstentions are errors in this metric. Coverage is decided/eligible.
  Confusion totals, correct counts, abstentions, per-class recall, macro F1,
  and reported accuracy agree. Independent deterministic reconstruction
  matches all raw weak-condition confusion matrices.
- There is no confirmed label leak, class imbalance, or scoring bug explaining
  the collapse. The confirmed explanation is training support restricted to
  ID intensity. Correlation is a separate modeling risk: V6's burst process
  violates the independent-trial assumptions of its statistical tests.

## Confirmed versus untested

**Confirmed:** weak intensity is outside train/development support; the
full-budget supervised confusion matrices collapse to baseline; the effect
is consistent across centroid, logistic regression, random forest and
XGBoost; calibration is a development coverage rule; scoring and stored
results are reproducible.

**Not established by V6:** that a particular model family is intrinsically
inferior, that added measurements reduce information, that any deployment
has the same loss distribution, or that observed selective loss implies
malicious intent. V6 also cannot establish statistical significance for
differences between models because it did not preserve paired session-level
confusion data for all requested comparisons.

The separately versioned robustness experiment and frozen protocol are
reported in [ML robustness results](ML_ROBUSTNESS_RESULTS.md) and
[ML robustness protocol](ML_ROBUSTNESS_PROTOCOL.md). They use fresh sessions
and do not tune on V6 held-out results. In the new weak IID evaluation,
multi-intensity training raised full-budget raw logistic accuracy from 20% to
91.5%, and random forest/XGBoost from 20% to 100%, using the V6-compatible
rate features. The nearest-centroid `rate_z` pipeline improved only from 20%
to 24%; with the independently tested Anscombe representation it reached
86.5%. This confirms the support-shift diagnosis while showing that model and
feature geometry still matter. Correlated weak loss remains substantially
harder, so this does not establish broad real-network generalization.
