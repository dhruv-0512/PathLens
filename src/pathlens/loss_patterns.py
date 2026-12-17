"""Offline Stage 7. Fixed synthetic session split, no external data."""
import json
from collections import Counter
from dataclasses import dataclass
from math import dist
from statistics import mean, pstdev

from pathlens.security_analysis import KINDS, PATHS, analyze, endpoints

# benign_qos is an exact duplicate of class_dependent for every seed.
PATTERNS = {"clean": "baseline", "uniform": "both_paths",
            "route_mix": "lower_only", "class_dependent": "bulk",
            "application_gap": "application"}
LABELS = tuple(PATTERNS.values())
TRAIN = range(40)
TEST = range(40, 60)
CELLS = tuple((p, k) for p in PATHS for k in KINDS)


def seeds(session):
    return range(73000 + 2 * session, 73002 + 2 * session)


def trials(sessions):
    for session in sessions:
        for seed in seeds(session):
            for case, label in PATTERNS.items():
                rows = list(endpoints(case, seed))
                seen = Counter()
                short = []
                for path, kind, loss in rows:
                    seen[path, kind] += 1
                    if seen[path, kind] <= 32:
                        short.append((path, kind, loss))
                yield "first32_per_cell", short, label
                yield "full", rows, label


def features(rows):
    """Only matched loss rates. Exclude even the allocation counts."""
    sent, lost = Counter(), Counter()
    for path, kind, loss in rows:
        if (path, kind) not in CELLS or type(loss) is not bool:
            raise ValueError("invalid endpoint")
        sent[path, kind] += 1
        lost[path, kind] += loss
    if any(not sent[cell] for cell in CELLS):
        raise ValueError("missing endpoint cell")
    return tuple(lost[cell] / sent[cell] for cell in CELLS)


def standardize(x, center, scale):
    return tuple((v - m) / s for v, m, s in zip(x, center, scale, strict=True))


@dataclass(frozen=True)
class Model:
    center: tuple
    scale: tuple
    centroids: dict

    def predict(self, x):
        z = standardize(x, self.center, self.scale)
        return min(LABELS, key=lambda label: dist(z, self.centroids[label]))


def fit(samples):
    samples = list(samples)
    columns = list(zip(*(x for x, _ in samples), strict=True))
    center = tuple(map(mean, columns))
    scale = tuple(pstdev(c) or 1.0 for c in columns)
    centroids = {}
    for label in LABELS:
        group = [standardize(x, center, scale) for x, y in samples if y == label]
        if not group:
            raise ValueError("missing training pattern")
        centroids[label] = tuple(map(mean, zip(*group)))
    return Model(center, scale, centroids)


def statistical(rows):
    paths = analyze(rows)
    gaps = {kind for kind in KINDS[1:] for p in PATHS
            if paths[p]["tests"][kind]["alarm"]
            and paths[p]["tests"][kind]["minus_probe"] > 0}
    if gaps:
        return next(iter(gaps)) if len(gaps) == 1 else "unresolved"
    excess = tuple(p for p in PATHS if paths[p]["tests"]["excess"]["alarm"])
    return {(): "baseline", PATHS: "both_paths",
            ("lower",): "lower_only"}.get(excess, "unresolved")


def metrics(counts):
    matrix = {y: {p: counts[y, p] for p in (*LABELS, "unresolved")} for y in LABELS}
    n = sum(counts.values())
    recall = {y: matrix[y][y] / sum(matrix[y].values()) for y in LABELS}
    return dict(n=n, accuracy=sum(matrix[y][y] for y in LABELS) / n,
                balanced_accuracy=mean(recall.values()), recall=recall,
                actual_by_prediction=matrix)


def report():
    model = fit((features(rows), y) for _, rows, y in trials(TRAIN))
    scores = {}
    for budget, rows, y in trials(TEST):
        pair = scores.setdefault(budget, {"centroid": Counter(), "statistical": Counter()})
        pair["centroid"][y, model.predict(features(rows))] += 1
        pair["statistical"][y, statistical(rows)] += 1
    return dict(synthetic=True, train_sessions=list(TRAIN), test_sessions=list(TEST),
                rate_cells=CELLS, test={b: {k: metrics(c) for k, c in pair.items()}
                                      for b, pair in scores.items()})


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
