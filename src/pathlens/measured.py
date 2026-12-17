"""Endpoint-only M4–M6. No file access, intervention parameters or evaluation."""
from contextlib import nullcontext
from collections import Counter, defaultdict, deque
from random import Random
from statistics import mean
from time import perf_counter_ns

from .batch_planning import MIN_PER_BRANCH, plan_batch
from .bayes_v2 import BayesV2
from .rate_baselines import RateBaselines
from .inference import Flow, Model, Observation
from .planning import select
from .stats import wilson

PATHS = {"upper": ("entry", "lu", "ur", "exit"),
         "lower": ("entry", "ld", "dr", "exit")}
GROUPS = {"shared": ("entry", "exit"), "upper": ("lu", "ur"), "lower": ("ld", "dr")}
POLICIES = ("uniform", "random", "adaptive")
BATCH_POLICIES = (*POLICIES, *MIN_PER_BRANCH)
BUDGETS = (8, 16, 32, 64)


def calibrate(baseline, upper_block, lower_block):
    """Use only pre-diagnostic controls. Require unambiguous repeated tuples."""
    counts = []
    for rows in (baseline, upper_block, lower_block):
        acc = defaultdict(list)
        for row in rows:
            acc[row["sport"]].append(row["lost"])
        counts.append(acc)
    ports = Counter(r["sport"] for r in baseline)
    if not ports or min(ports.values()) < 3 or any(
        Counter(r["sport"] for r in phase) != ports for phase in (upper_block, lower_block)
    ):
        raise ValueError("Incomplete calibration")
    labels = {}
    for port in ports:
        clean, up, down = (c[port] for c in counts)
        if any(clean) or not ((all(up) and not any(down)) or (all(down) and not any(up))):
            raise ValueError("Ambiguous calibration")
        labels[port] = "upper" if all(up) else "lower"
    if set(labels.values()) != set(PATHS):
        raise ValueError("No path diversity")
    return labels


def features(rows):
    """Allowlist only observable values. No experiment IDs, seeds, roles or targets."""
    result = {}
    for branch in PATHS:
        samples = [r for r in rows if r["branch"] == branch]
        delays = [r["delay_ns"] / 1e6 for r in samples if r.get("delay_ns") is not None]
        classes = {}
        for kind in sorted({r["kind"] for r in samples}):
            selected = [r for r in samples if r["kind"] == kind]
            classes[kind] = dict(sent=len(selected), lost=sum(r["lost"] for r in selected))
        result[branch] = dict(sent=len(samples), lost=sum(r["lost"] for r in samples),
                              by_class=classes, mean_delay_ms=mean(delays) if delays else None)
    return result


def summarize(model):
    result = {}
    for name, pred in model.predict().items():
        scores = {group: sum(pred["scores"][k] for k in links)
                  for group, links in GROUPS.items()}
        # Equal multiplicity within each group. Keep vote counts on their original scale.
        if name != "bayes":
            scores = {g: s/2 for g, s in scores.items()}
        tied = [g for g, s in scores.items() if abs(s-max(scores.values())) < 1e-10]
        choice = tied[0] if len(tied) == 1 and pred["abstain"] != "no losses" else None
        result[name] = dict(link=pred, group_scores=scores, group_choice=choice,
                            group_ties=tied)
    return result


class Session:
    """A policy receives only prior observations, never the future packet pool."""
    def __init__(self, policy, seed):
        self.flows = [Flow(k, ((v, 1.),), "endpoint calibration") for k, v in PATHS.items()]
        self.model = Model(self.flows)
        self.policy = policy
        self.rng = Random(seed)
        self.rows = []
        self.plan_ns = self.update_ns = 0

    def plan(self, size):
        start = perf_counter_ns()
        if self.policy in MIN_PER_BRANCH:
            names = plan_batch(self.policy, self.model, self.flows, size, self.rng)
        else:
            names = [select(self.policy, self.model, self.flows, len(self.rows)+i, self.rng).name
                     for i in range(size)]
        self.plan_ns += perf_counter_ns() - start
        return names

    def observe(self, rows):
        start = perf_counter_ns()
        for row in rows:
            if type(row["lost"]) is not bool:
                raise ValueError("Invalid outcome")
            flow = next(f for f in self.flows if f.name == row["branch"])
            self.model.update(Observation(flow, row["lost"], row["kind"]))
            self.rows.append(row)
        self.update_ns += perf_counter_ns() - start

    def snapshot(self):
        start = perf_counter_ns()
        predictions = summarize(self.model)
        return dict(predictions=predictions, planner_ns=self.plan_ns, update_ns=self.update_ns,
                    ranking_ns=perf_counter_ns()-start, features=features(self.rows))


class ComparisonSession(Session):
    """Only the original single-fault Model drives plan(). V2 estimates only."""

    def __init__(self, policy, seed):
        super().__init__(policy, seed)
        self.v2 = BayesV2()
        self.rates = RateBaselines()

    def observe(self, rows, *, timer=nullcontext):
        rows = list(rows)
        for row in rows:
            if (set(row) != {"branch", "kind", "lost"} or row["kind"] != "probe"
                    or row["branch"] not in PATHS or type(row["lost"]) is not bool):
                raise ValueError("Expected diagnostic endpoints only")
        with timer("update-v1"):
            super().observe(rows)
        start = perf_counter_ns()
        for name, estimator in (("v2", self.v2), ("rates", self.rates)):
            with timer("update-"+name):
                for row in rows:
                    estimator.update(row["branch"], row["lost"])
        self.update_ns += perf_counter_ns() - start

    def snapshot(self, *, timer=nullcontext):
        with timer("rank-v1"):
            snap = super().snapshot()
        start = perf_counter_ns()
        with timer("rank-v2"):
            v2 = self.v2.predict()
        with timer("rank-rates"):
            rates = self.rates.predict()
        predictions = snap["predictions"]
        predictions.update(bayes_v2=v2,
                           path_rate_v1=rates["path_rate_v1"],
                           weighted_ls_v1=rates["weighted_ls_v1"])
        for pred in predictions.values():
            # Every exposure class contains two observationally identical links.
            pred["compatible_links"] = list(GROUPS.get(pred["group_choice"], ()))
            pred["exact_choice"] = None
        snap["ranking_ns"] += perf_counter_ns() - start
        snap["planner_model"] = ("none" if self.policy in ("recorded", "random", "uniform")
                                 else "single_fault_v1")
        return snap


def endpoint_rows(rows, labels):
    return [dict(branch=labels[r["sport"]], kind=r["kind"], lost=r["lost"],
                 delay_ns=r.get("delay_ns")) for r in rows]


def replay(rows, seed=42):
    """Finite FIFO replay. No reuse, replacement, future-outcome lookup or imputation."""
    result = {}
    for policy in ("recorded", *BATCH_POLICIES):
        session = ComparisonSession(policy, seed)
        pools = {k: deque(r for r in rows if r["branch"] == k) for k in PATHS}
        snapshots = {}
        observed = []
        size = 8 if policy in MIN_PER_BRANCH else 1
        while len(session.rows) + size <= len(rows):
            if policy == "recorded":
                batch = [rows[len(session.rows)]]
            else:
                plan = session.plan(size)
                if any(len(pools[b]) < n for b, n in Counter(plan).items()):
                    break
                batch = [pools[b].popleft() for b in plan]
            session.observe([{k: r[k] for k in ("branch", "kind", "lost")} for r in batch])
            observed.extend(batch)
            end = len(session.rows)
            if end in (*BUDGETS, 128, 256, len(rows)):
                snapshots[str(end)] = session.snapshot()
                snapshots[str(end)]["features"] = features(observed)
        result[policy] = dict(consumed=len(session.rows), batch_size=size, snapshots=snapshots)
    return result


def loss_summary(rows):
    n = len(rows)
    k = sum(r["lost"] for r in rows)
    return dict(sent=n, lost=k, rate=k/n, wilson95=wilson(k, n))
