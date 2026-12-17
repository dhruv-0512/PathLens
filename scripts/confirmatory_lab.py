"""Preview a balanced session by default. Collection requires explicit --live."""
import argparse
import json
import os
import platform
import secrets
from pathlib import Path

from pathlens.lab import active, controlled, qualification as lab
from pathlens.lab.timing import budget, remaining, span
from pathlens.lab.udp import join, plans
from . import confirmatory_session as sessions
from . import confirmatory_dry_run as dry
from .confirmatory_evidence import checked_rows, audit_measured


def collect(folder, build, assignment, nodes, guard, manifest, config, stats, trace, timings):
    seed = build["endpoint"]
    phases = iter(f"{policy}-{i}" for policy in build["order"] for i in range(8))

    clocks = []

    def capture(phase, target="healthy", percent=0, ports=None):
        guard()
        tag = secrets.token_hex(8)
        if tag in manifest["tags"].values():
            raise ValueError("Repeated capture tag")
        manifest["tags"][phase] = tag
        count, repeats = (32, 4) if ports is None else (8, 1)
        expected = plans(seed, count, repeats)
        options = ["b:"+seed, str(count), str(repeats), tag]
        if ports is not None:
            options.append(json.dumps(ports))
            for packet, port in zip(expected, ports, strict=True):
                packet["sport"] = port
        with lab.window(nodes, phase, target, percent, config, stats, timings, guard) as delta:
            guard()
            with span(timings, phase):
                rows, diag = lab.measure(nodes, options, folder, phase)
            manifest["diagnostics"][phase] = diag
        manifest["deltas"][phase] = delta
        guard()
        return checked_rows(folder, phase, tag, expected, rows, diag, clocks=clocks)

    def controls(prefix, clean):
        return [capture(clean)] + [capture(prefix+b, b, 100) for b in lab.BRANCHES]

    def batch(ports):
        rows = capture(next(phases), assignment["condition"], assignment["percent"], ports)
        return [r["lost"] for r in rows]

    return dry.controller(build, controls("pre-", "baseline"), batch,
                          lambda: controls("post-", "recovery"), trace, timings)


def attempt(folder, build, assignment):
    folder.mkdir(mode=0o700)
    dry.write(folder/"started.json", build)
    dry.write(folder/"evidence.json", dict(schema="measured-v2", build_id=build["id"]))
    manifest = dict(source="stage-b", build_id=build["id"], assignment=assignment, cleaned=False, tags={}, diagnostics={}, deltas={})
    config, stats, trace = [], [], {}
    timings = []
    report = dict(status="failed")
    try:
        before = sorted(active())
        dry.write(folder/"before.json", before)
        try:
            with controlled.topology(folder, manifest, timings) as (nodes, guard):
                result = collect(folder, build, assignment, nodes, guard, manifest,
                                 config, stats, trace, timings)
        finally:
            with budget(15, teardown=True):
                after = sorted(active())
            dry.write(folder/"after.json", after)
        if not manifest["cleaned"] or before != after:
            raise RuntimeError("Cleanup or namespace inventory mismatch")
        dry.write(folder/"review.json", audit_measured(folder, build, trace,
                                                       collected=(config, stats, timings)))
        remaining(1)
        report["status"] = "complete"
    except BaseException as error:
        report["error"] = repr(error)
        result = dict(technical_failure=repr(error))
        raise
    finally:
        dry.write(folder/"timing.json", timings)
        dry.write(folder/"queue-config.json", config)
        dry.write(folder/"queue-stats.json", stats)
        dry.write(folder/"trace.json", trace)
        dry.write(folder/"report.json", dict(report, cleaned=manifest["cleaned"]))
        dry.write(folder/"result.json", result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--session", type=int, choices=range(12), required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--resume", action="store_true", help="Continue untouched attempts only; partial evidence blocks execution")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.resume and not args.live:
        parser.error("Resume requires explicit live mode and deployment preflight")
    if not args.live:
        builds, seeds, digest = dry.fixture_plan(args.plan)
        dry.validate(builds, dry.read(args.plan/"ledger.json"), seeds)
        block = [b for b in builds if b["session"] == args.session]
        print(json.dumps(dict(session=args.session, builds=block,
                              commitments=dry.commitments(seeds),
                              plan_sha256=digest, live=False)))
        return
    if not args.output or platform.system() != "Linux" or os.geteuid() != 0:
        parser.error("Collection requires a new output directory and root in a dedicated Linux VM")
    (sessions.resume if args.resume else sessions.run)(args.plan, args.output, args.session, attempt)


if __name__ == "__main__":
    main()
