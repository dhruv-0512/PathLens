"""Diamond endpoint inference under independent Bernoulli loss."""
from math import exp, fsum, isclose, isfinite, log, log1p

GROUPS = ("shared", "upper", "lower")
STATES = ("healthy", *GROUPS)


def _normalize(log_weights):
    peak = max(log_weights.values())
    weights = {k: exp(v - peak) for k, v in log_weights.items()}
    total = fsum(weights.values())
    return {k: v / total for k, v in weights.items()}


class BayesV2:
    """Equal prior odds of healthy vs fault, then uniform fault location.

    Rates are fixed model assumptions. Each update takes a calibrated branch
    and a diagnostic loss flag. Counts suffice for any observation order.
    """

    def __init__(self, *, priors=None, base=0.005, bad=0.25):
        if priors is None:
            priors = dict(healthy=0.5, shared=1/6, upper=1/6, lower=1/6)
        if (set(priors) != set(STATES)
                or any(not isfinite(p) or not 0 < p < 1 for p in priors.values())
                or not isclose(fsum(priors.values()), 1, rel_tol=1e-12)):
            raise ValueError("Require positive normalized priors for all four states")
        if not 0 < base < bad < 1:
            raise ValueError("Require 0 < base < bad < 1")
        self._priors = dict(priors)
        self._base, self._bad = base, bad
        self._sent = dict(upper=0, lower=0)
        self._lost = self._sent.copy()

    def update(self, branch: str, lost: bool):
        if branch not in self._sent or type(lost) is not bool:
            raise ValueError("Expected calibrated branch and boolean loss")
        self._sent[branch] += 1
        self._lost[branch] += lost

    def predict(self):
        # Cancel the common healthy likelihood. Shared affects both branches.
        loss = log(self._bad) - log(self._base)
        success = log1p(-self._bad) - log1p(-self._base)
        ratios = {b: n * loss + (self._sent[b] - n) * success
                  for b, n in self._lost.items()}
        ratios["shared"] = fsum(ratios.values())
        weights = {s: log(self._priors[s]) + ratios.get(s, 0) for s in STATES}
        posterior = _normalize(weights)
        # Normalize independently even when total fault mass underflows.
        conditional = _normalize({g: weights[g] for g in GROUPS})
        fault = fsum(posterior[g] for g in GROUPS)
        peak = max(conditional.values())
        ties = [g for g, p in conditional.items() if abs(p - peak) < 1e-10]

        detection = choice = None
        if not any(self._sent.values()):
            reason = "no observations"
        elif abs(fault - posterior["healthy"]) < 1e-10:
            reason = "detection tie"
        elif fault < posterior["healthy"]:
            detection, reason = "healthy", "healthy"
        else:
            detection = "fault"
            if not all(self._sent.values()):
                reason = "missing branch"
            elif not any(self._lost.values()):
                reason = "no losses"
            elif len(ties) > 1:
                reason = "tied groups"
            else:
                choice, reason = ties[0], None

        return dict(version="bayes_v2", priors=self._priors.copy(),
                    base=self._base, bad=self._bad, sent=self._sent.copy(),
                    lost=self._lost.copy(), posterior=posterior,
                    fault_probability=fault, detection=detection,
                    group_given_fault=conditional, group_ties=ties,
                    group_choice=choice, localization_abstain=reason)
