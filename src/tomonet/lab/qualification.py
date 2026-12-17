"""Stage A engineering checks only. No scoring or prediction."""
import argparse
import json
import os
import platform
import re
import secrets
from contextlib import contextmanager
from itertools import groupby
from pathlib import Path
from statistics import correlation

from . import run
from .timing import budget, span
from .controlled import INTERVENTIONS, save, topology
from .diamond import measure, queue
from .udp import plans
from ..measured import calibrate
from ..stats import wilson

EGRESS = dict(upper=INTERVENTIONS["ur"], lower=INTERVENTIONS["dr"],
              shared=INTERVENTIONS["entry"])
BRANCHES = ("upper", "lower")
EXPOSURE = 256


def schedule(seed, repeats):
    cells = [("healthy", 0)] + [(b, p) for b in EGRESS for p in (5, 10, 25, 50)]
    return [dict(seed=s, condition=b, percent=p)
            for s in range(seed, seed + repeats) for b, p in cells]


def corr(x, y):
    return correlation(x, y) if len(set(x)) > 1 and len(set(y)) > 1 else None


def summarize(bits):
    n, lost = len(bits), sum(bits)
    bursts = [len(list(group)) for loss, group in groupby(bits) if loss]
    return dict(sent=n, received=n-lost, lost=lost, rate=lost/n, wilson95=wilson(lost, n),
                lag1=corr(bits[:-1], bits[1:]), loss_runs=len(bursts),
                longest_loss_run=max(bursts, default=0))


def endpoints(rows, labels):
    series = {b: [int(r["lost"]) for r in rows if labels[r["sport"]] == b]
              for b in BRANCHES}
    if any(len(bits) != EXPOSURE for bits in series.values()):
        raise ValueError("Unequal branch exposure")
    up, down = series.values()
    return dict(branches={b: summarize(bits) for b, bits in series.items()},
                adjacent_pair_correlation=corr(up, down),
                both_lost=sum(a*b for a, b in zip(up, down)),
                flows={p: summarize([int(r["lost"]) for r in rows if r["sport"] == p])
                       for p in labels})


def queue_counts(text, expected):
    """Parse one root and one complete statistics block, in bytes and packets."""
    header = (rf"qdisc netem [0-9a-fA-F]+: root (?:refcnt \d+ )?(?:limit \d+ )?"
              rf"loss (?:random )?{expected}(?:\.0+)?%" if expected else
              r"qdisc noqueue 0: root(?: refcnt \d+)?")
    counts = re.fullmatch(header + r"[ \t]*\n *Sent (\d+) bytes (\d+) pkt "
                          r"\(dropped (\d+), overlimits 0 requeues 0\)"
                          r"(?:[ \t]*\n *backlog 0b 0p requeues 0)?\s*", text, re.ASCII)
    if not counts:
        raise ValueError("Invalid root queue or missing statistics")
    return tuple(map(int, counts.groups()))


def readback(text, expected):
    return queue_counts(text, expected)[1:]


@contextmanager
def window(n, phase, target, percent, config, stats, timings=None, guard=None):
    if (target not in EGRESS and target != "healthy") or (target == "healthy") != (percent == 0):
        raise ValueError("Invalid queue target")
    previous = {}

    def snapshot(stage, active):
        result = None
        for branch, (role, dev) in EGRESS.items():
            expected = percent if active and target == branch else 0
            meta = dict(phase=phase, stage=stage, role=role, device=dev, expected=expected)
            base = ["ip", "netns", "exec", n[role], "tc"]
            tail = ["qdisc", "show", "dev", dev]
            setting = run(base + tail)
            config.append(dict(meta, raw=setting))
            counters = run(base + ["-s"] + tail)
            stats.append(dict(meta, raw=counters))
            if setting.splitlines() != counters.splitlines()[:1]:
                raise ValueError("Queue configuration changed during readback")
            counts = queue_counts(counters, expected)
            if branch in previous:
                rate, header, old = previous[branch]
                if rate == expected and (setting != header or any(
                        a > b for a, b in zip(old, counts))):
                    raise ValueError("Queue changed or counters regressed")
            previous[branch] = expected, setting, counts
            values = counts[1:]
            if expected:
                result = values
        return result

    def change(rate):
        if guard is not None:
            guard(ownership_only=True)
        role, dev = EGRESS[target]
        cmd = queue(n, role, rate)
        cmd[cmd.index("tor")] = dev
        run(cmd)

    installed = complete = False
    delta = {}
    try:
        with span(timings, "install-"+phase):
            snapshot("before", False)
            if percent:
                change(percent)
                installed = True
            start = snapshot("installed", True)
        yield delta
        complete = True
    finally:
        with span(timings, "clear-"+phase):
            try:
                if complete:
                    end = snapshot("end", True)
                    if percent:
                        sent, drops = (b-a for a, b in zip(start, end))
                        delta.update(forwarded=sent, dropped=drops)
            finally:
                with budget(15, teardown=True):
                    if installed:
                        change(0)
                    snapshot("cleared", False)


def attempt(root, seed, condition, percent):
    root.mkdir(mode=0o700)
    manifest = dict(source="stage-a", seed=seed, condition=condition, percent=percent,
                    tags={}, diagnostics={}, cleaned=False, kernel=platform.release())
    config, stats = [], []
    report = dict(status="failed", controls={})
    try:
        with topology(root, manifest) as (n, guard):
            def collect(phase, target="healthy", rate=0, ports=None):
                guard()
                tag = secrets.token_hex(8)
                manifest["tags"][phase] = tag
                count, repeats = (32, 4) if ports is None else (len(ports), 1)
                options = [str(seed), str(count), str(repeats), tag]
                expected = plans(seed, count, repeats)
                if ports is not None:
                    options.append(json.dumps(ports))
                    for packet, port in zip(expected, ports):
                        packet["sport"] = port
                with window(n, phase, target, rate, config, stats) as delta:
                    rows, diag = measure(n, options, root, phase)
                    manifest["diagnostics"][phase] = diag
                if any(diag.values()) or len(rows) != len(expected) or any(
                    row["tag"] != tag or any(row[k] != v for k, v in packet.items())
                    for row, packet in zip(rows, expected)
                ):
                    raise ValueError(f"Endpoint accounting failed in {phase}")
                if ports is None:
                    report["controls"][phase] = summarize([int(r["lost"]) for r in rows])
                return rows, delta

            def controls(prefix, clean):
                return calibrate(clean, *(collect(prefix+b, b, 100)[0] for b in BRANCHES))

            labels = controls("pre-", collect("baseline")[0])
            report["pre"] = labels
            pools = [sorted(p for p in labels if labels[p] == b) for b in BRANCHES]
            ports = [pool[i % len(pool)] for i in range(EXPOSURE) for pool in pools]
            rows, delta = collect("diagnostic", condition, percent, ports)
            result = endpoints(rows, labels)
            save(root/"endpoints.json", result)
            report["review"] = []
            affected = [b for b in BRANCHES if condition in (b, "shared")]
            for b, data in result["branches"].items():
                lo, hi = data["wilson95"]
                if not lo <= (percent/100 if b in affected else 0) <= hi:
                    report["review"].append(f"{b} outside nominal interval")
            if percent:
                lost = sum(result["branches"][b]["lost"] for b in affected)
                report["accounting"] = dict(delta, exposed=len(affected)*EXPOSURE,
                    endpoint_lost=lost, excess_drops=delta["dropped"]-lost,
                    excess_packets=sum(delta.values())-len(affected)*EXPOSURE)
                if delta["dropped"] != lost or sum(delta.values()) != len(affected)*EXPOSURE:
                    report["review"].append("Queue and endpoint counts differ")
            report["post"] = controls("post-", collect("recovery")[0])
            report["stable"] = labels == report["post"]
            if not report["stable"]:
                raise ValueError("Flow calibration drift")
        if not manifest["cleaned"]:
            raise RuntimeError("Incomplete cleanup")
        report["status"] = "complete"
    except BaseException as exc:
        report["error"] = repr(exc)
        raise
    finally:
        save(root/"queue-config.json", config)
        save(root/"queue-stats.json", stats)
        save(root/"report.json", dict(report, cleaned=manifest["cleaned"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--seed", type=int, default=51000)
    parser.add_argument("--repeats", type=int, default=3)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 2 <= args.repeats <= 100:
        parser.error("Choose 2–100 seeds")
    protocol = dict(per_branch=EXPOSURE, controls=[32, 4],
                    phases=["baseline", "pre-upper", "pre-lower", "diagnostic",
                            "recovery", "post-upper", "post-lower"],
                    attempts=schedule(args.seed, args.repeats))
    if not args.live:
        print(json.dumps(protocol, indent=2))
        return
    if not args.output or platform.system() != "Linux" or os.geteuid() != 0:
        parser.error("Requires a new output path and root in a dedicated Linux VM")
    args.output.mkdir(mode=0o700)
    save(args.output/"protocol.json", protocol)
    for i, cell in enumerate(protocol["attempts"]):
        attempt(args.output/f"attempt-{i:04d}", **cell)


if __name__ == "__main__":
    main()
