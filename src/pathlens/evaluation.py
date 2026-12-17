"""Score frozen predictions after all trials have finished."""

import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from .stats import wilson
from math import log, sqrt


def interval(values: list) -> dict:
    low, high = wilson(sum(values), len(values))
    return dict(
        rate=mean(values), low=low, high=high, n=len(values)
    )


def evaluate(root: Path) -> None:
    groups = defaultdict(list)
    security = defaultdict(list)
    pairs = defaultdict(dict)
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        estimates = json.loads((d / "predictions.json").read_text())
        truth = json.loads((d / "truth.json").read_text())
        targets = set(truth["faults"])
        for budget, pred in estimates.items():
            if truth["schedule"] == "matched":
                if "assessment" in pred:
                    label = pred["assessment"]["label"]
                    hit = label in (
                        "probe/application inconsistency",
                        "class-dependent degradation",
                    )
                    security[truth["scenario"], truth["recognition"]].append(hit)
                continue
            for method, result in pred["rankings"].items():
                order = result["order"]
                ok = not result["abstain"]
                hits = len(set(order[:3]) & targets) if ok else 0
                scores = result["scores"]
                if method == "bayes":
                    pairs[int(budget), truth["seed"]][truth["schedule"]] = int(
                        ok and order[0] in targets
                    )
                boundary = scores[order[min(2, len(order)-1)]]
                above = {k for k in order if scores[k] > boundary + 1e-10}
                tied = {k for k in order if abs(scores[k]-boundary) <= 1e-10}
                expected_hits = len(above & targets) + (
                    (3-len(above)) * len(tied & targets) / len(tied)
                )
                groups[truth["schedule"], method, int(budget)].append(
                    dict(
                        top1=bool(ok and order[0] in targets),
                        top3=hits > 0,
                        abstain=not ok,
                        single=len(targets) == 1,
                        tie_averaged_precision3=expected_hits / 3 if ok else 0,
                        precision3=hits / 3,
                        recall3=hits / len(targets),
                        overhead=pred["planner_seconds"],
                        confidence=scores[order[0]],
                        correct=order[0] in targets,
                        brier=sum(
                            (v - int(k in targets)) ** 2 for k, v in scores.items()
                        ),
                    )
                )
    summary = []
    for (schedule, method, budget), rows in sorted(groups.items()):
        data = dict(schedule=schedule, method=method, budget=budget)
        for key in ["top1", "top3", "abstain"]:
            data[key] = interval([r[key] for r in rows])
        for key in ["precision3", "recall3", "overhead", "tie_averaged_precision3"]:
            data[key] = mean(r[key] for r in rows)
        if method == "bayes" and all(r["single"] for r in rows):
            data["brier"] = mean(r["brier"] for r in rows)
            data["calibration"] = []
            for i in range(5):
                subset = [r for r in rows if min(4, int(5 * r["confidence"])) == i]
                if subset:
                    data["calibration"].append(
                        dict(
                            confidence=mean(r["confidence"] for r in subset),
                            accuracy=interval([r["correct"] for r in subset]),
                        )
                    )
        summary.append(data)
    tests = [
        dict(
            scenario=s,
            recognition=r,
            alarm=interval(values),
            metric=(
                "FPR"
                if s in ("clean", "uniform")
                else (
                    "benign QoS alarm"
                    if s == "qos"
                    else (
                        "zero-recognition control" if s == "aware" and r == 0 else "TPR"
                    )
                )
            ),
        )
        for (s, r), values in sorted(security.items())
    ]
    targets80 = {}
    for row in summary:
        if row["top1"]["rate"] >= 0.8:
            targets80.setdefault(row["schedule"] + "/" + row["method"], row["budget"])
    differences = []
    for budget in sorted({b for b, seed in pairs}):
        for other in ("uniform", "random"):
            deltas = [v["adaptive"] - v[other] for (b, seed), v in pairs.items()
                      if b == budget and "adaptive" in v and other in v]
            if deltas:
                center = mean(deltas)
                radius = sqrt(2 * log(40) / len(deltas))
                differences.append(dict(budget=budget, comparator=other, n=len(deltas),
                                        adaptive_minus_other=center,
                                        hoeffding95=[max(-1, center-radius), min(1, center+radius)]))
    (root / "report.json").write_text(
        json.dumps(
            dict(
                source="simulation", paired_bayes=differences, localization=summary,
                security=tests,
                first_observed_budget_at_80pct=targets80,
            ),
            indent=2,
        )
    )
    plot(root, summary, tests)


def plot(root: Path, summary: list, tests: list) -> None:
    try:
        import matplotlib
    except ImportError:
        from .charts import draw
        draw(root, summary, tests)
        return

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for name, rows in [
        ("accuracy", summary),
        ("recognition", [r for r in tests if r["scenario"] == "aware"]),
    ]:
        if not rows:
            continue
        fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
        series = defaultdict(list)
        for r in rows:
            if name == "accuracy":
                series[r["schedule"] + " / " + r["method"]].append(
                    (r["budget"], r["top1"])
                )
            else:
                series["Application discrepancy"].append((r["recognition"], r["alarm"]))
        for label, points in series.items():
            x, y = zip(*sorted(points))
            ax.plot(x, [p["rate"] for p in y], "o-", label=label)
            ax.fill_between(
                x, [p["low"] for p in y], [p["high"] for p in y], alpha=0.08
            )
        ax.set(
            ylim=(-0.03, 1.03),
            xlabel=(
                "Probe budget"
                if summary and name == "accuracy"
                else "Recognition probability"
            ),
            ylabel="Top-1 accuracy" if name == "accuracy" else "Alarm rate",
            title="Synthetic trials | 95% Wilson intervals",
        )
        ax.legend(loc="upper left", bbox_to_anchor=(1, 1))
        fig.savefig(root / (name + ".png"), dpi=160)
        plt.close(fig)
