"""Endpoint-only learners and train/development transformations for ML V7."""
from dataclasses import dataclass
from math import dist
from statistics import mean, pstdev

from pathlens import loss_patterns as historical
from .ml_robust_v1 import features
from .ml_v6.models import fit_logistic, optional_tree, probabilities

LABELS = historical.LABELS
ABSTAIN = "unresolved"


@dataclass(frozen=True)
class Fitted:
    method: str
    transform: str
    center: tuple
    scale: tuple
    predictor: object
    centroids: object = None

    def matrix(self, trials):
        return [self.scale_features(features(t.rows, self.transform)) for t in trials]

    def scale_features(self, x):
        return tuple((v-m)/s for v, m, s in zip(x, self.center, self.scale, strict=True))

    def predict(self, trials):
        return self.predict_features([features(t.rows, self.transform) for t in trials])

    def predict_features(self, raw_features):
        xs = [self.scale_features(x) for x in raw_features]
        if self.method == "centroid":
            decisions, confidence = [], []
            for x in xs:
                distances = sorted((dist(x, self.centroids[label]), label) for label in LABELS)
                decisions.append(distances[0][1])
                confidence.append(distances[1][0]-distances[0][0])
            return decisions, confidence
        probabilities_by_row = self.predictor(xs)
        decisions, confidence = [], []
        for row in probabilities_by_row:
            order = sorted(range(len(LABELS)), key=lambda i: row[i], reverse=True)
            decisions.append(LABELS[order[0]])
            confidence.append(float(row[order[0]]))
        return decisions, confidence


def fit(method, transform, samples):
    if method not in ("centroid", "logistic", "random_forest", "xgboost"):
        raise ValueError("unknown learner")
    samples = list(samples)
    if not samples:
        raise ValueError("empty training sample")
    columns = list(zip(*(x for x, _ in samples), strict=True))
    center = tuple(mean(c) for c in columns)
    scale = tuple(pstdev(c) or 1. for c in columns)
    xs = [tuple((v-m)/s for v, m, s in zip(x, center, scale, strict=True))
          for x, _ in samples]
    ys = [LABELS.index(label) for _, label in samples]
    if set(ys) != set(range(len(LABELS))):
        raise ValueError("training must cover every class")
    if method == "centroid":
        centroids = {}
        for label in LABELS:
            group = [x for x, y in zip(xs, ys, strict=True) if LABELS[y] == label]
            centroids[label] = tuple(mean(c) for c in zip(*group, strict=True))
        return Fitted(method, transform, center, scale, None, centroids)
    if method == "logistic":
        weights = fit_logistic(xs, ys)
        predictor = lambda batch: [probabilities(weights, x) for x in batch]
    else:
        predictor = optional_tree(method)(xs, ys)
    return Fitted(method, transform, center, scale, predictor)


def calibrate(scores, target):
    if type(target) is not int or not 0 <= target <= len(scores):
        raise ValueError("invalid calibration target")
    cutoff = sorted(scores, reverse=True)[target-1] if target else None
    return dict(eligible=len(scores), target=target, cutoff=cutoff,
                accepted=sum(cutoff is not None and score >= cutoff for score in scores))


def apply_cutoff(decisions, scores, cutoff):
    if len(decisions) != len(scores):
        raise ValueError("decision/score length mismatch")
    return [label if cutoff is not None and score >= cutoff else ABSTAIN
            for label, score in zip(decisions, scores, strict=True)]


def hybrid(statistical, logistic, confidence, cutoff):
    """Retain statistical localizations; use calibrated ML only on abstentions."""
    if not (len(statistical) == len(logistic) == len(confidence)):
        raise ValueError("hybrid input length mismatch")
    out = []
    for baseline, ml_label, score in zip(statistical, logistic, confidence, strict=True):
        if baseline != ABSTAIN:
            out.append(baseline)
        elif cutoff is not None and score >= cutoff:
            out.append(ml_label)
        else:
            out.append(ABSTAIN)
    return out

