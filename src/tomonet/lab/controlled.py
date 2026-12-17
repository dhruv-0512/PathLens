"""Fresh, isolated ECMP trial per seed. Only this controller configures faults."""
import argparse
import json
import os
import platform
import re
import secrets
import signal
import stat
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from random import Random
from time import monotonic

from . import active, run
from .timing import remaining, budget, span
from .diamond import nodes, setup, measure, queue
from ..measured import BUDGETS, POLICIES, Session, calibrate, endpoint_rows

# Map controlled egress to the physical edge in the evaluation ledger only.
INTERVENTIONS = {"ur": ("u", "tor"), "dr": ("d", "tor"), "entry": ("a", "tol")}
BATCH = 8


def save(path, obj):
    with path.open("x") as out:
        json.dump(obj, out, indent=2, allow_nan=False)


def identity(name):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", name):
        raise RuntimeError("Ambiguous namespace name")
    info = os.stat("/run/netns/" + name, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode):
        raise RuntimeError("Unexpected namespace entry")
    return [info.st_dev, info.st_ino]


def inventory():
    return {name: identity(name) for name in sorted(active())}


def release(owned, removed):
    errors = []
    for name in reversed(owned):
        try:
            observed = identity(name)
            if observed != owned[name]:
                raise RuntimeError("Ownership changed")
            run(["ip", "netns", "del", name])
            removed.append([name, observed])
        except Exception as exc:
            errors.append(f"{name} {exc}")
    if errors:
        raise RuntimeError("Cleanup incomplete " + " | ".join(errors))


@contextmanager
def topology(root, manifest, timings=None):
    n = nodes(secrets.token_hex(5))
    before = inventory()
    if set(before).intersection(n.values()):
        raise RuntimeError("Namespace collision")
    owned, removed = {}, []
    pending = during = after = None
    cancelled = []
    start = monotonic()

    def guard(*, ownership_only=False):
        for name, expected in owned.items():
            if identity(name) != expected:
                raise RuntimeError("Namespace ownership changed")
        if ownership_only:
            return
        remaining(1)
        if cancelled:
            raise InterruptedError("Trial interrupted")

    previous = {sig: signal.signal(sig, lambda num, frame: cancelled.append(num))
                for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM)}
    try:
        manifest.update(nodes=n, cleaned=False)
        for command in setup(n):
            guard()
            if command[:3] == ["ip", "netns", "add"]:
                pending = command[3]
                (root/"creation.json").write_text(json.dumps(dict(pending=pending, owned=owned)))
                run(command)
                observed = identity(pending)
                if observed in before.values() or observed in owned.values():
                    raise RuntimeError("Namespace identity collision")
                owned[pending] = observed
                pending = None
                (root/"owned.json").write_text(json.dumps(list(owned)))
                (root/"creation.json").write_text(json.dumps(dict(pending=None, owned=owned)))
            else:
                run(command)
        during = inventory()
        if during != {**before, **owned}:
            raise RuntimeError("Setup inventory mismatch")
        save(root/"routes.json", {role: json.loads(run(["ip", "-j", "-n", name, "route", "show"]))
                                  for role, name in n.items()})
        yield n, guard
        guard()
    finally:
        try:
            with span(timings, "cleanup"), budget(60, teardown=True):
                try:
                    release(owned, removed)
                finally:
                    after = inventory()
            manifest["cleaned"] = pending is None and before == after
            if not manifest["cleaned"]:
                raise RuntimeError("Namespace cleanup incomplete")
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
            manifest["elapsed_seconds"] = monotonic() - start
            save(root/"manifest.json", manifest)
            save(root/"ownership.json", dict(before=before, during=during, owned=owned, removed=removed,
                                             pending=pending, after=after))
    remaining(1)
    if cancelled:
        raise InterruptedError("Trial interrupted")


def read_queue(n, role, device, expected):
    text = run(["ip", "netns", "exec", n[role], "tc", "-s", "qdisc", "show", "dev", device])
    lines = [line for line in text.splitlines() if line.startswith("qdisc ")]
    if not lines:
        raise RuntimeError("Missing queue readback")
    netem = [line for line in lines if line.startswith("qdisc netem ")]
    if expected is None:
        if netem:
            raise RuntimeError("Unexpected netem queue")
    elif (len(netem) != 1 or " root " not in netem[0]
          or not re.search(r"\bloss (?:random )?" + str(expected) + r"(?:\.0+)?%", netem[0])):
        raise RuntimeError(f"Expected root netem loss {expected}% on {role}/{device}")
    return text


@contextmanager
def impairment(n, role, device, percent, evidence):
    def command(value):
        args = queue(n, role, value)
        args[args.index("tor")] = device
        return args

    def snapshot(expected):
        return read_queue(n, role, device, expected)

    record = dict(role=role, device=device, percent=percent, before=snapshot(None))
    evidence.append(record)
    run(command(percent))
    try:
        record["installed"] = snapshot(percent)
        yield
        record["end"] = snapshot(percent)
    finally:
        run(command(0))
        record["cleared"] = snapshot(None)


def experiment(root, seed, target):
    root.mkdir(mode=0o700)
    order = list(POLICIES)
    Random(f"order:{seed}").shuffle(order)
    manifest = dict(source="live-udp-online", schema=2, seed=seed, order=order,
                    tags={}, diagnostics={}, kernel=platform.release(), controls=[32, 4])
    frozen = {}
    evidence = []
    with topology(root, manifest) as (n, guard):
        def collect(phase, ports=None):
            guard()
            tag = secrets.token_hex(8)
            manifest["tags"][phase] = tag
            options = [str(seed), "32", "4", tag] if ports is None else [
                str(seed), str(len(ports)), "1", tag, json.dumps(ports)]
            rows, diagnostics = measure(n, options, root, phase)
            manifest["diagnostics"][phase] = diagnostics
            if any(diagnostics.values()) or any(r["tag"] != tag for r in rows):
                raise ValueError(f"{phase} failed endpoint checks")
            if ports is not None and [r["sport"] for r in rows] != ports:
                raise ValueError("Sender deviated from selected plan")
            return rows

        def controls(prefix):
            clean = collect(prefix+"baseline")
            with impairment(n, "u", "tor", 100, evidence):
                up = collect(prefix+"upper")
            with impairment(n, "d", "tor", 100, evidence):
                down = collect(prefix+"lower")
            return calibrate(clean, up, down)

        labels = controls("pre-")
        pools = {k: sorted(p for p in labels if labels[p] == k) for k in ("upper", "lower")}
        manifest["branch_counts"] = dict(Counter(labels.values()))
        with impairment(n, *INTERVENTIONS[target], 25, evidence):
            for policy in order:
                session = Session(policy, seed)
                used = Counter()
                snapshots = {}
                for stop in range(BATCH, max(BUDGETS)+1, BATCH):
                    ports = []
                    for branch in session.plan(BATCH):
                        ports.append(pools[branch][used[branch] % len(pools[branch])])
                        used[branch] += 1
                    rows = collect(f"{policy}-{stop}", ports)
                    session.observe(endpoint_rows(rows, labels))
                    if stop in BUDGETS:
                        snapshots[str(stop)] = session.snapshot()
                frozen[policy] = snapshots
        save(root/"frozen.json", frozen)
        if labels != controls("post-"):
            raise ValueError("Calibration drift. Reject complete trial.")
    save(root/"queue-evidence.json", evidence)
    save(root/"truth.json", dict(link=target, configured_loss=.25))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--trials", type=int, default=10)
    p.add_argument("--seed", type=int, default=41000)
    p.add_argument("--live", action="store_true")
    p.add_argument("--intervention-seed", type=int, default=918271)
    args = p.parse_args()
    if not 1 <= args.trials <= 500:
        p.error("Choose 1–500 trials")
    protocol = dict(trials=args.trials, seed=args.seed, policies=POLICIES, budgets=BUDGETS,
                    batch=BATCH, control_packets=6*32*4, diagnostic_packets=3*max(BUDGETS),
                    design="fresh topology, randomized order, uniform independent group draws")
    if not args.live:
        print(json.dumps(protocol, indent=2))
        return
    if platform.system() != "Linux" or os.geteuid() != 0:
        p.error("Requires root in the dedicated Linux VM")
    args.output.mkdir(mode=0o700)
    save(args.output/"protocol.json", protocol)
    # Independent of planner seeds. Preserve the draw sequence for replication.
    save(args.output/"scoring-seed.json", dict(seed=args.intervention_seed))
    targets = Random(args.intervention_seed)
    for i in range(args.trials):
        print(f"Collecting trial {i+1}/{args.trials}", flush=True)
        experiment(args.output/f"trial-{i:04d}", args.seed+i, targets.choice(tuple(INTERVENTIONS)))


if __name__ == "__main__":
    main()
