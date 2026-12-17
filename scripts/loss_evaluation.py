"""Descriptive offline comparisons on grouped synthetic endpoints only."""
import json
from collections import Counter, defaultdict
from math import dist
from random import Random
from statistics import quantiles

from scripts import loss_patterns as lp
from scripts.security_analysis import BASE, analyze

DEV = range(60, 70)
STRESS = range(70, 78)
ABSTAIN = "unresolved"


def check_groups(*groups):
    sessions, draws = set(), set()
    for group in groups:
        for session in group:
            if type(session) is not int or session < 0 or session in sessions:
                raise ValueError("invalid or reused session")
            sessions.add(session)
            for seed in lp.seeds(session):
                if seed in draws:
                    raise ValueError("reused draw")
                draws.add(seed)


def score(model, rows):
    x = lp.features(rows)
    label = model.predict(x)
    z = lp.standardize(x, model.center, model.scale)
    return label, dist(z, model.centroids[label]), lp.statistical(rows)


def calibrate(model):
    """Match detector decision count on development, retaining distance ties."""
    distances = defaultdict(list)
    target = Counter()
    for budget, rows, _ in lp.trials(DEV):
        _, distance, detector = score(model, rows)
        distances[budget].append(distance)
        target[budget] += detector != ABSTAIN
    result = {}
    for budget, values in distances.items():
        k = target[budget]
        cutoff = sorted(values)[k-1] if k else -1
        result[budget] = dict(cutoff=cutoff, eligible=len(values), detector=k,
                              accepted=sum(d <= cutoff for d in values))
    return result


def ratio(k, n):
    return k / n if n else None


def metrics(pairs):
    n = len(pairs)
    decided = sum(p != ABSTAIN for y, p in pairs)
    correct = sum(y == p for y, p in pairs)
    support = Counter(y for y, p in pairs)
    hits = Counter(y for y, p in pairs if y == p)
    return dict(eligible=n, decisions=decided, abstentions=n-decided,
                coverage=ratio(decided, n), correct=correct, errors=n-correct,
                error_rate=ratio(n-correct, n), wrong_decisions=decided-correct,
                selective_accuracy=ratio(correct, decided),
                recall={y: dict(correct=hits[y], eligible=m, rate=hits[y]/m)
                        for y, m in support.items()})


def paired_interval(rows):
    """Resample whole sessions for the all-eligible accuracy difference."""
    groups = defaultdict(list)
    for session, y, a, b in rows:
        groups[session].append((a == y) - (b == y))
    clusters = [(sum(v), len(v)) for v in groups.values()]
    if len(clusters) < 2:
        return None
    rng = Random(601)
    samples = []
    for _ in range(1000):
        delta, size = zip(*rng.choices(clusters, k=len(clusters)))
        samples.append(sum(delta)/sum(size))
    cuts = quantiles(samples, n=40, method="inclusive")
    return [cuts[0], cuts[-1]]


def compare(rows):
    common = [r for r in rows if ABSTAIN not in r[2:]]

    def summarize(subset):
        return {name: metrics([(r[1], r[i]) for r in subset])
                for i, name in enumerate(("centroid", "statistical"), 2)}

    return dict(all_eligible=summarize(rows), common_decisions=summarize(common),
                common_fraction=ratio(len(common), len(rows)),
                sessions=len({r[0] for r in rows}),
                all_accuracy_centroid_minus_statistical_bootstrap95=paired_interval(rows))


def stress_trials():
    for session in STRESS:
        for seed in lp.seeds(session):
            for scenario, label in (("weak_bulk", "bulk"), ("baseline_drift", "baseline"),
                                    ("allocation_shift", "lower_only"),
                                    ("burst_clean", "baseline"), ("upper_only", None),
                                    ("dual_gap", None), ("mixed", None)):
                rng = Random(seed)
                rows = []
                for path, kind in lp.CELLS:
                    rate = BASE
                    n = 32
                    if scenario == "weak_bulk" and kind == "bulk":
                        rate = .06
                    elif scenario == "baseline_drift":
                        rate = .02 + .005 * (session - STRESS.start)
                    elif scenario == "allocation_shift":
                        n = 16 if (path == "upper") == (kind == "probe") else 48
                        rate = .20 if path == "lower" else BASE
                    elif ((scenario == "upper_only" and path == "upper") or
                          (scenario == "dual_gap" and kind != "probe") or
                          (scenario == "mixed" and (path == "lower" or kind == "bulk"))):
                        rate = .20
                    block = 4 if scenario == "burst_clean" else 1
                    for _ in range(n // block):
                        rows.extend([(path, kind, rng.random() < rate)] * block)
                yield scenario, session, label, rows


def report():
    check_groups(lp.TRAIN, DEV, lp.TEST, STRESS)
    model = lp.fit((lp.features(rows), y) for _, rows, y in lp.trials(lp.TRAIN))
    calibration = calibrate(model)
    comparisons = defaultdict(list)
    unknown = defaultdict(Counter)
    clean = Counter()

    def evaluate(name, session, y, rows, budget):
        label, distance, detector = score(model, rows)
        accepted = distance <= calibration[budget]["cutoff"]
        if y is None:
            counts = unknown[name]
            counts["eligible"] += 1
            counts["forced_known"] += 1
            counts["threshold_known"] += accepted
            counts["statistical_known"] += detector != ABSTAIN
            counts["forced_abstentions"] += 0
            counts["threshold_abstentions"] += not accepted
            counts["statistical_abstentions"] += detector == ABSTAIN
            return
        comparisons[name, "forced"].append((session, y, label, detector))
        comparisons[name, "threshold"].append(
            (session, y, label if accepted else ABSTAIN, detector))

    for session in lp.TEST:
        for budget, rows, y in lp.trials([session]):
            evaluate(budget, session, y, rows, budget)
    for name, session, y, rows in stress_trials():
        evaluate(name, session, y, rows, "first32_per_cell")
        if name == "burst_clean":
            clean["eligible"] += 1
            paths = analyze(rows)
            for kind in ("excess", "bulk", "application"):
                clean[kind] += any(r["tests"][kind]["alarm"] for r in paths.values())
    results = defaultdict(dict)
    for (name, policy), rows in comparisons.items():
        results[name][policy] = compare(rows)
    return dict(synthetic=True, train=list(lp.TRAIN), development=list(DEV),
                test=list(lp.TEST), stress=list(STRESS), calibration=calibration,
                comparisons=results, unknown_known_calls=unknown, burst_clean_alarms=clean)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, allow_nan=False))
