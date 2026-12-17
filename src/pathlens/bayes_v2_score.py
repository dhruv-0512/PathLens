"""Offline reliability diagnostics for frozen V2 predictions."""
from collections import defaultdict
from math import fsum, isclose
from statistics import mean

from .bayes_v2 import GROUPS, STATES


def probability(value):
    return type(value) in (int, float) and 0 <= value <= 1


def distribution(values, keys):
    return (isinstance(values, dict) and set(values) == set(keys)
            and all(map(probability, values.values()))
            and isclose(fsum(values.values()), 1, rel_tol=1e-12))


def scored_rows(data):
    """Validate before weighting. Only true faults yield location components."""
    for truth, pred in data:
        if (truth not in STATES or not isinstance(pred, dict)
                or pred.get("version") != "bayes_v2"
                or not distribution(pred.get("posterior"), STATES)
                or not probability(pred.get("fault_probability"))):
            raise ValueError("Expected a four-state label and valid V2 probabilities")
        components = []
        if truth != "healthy":
            if not distribution(pred.get("group_given_fault"), GROUPS):
                raise ValueError("Expected three normalized fault probabilities")
            components = [(g, pred["group_given_fault"][g], g == truth) for g in GROUPS]
        yield truth, pred, components


def location_score(rows, total):
    """One (weight, component vector) per eligible build, including abstentions."""
    denominator = fsum(w for w, _ in rows)
    numerator = fsum(w * fsum((p-y)**2 for _, p, y in components)
                     for w, components in rows)
    return dict(definition="multiclass_sum_per_true_fault_v1",
                numerator=numerator, denominator=denominator,
                eligible=len(rows), excluded_healthy=total-len(rows),
                brier=numerator/denominator if denominator else None)


def calibration(pairs):
    """Include abstentions. Conditional location is evaluated on true faults."""
    events = {"detection": [], "location_given_fault": []}
    scores = []
    faults = []
    for truth, prediction, components in scored_rows((y, p) for p, y in pairs):
        posterior = prediction["posterior"]
        scores.append(sum((posterior[s] - (truth == s))**2 for s in STATES))
        events["detection"].append((prediction["fault_probability"], truth != "healthy"))
        if components:
            faults.append((1, components))
            events["location_given_fault"].extend((p, y) for _, p, y in components)

    report = dict(count=len(scores), state_brier=mean(scores) if scores else None)
    for name, rows in events.items():
        bins = defaultdict(list)
        for p, outcome in rows:
            bins[min(4, int(p * 5))].append((p, outcome))
        summary = (location_score(faults, len(scores)) if name == "location_given_fault"
                   else dict(brier=mean((p-y)**2 for p, y in rows) if rows else None))
        summary["bins"] = [
            dict(bin=i, count=len(items), probability=mean(p for p, _ in items),
                 frequency=mean(y for _, y in items))
            for i, items in sorted(bins.items())]
        report[name] = summary
    return report
