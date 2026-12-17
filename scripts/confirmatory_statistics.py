"""Offline paired-difference sensitivities. No confirmatory decision defaults."""
from collections import Counter
from math import lcm
from random import Random
from statistics import mean

from .confirmatory_evidence import require


def validate_choices(options):
    # Only configurations consistent with the current candidate endpoint.
    allowed = dict(endpoint=("v2_coverage_minus_uniform_equal_fault_64",),
                   exclusions=("require_all", "verified_whole_builds"),
                   missing_strata=("inconclusive",),
                   method=("session_sign_flip", "session_percentile"),
                   population=("complete_sessions", "available_pairs"),
                   disagreement=("inconclusive",),
                   secondary=("descriptive", "pooled_holm_sensitivity"))
    require(type(options) is dict and set(options) == set(allowed) | {"minimum_sessions"},
            "Statistical choices required")
    for key, values in allowed.items():
        require(options[key] in values, f"Unsupported choice {key}")
    minimum = options["minimum_sessions"]
    require(type(minimum) is int and 2 <= minimum <= 12, "Invalid session minimum")
    require(options["exclusions"] != "require_all" or minimum == 12,
            "Complete design requires twelve sessions")


def flip_p(net):
    """Exact two-sided tail, including ties, for integer session contributions."""
    totals = Counter({0: 1})
    for value in net:
        updated = Counter()
        for total, count in totals.items():
            updated[total+value] += count
            updated[total-value] += count
        totals = updated
    observed = abs(sum(net))
    return sum(n for x, n in totals.items() if abs(x) >= observed)/2**len(net)


def clustered(cells):
    """Each session contains three (net hits, pair count) cells in fault order."""
    def combine(sample):
        return [(sum(x for x, _ in group), sum(n for _, n in group))
                for group in zip(*sample)]

    totals = combine(cells)
    if len(cells) < 2 or not all(n for _, n in totals):
        return None
    scale = lcm(*(n for _, n in totals))
    net = [sum(x*(scale//n) for (x, _), (_, n) in zip(row, totals)) for row in cells]
    rng = Random(783401)
    draws = []
    for _ in range(50000):
        sample = combine(rng.choices(cells, k=len(cells)))
        if all(n for _, n in sample):
            draws.append(sum(x/n for x, n in sample)/3)
    interval = None
    if len(draws) == 50000:
        draws.sort()
        interval = [draws[1249], draws[48749]]
    return dict(difference=sum(net)/(3*scale), sessions=len(cells), sign_flip_p=flip_p(net),
                percentile95=interval, undefined_draws=50000-len(draws), draws=50000, seed=783401)


def simulate(*, trials, seed, discordance, effect, correlation, drop, win_drop,
             minimum_sessions, alpha):
    """Illustrative complete-session flip rejection frequencies, including attrition."""
    if not (type(trials) is int and trials > 0 and type(seed) is int
            and abs(effect) <= discordance <= 1 and 0 <= correlation <= 1
            and 0 <= drop <= 1 and 0 <= win_drop <= 1 and 0 < alpha < 1
            and type(minimum_sessions) is int and 2 <= minimum_sessions <= 12):
        raise ValueError("Invalid scenario")
    scenario = locals().copy()
    rng = Random(seed)

    def pair():
        u = rng.random()
        return 1 if u < (discordance+effect)/2 else -1 if u < discordance else 0

    retained = []
    rejected = eligible = 0
    for _ in range(trials):
        net = []
        for _ in range(12):
            common = pair()
            values = [common if rng.random() < correlation**.5 else pair() for _ in range(30)]
            missing = [rng.random() < (win_drop if x == 1 else drop) for x in values]
            if not any(missing):
                net.append(sum(values))
        retained.append(len(net))
        if len(net) >= minimum_sessions:
            eligible += 1
            rejected += flip_p(net) <= alpha
    return dict(scenario=scenario, eligible=eligible, rejected=rejected,
                rejection_fraction=rejected/trials, mean_complete=mean(retained))
