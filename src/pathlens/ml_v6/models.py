"""Offline per-budget models with development-only coverage calibration."""
from dataclasses import dataclass
from math import dist, exp

from pathlens import loss_patterns as lp
from . import LABELS, trials

SEED = 900000
ABSTAIN = "unresolved"


def softmax(logits):
    peak = max(logits)
    weights = [exp(v - peak) for v in logits]
    total = sum(weights)
    return [v / total for v in weights]


def probabilities(weights, x):
    return softmax([sum(a*b for a, b in zip(row, (*x, 1), strict=True))
                    for row in weights])


def fit_logistic(xs, ys):
    """Full batch gradient descent, final column is an unpenalized intercept."""
    weights = [[0.] * (len(xs[0])+1) for _ in LABELS]
    for _ in range(150):
        grad = [[0.] * len(row) for row in weights]
        for x, y in zip(xs, ys, strict=True):
            for k, p in enumerate(probabilities(weights, x)):
                for j, value in enumerate((*x, 1)):
                    grad[k][j] += (p - (k == y)) * value
        for row, delta in zip(weights, grad):
            for j, g in enumerate(delta):
                penalty = .001 * row[j] if j < len(xs[0]) else 0.
                row[j] -= .25 * (g / len(xs) + penalty)
    return weights


def optional_tree(name):
    import numpy as np
    from threadpoolctl import threadpool_limits
    options = dict(n_estimators=100, max_depth=6, random_state=SEED, n_jobs=1)
    if name == "random_forest":
        from sklearn.ensemble import RandomForestClassifier
        model = RandomForestClassifier(**options)
    elif name == "xgboost":
        from xgboost import XGBClassifier
        model = XGBClassifier(objective="multi:softprob", num_class=len(LABELS),
                              tree_method="hist", **options)
    else:
        raise ValueError(name)

    def train(xs, ys):
        with threadpool_limits(limits=1):
            model.fit(np.asarray(xs), np.asarray(ys))

        def predict(batch):
            with threadpool_limits(limits=1):
                return model.predict_proba(np.asarray(batch))
        return predict
    return train


@dataclass(frozen=True)
class Suite:
    budget: str
    centroid: object
    predictors: dict
    calibration: dict
    unavailable: dict

    def scale(self, x):
        return lp.standardize(x, self.centroid.center, self.centroid.scale)

    def scores(self, rows):
        if not rows or any(r.budget != self.budget for r in rows):
            raise ValueError("expected one nonempty budget")
        xs = [r.x for r in rows]
        zs = list(map(self.scale, xs))
        result = {"statistical": [(lp.statistical(r.rows), None) for r in rows],
                  "centroid": []}
        for x, z in zip(xs, zs):
            label = self.centroid.predict(x)
            result["centroid"].append((label, -dist(z, self.centroid.centroids[label])))
        for name, predictor in self.predictors.items():
            result[name] = []
            for probs in predictor(zs):
                k = max(range(len(LABELS)), key=probs.__getitem__)
                result[name].append((LABELS[k], float(probs[k])))
        return result

    def predict(self, rows, calibrated=True):
        result = {}
        for name, pairs in self.scores(rows).items():
            if name == "statistical" or not calibrated:
                result[name] = [label for label, _ in pairs]
            else:
                cutoff = self.calibration[name]["cutoff"]
                result[name] = [label if cutoff is not None and s >= cutoff else ABSTAIN
                                for label, s in pairs]
        return result


def calibrate(values, target):
    cutoff = sorted(values, reverse=True)[target-1] if target else None
    return dict(eligible=len(values), detector=target, cutoff=cutoff,
                accepted=sum(cutoff is not None and s >= cutoff for s in values))


def train(budget, train_sessions=None, dev_sessions=None):
    if budget not in ("short", "full"):
        raise ValueError("unknown budget")
    dev = [r for r in trials("development", dev_sessions) if r.budget == budget]
    samples = [(r.x, r.label) for r in trials("train", train_sessions)
               if r.budget == budget]
    suite = Suite(budget, lp.fit(samples), {}, {}, {})
    xs = [suite.scale(x) for x, _ in samples]
    ys = [LABELS.index(y) for _, y in samples]
    weights = fit_logistic(xs, ys)
    suite.predictors["logistic"] = lambda batch: [probabilities(weights, x) for x in batch]
    for name in ("random_forest", "xgboost"):
        try:
            factory = optional_tree(name)
        except (ImportError, OSError) as exc:
            suite.unavailable[name] = getattr(exc, "name", None) or type(exc).__name__
        else:
            suite.predictors[name] = factory(xs, ys)
    scores = suite.scores(dev)
    target = sum(y != ABSTAIN for y, _ in scores.pop("statistical"))
    for name, pairs in scores.items():
        suite.calibration[name] = calibrate([s for _, s in pairs], target)
    return suite
