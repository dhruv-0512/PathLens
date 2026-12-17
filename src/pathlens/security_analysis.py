"""Fixed offline synthetic endpoint experiment. No capture or file inputs."""
import json
from collections import Counter
from random import Random

from pathlens.stats import fisher, upper_tail, wilson

PATHS = ("upper", "lower")
KINDS = ("probe", "bulk", "application")
CASES = ("clean", "uniform", "class_dependent", "benign_qos",
         "application_gap", "route_mix")
BASE = .005
FAMILY = len(CASES) * len(PATHS) * 3


def endpoints(case, seed):
    """Common random draws across controls, independent sends within a case."""
    if case not in CASES:
        raise ValueError("unknown fixture")
    rng = Random(seed)
    for path in PATHS:
        for kind in KINDS:
            n = 256
            impaired = (case == "uniform" or
                        (case in ("class_dependent", "benign_qos") and kind == "bulk") or
                        (case == "application_gap" and kind == "application"))
            if case == "route_mix":
                impaired = path == "lower"
                n = 448 if impaired == (kind != "probe") else 64
            for _ in range(n):
                yield path, kind, rng.random() < (.20 if impaired else BASE)


def rate(k, n):
    return dict(lost=k, sent=n, rate=k/n, wilson95=wilson(k, n))


def test_result(p):
    adjusted = min(1., p * FAMILY)
    return dict(p=p, bonferroni_p=adjusted, alarm=adjusted <= .05)


def analyze(records):
    sent, lost = Counter(), Counter()
    for path, kind, loss in records:
        if path not in PATHS or kind not in KINDS or type(loss) is not bool:
            raise ValueError("invalid endpoint")
        sent[path, kind] += 1
        lost[path, kind] += loss

    results = {}
    for path in PATHS:
        if any(not sent[path, k] for k in KINDS):
            raise ValueError("incomplete path match")
        cells = {k: rate(lost[path, k], sent[path, k]) for k in KINDS}
        total = sum(c["sent"] for c in cells.values())
        losses = sum(c["lost"] for c in cells.values())
        tests = {"excess": test_result(upper_tail(losses, total, BASE))}
        probe = cells["probe"]
        for kind in KINDS[1:]:
            other = cells[kind]
            p = fisher(*[(c["lost"], c["sent"] - c["lost"]) for c in (other, probe)])
            tests[kind] = dict(test_result(p), minus_probe=other["rate"] - probe["rate"])
        results[path] = dict(cells=cells, tests=tests)
    return results


def report():
    trials = range(62000, 62100)
    summary = {}
    for case in CASES:
        counts = Counter()
        by_path = {p: Counter() for p in PATHS}
        for seed in trials:
            paths = analyze(endpoints(case, seed))
            for name in ("excess", "bulk", "application"):
                counts[name] += any(r["tests"][name]["alarm"] for r in paths.values())
                for path in PATHS:
                    by_path[path][name] += paths[path]["tests"][name]["alarm"]
        summary[case] = {
            "trials": len(trials), "alarms_by_path": by_path,
            "first_trial": analyze(endpoints(case, trials.start)),
            "any_path": {name: dict(alarms=k, fraction=k/len(trials),
                                    wilson95=wilson(k, len(trials)))
                         for name, k in counts.items()}}
    return dict(synthetic=True, seeds=[trials.start, trials.stop-1],
                tests_per_trial=FAMILY, cases=summary)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
