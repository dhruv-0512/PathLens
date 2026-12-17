"""Design template and sensitivity only. No collection, namespace or networking code."""
import json
from collections import Counter
from itertools import permutations
from math import comb

POLICIES = ["uniform", "random", "adaptive", "joint_v1", "coverage_v1"]
STATES = ["healthy", "upper", "lower", "shared"]


def orders():
    base = (0, 1, 4, 2, 3)
    rows = [[POLICIES[(x+i) % 5] for x in seq]
            for seq in (base, base[::-1]) for i in range(5)]
    for column in zip(*rows):
        if Counter(column) != Counter({k:2 for k in POLICIES}):
            raise ValueError("Position imbalance")
    if Counter((a,b) for row in rows for a,b in zip(row, row[1:])) != Counter(
            {pair:2 for pair in permutations(POLICIES,2)}):
        raise ValueError("Carryover imbalance")
    return rows


def power(n, discordance, difference=.1):
    """Independent pairs, two-sided exact McNemar, alpha .05."""
    def mass(n, p):
        return [comb(n,k)*p**k*(1-p)**(n-k) for k in range(n+1)]

    result = 0.
    for m, prob in enumerate(mass(n, discordance)):
        alt = mass(m, .5+difference/(2*discordance))
        tail = 0
        for i in range(m//2+1):
            tail += comb(m,i)
            if 40*tail > 2**m:
                break
            result += prob*(alt[i]+alt[m-i])
    return result


def design():
    return dict(status="proposal only", blocks=12, per_block=40, builds=480,
                states=STATES, order_templates_per_state=orders(), exposures_per_policy=64,
                batch=8, checkpoints=[8,16,32,64], active_percent=25,
                methods=["naive","vote","bayes","bayes_v2","path_rate_v1","weighted_ls_v1"],
                primary="bayes_v2 group accuracy at 64, coverage_v1 minus uniform, faults only",
                intervention_schedule="Private shuffle of state x order per session, not drawn",
                power_assumptions=dict(n_faults=360, difference=.10, alpha=.05,
                                       independent_pairs=True),
                power_by_discordance={str(d):power(360,d) for d in (.2,.25,.35,.4)})


if __name__ == "__main__":
    print(json.dumps(design(),indent=2))
