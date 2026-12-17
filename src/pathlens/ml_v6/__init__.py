"""Grouped offline synthetic endpoints. See docs/V6_ML_PROTOCOL.md."""
from dataclasses import dataclass
from random import Random

from pathlens.loss_patterns import CELLS, LABELS, features
from pathlens.security_analysis import BASE

TRAIN = range(1000, 1040)
DEV = range(1040, 1050)
HELD = range(1050, 1130)
_SPLITS = {"train": TRAIN, "development": DEV, "held_out": HELD}


def seeds(session):
    if type(session) is not int or not 1000 <= session < 1130:
        raise ValueError("unknown V6 session")
    first = 900000 + 2 * (session - 1000)
    return first, first + 1


def validate_groups(train, development, held_out):
    """Allow subsets, but never reassign a reserved session."""
    seen = set()
    draws = set()
    for group, reserved in zip((train, development, held_out), (TRAIN, DEV, HELD)):
        for session in group:
            pair = seeds(session)
            if session not in reserved or session in seen:
                raise ValueError("misplaced or duplicate session")
            seen.add(session)
            for seed in pair:
                if seed in draws or seed in range(73000, 73156) or seed in range(62000, 62100):
                    raise ValueError("reused seed")
                draws.add(seed)


def condition(session):
    seeds(session)
    if session < 1070:
        return "id"
    if session < 1090:
        return "weak"
    if session < 1110:
        return "burst"
    return "route_mix"


@dataclass(frozen=True)
class Trial:
    session: int
    seed: int
    condition: str
    budget: str
    label: str
    rows: tuple

    @property
    def x(self):
        return features(self.rows)


def _uniforms(case, seed):
    rng = Random(seed)
    for path, kind in CELLS:
        n = 256
        if case == "route_mix":
            n = 448 if (path == "upper") == (kind == "probe") else 64
        for i in range(n):
            if not i or case != "burst" or rng.random() >= .8:
                value = rng.random()
            yield path, kind, value, i < n // 8


def _paired(case, seed):
    draws = tuple(_uniforms(case, seed))
    elevated = .045 if case == "weak" else .20
    for label in LABELS:
        full, short = [], []
        for path, kind, value, prefix in draws:
            impaired = (label == "both_paths" or label == kind or
                        (label == "lower_only" and path == "lower"))
            row = path, kind, value < (elevated if impaired else BASE)
            full.append(row)
            if prefix:
                short.append(row)
        yield label, "short", tuple(short)
        yield label, "full", tuple(full)


def trials(split, sessions=None):
    """Validate the entire selection before yielding any complete draw pairs."""
    if split not in _SPLITS:
        raise ValueError("unknown split")
    selected = tuple(_SPLITS[split] if sessions is None else sessions)
    if not selected:
        raise ValueError("empty selection")
    validate_groups(*(selected if name == split else group
                      for name, group in _SPLITS.items()))
    for session in selected:
        case = condition(session)
        for seed in seeds(session):
            for label, budget, rows in _paired(case, seed):
                yield Trial(session, seed, case, budget, label, rows)
