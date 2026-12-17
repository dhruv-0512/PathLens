"""Synthetic endpoint generator. Never hand the scenario to the estimator."""

from random import Random
from .inference import Flow, Observation


def routes(uncertainty: float, topology: str) -> list[Flow]:
    if not 0 <= uncertainty <= 0.5:
        raise ValueError("uncertainty must be in [0, .5]")
    u, v = ("entry", "lu", "ur", "exit"), ("entry", "ld", "dr", "exit")
    result = [
        Flow(name, ((p, 1 - uncertainty), (q, uncertainty)))
        for name, p, q in [("a-b-upper", u, v), ("a-b-lower", v, u)]
    ]
    if topology == "extended":
        # Additional trusted monitors at intermediate attachment points.
        for name, path in [
            ("a-u", u[:2]),
            ("a-d", v[:2]),
            ("u-b", u[2:]),
            ("d-b", v[2:]),
            ("l-r-upper", u[1:3]),
            ("l-r-lower", v[1:3]),
        ]:
            result.append(Flow(name, ((path, 1.0),)))
    return result


def draw(
    flow: Flow,
    kind: str,
    faults: list[str],
    scenario: str,
    intensity: float,
    recognition: float,
    rng: Random,
) -> Observation:
    path = rng.choices([p for p, w in flow.paths], [w for p, w in flow.paths])[0]
    hits = len(set(path).intersection(faults))
    if scenario in ("selective", "qos") and kind != "bulk":
        hits = 0
    if scenario == "aware" and kind == "probe" and rng.random() < recognition:
        hits = 0
    if scenario == "clean" or not hits:
        rate = 0.005
    else:
        rate = 1 - (1 - intensity) ** hits
    return Observation(flow, rng.random() < rate, kind)
