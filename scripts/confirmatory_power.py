"""Synthetic operating characteristics for the proposed all-480 decision."""
import json
from random import Random
from .confirmatory_statistics import flip_p


def assess(trials=1000):
    import numpy as np
    # Same bootstrap indices for every simulated study, as in clustered().
    bootstrap = Random(783401)
    weights = np.array([np.bincount(bootstrap.choices(range(12), k=12), minlength=12)
                        for _ in range(50000)], dtype=np.int16)
    rng = np.random.default_rng(783402)
    scenarios = []
    for effects in ((0.,0.,0.), (-.1,0.,.1), (.1,.1,.1), (0.,.1,.2)):
        for rho in (0.,.05,.2):
            # Shared uniform per session, independent refresh per pair.
            # rho is the correlation for pairs with identical marginals.
            shape = (trials,12,3,10)
            u = np.where(rng.random(shape) < rho**.5,
                         rng.random((trials,12,1,1)), rng.random(shape))
            threshold = (.4+np.array(effects)[:,None])/2
            net = np.where(u<threshold,1,np.where(u<.4,-1,0)).sum(axis=(2,3))
            positive = tested = 0
            for row in net:
                if flip_p(row.tolist()) <= .05:
                    tested += 1
                    if row.sum() > 0:
                        positive += int(np.count_nonzero(weights @ row.astype(np.int16) <= 0) < 1250)
            scenarios.append(dict(effects=effects, rho=rho, two_sided_rejections=tested,
                                  positive_decisions=positive, fraction=positive/trials,
                                  with_independent_failure={str(p):positive/trials*(1-p)**480
                                                            for p in (.001,.005,.01)}))
    return dict(synthetic=True, trials=trials, discordance=.4, seed=783402,
                bootstrap_seed=783401, draws=50000, scenarios=scenarios)


if __name__ == '__main__':
    print(json.dumps(assess(),indent=2))
