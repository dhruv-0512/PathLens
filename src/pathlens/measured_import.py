"""Reconstruct historical measurements directly from the two endpoints."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from .inference import Flow, Model, Observation
from .lab import parse
from .lab.udp import join, plans
from .measured import PATHS, calibrate, endpoint_rows, loss_summary, replay
from .replay import lines, load


def icmp(report):
    if report["source"] != "live-m1":
        raise ValueError("Unexpected source")
    flow = Flow("icmp", ((("a-router", "router-b"), 1.),))
    phases = {}
    for phase, raw in report["raw"].items():
        sample = parse(raw)
        seen = [int(s) for s in re.findall(r"icmp_seq=(\d+) ttl=", raw)]
        if (sample != report["samples"][phase] or len(set(seen)) != sample["received"]
                or any(i < 1 or i > sample["sent"] for i in seen)):
            raise ValueError("Inconsistent ICMP summary")
        model = Model([flow])
        rows = [dict(lost=i not in seen) for i in range(1, sample["sent"]+1)]
        for row in rows:
            model.update(Observation(flow, row["lost"], "icmp"))
        phases[phase] = dict(**loss_summary(rows), predictions=model.predict())
    return dict(source="measured-icmp", phases=phases, cleanup=report["cleanup"])


def historical(directory):
    manifest = load(directory/"manifest.json")
    if manifest["source"] != "live-udp" or not manifest["cleaned"]:
        raise ValueError("Invalid or unclean run")
    expected = plans(manifest["seed"], manifest["flows"], manifest["repeats"])
    phases = {}
    for phase in ("baseline", "block_upper", "block_lower", "impaired",
                  "repeat_upper", "repeat_lower", "recovery"):
        sent = lines(directory/f"{phase}.sender.jsonl")
        if len(sent) != len(expected) or any(
            r["tag"] != manifest["tags"][phase] or any(r[k] != v for k, v in plan.items())
            for r, plan in zip(sent, expected)
        ):
            raise ValueError(f"Unexpected sender schedule in {phase}")
        rows, diag = join(sent, load(directory/f"{phase}.receiver.json"))
        if any(diag.values()) or rows != load(directory/f"{phase}.json"):
            raise ValueError(f"Endpoint diagnostics or join failed for {phase}")
        phases[phase] = rows
    labels = calibrate(phases["baseline"], phases["block_upper"], phases["block_lower"])
    rows = endpoint_rows(phases["impaired"], labels)
    predictions = replay(rows)
    # Post-run controls are a validity check only. They never determine prior labels.
    stable = labels == calibrate(phases["recovery"], phases["repeat_upper"], phases["repeat_lower"])
    return dict(source="measured-udp-retrospective", stable=stable,
                flow_counts=dict(Counter(labels.values())),
                loss={k: loss_summary([r for r in rows if r["branch"] == k]) for k in PATHS},
                policies=predictions)


def score_frozen(frozen, state):
    """Score one retrospective trace without treating its prefixes as trials."""
    from .bayes_v2 import STATES
    from .bayes_v2_score import calibration

    if state not in STATES or not frozen["stable"]:
        raise ValueError("Invalid state or unstable calibration")
    report = {}
    for policy, value in frozen["policies"].items():
        report[policy] = {}
        for budget, snap in value["snapshots"].items():
            predictions = snap["predictions"]
            v2 = predictions["bayes_v2"]
            groups = {}
            for name, pred in predictions.items():
                choice = pred["group_choice"]
                groups[name] = dict(
                    correct=choice == state if state != "healthy" else None,
                    false_group_call=choice is not None if state == "healthy" else None,
                    abstain=choice is None, exact_abstain=pred["exact_choice"] is None)
            report[policy][budget] = dict(
                groups=groups, detection=v2["detection"],
                detection_correct=v2["detection"] == ("healthy" if state == "healthy" else "fault"),
                calibration=calibration([(v2, state)]))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    if (args.run/"m1.json").is_file():
        data = icmp(load(args.run/"m1.json"))
        (args.output/"icmp.json").write_text(json.dumps(data, indent=2))
        print("ICMP", {k: v["lost"] for k, v in data["phases"].items()})
    directory = args.run/"endpoint-copy"
    if not directory.exists():
        directory = args.run/"diamond"
    try:
        result = historical(directory)
    except PermissionError:
        parser.error("Root-private diamond. Run bash scripts/import-measured.sh in the VM terminal.")
    (args.output/"frozen.json").write_text(json.dumps(result, indent=2))
    print("UDP", result["loss"])
    if not result["stable"]:
        raise SystemExit("Unstable calibration. No scoring.")
    frozen = load(args.output/"frozen.json")
    intervention = load(directory/"truth.json")["impaired"]
    state = "healthy" if intervention is None else {"u": "upper", "d": "lower",
                                                     "a": "shared"}[intervention[0]]
    report = score_frozen(frozen, state)
    (args.output/"scores.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    metrics = {p: {b: {m: score["correct"] for m, score in s["groups"].items()}
                   for b, s in checkpoints.items()} for p, checkpoints in report.items()}
    (args.output/"group_hits.json").write_text(json.dumps(metrics, indent=2))
    print("Single-run group hits", metrics)


if __name__ == "__main__":
    main()
