# Endpoint-only hybrid detector · V1

## Decision rule

The hybrid consumes the same trusted endpoint packet observations as the
statistical detector and supervised classifiers. For each trial, its inputs
are endpoint path, traffic category and received/lost outcome for each
transmission. Features are six loss counts divided by their corresponding
transmission counts, transformed with the prespecified binomial Anscombe
transform and scaled using multi-intensity training data. It has no access to
the generated class, condition name, configured probabilities, random seed,
session ID, routing table, queue state, or router namespace.

Let `S(x)` be the existing exact-test statistical detector's class or
`unresolved`; let `M(x)` and `q(x)` be the maximum-probability class and
maximum softmax score from multi-intensity logistic regression. Let `tau` be
the development-only cutoff chosen to match the number of non-abstaining
statistical decisions on the mixed development set. Then:

```text
H(x) = S(x)                         if S(x) is a class
       M(x)                         if S(x) is unresolved and q(x) >= tau
       unresolved                   otherwise
```

This is a conservative fallback: ML cannot replace a statistical class or
override it when the two disagree. The result is a localization among the
synthetic endpoint loss-profile classes, not an attribution of intent.

## Why this design

The statistical detector already uses endpoint counts and explicit binomial
tests, and has stronger behavior on some weak-loss conditions. The learned
classifier can use a wider training support across impairment intensities,
background loss and temporal correlation. Routing ML only into statistical
abstentions avoids discarding a detector decision and makes fallback
contribution measurable. It does not guarantee accuracy: a wrong non-abstaining
statistical decision remains wrong, and the ML fallback may also be wrong.

Development cutoff matching targets comparable decision opportunity, not
calibrated probabilities. Softmax scores are not proven to be probabilistic
confidence. Tied scores can make achieved coverage differ from the target.
The report preserves calibration eligibility, target, cutoff and accepted
count for every model/regime/feature/budget. Test coverage and selective
accuracy are reported separately, and unresolved predictions count as errors
in all-case accuracy and class recall.

## V1 measured synthetic behavior

The frozen benchmark uses this detector without tuning on evaluation data.
At full weak IID, hybrid accuracy was 83% versus 78% for the statistical
detector; the paired difference was +5 percentage points (95% whole-session
bootstrap interval +2.5 to +8). At full weak correlated, it was 65.5% versus
59.5% (+6 points; +2.5 to +9.5). At full moderate IID both were 100%; the
paired interval for the difference was zero. These are conditional results
from 20 held-out sessions per condition, not a deployment guarantee. See
[the complete results](ML_ROBUSTNESS_RESULTS.md), including short budget,
background shift, confusion matrices and session intervals.

## Limitations and future tests

- The fallback only adds decisions where the statistical detector abstains; it
  cannot correct an already-emitted wrong class.
- The confidence cutoff does not establish calibrated posterior probability.
- The fixed five-class generator has balanced labels and simple stationary
  loss processes. Real prevalence and traffic mixtures can change both models'
  behavior.
- The statistical test assumes independent trials; correlated loss violates
  that assumption and is explicitly included as a stress condition.
- The V1 hybrid is a rule-based ensemble, not a learned meta-classifier and
  not a Bayesian posterior fusion model.
- Evaluation intervals condition on fitted models and omit training-sample,
  model-selection and multiple-comparison uncertainty.

Future work should test calibration on separate development distributions,
selective risk/coverage curves, more autocorrelation processes, unseen fault
types, and varied class prevalence. Keep these tests synthetic until a
separately approved, isolated measurement protocol is defined. Do not infer
malicious intent from loss patterns alone.
