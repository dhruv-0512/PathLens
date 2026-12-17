"""Offline proposal fixture. Run from the repository with -m scripts.confirmatory_dry_run."""
import argparse
import json
from collections import Counter
from copy import deepcopy
from functools import cache
from hashlib import sha256
from itertools import cycle, product
from pathlib import Path
from random import Random

from pathlens.lab.udp import plans
from pathlens.lab.timing import span
from pathlens.measured import PATHS, Session, calibrate
from pathlens.offline_comparison import predict
from .confirmatory_evidence import audit_measured, decode, match, read, read_bytes, require
from .confirmatory_design import POLICIES, STATES, design, orders

STREAMS = ("order", "endpoint", "policy")
CELLS = list(product(STATES, range(10)))


def digest(*parts):
    return sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def schedule(seeds):
    if (type(seeds) is not dict or set(seeds) != set(STREAMS)
            or any(type(s) is not int or s < 0 for s in seeds.values())
            or len(set(seeds.values())) != 3):
        raise ValueError("Supply three distinct nonnegative fixture seeds")
    builds, ledger = [], {}
    templates = orders()
    for session in range(12):
        cells = CELLS.copy()
        Random(digest("order", seeds["order"], session)).shuffle(cells)
        for slot, (condition, index) in enumerate(cells):
            key = f"s{session:02d}-{slot:02d}"
            ledger[key] = dict(condition=condition, percent=0 if condition == "healthy" else 25)
            builds.append(dict(id=key, session=session, order=templates[index].copy(),
                               endpoint=digest("endpoint", seeds["endpoint"], key),
                               policy=digest("policy", seeds["policy"], key)))
    return builds, ledger


def validate(builds, ledger, seeds):
    match((builds, ledger), schedule(seeds), "Schedule differs from seeded replay")
    templates = orders()
    if len(builds) != 480 or len(ledger) != 480:
        raise ValueError("Incomplete schedule")
    if {b["id"] for b in builds} != set(ledger):
        raise ValueError("Assignment keys differ")
    for session in range(12):
        block = builds[40*session:40*(session+1)]
        cells = [(ledger[b["id"]]["condition"], templates.index(b["order"])) for b in block]
        if Counter(cells) != Counter(CELLS):
            raise ValueError("Unbalanced session")
    ports = {frozenset(r["sport"] for r in plans(b["endpoint"], 32, 1)) for b in builds}
    if len(ports) != 480:
        raise ValueError("Reused flow set")


def controls(rows, mapping):
    return [[dict(sport=r["sport"], lost=mapping[r["sport"]] == blocked)
             for r in rows] for blocked in (None, "upper", "lower")]


def fixture(seed, condition):
    """Only the synthetic endpoint owns the intervention and simulated routes."""
    rows = plans(seed, 32, 4)
    rng = Random(digest(seed, "routes"))
    mapping = {r["sport"]: rng.choice(tuple(PATHS)) for r in rows[:32]}
    draws = Random(digest(seed, "diagnostics"))

    def capture(ports):
        return [draws.random() < (.25 if condition in ("shared", mapping[p]) else .005)
                for p in ports]

    return controls(rows, mapping), capture, lambda: controls(rows, mapping)


def controller(build, pre, capture, post, trace, timings=None):
    expected = [r["sport"] for r in plans(build["endpoint"], 32, 4)]

    def check(windows):
        if (type(windows) is not list or len(windows) != 3
                or any(type(w) is not list or [r["sport"] for r in w] != expected for w in windows)
                or any(set(r) != {"sport", "lost"} or type(r["sport"]) is not int
                       for w in windows for r in w)):
            raise ValueError("Invalid control schedule")
        if any(type(r["lost"]) is not bool for w in windows for r in w):
            raise ValueError("Invalid control outcome")
        return calibrate(*windows)

    trace["pre"] = pre
    labels = check(pre)
    packets = plans(build["endpoint"], 8, 1)
    frozen = {}
    for policy in build["order"]:
        pools = {b: cycle(sorted(p for p in labels if labels[p] == b)) for b in PATHS}
        session = Session(policy, build["policy"])
        batches = trace[policy] = []
        for index in range(8):
            with span(timings, f"plan-{policy}-{index}"):
                branches = session.plan(8)
            ports = [next(pools[b]) for b in branches]
            batch = dict(ports=ports)
            batches.append(batch)
            losses = batch["lost"] = capture(ports)
            if type(losses) is not list or len(losses) != 8 or any(type(x) is not bool for x in losses):
                raise ValueError("Incomplete capture")
            with span(timings, f"observe-{policy}-{index}"):
                session.observe([dict(branch=labels[p], kind="probe", lost=x)
                                 for p, x in zip(ports, losses)])
        frozen[policy], _ = predict(policy, session.rows, build["policy"], timings=timings)
    trace["post"] = post()
    if check(trace["post"]) != labels:
        raise ValueError("Unstable calibration")
    return dict(batch_template=[[p["offset_ms"], p["size"]] for p in packets],
                predictions=frozen)


def write(path, data):
    with path.open("x") as file:
        json.dump(data, file, sort_keys=True, allow_nan=False)


def attempt(root, build, source):
    folder = root / build["id"]
    folder.mkdir()
    write(folder / "started.json", build)
    write(folder / "evidence.json", dict(schema="synthetic-v2", build_id=build["id"]))
    trace = {}
    try:
        result = controller(build, *source, trace)
    except ValueError as error:
        result = dict(technical_failure=str(error))
    finally:
        write(folder / "trace.json", trace)
    write(folder / "result.json", result)


def verified_record(folder, build, *, schema="measured-v2", verified_trace=None):
    """Replay from endpoints. Legacy v1 is explicit and never used by evaluation."""
    try:
        if not (folder / "result.json").exists():
            return dict(technical_failure="unfinished")
        match(read(folder/"started.json"), build, "Attempt assignment mismatch")
        record = read(folder/"result.json")
        require(type(record) is dict, "Expected result object")
        require(schema in ("synthetic-v2", "measured-v2", "legacy-v1"))
        if schema != "legacy-v1":
            match(read(folder/"evidence.json"), dict(schema=schema, build_id=build["id"]))
        else:
            require(not (folder/"evidence.json").exists())
        if "technical_failure" in record:
            reason = record["technical_failure"]
            require(len(record) == 1 and type(reason) is str and reason.strip(), "Invalid failure")
            return record
        trace = read(folder/"trace.json")
        require(type(trace) is dict and all(type(trace[p]) is list and len(trace[p]) == 8
                                           for p in build["order"]))
        batches = iter(batch for p in build["order"] for batch in trace[p])

        def capture(ports):
            batch = next(batches)
            if digest(ports) != digest(batch["ports"]):
                raise ValueError("Port schedule mismatch")
            return batch["lost"]

        replay = {}
        result = controller(build, trace["pre"], capture, lambda: trace["post"], replay)
        match(trace, replay, "Trace mismatch")
        match(record, result, "Frozen result mismatch")
        if schema == "measured-v2":
            audit_measured(folder, build, replay)
        if verified_trace is not None:
            verified_trace.update(replay)
        return record
    except (OSError, LookupError, TypeError, StopIteration, ValueError, ArithmeticError, RecursionError) as error:
        return dict(technical_failure=f"Invalid attempt ({type(error).__name__}) {error}")


def evaluate(root):
    """Verify all attempts before joining the intervention key."""
    builds, seeds, _ = fixture_plan(root)
    records = [verified_record(root / b["id"], b, schema="synthetic-v2") for b in builds]
    ledger = read(root/"ledger.json")
    validate(builds, ledger, seeds)
    pairs, healthy, failures = [], [], []
    for build, record in zip(builds, records):
        key = build["id"]
        unit = dict(id=key, session=build["session"], condition=ledger[key]["condition"])
        if "technical_failure" in record:
            failures.append(dict(unit, reason=record["technical_failure"]))
            continue
        rows = {p: r["64"] for p, r in record["predictions"].items()}
        if unit["condition"] == "healthy":
            healthy.append(dict(unit, detection={p: r["bayes_v2"]["detection"]
                                                 for p, r in rows.items()},
                                group_calls={p: [m for m, v in r.items()
                                                 if v["group_choice"] is not None]
                                             for p, r in rows.items()}))
            continue
        hits = {p: int(r["bayes_v2"]["group_choice"] == unit["condition"])
                for p, r in rows.items()}
        secondary = {p: hits[p]-hits["uniform"] for p in ("joint_v1", "adaptive", "random")}
        for method in ("bayes", "path_rate_v1", "weighted_ls_v1"):
            secondary[method] = hits["uniform"] - int(
                rows["uniform"][method]["group_choice"] == unit["condition"])
        pairs.append(dict(unit, hits=hits, difference=hits["coverage_v1"]-hits["uniform"],
                          secondary=secondary))

    def effect(rows):
        groups = [[r["difference"] for r in rows if r["condition"] == g] for g in STATES[1:]]
        if all(groups):
            return sum(sum(g)/len(g) for g in groups)/3

    missing = 360-len(pairs)
    total = sum(r["difference"] for r in pairs)
    counts = Counter((r["hits"]["coverage_v1"], r["hits"]["uniform"]) for r in pairs)
    paired = dict(wins=counts[1, 0], losses=counts[0, 1], both_hit=counts[1, 1],
                  both_miss=counts[0, 0], ties=counts[0, 0]+counts[1, 1])
    checks = {}
    for policy in POLICIES:
        decisions = Counter(r["detection"][policy] for r in healthy)
        checks[policy] = dict(false_alarms=decisions["fault"], healthy=decisions["healthy"],
                              undecided=decisions[None])
    return dict(synthetic=True, role="candidate_descriptive",
                status="inconclusive" if effect(pairs) is None or len({r["session"] for r in pairs}) < 2
                else "incomplete" if failures else "descriptive",
                paired=paired, healthy_checks=checks, pairs=pairs, healthy=healthy, failures=failures,
                primary=effect(pairs), bounds=[(total-missing)/360, (total+missing)/360],
                session_effects=[effect([r for r in pairs if r["session"] == i])
                                 for i in range(12)])


def commitments(seeds):
    return {s: digest(s, v) for s, v in seeds.items()}


@cache
def _template():
    return design()


def metadata(seeds, *, measured=False):
    proposal = deepcopy(_template())
    proposal.update(intervention_schedule="synthetic only", controls=6*32*4,
                    total_sends=480*(768+320), bootstrap_seed=783401, bootstrap_draws=50000,
                    commitments=commitments(seeds), healthy_controls=120,
                    pairing_unit="build", resampling_unit="session",
                    fault_weights={g: 1/3 for g in STATES[1:]},
                    primary_test="two-sided exact McNemar",
                    power_limit="Independent pairs without clustering or exclusions",
                    secondary_vs_uniform=["joint_v1", "adaptive", "random"],
                    secondary_vs_v2_uniform=["bayes", "path_rate_v1", "weighted_ls_v1"],
                    secondary_adjustment="Holm over six contrasts")
    if measured:
        proposal.update(status="frozen-v1", intervention_schedule="private-v1",
                        primary_test="requires independent statistical freeze",
                        secondary_adjustment="requires independent statistical freeze")
    return proposal


def checked_plan(raw, seeds, *, measured=False):
    builds, _ = schedule(seeds)
    match(decode(raw), dict(metadata(seeds, measured=measured), builds=builds),
          "Plan metadata, commitments or schedule mismatch")
    return builds


def fixture_plan(root):
    raw = read_bytes(root/"plan.json")
    seeds = read(root/"fixture-seeds.json")
    return checked_plan(raw, seeds), seeds, sha256(raw).hexdigest()


def generate(root, seeds):
    builds, ledger = schedule(seeds)
    validate(builds, ledger, seeds)
    root.mkdir()
    proposal = metadata(seeds)
    write(root / "plan.json", dict(proposal, builds=builds))
    write(root / "fixture-seeds.json", seeds)
    write(root / "ledger.json", ledger)
    return builds, ledger


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    for stream in STREAMS:
        parser.add_argument("--"+stream, required=True, type=int)
    parser.add_argument("--plan-only", action="store_true", help="Skip synthetic attempts")
    args = parser.parse_args()
    seeds = {s: getattr(args, s) for s in STREAMS}
    root = args.directory
    builds, ledger = generate(root, seeds)
    if args.plan_only:
        return
    for build in builds:
        attempt(root, build, fixture(build["endpoint"], ledger[build["id"]]["condition"]))
    write(root / "evaluation.json", evaluate(root))


if __name__ == "__main__":
    main()
