"""Small held-out diamond smoke comparison. Only the simulator sees exposure."""
import argparse
import json
from pathlib import Path
from random import Random
from statistics import mean

from .lab.timing import span
from .bayes_v2 import BayesV2, STATES
from .bayes_v2_score import calibration
from .measured import BATCH_POLICIES, BUDGETS, PATHS, ComparisonSession, Session

HELD_OUT = (860001, 860002)
METHODS = ("naive", "vote", "bayes", "bayes_v2", "path_rate_v1", "weighted_ls_v1")


def simulate():
    """Pair policies on identical per-branch FIFO draws within each case."""
    traces, labels = [], []
    for block, seed in enumerate(HELD_OUT):
        states = list(STATES)
        Random(f"order:{seed}").shuffle(states)
        for state in states:
            labels.append(state)
            case = {}
            for policy in BATCH_POLICIES:
                session = Session(policy, 73000 + block)
                streams = {b: Random(f"endpoint:{seed}:{state}:{b}") for b in PATHS}
                while len(session.rows) < max(BUDGETS):
                    batch = session.plan(8)
                    session.observe([
                        dict(branch=b, kind="probe",
                             lost=streams[b].random() < (.25 if state in ("shared", b) else .005))
                        for b in batch])
                case[policy] = session.rows
            traces.append(case)
    return traces, labels


def predict(policy, rows, planner_seed, *, timings=None):
    if len(rows) != max(BUDGETS):
        raise ValueError("Incomplete endpoint trace")
    session = ComparisonSession(policy, planner_seed)
    predictions, costs = {}, {}
    ranking = 0
    for end in range(8, len(rows)+1, 8):
        with span(timings, f"replan-{policy}-{end}"):
            plan = session.plan(8)
        batch = rows[end-8:end]
        if plan != [r["branch"] for r in batch]:
            raise ValueError("Unexpected branch plan")

        def timer(label):
            return span(timings, f"{label}-{policy}-{end}")

        session.observe(batch, timer=timer)
        if end in BUDGETS:
            snap = session.snapshot(timer=timer)
            predictions[str(end)] = snap["predictions"]
            ranking += snap["ranking_ns"]
            costs[str(end)] = dict(planner_ns=session.plan_ns,
                                   update_ns=session.update_ns, ranking_ns=ranking,
                                   **snap["predictions"]["bayes_v2"]["sent"])
    return predictions, costs


def replay(traces):
    """Freeze deterministic predictions separately from variable replay timings."""
    if len(traces) != len(HELD_OUT)*len(STATES):
        raise ValueError("Incomplete comparison")
    frozen, costs = [], []
    for i, case in enumerate(traces):
        if set(case) != set(BATCH_POLICIES):
            raise ValueError("Incomplete policy set")
        predictions, timings = {}, {}
        for policy in BATCH_POLICIES:
            predictions[policy], timings[policy] = predict(
                policy, case[policy], 73000 + i//len(STATES))
        frozen.append(predictions)
        costs.append(timings)
    return json.dumps(frozen, sort_keys=True, allow_nan=False), costs


def decisions(values, expected):
    errors = sum(x is not None and x != expected for x in values)
    return dict(n=len(values), correct=values.count(expected), wrong=errors,
                abstained=values.count(None), accuracy=values.count(expected)/len(values))


def metrics(rows, labels):
    groups = {}
    for method in METHODS:
        groups[method] = {}
        for state in STATES[1:]:
            choices = [row[method]["group_choice"] for row, y in zip(rows, labels) if y == state]
            groups[method][state] = decisions(choices, state)
    pairs = [(row["bayes_v2"], y) for row, y in zip(rows, labels)]
    healthy = decisions([p["detection"] for p, y in pairs if y == "healthy"], "healthy")
    fault = decisions([p["detection"] for p, y in pairs if y != "healthy"], "fault")
    controls = {}
    for method in METHODS:
        choices = [row[method]["group_choice"] for row, y in zip(rows, labels)
                   if y == "healthy"]
        controls[method] = dict(group_calls=len(choices)-choices.count(None),
                                no_group=choices.count(None))
    return dict(localization=groups, healthy_controls=controls,
                macro_accuracy={m: mean(g["accuracy"] for g in scores.values())
                                for m, scores in groups.items()},
                detection=dict(healthy=healthy, fault=fault, false_positive=healthy["wrong"],
                               false_negative=fault["wrong"]),
                calibration=calibration(pairs))


def score(frozen, costs, labels):
    cases = json.loads(frozen)
    if (len(cases) != len(labels) or len(costs) != len(labels)
            or len(labels) != len(HELD_OUT)*len(STATES)
            or any(set(labels[i:i+len(STATES)]) != set(STATES)
                   for i in range(0, len(labels), len(STATES)))):
        raise ValueError("Expected balanced held-out blocks")
    report = {}
    for policy in BATCH_POLICIES:
        report[policy] = {}
        for budget in map(str, BUDGETS):
            result = metrics([case[policy][budget] for case in cases], labels)
            samples = [case[policy][budget] for case in costs]
            result["mean_cost"] = {k: mean(s[k] for s in samples) for k in samples[0]}
            result["missing_branch"] = sum(min(s["upper"], s["lower"]) == 0 for s in samples)
            report[policy][budget] = result
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--replay", action="store_true", help="verify without labels")
    args = parser.parse_args()
    root = args.directory
    endpoints = root / "endpoints.json"
    predictions = root / "predictions.json"
    truth = root / "truth.json"
    if not args.replay:
        root.mkdir()
        traces, labels = simulate()
        endpoints.write_text(json.dumps(traces))
        truth.write_text(json.dumps(labels))
    frozen, costs = replay(json.loads(endpoints.read_text()))
    if args.replay:
        if frozen != predictions.read_text():
            raise ValueError("Prediction mismatch")
        return
    predictions.write_text(frozen)
    (root / "costs.json").write_text(json.dumps(costs))
    report = score(predictions.read_text(), costs, json.loads(truth.read_text()))
    (root / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
