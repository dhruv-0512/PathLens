"""Rebuild each decision from endpoint logs before enabling evaluation."""
import json
from pathlib import Path
import argparse
from collections import Counter
from random import Random

from .lab.udp import join, plans
from .measured import Session, POLICIES, BUDGETS, endpoint_rows, calibrate
from .replay import load, lines


def verify_trial(root, batch):
    manifest = load(root/"manifest.json")
    frozen = load(root/"frozen.json")
    seed = manifest["seed"]
    tags = set()
    if batch <= 0 or any(b % batch for b in BUDGETS):
        raise ValueError("Batch must divide each checkpoint")
    order = list(POLICIES)
    Random(f"order:{seed}").shuffle(order)
    if manifest["order"] != order:
        raise ValueError("Policy order differs from seeded order")
    if set(frozen) != set(POLICIES) or any(set(frozen[p]) != set(map(str, BUDGETS)) for p in POLICIES):
        raise ValueError("Missing or extra policy checkpoints")
    times = {}

    def read(phase, size=None):
        sent = lines(root/f"{phase}.sender.jsonl")
        tag = manifest["tags"][phase]
        if tag in tags:
            raise ValueError("Reused tag")
        tags.add(tag)
        expected = plans(seed, size, 1) if size else plans(seed, *manifest["controls"])
        if len(expected) != len(sent):
            raise ValueError("Incomplete sends")
        for packet, planned in zip(sent, expected):
            if size:
                planned.pop("sport")
            if packet["tag"] != tag or any(packet[k] != v for k, v in planned.items()):
                raise ValueError("Packet schedule mismatch")
        times[phase] = [p["start_ns"] for p in sent]
        events = load(root/f"{phase}.receiver.json")
        rows, diag = join(sent, events)
        if any(r.get("delay_ns", 0) < 0 for r in rows):
            raise ValueError("Reception predates send")
        if any(diag.values()) or diag != manifest["diagnostics"][phase]:
            raise ValueError("Unreliable endpoint records")
        return rows

    def controls(prefix):
        return calibrate(*(read(prefix+key) for key in ("baseline", "upper", "lower")))

    labels = controls("pre-")
    if manifest["branch_counts"] != Counter(labels.values()):
        raise ValueError("Branch counts differ from calibration")
    pools = {b: sorted(p for p in labels if labels[p] == b) for b in set(labels.values())}
    for policy in order:
        used = Counter()
        session = Session(policy, seed)
        for stop in range(batch, max(BUDGETS)+1, batch):
            plan = session.plan(batch)
            raw = read(f"{policy}-{stop}", batch)
            for branch, packet in zip(plan, raw):
                pool = pools[branch]
                if packet["sport"] != pool[used[branch] % len(pool)]:
                    raise ValueError("Unexpected calibrated port")
                used[branch] += 1
            rows = endpoint_rows(raw, labels)
            if [r["branch"] for r in rows] != plan:
                raise ValueError("Unexpected branch choice")
            session.observe(rows)
            if stop in BUDGETS:
                snapshot = session.snapshot()
                for key in ("predictions", "features"):
                    if snapshot[key] != frozen[policy][str(stop)][key]:
                        raise ValueError(f"Replay mismatch in {root}/{policy}/{stop}/{key}")
    if labels != controls("post-"):
        raise ValueError("Path instability")
    if times.keys() != manifest["tags"].keys() or times.keys() != manifest["diagnostics"].keys():
        raise ValueError("Incomplete or extra measurement phases")
    starts = [t for block in times.values() for t in block]
    if any(a >= b for a, b in zip(starts, starts[1:])):
        raise ValueError("Nonmonotonic sender schedule or incorrect phase order")
    return frozen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--write-new", action="store_true", help="Create new outputs only")
    args = parser.parse_args()
    root = args.root
    protocol = load(root/"protocol.json")
    features = []
    for i in range(protocol["trials"]):
        folder = root/f"trial-{i:04d}"
        if load(folder/"manifest.json")["seed"] != protocol["seed"] + i:
            raise ValueError("Unexpected trial seed")
        frozen = verify_trial(folder, protocol["batch"])
        for policy in POLICIES:
            for budget, s in frozen[policy].items():
                features.append(dict(schema=1, split_group=i, policy=policy, budget=int(budget),
                                     features=s["features"]))
    from .measured_score import evaluate
    report = evaluate(root)
    feature_path = root/"features.jsonl"
    report_path = root/"report.json"
    if args.write_new:
        if feature_path.exists() or report_path.exists():
            raise FileExistsError("Refusing to overwrite existing results")
        with feature_path.open("x") as stream:
            for row in features:
                print(json.dumps(row), file=stream)
        with report_path.open("x") as stream:
            json.dump(report, stream, indent=2)
    elif features != lines(feature_path) or report != load(report_path):
        raise ValueError("Published outputs differ from replay")
    for r in report["metrics"]:
        if r["budget"] == max(BUDGETS):
            print(r["policy"], r["method"], "group top-1", r["correct"],
                  "exact abstention", r["exact_abstain"]["rate"])


if __name__ == "__main__":
    main()
