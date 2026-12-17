"""Fresh grouped synthetic endpoint generator for ML robustness V1."""
from dataclasses import dataclass
from itertools import product
from random import Random

from pathlens.loss_patterns import CELLS, LABELS

BASELINE = range(2000, 2054)
TRAIN_MULTI = range(2054, 2108)
DEV_BASELINE = range(2108, 2126)
DEV_MULTI = range(2126, 2144)
EVALUATION = range(2144, 2264)
BUDGET_COUNTS = {"short": 32, "full": 256}
SEEDS_START = 1_700_000
GRID = tuple(product((.045, .10, .20), (.001, .005, .01), (0., .8)))
CONDITIONS = {
    "id_iid": (.20, .005, 0.),
    "weak_iid": (.045, .005, 0.),
    "moderate_iid": (.10, .005, 0.),
    "background_shift": (.10, .02, 0.),
    "weak_correlated": (.045, .005, .8),
    "id_correlated": (.20, .005, .8),
}
EVAL_RANGES = {name: range(2144+20*i, 2164+20*i)
               for i, name in enumerate(CONDITIONS)}


def seed_pair(session):
    if type(session) is not int or session not in range(2000, 2264):
        raise ValueError("unknown robustness session")
    first = SEEDS_START + 2*(session-2000)
    return first, first+1


def validate_splits():
    groups = (BASELINE, TRAIN_MULTI, DEV_BASELINE, DEV_MULTI, EVALUATION)
    ids = [session for group in groups for session in group]
    if len(ids) != len(set(ids)) or set(ids) != set(range(2000, 2264)):
        raise ValueError("overlapping or incomplete session split")
    seeds = [seed for session in ids for seed in seed_pair(session)]
    if len(seeds) != len(set(seeds)) or set(seeds) & set(range(900000, 900260)):
        raise ValueError("overlapping seed split")
    for name, group in EVAL_RANGES.items():
        if tuple(group) != tuple(range(2144+20*list(CONDITIONS).index(name),
                                      2164+20*list(CONDITIONS).index(name))):
            raise ValueError("invalid evaluation allocation")
    return True


def _parameters(split, session):
    if split == "train_id" and session in BASELINE:
        return .20, .005, 0., "id_training"
    if split == "train_multi" and session in TRAIN_MULTI:
        return (*GRID[(session-TRAIN_MULTI.start) % len(GRID)], "multi_training")
    if split == "dev_id" and session in DEV_BASELINE:
        return .20, .005, 0., "id_development"
    if split == "dev_multi" and session in DEV_MULTI:
        return (*GRID[session-DEV_MULTI.start], "multi_development")
    if split == "held_out" and session in EVALUATION:
        for name, group in EVAL_RANGES.items():
            if session in group:
                return (*CONDITIONS[name], name)
    raise ValueError("session is outside requested split")


def _uniform_cells(seed, rho):
    rng = Random(seed)
    output = {}
    for cell in CELLS:
        previous = None
        values = []
        for _ in range(256):
            if previous is None or rng.random() >= rho:
                previous = rng.random()
            values.append(previous)
        output[cell] = values
    return output


def _elevated(label, path, kind):
    return (label == "both_paths" or label == kind or
            (label == "lower_only" and path == "lower"))


@dataclass(frozen=True)
class Trial:
    session: int
    seed: int
    condition: str
    elevated: float
    background: float
    rho: float
    label: str
    budget: str
    rows: tuple


def _draw(session, seed, elevated, background, rho, condition, budget=None):
    uniforms = _uniform_cells(seed, rho)
    for label in LABELS:
        full = []
        for path, kind in CELLS:
            threshold = elevated if _elevated(label, path, kind) else background
            full.extend((path, kind, value < threshold) for value in uniforms[path, kind])
        short = tuple(row for i, row in enumerate(full)
                      if i % 256 < BUDGET_COUNTS["short"])
        if budget in (None, "short"):
            yield Trial(session, seed, condition, elevated, background, rho,
                        label, "short", short)
        if budget in (None, "full"):
            yield Trial(session, seed, condition, elevated, background, rho,
                        label, "full", tuple(full))


def trials(split, sessions=None, budget=None):
    allowed = {"train_id": BASELINE, "train_multi": TRAIN_MULTI,
               "dev_id": DEV_BASELINE, "dev_multi": DEV_MULTI,
               "held_out": EVALUATION}
    if split not in allowed:
        raise ValueError("unknown split")
    if budget not in (None, "short", "full"):
        raise ValueError("unknown measurement budget")
    selected = tuple(allowed[split] if sessions is None else sessions)
    if not selected or len(selected) != len(set(selected)):
        raise ValueError("empty or duplicate session selection")
    parameters = [(session, *_parameters(split, session)) for session in selected]
    # Validate every requested session before emitting any trial.
    for session, elevated, background, rho, _ in parameters:
        seed_pair(session)
        if not (0 < elevated < 1 and 0 <= background < elevated and 0 <= rho < 1):
            raise ValueError("invalid synthetic rates")
    for session, elevated, background, rho, condition in parameters:
        for seed in seed_pair(session):
            yield from _draw(session, seed, elevated, background, rho, condition, budget)


def features(rows, transform="rate_z"):
    """Six endpoint rates, optionally variance-stabilized for binomial data."""
    if transform not in ("rate_z", "anscombe_z"):
        raise ValueError("unknown feature transform")
    values = []
    for cell in CELLS:
        selected = [loss for path, kind, loss in rows if (path, kind) == cell]
        if not selected or any(type(loss) is not bool for loss in selected):
            raise ValueError("missing or invalid endpoint cell")
        n, k = len(selected), sum(selected)
        if transform == "rate_z":
            values.append(k/n)
        else:
            # Anscombe's binomial variance-stabilizing transform with smoothing.
            from math import asin, sqrt
            values.append(2*asin(sqrt((k+3/8)/(n+3/4))))
    return tuple(values)

