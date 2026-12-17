"""Run the complete M1 acceptance test under one lock, using system Python."""

import json
import re
import signal
import subprocess
import sys
from datetime import datetime, timezone

from . import active, dispatch, doctor, locked, parse

COUNT = 400
PHASES = ("baseline", "impaired", "recovered")


def check_status(status, nodes, impaired):
    if status["state"] != "up" or status["forwarding"] != "1":
        raise RuntimeError("Incomplete topology or IPv4 forwarding disabled")
    for i, host in enumerate(nodes[::2], 1):
        if not any(
            route.get("dst") == f"10.77.{3-i}.0/24"
            and route.get("gateway") == f"10.77.{i}.1"
            and route.get("dev") == "eth0"
            for route in status["routes"][host]
        ):
            raise RuntimeError(f"Missing route on {host}")
    queue = status["qdisc"] or ""
    if impaired:
        if not re.search(r"qdisc netem 10: root .*?loss (?:random )?20(?:\.0+)?%", queue):
            raise RuntimeError(f"Expected 20% netem on lan2, saw {queue!r}")
    elif not queue.strip() or "netem" in queue:
        raise RuntimeError(f"Unexpected lan2 queue: {queue!r}")


def accepted(samples):
    return (
        all(samples[k]["sent"] == COUNT for k in PHASES)
        and samples["baseline"]["lost"] == samples["recovered"]["lost"] == 0
        and 60 <= samples["impaired"]["lost"] <= 101
    )


def experiment(report):
    # Defer cancellation until a command completes so ownership can be recorded.
    cancelled = []

    def cancel(signum, frame):
        cancelled.append(signum)

    def check_cancelled():
        if cancelled:
            raise RuntimeError(f"Interrupted by signal {cancelled[0]}")

    with locked():
        previous = {sig: signal.signal(sig, cancel)
                    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
        try:
            before = active()
            nodes = dispatch("up", COUNT)["nodes"]
            try:
                report["nodes"] = nodes
                samples = report["samples"] = {}
                for phase, action in zip(PHASES, (None, "inject-loss", "clear-loss")):
                    check_cancelled()
                    if action:
                        dispatch(action, COUNT)
                    status = dispatch("status", COUNT)
                    report.setdefault("status", {})[phase] = status
                    check_status(status, nodes, phase == "impaired")
                    check_cancelled()
                    print(f"Measuring {phase}", file=sys.stderr, flush=True)
                    raw = dispatch("raw-ping", COUNT)
                    report.setdefault("raw", {})[phase] = raw
                    samples[phase] = parse(raw)
            finally:
                dispatch("down", COUNT)
                again = dispatch("down", COUNT)
                after = active()
                report["cleanup"] = again["state"] == "down" and not after.intersection(nodes)
                report["namespace_set_unchanged"] = before == after
            check_cancelled()
            report["passed"] = (
                report["cleanup"] and report["namespace_set_unchanged"] and accepted(samples)
            )
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)


def validate():
    report = dict(schema=1, source="live-m1", passed=False, environment=doctor(),
                  started=datetime.now(timezone.utc).isoformat(), expected_lost=[60, 101])
    try:
        experiment(report)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        report["error"] = str(exc)
    report["finished"] = datetime.now(timezone.utc).isoformat()
    return report


def main():
    report = validate()
    print(json.dumps(report, indent=2))
    return int(not report["passed"])


if __name__ == "__main__":
    sys.exit(main())
