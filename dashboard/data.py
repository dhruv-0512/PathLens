"""Offline, read-only projections of selected TomoNet-X reports."""
import csv
import hashlib
import io
import json
import math
import os
import re
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = 1
LIMIT = 1 << 20
SOURCE_LIMITS = {"runs/ml-robust-v1.json": 32 << 20}
REPLAY = "runs/replay-9PgWOcS7/result/"
WINDOWS = "docs/results/stage-a/windows.csv"
FROZEN = {f"trial-{i:04d}": f"runs/controlled-nWR69gsh/study/trial-{i:04d}/frozen.json"
          for i in range(3)}
FROZEN["replay"] = REPLAY + "frozen.json"
CATALOG = {
    "stage_a": ("measured", "docs/results/stage-a/audit.json"),
    "builds": ("measured", "docs/results/stage-a/attempts.csv"),
    "cells": ("measured", "docs/results/stage-a/cells.csv"),
    "pilot": ("measured", "docs/results/pilot-audit.json"),
    "scores": ("measured", "runs/controlled-nWR69gsh/study/report.json"),
    "icmp": ("measured", "docs/results/live-nUi5w84W-icmp.json"),
    "replay": ("measured_replay", REPLAY + "group_hits.json"),
    "security": ("synthetic", "docs/STAGE_B_PROGRESS.md"),
    "benchmark": ("synthetic", "dashboard/data_v6/synthetic.json"),
    "ml_full": ("synthetic", "runs/ml-full.json"),
    "ml_robust": ("synthetic", "runs/ml-robust-v1.json"),
    "ml": ("synthetic", "docs/LOSS_EVALUATION.md"),
    **{name: ("simulation", f"docs/results/{name}.json")
       for name in ("controls", "dev", "stress", "validation")},
}
POLICIES = ("uniform", "random", "adaptive")
METHODS = ("bayes", "vote", "naive")
ML_FULL_SHA256 = "12c28ad01e867c2be9bfd51f8c7b744dd0ad504b5f81a925328b7cfbd621ec4b"
ML_FULL_MODELS = ("centroid", "logistic", "random_forest", "statistical", "xgboost")
ML_FULL_CLASSES = ("application", "baseline", "both_paths", "bulk", "lower_only")
ML_FULL_CONDITIONS = ("id", "weak", "burst", "route_mix")
INVALID = (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, csv.Error)


def require(condition):
    if not condition:
        raise ValueError("invalid report")


def read_report(root, relative):
    # Pin each directory against replacement and never follow links.
    require(relative == WINDOWS or relative in FROZEN.values() or relative in {p for _, p in CATALOG.values()})
    directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(root, directory)
    try:
        parts = Path(relative).parts
        for part in parts[:-1]:
            child = os.open(part, directory, dir_fd=fd)
            os.close(fd)
            fd = child
        file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW,
                          dir_fd=fd)
        with os.fdopen(file_fd, "rb", buffering=0) as stream:
            info = os.fstat(file_fd)
            limit = SOURCE_LIMITS.get(relative, LIMIT)
            require(stat.S_ISREG(info.st_mode) and info.st_size <= limit)
            data = stream.read(limit + 1)
            require(len(data) <= limit)
            return data.decode("utf-8")
    finally:
        os.close(fd)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def number(value):
    result = float(value)
    require(math.isfinite(result))
    return result


def count(value, minimum=0):
    require(type(value) is int and minimum <= value <= 2**53 - 1)
    return value


def fraction(value):
    require(type(value) in (float, int) and 0 <= value <= 1)
    return value


def choice(value, options):
    require(value in options)
    return value


def ratio(metric, hits, total, population, **dims):
    require(count(hits) <= count(total, 1))
    return dict(metric=metric, dimensions=dims, value=hits / total,
                unit="fraction", numerator=hits, denominator=total,
                population=population)


def estimate(metric, obj, **dims):
    value = fraction(obj["rate"])
    low, high = fraction(obj["low"]), fraction(obj["high"])
    require(low - 1e-12 <= value <= high + 1e-12)
    return dict(metric=metric, dimensions=dims, value=value, unit="fraction",
                denominator=count(obj["n"], 1), population="trials",
                low=low, high=high)


def table(source, text):
    security = source == "security"
    header = ("| Synthetic case | Excess | Bulk vs probe | Application vs probe |"
              if security else "| Policy | Decisions | Abstentions | Correct | Errors including abstentions | Wrong among decisions | Correct on common decisions |")
    lines = text.splitlines()
    require(lines.count(header) == 1)
    start = lines.index(header)
    if security:
        match = re.search(r"Counts out of ([0-9]+) follow\.$", lines[start-2])
        require(match)
        total = count(int(match[1]), 1)
        labels = ("Clean", "Uniform", "Class-dependent", "Benign QoS",
                  "Application gap", "Route mix")
    else:
        require("## Short budget replay" in lines[:start])
        labels = ("Forced centroid", "Detector paired with forced",
                  "Threshold centroid", "Detector paired with threshold")
    populations = {}
    seen = set()
    for line in lines[start+2:]:
        if not line.startswith("|"):
            break
        require(line.endswith("|"))
        label, *cells = [s.strip() for s in line[1:-1].split("|")]
        seen.add(choice(label, labels))
        if security:
            for metric, cell in zip(("excess", "bulk_gap", "application_gap"),
                                    cells, strict=True):
                yield ratio(metric, int(cell), total, "seeds", scenario=label)
        else:
            pairs = [tuple(map(int, cell.split("/"))) for cell in cells]
            (d, n), (a, na), (c, nc), (e, ne), (_, nd), (_, common) = pairs
            require(n == na == nc == ne == d+a == c+e and nd == d and
                    common <= d and c + pairs[4][0] == d and pairs[5][0] <= c)
            require(common - pairs[5][0] <= pairs[4][0])
            populations[label] = (n, d, common)
            for metric, (hits, size), pop in zip(
                    ("coverage", "abstain", "correct", "error", "wrong", "common_correct"),
                    pairs, ("cases",)*4 + ("decisions", "common_decisions"), strict=True):
                if size == 0 and hits == 0 and metric in ("wrong", "common_correct"):
                    continue
                yield ratio(metric, hits, size, pop, policy=label, budget="short")
    require(seen == set(labels))
    if not security:
        require(len({v[0] for v in populations.values()}) == 1)
        for left, right in (labels[:2], labels[2:]):
            n, decisions, common = populations[left]
            _, other, shared = populations[right]
            require(common == shared and decisions + other - n <= common)
        # Only the explicitly scored outcomes in the archived prose are known.
        paragraph = "\n".join(lines[start+2:]).partition("\n## ")[0]
        full = re.findall(
            r"(?m)^Full-budget forced and detector scores were ([0-9]{1,15})/([0-9]{1,15}) each\.[ \n]"
            r"Thresholding[ \n]abstained on ([0-9]{1,15})/([0-9]{1,15}) and both were correct "
            r"on ([0-9]{1,15})/([0-9]{1,15}) common decisions\.$", paragraph)
        if len(full) == 1 and paragraph.count("Full-budget") == 1:
            score, total, unresolved, eligible, hits, shared = map(int, full[0])
            if (total == eligible == n and score <= total and
                    hits <= min(score, shared) and shared <= total - unresolved and
                    shared - hits <= total - score and score - unresolved <= shared):
                for policy in ("Forced centroid", "Detector"):
                    yield ratio("correct", score, total, "cases", policy=policy, budget="full")
                yield ratio("abstain", unresolved, total, "cases",
                            policy="Threshold centroid", budget="full")
                if shared:
                    for policy in labels[2:]:
                        yield ratio("common_correct", hits, shared, "common_decisions",
                                    policy=policy, budget="full")


def benchmark_rows(text):
    """Accept only the reviewed held-out artifact, never a smoke run or retry."""
    doc = json.loads(text, object_pairs_hook=unique)
    digest = doc.pop("sha256")
    payload = json.dumps(doc, sort_keys=True, allow_nan=False, indent=2)
    require(hashlib.sha256(payload.encode()).hexdigest() == digest ==
            "948b99c1f84a3c94404e0a9494d6175abcb17741a835090c858b162a53b19a32")
    meta = doc["metadata"]
    require(meta["schema"] == "tomonet.synthetic.v6.1" and meta["synthetic_only"] is True
            and meta["mode"] == "exploratory_held_out")
    for budget, block in doc["results"].items():
        for condition, group in block["conditions"].items():
            base = dict(condition=condition, budget=budget, outcomes=meta["budgets"][budget],
                        sessions=group["sessions"], unavailable=", ".join(block["unavailable"]))
            for model, modes in group["models"].items():
                for mode, m in modes.items():
                    dims = dict(base, method=model, policy=mode)
                    matrix = m["confusion"]
                    n = count(m["eligible"], 1)
                    d = count(m["decisions"])
                    hits = count(m["correct"])
                    require(sum(sum(row.values()) for row in matrix.values()) == n)
                    require(sum(row[y] for y, row in matrix.items()) == hits)
                    require(sum(row["unresolved"] for row in matrix.values()) == n-d == m["abstentions"])
                    for metric, a, b in (("accuracy", hits, n), ("coverage", d, n),
                                         ("selective_accuracy", hits, d)):
                        if b:
                            require(m[metric] == a/b)
                            yield ratio(metric, a, b, "decisions" if metric == "selective_accuracy" else "cases", **dims)
                    for y, row in matrix.items():
                        support = sum(row.values())
                        predicted = sum(r[y] for r in matrix.values())
                        cls = m["per_class"][y]
                        require((support, predicted) == (cls["support"], cls["predicted"]))
                        for prediction, value in row.items():
                            yield ratio("confusion", value, support, "actual_class",
                                        label=y, prediction=prediction, **dims)
                        for metric, a, b in (("precision", row[y], predicted),
                                             ("recall", row[y], support),
                                             ("f1", 2*row[y], predicted+support)):
                            if b:
                                require(cls[metric] == a/b)
                                yield ratio(metric, a, b, {"precision": "predicted_class",
                                            "recall": "actual_class", "f1": "actual_plus_predicted"}[metric],
                                            label=y, **dims)


def ml_full_rows(text):
    """Validate and project the immutable, aggregate-only ML v6.1 artifact."""
    doc = json.loads(text, object_pairs_hook=unique)
    require(type(doc) is dict and set(doc) == {"metadata", "results", "sha256"})
    digest = doc.pop("sha256")
    payload = json.dumps(doc, sort_keys=True, allow_nan=False, indent=2)
    require(digest == ML_FULL_SHA256 and hashlib.sha256(payload.encode()).hexdigest() == digest)
    meta, results = doc["metadata"], doc["results"]
    require(meta["schema"] == "tomonet.synthetic.v6.1" and meta["synthetic_only"] is True
            and meta["mode"] == "exploratory_held_out"
            and meta["source_sha256"] == "08e381b2dc4afe02e0e255b8a7c2d7891eb87edb1a239dab60a0cf8d5fa1b970"
            and meta["train_sessions"] == 40 and meta["development_sessions"] == 10
            and meta["evaluation_sessions"] == 80 and meta["draws"] == 2
            and meta["session_resamples"] == 1000 and meta["bootstrap_seed"] == 603
            and meta["budgets"] == {"short": 192, "full": 1536}
            and meta["protocol"] == "V6_ML_PROTOCOL.md")
    require(set(results) == {"short", "full"})
    for budget, block in results.items():
        require(set(block) == {"calibration", "conditions", "unavailable"})
        require(type(block["unavailable"]) is dict and not block["unavailable"])
        require(set(block["conditions"]) == set(ML_FULL_CONDITIONS))
        require(set(block["calibration"]) == set(ML_FULL_MODELS) - {"statistical"})
        for model, calibration in block["calibration"].items():
            require(set(calibration) == {"eligible", "accepted", "detector", "cutoff"})
            eligible = count(calibration["eligible"], 1)
            accepted = count(calibration["accepted"])
            detector = count(calibration["detector"])
            number(calibration["cutoff"])
            require(eligible == 100 and accepted <= eligible and detector <= eligible)
        for condition, group in block["conditions"].items():
            require(set(group) == {"sessions", "models"}
                    and count(group["sessions"], 1) == 20
                    and set(group["models"]) == set(ML_FULL_MODELS))
            base = dict(condition=choice(condition, ML_FULL_CONDITIONS), budget=budget,
                        outcomes=meta["budgets"][budget], sessions=group["sessions"])
            eligible_expected = group["sessions"] * 10
            for model in ML_FULL_MODELS:
                modes = group["models"][model]
                expected_modes = {"raw"} if model == "statistical" else {"raw", "calibrated"}
                require(set(modes) == expected_modes)
                for mode, report in modes.items():
                    fields = {"abstentions", "accuracy", "accuracy_ci95", "confusion", "correct",
                              "coverage", "decisions", "eligible", "macro_f1", "per_class",
                              "selective_accuracy", "selective_error", "wrong_decisions"}
                    if model != "statistical":
                        fields.add("common")
                    require(set(report) == fields)
                    dims = dict(base, method=model, policy=mode)
                    eligible = count(report["eligible"], 1)
                    decisions = count(report["decisions"])
                    correct = count(report["correct"])
                    abstentions = count(report["abstentions"])
                    wrong = count(report["wrong_decisions"])
                    require(eligible == eligible_expected and decisions + abstentions == eligible
                            and correct + wrong == decisions)
                    matrix = report["confusion"]
                    require(type(matrix) is dict and set(matrix) == set(ML_FULL_CLASSES))
                    support_by_class = {}
                    predicted_by_class = {label: 0 for label in ML_FULL_CLASSES}
                    diagonal = 0
                    for actual in ML_FULL_CLASSES:
                        row = matrix[actual]
                        require(type(row) is dict and set(row) == {*ML_FULL_CLASSES, "unresolved"})
                        support = sum(count(v) for v in row.values())
                        require(support == eligible_expected // len(ML_FULL_CLASSES))
                        support_by_class[actual] = support
                        for predicted, value in row.items():
                            value = count(value)
                            if predicted in predicted_by_class:
                                predicted_by_class[predicted] += value
                            if predicted == actual:
                                diagonal += value
                            yield ratio("confusion", value, support, "actual_class",
                                        label=actual, prediction=predicted, **dims)
                    require(sum(support_by_class.values()) == eligible and diagonal == correct)
                    require(sum(matrix[y]["unresolved"] for y in ML_FULL_CLASSES) == abstentions)
                    if model != "statistical":
                        common = report["common"]
                        require(type(common) is dict and set(common) == {"n", "statistical", "model"}
                                and count(common["n"]) <= eligible
                                and fraction(common["statistical"]) <= 1
                                and fraction(common["model"]) <= 1)
                    for metric, expected in (("accuracy", correct / eligible),
                                             ("coverage", decisions / eligible),
                                             ("selective_accuracy", correct / decisions if decisions else None),
                                             ("selective_error", wrong / decisions if decisions else None)):
                        value = report[metric]
                        require((value is None) if expected is None else
                                (type(value) in (float, int) and math.isclose(value, expected, rel_tol=1e-12, abs_tol=1e-12)))
                    ci = report["accuracy_ci95"]
                    require(type(ci) is list and len(ci) == 2)
                    low, high = map(fraction, ci)
                    accuracy = correct / eligible
                    require(low <= accuracy <= high)
                    yield dict(metric="accuracy", dimensions=dims, value=accuracy, unit="fraction",
                               numerator=correct, denominator=eligible, population="cases",
                               low=low, high=high)
                    yield ratio("coverage", decisions, eligible, "cases", **dims)
                    yield ratio("abstention_rate", abstentions, eligible, "cases", **dims)
                    if decisions:
                        yield ratio("selective_accuracy", correct, decisions, "decisions", **dims)
                        yield ratio("selective_error", wrong, decisions, "decisions", **dims)
                    f1_values = []
                    require(set(report["per_class"]) == set(ML_FULL_CLASSES))
                    for label in ML_FULL_CLASSES:
                        cls = report["per_class"][label]
                        support = support_by_class[label]
                        predicted = predicted_by_class[label]
                        tp = matrix[label][label]
                        require(count(cls["support"]) == support and count(cls["predicted"]) == predicted)
                        for metric, numerator, denominator, population in (
                                ("precision", tp, predicted, "predicted_class"),
                                ("recall", tp, support, "actual_class"),
                                ("f1", 2*tp, support+predicted, "actual_plus_predicted")):
                            expected = numerator / denominator if denominator else None
                            value = cls[metric]
                            require((value is None) if expected is None else
                                    (type(value) in (float, int) and math.isclose(value, expected, rel_tol=1e-12, abs_tol=1e-12)))
                            if value is not None:
                                yield dict(metric=metric, dimensions=dict(dims, label=label),
                                           value=value, unit="fraction", denominator=denominator,
                                           population=population)
                        if cls["f1"] is not None:
                            f1_values.append(cls["f1"])
                    macro = report["macro_f1"]
                    expected_macro = sum(f1_values) / len(ML_FULL_CLASSES)
                    require(type(macro) in (float, int) and math.isclose(macro, expected_macro,
                                                                           rel_tol=1e-12, abs_tol=1e-12))
                    yield dict(metric="macro_f1", dimensions=dims, value=macro, unit="fraction",
                               denominator=len(ML_FULL_CLASSES), population="classes")


ROBUST_CLASSES = ("baseline", "both_paths", "lower_only", "bulk", "application")
ROBUST_METHODS = ("statistical", "centroid", "logistic", "random_forest", "xgboost", "hybrid")
ROBUST_CONDITIONS = ("id_iid", "weak_iid", "moderate_iid", "background_shift",
                     "weak_correlated", "id_correlated")


def ml_robust_rows(text):
    """Validate and project the versioned V1 robustness report, excluding raw sessions."""
    doc = json.loads(text, object_pairs_hook=unique, parse_float=number, parse_constant=number)
    require(type(doc) is dict and set(doc) == {"metadata", "results", "sha256"})
    digest = doc.pop("sha256")
    canonical = json.dumps(doc, sort_keys=True, allow_nan=False, separators=(",", ":"))
    require(type(digest) is str and hashlib.sha256(canonical.encode()).hexdigest() == digest)
    meta = doc["metadata"]
    require(meta["schema"] == "tomonet.synthetic.ml_robust.v1" and meta["synthetic_only"] is True
            and meta["mode"] == "frozen_held_out" and meta["evaluation_sessions"] == 120
            and meta["sessions_per_condition"] == 20 and meta["train_sessions"] == 54
            and meta["development_sessions"] == 18 and meta["budgets"] == {"short": 192, "full": 1536}
            and set(doc["results"]) == {"short", "full"})
    expected_splits = {"id_only_train": [2000, 2053], "multi_intensity_train": [2054, 2107],
                       "id_only_dev": [2108, 2125], "mixed_dev": [2126, 2143],
                       "held_out": [2144, 2263]}
    require(meta["splits"] == expected_splits and meta["classes"] == list(ROBUST_CLASSES)
            and set(meta["conditions"]) == set(ROBUST_CONDITIONS))
    source_digest = hashlib.sha256()
    for relative in meta["source_files"]:
        require(relative in {"scripts/benchmark_ml_robust.py", "scripts/loss_patterns.py",
                "scripts/security_analysis.py", "src/tomonet/ml_robust_v1.py",
                "src/tomonet/ml_robust_models.py", "src/tomonet/ml_robust_evaluation.py",
                "src/tomonet/ml_v6/models.py", "src/tomonet/ml_v6/evaluation.py",
                "docs/ML_ROBUSTNESS_PROTOCOL.md"})
        source_digest.update(relative.encode()); source_digest.update(b"\0")
        source_digest.update((ROOT / relative).read_bytes()); source_digest.update(b"\0")
    require(source_digest.hexdigest() == meta["source_sha256"]
            and hashlib.sha256((ROOT / "docs/ML_ROBUSTNESS_PROTOCOL.md").read_bytes()).hexdigest()
            == meta["protocol_sha256"])
    records_out = []
    for budget, block in doc["results"].items():
        require(set(block) == {"calibration", "fit_runtime", "conditions"}
                and set(block["conditions"]) == set(ROBUST_CONDITIONS))
        for regime, fitted in block["fit_runtime"].items():
            require(regime in ("id_only", "multi_intensity"))
            for key, timing in fitted.items():
                method, feature = key.split("/", 1)
                require(method in ("centroid", "logistic", "random_forest", "xgboost")
                        and feature in ("rate_z", "anscombe_z"))
                dims = dict(budget=budget, method=method, regime=regime, feature=feature,
                            dataset_version="v1")
                for name in ("feature_fit_wall_ns", "feature_fit_cpu_ns",
                             "model_fit_wall_ns", "model_fit_cpu_ns"):
                    if name in timing:
                        records_out.append(dict(metric="fit_"+name, dimensions=dims,
                            value=count(timing[name])/1_000_000, unit="milliseconds", population="fit"))
        for condition, group in block["conditions"].items():
            require(count(group["sessions"], 1) == 20 and len(group["session_ids"]) == 20
                    and len(set(group["session_ids"])) == 20
                    and set(group["models"]) == set(ROBUST_METHODS))
            env = meta["conditions"][condition]
            require(group["environment"] == {"elevated": env["elevated"],
                    "background": env["background"], "rho": env["rho"]})
            base = dict(condition=condition, budget=budget, outcomes=meta["budgets"][budget],
                        sessions=20, dataset_version="v1")
            for method in ROBUST_METHODS:
                model = group["models"][method]
                for regime, transforms in model.items():
                    require(regime in ("shared", "id_only", "multi_intensity"))
                    for transform, policies in transforms.items():
                        require(transform in ("endpoint", "rate_z", "anscombe_z"))
                        for policy, report in policies.items():
                            require(policy in ("raw", "calibrated", "hybrid"))
                            if method == "statistical":
                                require((regime, transform, policy) == ("shared", "endpoint", "raw"))
                            elif method == "hybrid":
                                require((regime, transform, policy) == ("multi_intensity", "anscombe_z", "hybrid"))
                            else:
                                require(regime in ("id_only", "multi_intensity") and
                                        transform in ("rate_z", "anscombe_z") and
                                        policy in ("raw", "calibrated"))
                            dims = dict(base, method=method, regime=regime,
                                        feature=transform, policy=policy)
                            matrix = report["confusion"]
                            require(len(matrix) == len(ROBUST_CLASSES) and
                                    all(len(row) == len(ROBUST_CLASSES)+1 for row in matrix))
                            total = sum(sum(row) for row in matrix)
                            require(total == report["eligible"] == 200)
                            correct = sum(matrix[i][i] for i in range(len(ROBUST_CLASSES)))
                            decisions = sum(sum(row[:-1]) for row in matrix)
                            require(correct == report["correct"] and decisions == report["decisions"]
                                    and total-decisions == report["abstentions"])
                            sessions = report["session_confusion"]
                            require([r["session"] for r in sessions] == group["session_ids"])
                            summed = [[sum(s["confusion"][i][j] for s in sessions)
                                       for j in range(len(ROBUST_CLASSES)+1)]
                                      for i in range(len(ROBUST_CLASSES))]
                            require(summed == matrix and all(sum(map(sum, s["confusion"])) == 10
                                                           for s in sessions))
                            supports = [sum(matrix[i]) for i in range(len(ROBUST_CLASSES))]
                            predicted = [sum(matrix[i][j] for i in range(len(ROBUST_CLASSES)))
                                         for j in range(len(ROBUST_CLASSES))]
                            tps = [matrix[i][i] for i in range(len(ROBUST_CLASSES))]
                            precision = [t/p if p else 0 for t, p in zip(tps, predicted)]
                            recall = [t/n if n else 0 for t, n in zip(tps, supports)]
                            f1 = [2*t/(n+p) if n+p else 0 for t,n,p in zip(tps,supports,predicted)]
                            selective_accuracy = correct/decisions if decisions else 0
                            derived = {"macro_precision": sum(precision)/5,
                                "macro_recall": sum(recall)/5, "macro_f1": sum(f1)/5,
                                "selective_accuracy": selective_accuracy,
                                "selective_error": 1-selective_accuracy}
                            for metric, expected in derived.items():
                                require(math.isclose(report["metrics"][metric]["value"], expected,
                                                     rel_tol=1e-12, abs_tol=1e-12))
                            for metric, expected in (("accuracy", correct/total),
                                    ("coverage", decisions/total),
                                    ("abstention_rate", (total-decisions)/total),
                                    ("balanced_accuracy", sum(matrix[i][i]/sum(matrix[i])
                                        for i in range(len(ROBUST_CLASSES)))/len(ROBUST_CLASSES))):
                                item = report["metrics"][metric]
                                value = fraction(item["value"])
                                ci = item["ci95"]
                                require(math.isclose(value, expected, rel_tol=1e-12, abs_tol=1e-12)
                                        and len(ci) == 2 and fraction(ci[0]) <= value <= fraction(ci[1]))
                                records_out.append(dict(metric=metric, dimensions=dims, value=value,
                                    unit="fraction", numerator=correct if metric == "accuracy" else None,
                                    denominator=total, population="cases", low=ci[0], high=ci[1]))
                            for metric in ("macro_precision", "macro_recall", "macro_f1",
                                           "selective_accuracy", "selective_error"):
                                item = report["metrics"][metric]
                                value = fraction(item["value"])
                                ci = item["ci95"]
                                require(len(ci) == 2 and fraction(ci[0]) <= value <= fraction(ci[1]))
                                records_out.append(dict(metric=metric, dimensions=dims, value=value,
                                    unit="fraction", denominator=total, population="cases",
                                    low=ci[0], high=ci[1]))
                            for i, label in enumerate(ROBUST_CLASSES):
                                cls = report["per_class"][label]
                                require(count(cls["support"]) == supports[i]
                                        and count(cls["predicted"]) == predicted[i]
                                        and math.isclose(cls["precision"], precision[i], abs_tol=1e-12)
                                        and math.isclose(cls["recall"], recall[i], abs_tol=1e-12)
                                        and math.isclose(cls["f1"], f1[i], abs_tol=1e-12))
                                for metric in ("precision", "recall", "f1"):
                                    key = metric+"_ci95"
                                    value = fraction(cls[metric])
                                    low, high = cls[key]
                                    require(fraction(low) <= value <= fraction(high))
                                    records_out.append(dict(metric="per_class_"+metric,
                                        dimensions=dict(dims, label=label), value=value,
                                        unit="fraction", denominator=cls["support"],
                                        population="actual_class", low=low, high=high))
                                for j, prediction in enumerate((*ROBUST_CLASSES, "unresolved")):
                                    records_out.append(dict(metric="confusion", dimensions=dict(
                                        dims, label=label, prediction=prediction), value=matrix[i][j]/sum(matrix[i]),
                                        unit="fraction", numerator=matrix[i][j], denominator=sum(matrix[i]),
                                        population="actual_class"))
                            runtime = report["runtime"]
                            for name, value in runtime.items():
                                if name.endswith("_us_per_case"):
                                    records_out.append(dict(metric="runtime_"+name,
                                        dimensions=dims, value=number(value), unit="microseconds/case",
                                        population="cases"))
            # Paired contrasts are aggregate results; preserve interval and sign.
            for comparison, metrics in group["paired_improvements"].items():
                def walk(node, path=()):
                    if isinstance(node, dict) and set(node) == {"value", "ci95"}:
                        value = float(node["value"]); low, high = map(float, node["ci95"])
                        require(all(math.isfinite(x) for x in (value, low, high)) and low <= value <= high)
                        records_out.append(dict(metric="paired_delta", dimensions=dict(base,
                            comparison=comparison, contrast="/".join(path[:-1]), measure=path[-1]),
                            value=value, unit="fraction", low=low, high=high, population="sessions"))
                    elif isinstance(node, dict):
                        for k, v in node.items(): walk(v, path+(k,))
                walk(metrics)
    return records_out


def records(source, text):
    if source == "benchmark":
        yield from list(benchmark_rows(text))
        return
    if source == "ml_full":
        yield from list(ml_full_rows(text))
        return
    if source == "ml_robust":
        yield from ml_robust_rows(text)
        return
    if source in ("ml", "security"):
        yield from table(source, text)
        return
    if source == "builds":
        reader = csv.DictReader(io.StringIO(text), strict=True)
        require(reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames))
        attempts = set()
        totals = dict(complete=0, cleaned=0, stable=0)
        for row in reader:
            require(None not in row and None not in row.values())
            attempt = count(int(row["attempt"]))
            require(attempt not in attempts)
            attempts.add(attempt)
            for field in totals:
                totals[field] += choice(row[field], ("True", "False")) == "True"
        for field, total in totals.items():
            yield ratio(field, total, len(attempts), "builds")
        return
    if source == "cells":
        reader = csv.DictReader(io.StringIO(text), strict=True)
        require(reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames))
        for row in reader:
            require(None not in row)
            dims = dict(condition=choice(row["condition"], ("upper", "lower", "shared")),
                        nominal_percent=count(int(row["percent"])))
            require(dims["nominal_percent"] <= 100)
            item = ratio("loss", int(row["lost"]), int(row["n"]), "packets", **dims)
            interval = estimate("loss", dict(rate=number(row["rate"]), n=item["denominator"],
                                low=number(row["low"]), high=number(row["high"])), **dims)
            require(math.isclose(interval["value"], item["value"]))
            yield dict(item, low=interval["low"], high=interval["high"])
        return
    obj = json.loads(text, object_pairs_hook=unique, parse_float=number,
                     parse_constant=number)
    require(isinstance(obj, dict))
    if source == "stage_a":
        yield ratio("delivery", obj["received"], obj["sent"], "packets")
        queues = obj["diagnostic_queue_totals"]
        yield ratio("loss", queues["udp_lost"], queues["exposed"], "exposed_packets")
    elif source == "pilot":
        for trial, row in obj.items():
            if trial == "historical":
                continue
            require(re.fullmatch(r"trial-[0-9]{4}", trial))
            for policy in POLICIES:
                data = row["policies"][policy]
                for path in ("upper", "lower"):
                    yield ratio("loss", data["losses"][path], data["sent"][path],
                                "packets", trial=trial, policy=policy, path=path,
                                target=choice(row["target"], ("ur", "dr", "shared")))
    elif source == "icmp":
        require(obj["source"] == "measured-icmp")
        for phase in ("baseline", "impaired", "recovered"):
            row = obj["phases"][phase]
            item = ratio("loss", row["lost"], row["sent"], "packets", phase=phase)
            require(math.isclose(item["value"], fraction(row["rate"])))
            low, high = row["wilson95"]
            require(fraction(low) <= item["value"] <= fraction(high))
            yield dict(item, low=low, high=high)
    elif source == "replay":
        for policy in ("recorded", *POLICIES):
            for budget, scores in obj[policy].items():
                require(re.fullmatch("[1-9][0-9]*", budget))
                for method in METHODS:
                    require(type(scores[method]) is bool)
                    yield ratio("group_hit", int(scores[method]), 1, "traces",
                                policy=policy, budget=count(int(budget)), method=method)
    else:
        pilot = source == "scores"
        require(obj["source"] == ("live-udp-online" if pilot else "simulation"))
        if source == "controls":
            for row in obj["security"]:
                yield estimate("alarm", row["alarm"],
                               scenario=choice(row["scenario"], ("aware", "selective", "uniform", "qos", "clean")),
                               recognition=fraction(row["recognition"]),
                               label=choice(row["metric"], ("TPR", "FPR", "benign QoS alarm", "zero-recognition control")))
            return
        for row in obj["metrics" if pilot else "localization"]:
            dims = dict(policy=choice(row["policy" if pilot else "schedule"], POLICIES),
                        method=choice(row["method"], METHODS), budget=count(row["budget"], 1))
            metrics = ["correct", "abstain", "exact"] if pilot else ["top1", "top3", "abstain"]
            if pilot and "exact_abstain" in row:
                metrics.append("exact_abstain")
            for metric in metrics:
                item = estimate(metric, row[metric], **dims)
                if pilot:
                    require(item["denominator"] == count(obj["trials"], 1))
                yield item


def diagnostic_context(root, audit):
    """Reconcile diagnostic exposure and block windows before projecting counts."""
    def rows():
        text = read_report(root, WINDOWS)
        reader = csv.DictReader(io.StringIO(text), strict=True)
        require(reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames))
        for row in reader:
            require(None not in row and None not in row.values())
            yield row, count(int(row["attempt"]))

    phases = {"baseline", "recovery", "diagnostic", "pre-upper", "pre-lower",
              "post-upper", "post-lower"}
    windows = {}
    for row, attempt in rows():
        key = attempt, choice(row["phase"], phases)
        sent = count(int(row["sent"]), 1)
        lost = count(int(row["lost"]))
        require(key not in windows and sent == lost + count(int(row["received"])))
        windows[key] = sent, lost
    attempts = {a for a, phase in windows}
    require(len(windows) == count(audit["windows"]) == len(attempts) * len(phases))

    def totals(selected):
        return tuple(sum(pair[i] for (a, phase), pair in windows.items()
                         if phase in selected) for i in range(2))

    require(totals(phases) == (audit["sent"], audit["sent"] - audit["received"]))
    clean = {"baseline", "recovery"}
    require(totals(clean)[0] == count(audit["baseline_recovery_sent"]))
    blocked, absent = totals(phases - clean - {"diagnostic"})
    sent, lost = totals({"diagnostic"})
    queue = audit["diagnostic_queue_totals"]
    unaffected = sent - queue["exposed"]
    missing = lost - queue["udp_lost"]
    return [ratio("unaffected_delivery", unaffected - missing, unaffected,
                  "healthy_and_unaffected_packets"),
            ratio("block_absence", absent, blocked, "calibration_packets")]


def load_dashboard(root=ROOT):
    """Return JSON-safe source envelopes. Only callers in trusted code set root."""
    sources = []
    for source, (kind, path) in CATALOG.items():
        rows = {}
        status = "available"
        try:
            text = read_report(root, path)
            for item in records(source, text):
                key = (item["metric"], tuple(sorted(item["dimensions"].items())))
                if key in rows and rows[key] != item:
                    rows.clear()
                    raise ValueError("conflicting observations")
                row_limit = 50000 if source == "ml_robust" else 10000
                require(key in rows or len(rows) < row_limit)
                rows[key] = item
            require(rows)
        except FileNotFoundError:
            status = "missing"
        except OSError:
            status = "unreadable"
        except INVALID:
            status = "partial" if rows else "invalid"
        sources.append(dict(id=source, evidence_kind=kind, path=path,
                            status=status, records=list(rows.values())))
        if source == "stage_a" and status == "available":
            try:
                sources[-1]["records"].extend(diagnostic_context(root, json.loads(text)))
            except (OSError, *INVALID):
                pass  # Optional window evidence unavailable. Keep audit metrics.
        if source == "ml" and status == "available":
            splits = re.findall(r"Freeze before scoring historical sessions ([0-9]{1,9})–([0-9]{1,9})\.",
                                text.partition("## Short budget replay")[0])
            if len(splits) == 1:
                first, last = map(int, splits[0])
                if 0 < last - first + 1 <= next(iter(rows.values()))["denominator"]:
                    sources[-1]["test_sessions"] = last - first + 1
    return dict(schema_version=VERSION, sources=sources)


def checkpoints(root, key, rows):
    """Validate one frozen series against the corresponding summary observations."""
    obj = json.loads(read_report(root, FROZEN[key]), object_pairs_hook=unique,
                     parse_float=number, parse_constant=number)
    replay = key == "replay"
    if replay:
        require(obj["source"] == "measured-udp-retrospective")
        obj = obj["policies"]
    output = []
    for policy in sorted({r["dimensions"]["policy"] for r in rows}):
        selected = [r for r in rows if r["dimensions"]["policy"] == policy]
        series = obj[policy]["snapshots"] if replay else obj[policy]
        require(isinstance(series, dict) and 0 < len(series) <= 1024)
        require(all(re.fullmatch("[1-9][0-9]{0,15}", k) for k in series))
        previous = {}
        for k in sorted(series, key=int):
            budget = count(int(k), 1)
            entry = series[k]
            branches = {}
            for branch in ("upper", "lower"):
                obs = entry["features"][branch]
                sent, lost = count(obs["sent"]), count(obs["lost"])
                old = previous.get(branch, dict(sent=0, lost=0))
                require(0 <= lost - old["lost"] <= sent - old["sent"])
                delay = obs.get("mean_delay_ms")
                if delay is not None:
                    require(sent > lost and type(delay) in (float, int) and 0 <= delay <= 2**53-1)
                branches[branch] = dict(sent=sent, lost=lost, mean_delay_ms=delay)
            require(sum(b["sent"] for b in branches.values()) == budget)
            previous = branches
            groups = {m: choice(entry["predictions"][m]["group_choice"],
                                (None, "upper", "lower", "shared")) for m in METHODS}
            if replay and not any(r["dimensions"]["budget"] == budget for r in selected):
                continue
            output.append(dict(trial=None if replay else key, policy=policy, budget=budget,
                               branches=branches, groups=groups))
        if not replay:
            for r in selected:
                final = previous[r["dimensions"]["path"]]
                require((final["sent"], final["lost"]) == (r["denominator"], r["numerator"]))
    return output
