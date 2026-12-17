"""Pure endpoint inference. No experiment configuration or fault ledger access."""

from dataclasses import dataclass
from math import log, log1p, exp
from statistics import NormalDist
from typing import Iterable

PathMix = tuple[tuple[tuple[str, ...], float], ...]


@dataclass(frozen=True)
class Flow:
    name: str
    paths: PathMix
    evidence: str = "declared routing prior"

    def __post_init__(self) -> None:
        if (
            any(not p or not 0 <= w <= 1 for p, w in self.paths)
            or abs(sum(w for _, w in self.paths) - 1) > 1e-9
        ):
            raise ValueError("Invalid path distribution")

    def exposure(self, link: str) -> float:
        return sum(w for path, w in self.paths if link in path)


@dataclass(frozen=True)
class Observation:
    flow: Flow
    lost: bool
    kind: str


def entropy(p: float) -> float:
    return -p * log(p) - (1 - p) * log1p(-p) if 0 < p < 1 else 0.0


class Model:
    """Exactly one degraded link. New independent flow for each draw."""

    def __init__(self, flows: list[Flow], bad: float = 0.25, base: float = 0.005):
        if not 0 < base < bad < 1 or not flows:
            raise ValueError("Require flows and 0 < baseline < impaired < 1")
        self.links = sorted({k for f in flows for p, w in f.paths if w for k in p})
        self.rates = {
            f: {k: base + (bad - base) * f.exposure(k) for k in self.links}
            for f in flows
        }
        columns = {}
        for k in self.links:
            columns.setdefault(tuple(self.rates[f][k] for f in flows), []).append(k)
        self.ambiguity = [group for group in columns.values() if len(group) > 1]
        self.logp = dict.fromkeys(self.links, 0.0)
        self.votes = self.logp.copy()
        self.counts = {f: [0, 0] for f in flows}

    def update(self, obs: Observation) -> None:
        f = obs.flow
        self.counts[f][0] += 1
        self.counts[f][1] += obs.lost
        for k, p in self.rates[f].items():
            self.logp[k] += log(p) if obs.lost else log1p(-p)
            self.votes[k] += obs.lost * f.exposure(k)

    def posterior(self) -> dict[str, float]:
        peak = max(self.logp.values())
        weights = {k: exp(v - peak) for k, v in self.logp.items()}
        total = sum(weights.values())
        return {k: v / total for k, v in weights.items()}

    def gain(self, flow: Flow, prior: dict[str, float]) -> float:
        rates = self.rates[flow]
        return entropy(sum(prior[k] * p for k, p in rates.items())) - sum(
            prior[k] * entropy(p) for k, p in rates.items()
        )

    def predict(self) -> dict:
        rates = {f: l / n for f, (n, l) in self.counts.items() if n}
        worst = max(rates.values(), default=0)
        naive = {
            k: sum(f.exposure(k) for f, v in rates.items() if v == worst)
            for k in self.links
        }
        results = {}
        for method, scores in (
            ("naive", naive),
            ("vote", self.votes),
            ("bayes", self.posterior()),
        ):
            order = sorted(scores, key=scores.get, reverse=True)
            tied = [k for k in order if abs(scores[k] - scores[order[0]]) < 1e-10]
            reason = (
                "no losses" if not worst else "tied suspects" if len(tied) > 1 else None
            )
            results[method] = dict(
                order=order, scores=scores.copy(), tied=tied, abstain=reason,
                equivalent_links=self.ambiguity
            )
        return results


def assess(
    rows: Iterable[Observation], family: int = 1, baseline: float = 0.005
) -> dict:
    """Compare two classes within identical declared path mixtures."""
    from .stats import fisher, upper_tail, wilson

    groups = {}
    for row in rows:
        counts = groups.setdefault(tuple(sorted((p, w) for p, w in row.flow.paths if w)), {}).setdefault(row.kind, [0, 0])
        counts[int(row.lost)] += 1
    alpha = 0.05 / max(1, 2 * len(groups) * family)
    tests = []
    for paths, classes in groups.items():
        if len(classes) != 2 or min(map(sum, classes.values())) < 10:
            continue
        a, b = sorted(classes)
        x, y = classes[a], classes[b]
        n, m = sum(x), sum(y)
        p = fisher(x, y)
        pooled = (x[1] + y[1]) / (n + m)
        uniform = upper_tail(x[1] + y[1], n + m, baseline)
        z = NormalDist().inv_cdf(1 - alpha / 2)
        ci = {k: wilson(v[1], sum(v), alpha / 2) for k, v in classes.items()}
        tests.append(
            dict(
                paths=paths,
                counts=classes,
                p=p,
                shared_p=uniform,
                intervals=ci,
                difference=x[1] / n - y[1] / m,
                approximate_mde=(z + 0.842)
                * (pooled * (1 - pooled) * (1 / n + 1 / m)) ** 0.5 if 0 < pooled < 1 else None,
            )
        )
    label = "insufficient evidence"
    if any(t["shared_p"] < alpha for t in tests):
        label = "uniform degradation"
    if any(t["p"] < alpha for t in tests):
        label = (
            "probe/application inconsistency"
            if any("application" in t["counts"] and t["p"] < alpha for t in tests)
            else "class-dependent degradation"
        )
    return dict(
        label=label,
        tests=tests,
        alpha=alpha,
        limitations="QoS, routing drift and correlated loss can mimic selection. Intent unknown.",
    )
