"""Opt-in diamond group localization from calibrated diagnostic endpoints."""

BASE, BAD = 0.005, 0.25
MIDPOINT = (BASE + BAD) / 2
TOL = 1e-10


def _decision(ties, reason):
    return dict(group_ties=ties, group_choice=None if reason else ties[0],
                localization_abstain=reason)


def _path_rate(rates):
    # Classify each path independently. Both above threshold implies shared.
    boundary = [b for b, r in rates.items() if abs(r - MIDPOINT) <= TOL]
    high = [b for b, r in rates.items() if r - MIDPOINT > TOL]
    if boundary:
        possible = high or boundary
        if len(high) + len(boundary) == 2:
            possible = ["shared", *possible]
        return _decision(possible, "threshold tie")
    if not high:
        return _decision([], "below threshold")
    return _decision(["shared"] if len(high) == 2 else high, None)


def _weighted_ls(rates, sent):
    # Minimize packet-count weighted squared residuals under one fault.
    errors = {
        group: sum(sent[b] * (r - (BAD if group in ("shared", b) else BASE))**2
                   for b, r in rates.items())
        for group in ("shared", "upper", "lower")
    }
    best = min(errors.values())
    ties = [g for g, error in errors.items() if error - best <= TOL]
    return dict(_decision(ties, "tied groups" if len(ties) > 1 else None),
                weighted_sse=errors)


class RateBaselines:
    """Feed identical (branch, lost) pairs to both rules at each prefix."""

    def __init__(self):
        self._sent = dict(upper=0, lower=0)
        self._lost = self._sent.copy()

    def update(self, branch: str, lost: bool):
        if branch not in self._sent or type(lost) is not bool:
            raise ValueError("Expected calibrated branch and boolean loss")
        self._sent[branch] += 1
        self._lost[branch] += lost

    def predict(self):
        rates = {b: self._lost[b] / n if n else None for b, n in self._sent.items()}
        if not any(self._sent.values()):
            reason = "no observations"
        elif not all(self._sent.values()):
            reason = "missing branch"
        elif not any(self._lost.values()):
            reason = "no losses"
        else:
            reason = None
        return dict(sent=self._sent.copy(), lost=self._lost.copy(), rates=rates,
                    path_rate_v1=_decision([], reason) if reason else _path_rate(rates),
                    weighted_ls_v1=_decision([], reason) if reason else
                    _weighted_ls(rates, self._sent))
