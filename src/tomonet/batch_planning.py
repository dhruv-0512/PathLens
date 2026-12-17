"""Eight-probe designs for two calibrated flows under the endpoint Model."""
from math import comb, fsum, log

SIZE = 8
MIN_PER_BRANCH = {"joint_v1": 0, "coverage_v1": 1}


def _counts(n, p):
    return [comb(n, k) * p**k * (1-p)**(n-k) for k in range(n+1)]


def batch_gains(model, flows):
    """Mutual information in nats indexed by number sent on the first flow.

    Given the link, the two loss counts are independent binomials and
    sufficient for the ordered outcomes. Freeze the posterior for all splits.
    """
    first, second = flows
    prior = model.posterior()
    gains = []
    for n in range(SIZE + 1):
        distributions = []
        for link, weight in prior.items():
            if weight:
                a = _counts(n, model.rates[first][link])
                b = _counts(SIZE-n, model.rates[second][link])
                distributions.append((weight, [x*y for x in a for y in b]))
        terms = []
        for i in range((n+1)*(SIZE-n+1)):
            marginal = fsum(w * probs[i] for w, probs in distributions)
            if marginal:
                terms.extend(w * probs[i] * (log(probs[i]) - log(marginal))
                             for w, probs in distributions if probs[i])
        gains.append(fsum(terms))
    return gains


def plan_batch(policy, model, flows, size, rng):
    if size != SIZE:
        raise ValueError("Batch policies require exactly eight probes")
    floor = MIN_PER_BRANCH[policy]
    gains = batch_gains(model, flows)
    allowed = range(floor, SIZE-floor+1)
    best = max(gains[i] for i in allowed)
    # Prefer balance within numerical ties, then break mirror ties by seed.
    tied = [i for i in allowed if best - gains[i] <= 1e-12]
    rng.shuffle(tied)
    n = min(tied, key=lambda i: abs(2*i - SIZE))
    names = [flows[0].name]*n + [flows[1].name]*(SIZE-n)
    rng.shuffle(names)
    return names
