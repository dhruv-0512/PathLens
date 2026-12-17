"""Evaluation boundary. Ground truth enters only after prediction files are frozen."""
import json
from collections import Counter, defaultdict
from math import sqrt, log
from statistics import mean
from random import Random

from .evaluation import interval
from .measured import GROUPS, POLICIES, BUDGETS


def score(pred, target):
    group = next(g for g, members in GROUPS.items() if target in members)
    link = pred["link"]
    scores = pred["group_scores"]
    return dict(exact=not link["abstain"] and link["order"][0] == target,
                exact_abstain=bool(link["abstain"]), tied_links=len(link["tied"]),
                correct=pred["group_choice"] == group, abstain=pred["group_choice"] is None,
                confidence=max(scores.values()),
                brier=sum((v-int(g == group))**2 for g, v in scores.items()))


def aggregate(rows, bayes):
    report = {key: interval([r[key] for r in rows])
              for key in ("correct", "abstain", "exact", "exact_abstain")}
    report["mean_top_tie_size"] = mean(r["tied_links"] for r in rows)
    if bayes:
        report["group_brier"] = mean(r["brier"] for r in rows)
        bins = defaultdict(list)
        for r in rows:
            if not r["abstain"]:
                bins[min(4, int(r["confidence"]*5))].append(r)
        report["calibration_decisions_only"] = [
            dict(bin=i, confidence=mean(r["confidence"] for r in b),
                 accuracy=interval([r["correct"] for r in b])) for i, b in sorted(bins.items())]
    return report


def evaluate(root):
    trials = sorted(root.glob("trial-*"))
    data = []
    protocol = json.loads((root/"protocol.json").read_text())
    if protocol["trials"] != len(trials) or not trials:
        raise ValueError("Trial count mismatch")
    if (tuple(protocol["budgets"]) != BUDGETS or tuple(protocol["policies"]) != POLICIES
            or protocol["batch"] != 8 or protocol["diagnostic_packets"] != 192
            or protocol["control_packets"] != 768):
        raise ValueError("Unsupported controlled study protocol")
    rng = Random(json.loads((root/"scoring-seed.json").read_text())["seed"])
    for i, folder in enumerate(trials):
        if folder.name != f"trial-{i:04d}":
            raise ValueError("Trial sequence mismatch")
        manifest = json.loads((folder/"manifest.json").read_text())
        if not manifest["cleaned"]:
            raise ValueError("Unclean trial")
        frozen = json.loads((folder/"frozen.json").read_text())
        ledger = json.loads((folder/"truth.json").read_text())
        target = rng.choice(("ur", "dr", "entry"))
        if ledger["link"] != target or ledger["configured_loss"] != .25:
            raise ValueError("Intervention ledger differs from protocol draw")
        if manifest["schema"] == 2:
            evidence = json.loads((folder/"queue-evidence.json").read_text())
            controls = [("u", "tor", 100), ("d", "tor", 100)]
            diagnostic = {"ur": ("u", "tor", 25), "dr": ("d", "tor", 25),
                          "entry": ("a", "tol", 25)}[target]
            if ([(e["role"], e["device"], e["percent"]) for e in evidence]
                    != controls + [diagnostic] + controls or
                    not all(e[k] for e in evidence for k in ("before", "installed", "end", "cleared"))):
                raise ValueError("Queue evidence does not match trial")
        elif manifest["schema"] != 1:
            raise ValueError("Unknown trial schema")
        data.append((frozen, target))
    results = []
    comparisons = []
    for budget in BUDGETS:
        paired = {}
        for policy in POLICIES:
            samples = [(f[policy][str(budget)], t) for f, t in data]
            timing = {k: mean(s[k] for s, _ in samples)/1e6
                      for k in ("planner_ns", "update_ns", "ranking_ns")}
            for method in ("naive", "vote", "bayes"):
                rows = [score(s["predictions"][method], t) for s, t in samples]
                if method == "bayes":
                    paired[policy] = [int(r["correct"]) for r in rows]
                results.append(dict(policy=policy, budget=budget, method=method,
                                    mean_ms={k[:-3]: v for k, v in timing.items()},
                                    **aggregate(rows, method == "bayes")))
        for comparator in ("uniform", "random"):
            delta = mean(a-b for a, b in zip(paired["adaptive"], paired[comparator]))
            radius = sqrt(2*log(40)/len(data))
            comparisons.append(dict(budget=budget, comparator=comparator, difference=delta,
                                    hoeffding95=[max(-1, delta-radius), min(1, delta+radius)]))
    return dict(source="live-udp-online", trials=len(data), metrics=results,
                interventions=dict(Counter(t for _, t in data)),
                paired_bayes=comparisons)
