"""Single-run M2/M3 lab with automatic rollback and endpoint-based branch calibration."""

import argparse
import hashlib
import json
import os
import platform
import secrets
import selectors
import signal
from .udp import join
from ..stats import wilson
import subprocess
import sys
import time
from pathlib import Path
from collections.abc import Iterator
from . import active, cleanup, run
from .timing import remaining, budget
from ..inference import Flow, Observation, Model

EDGES = [("a", "l"), ("l", "u"), ("l", "d"), ("u", "r"), ("d", "r"), ("r", "b")]
PHASES = {
    "baseline": None,
    "block_upper": ("u", 100),
    "block_lower": ("d", 100),
    "impaired": ("u", 25),
    "repeat_upper": ("u", 100),
    "repeat_lower": ("d", 100),
    "recovery": None,
}


def nodes(token: str) -> dict:
    return {x: f"pathlens-{token}-{x}" for x in "aludrb"}


def setup(n: dict) -> Iterator[list[str]]:
    for role, name in n.items():
        yield ["ip", "netns", "add", name]
        yield ["ip", "-n", name, "link", "set", "lo", "up"]
        if role in "ludr":
            yield ["ip", "netns", "exec", name, "sysctl", "-w", "net.ipv4.ip_forward=1"]
    for i, (x, y) in enumerate(EDGES, 1):
        yield [
            "ip",
            "-n",
            n[x],
            "link",
            "add",
            "to" + y,
            "type",
            "veth",
            "peer",
            "name",
            "to" + x,
            "netns",
            n[y],
        ]
        for host, peer, last in [(x, y, 1), (y, x, 2)]:
            yield [
                "ip",
                "-n",
                n[host],
                "addr",
                "add",
                f"10.78.{i}.{last}/30",
                "dev",
                "to" + peer,
            ]
            yield ["ip", "-n", n[host], "link", "set", "to" + peer, "up"]
            yield [
                "ip",
                "netns",
                "exec",
                n[host],
                "sysctl",
                "-w",
                f"net.ipv4.conf.to{peer}.rp_filter=0",
            ]
    for role in n:
        yield [
            "ip",
            "netns",
            "exec",
            n[role],
            "sysctl",
            "-w",
            "net.ipv4.conf.all.rp_filter=0",
        ]
    for role, dest, via in [
        ("a", 6, "1.2"),
        ("b", 1, "6.1"),
        ("u", 1, "2.1"),
        ("u", 6, "4.2"),
        ("d", 1, "3.1"),
        ("d", 6, "5.2"),
        ("r", 1, "4.1"),
    ]:
        yield [
            "ip",
            "-n",
            n[role],
            "route",
            "add",
            f"10.78.{dest}.0/30",
            "via",
            "10.78." + via,
        ]
    yield [
        "ip",
        "netns",
        "exec",
        n["l"],
        "sysctl",
        "-w",
        "net.ipv4.fib_multipath_hash_policy=1",
    ]
    yield [
        "ip",
        "-n",
        n["l"],
        "route",
        "add",
        "10.78.6.0/30",
        "nexthop",
        "via",
        "10.78.2.2",
        "dev",
        "tou",
        "weight",
        "1",
        "nexthop",
        "via",
        "10.78.3.2",
        "dev",
        "tod",
        "weight",
        "1",
    ]


def queue(n: dict, role: str, percent: int) -> list[str]:
    args = ["ip", "netns", "exec", n[role], "tc", "qdisc"]
    if percent:
        return args + ["add", "dev", "tor", "root", "netem", "loss", f"{percent}%"]
    return args + ["del", "dev", "tor", "root"]


def agent(n: dict, mode: str, options: list[str]) -> list[str]:
    return [
        "ip",
        "netns",
        "exec",
        n["a" if mode == "send" else "b"],
        sys.executable,
        "-I",
        "-B",
        str(Path(__file__).with_name("udp.py").resolve()),
        mode,
        *options,
        n["a" if mode == "send" else "b"],
    ]


def measure(n: dict, options: list[str], root: Path, phase: str):
    remaining(8)
    proc = subprocess.Popen(
        agent(n, "receive", options), stdout=subprocess.PIPE, text=True
    )
    try:
        with proc.stdout:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                end = time.monotonic() + remaining(8)
                ready = bytearray()
                while len(ready) < 6:
                    left = end - time.monotonic()
                    if left <= 0 or not selector.select(left):
                        raise TimeoutError("Receiver readiness timeout")
                    chunk = os.read(proc.stdout.fileno(), 6-len(ready))
                    if not chunk or not b"ready\n".startswith(ready + chunk):
                        raise RuntimeError("Invalid receiver readiness")
                    ready.extend(chunk)
            with budget(15):
                sent = run(agent(n, "send", options))
            (root / f"{phase}.sender.jsonl").write_text(sent)
            data, _ = proc.communicate(timeout=remaining(15))
            (root / f"{phase}.receiver.json").write_text(data)
            if proc.returncode:
                raise RuntimeError("Receiver exited unexpectedly")
            rows = [json.loads(line) for line in sent.splitlines()]
            if len(rows) != int(options[1]) * int(options[2]):
                raise RuntimeError("Incomplete sender log")
            events = json.loads(data)
            if options[0].startswith("b:"):
                events = events["events"]
            return join(rows, events)
    finally:
        if proc.poll() is None:
            try:
                proc.kill()
            finally:
                proc.wait(timeout=5)


def analyze(samples: dict) -> dict:
    flows = {}
    counts = {}
    for phase, rows in samples.items():
        counts[phase] = {}
        for p in rows:
            totals = counts[phase].setdefault(p["sport"], [0, 0])
            totals[0] += 1
            totals[1] += p["lost"]
    upper, lower = ("entry", "lu", "ur", "exit"), ("entry", "ld", "dr", "exit")
    labels = {}
    for port in counts["baseline"]:

        def rate(key: str) -> float:
            total, lost = counts[key][port]
            return lost / total

        u, d = rate("block_upper"), rate("block_lower")
        weight = 0.5
        if rate("baseline") == rate("recovery") == 0:
            if u == 1 and d == 0:
                weight = 1.0
            elif d == 1 and u == 0:
                weight = 0.0
        labels[port] = {1.0: "upper", 0.0: "lower", 0.5: "unknown"}[weight]
        flows[port] = Flow(
            str(port), ((upper, weight), (lower, 1 - weight)), "paired branch controls"
        )
    model = Model(list(flows.values()))
    for row in samples["impaired"]:
        f = flows[row["sport"]]
        if labels[row["sport"]] != "unknown":
            model.update(Observation(f, row["lost"], row["kind"]))
    stable = {
        port: label != "unknown" and all(
            lost == total * (label == branch)
            for branch in ("upper", "lower")
            for total, lost in [counts["repeat_" + branch][port]]
        )
        for port, label in labels.items()
    }
    rates = {}
    intervals = {}
    for label in ("upper", "lower", "unknown"):
        packets = [r for r in samples["impaired"] if labels[r["sport"]] == label]
        if packets:
            intervals[label] = wilson(sum(r["lost"] for r in packets), len(packets), .01)
        rates[label] = (
            sum(r["lost"] for r in packets) / len(packets) if packets else None
        )
    return dict(
        labels=labels,
        stable=stable,
        branch_counts={k: list(labels.values()).count(k) for k in rates},
        loss_intervals_99=intervals,
        passed=bool(all(stable.values()) and rates["lower"] == 0
                    and rates["upper"] and intervals["upper"][0] <= .25 <= intervals["upper"][1]),
        counts=counts,
        loss=rates,
        diverse={"upper", "lower"} <= set(labels.values()),
        rankings=model.predict(),
        limits="Fixed flows. Unknown paths excluded. Serial links tie.",
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--live", action="store_true")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--flows", type=int, default=32)
    p.add_argument("--repeats", type=int, default=10)
    args = p.parse_args()
    if not 2 <= args.flows <= 128 or not 3 <= args.repeats <= 30:
        p.error("Choose 2-128 flows and 3-30 repeats")
    n = nodes(secrets.token_hex(5) if args.live else "preview")
    opts = list(map(str, [args.seed, args.flows, args.repeats]))
    commands = list(setup(n))
    tags = {phase: hashlib.sha256(f"{n['a']}:{phase}".encode()).hexdigest()[:16]
            for phase in PHASES}
    if not args.live:
        for phase, config in PHASES.items():
            if config:
                commands.append(queue(n, *config))
            commands.extend(agent(n, m, opts + [tags[phase]]) for m in ("receive", "send"))
            if config:
                commands.append(queue(n, config[0], 0))
        commands.extend(
            ["ip", "netns", "del", name] for name in reversed(list(n.values()))
        )
        print(json.dumps(commands, indent=2))
        return
    if platform.system() != "Linux" or os.geteuid() != 0:
        p.error("Requires root inside a Linux VM")
    if active().intersection(n.values()):
        p.error("Namespace collision")
    root = args.output
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    owned = []
    samples = {}
    start = time.monotonic()
    manifest = dict(
        schema=2, source="live-udp", tags=tags, diagnostics={}, cleaned=False,
        nodes=n,
        edges=EDGES,
        seed=args.seed,
        flows=args.flows,
        repeats=args.repeats,
        kernel=platform.release(),
        python=sys.version,
        ip=run(["ip", "-V"]),
        tc=run(["tc", "-V"]),
        topology_hash=hashlib.sha256(json.dumps(EDGES).encode()).hexdigest(),
    )

    def save(key: str, value: object) -> None:
        (root / (key + ".json")).write_text(json.dumps(value, indent=2))

    save("manifest", manifest)
    cancelled = []

    def guard():
        if cancelled:
            raise RuntimeError(f"Interrupted by signal {cancelled[0]}")

    previous = {sig: signal.signal(sig, lambda number, frame: cancelled.append(number))
                for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM)}
    try:
        for cmd in commands:
            guard()
            run(cmd)
            if cmd[:3] == ["ip", "netns", "add"]:
                owned.append(cmd[3])
                save("owned", owned)
        save(
            "routes",
            {
                k: json.loads(run(["ip", "-j", "-n", v, "route", "show"]))
                for k, v in n.items()
            },
        )
        for phase, config in PHASES.items():
            guard()
            if config:
                run(queue(n, *config))
            guard()
            samples[phase], manifest["diagnostics"][phase] = measure(
                n, opts + [tags[phase]], root, phase
            )
            save(phase, samples[phase])
            if config:
                run(queue(n, config[0], 0))
        guard()
        result = analyze(samples)
        result["passed"] &= not any(any(d.values()) for d in manifest["diagnostics"].values())
        save("predictions", result)
        save("truth", PHASES)
    finally:
        try:
            cleanup(owned)
            manifest["cleaned"] = not active().intersection(owned)
        finally:
            manifest["duration"] = time.monotonic() - start
            save("manifest", manifest)
            for sig, handler in previous.items():
                signal.signal(sig, handler)
    guard()
    passed = result["passed"] and manifest["cleaned"]
    print(json.dumps(dict(passed=passed, branches=result["branch_counts"], loss=result["loss"])))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
