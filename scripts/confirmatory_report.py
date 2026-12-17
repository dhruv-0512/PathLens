"""Read-only Stage B analysis of synthetic dry-run directories."""
import argparse
import json
from collections import Counter
from fractions import Fraction
from .confirmatory_statistics import clustered, flip_p
from math import comb
from pathlib import Path
from random import Random
from statistics import mean

from pathlens.bayes_v2 import BayesV2
from pathlens.bayes_v2_score import location_score, scored_rows
from pathlens.offline_comparison import METHODS
from pathlens.stats import wilson
from .confirmatory_evidence import read
from .confirmatory_dry_run import POLICIES, STATES, fixture_plan, validate, verified_record

FAULTS = STATES[1:]
V2 = "bayes_v2"
BUDGETS = ("8", "16", "32", "64")
RATES = (.20, .30)


def rate(k, n):
    return dict(count=k, n=n, rate=k/n if n else None, wilson95=wilson(k, n) if n else None)


def paired(rows, left, right, inference=False):
    """Rows contain session, state and the same build's policy snapshots."""
    counts = Counter()
    differences = {g: [] for g in FAULTS}
    for _, state, snapshots in rows:
        if state == "healthy":
            continue
        a, b = [int(snapshots[p][m]["group_choice"] == state) for p, m in (left, right)]
        counts[a, b] += 1
        differences[state].append(a-b)
    w, l = counts[1, 0], counts[0, 1]
    effect = (float(mean(Fraction(sum(v), len(v)) for v in differences.values()))
              if all(differences.values()) else None)
    result = dict(wins=w, losses=l, both_hit=counts[1, 1], both_miss=counts[0, 0],
                  ties=counts[1, 1]+counts[0, 0], difference=effect, n=sum(counts.values()))
    result["by_fault"] = {g: dict(net=sum(v), n=len(v), difference=mean(v) if v else None)
                          for g, v in differences.items()}
    result["pooled_difference"] = (w-l)/result["n"] if counts else None
    if inference:
        result["p_method"] = "pooled independent-pair McNemar sensitivity only"
        tail = sum(comb(w+l, i) for i in range(min(w, l)+1))
        result["p"] = min(1., 2*tail/2**(w+l)) if counts else None
    return result


def holm(family):
    # Never shrink the prespecified family when inference is unavailable.
    if any(item["p"] is None for item in family.values()):
        for item in family.values():
            item["holm_p"] = None
        return
    previous = 0
    for remaining, item in zip(range(len(family), 0, -1),
                               sorted(family.values(), key=lambda r: r["p"])):
        previous = max(previous, min(1., remaining*item["p"]))
        item["holm_p"] = previous


def uncertainty(effects):
    """Balanced complete sessions have equal weight in every resampled stratum."""
    if len(effects) < 2:
        return None
    n = len(effects)
    # Convert effects to integer net wins for exact comparisons at ties.
    net = [round(x*30) for x in effects]
    rng = Random(783401)
    draws = sorted(sum(rng.choices(net, k=n))/(30*n) for _ in range(50000))
    return dict(complete_session_difference=float(mean(effects)), sign_flip_p=flip_p(net), percentile95=[draws[1249], draws[48749]],
                seed=783401, draws=len(draws), sessions=n)


def calibration(data, prior=False):
    data = list(scored_rows(data))
    counts = Counter(y for y, _, _ in data)
    if prior and set(counts) != set(STATES):
        return None
    bins = {k: [[] for _ in range(5)] for k in ["detection", *FAULTS]}
    state_score = detection_score = 0
    faults = []

    def add(name, p, target, weight):
        bins[name][min(4, int(p*5))].append((p, int(target), weight))
        return weight*(p-target)**2

    for y, pred, components in data:
        weight = (.5 if y == "healthy" else 1/6)/counts[y] if prior else 1/len(data)
        state_score += weight*sum((pred["posterior"][s]-(s == y))**2 for s in STATES)
        detection_score += add("detection", pred["fault_probability"], y != "healthy", weight)
        if components:
            faults.append((weight if prior else 1, components))
            for g, p, target in components:
                add(g, p, target, weight)

    def summarize(items):
        mass = sum(w for _, _, w in items)
        return dict(n=len(items), probability=sum(p*w for p, _, w in items)/mass if mass else None,
                    frequency=sum(t*w for _, t, w in items)/mass if mass else None)

    location = location_score(faults, len(data))
    return dict(n=len(data), state_brier=state_score if data else None,
                detection_brier=detection_score if data else None,
                location_given_fault=location, location_given_fault_brier=location["brier"],
                bins={k: [summarize(b) for b in values] for k, values in bins.items()})


def detection(data):
    decisions = Counter(pred["detection"] for _, pred in data)
    return {key or "undecided": rate(decisions[key], len(data))
            for key in ("fault", "healthy", None)}


def localization(data):
    calls = sum(p["group_choice"] is not None for _, p in data)
    hits = sum(p["group_choice"] == y for y, p in data)
    n = len(data)
    return dict(group_hit=rate(hits, n), coverage=rate(calls, n), abstentions=n-calls,
                conditional_accuracy=rate(hits, calls), ambiguous_link_calls=calls)


def policy_summary(rows, policy, method=V2):
    data = [(y, r[policy][method]) for _, y, r in rows]
    faults = [(y, p) for y, p in data if y != "healthy"]
    controls = [(y, p) for y, p in data if y == "healthy"]
    result = dict(fault_detection=detection(faults), healthy_detection=detection(controls),
                  calibration=calibration(data), prior_weighted=calibration(data, True),
                  localization=localization(faults))
    if method != V2:
        return result
    result["branches"] = dict(
        both=rate(sum(all(p["sent"].values()) for _, p in data), len(data)),
        **{b: {k: sum(p[k][b] for _, p in data) for k in ("sent", "lost")}
           for b in ("upper", "lower")})
    result["methods"] = {}
    for m in METHODS:
        sample = [(y, r[policy][m]) for _, y, r in rows]
        healthy = [p for y, p in sample if y == "healthy"]
        result["methods"][m] = dict(
            faults=localization([(y, p) for y, p in sample if y != "healthy"]),
            by_fault={g: localization([(y, p) for y, p in sample if y == g]) for g in FAULTS},
            healthy_group_calls=rate(sum(p["group_choice"] is not None for p in healthy), len(healthy)))
    return result


def sensitivity(pred, bad):
    model = BayesV2(bad=bad)
    for branch, n in pred["sent"].items():
        for i in range(n):
            model.update(branch, i < pred["lost"][branch])
    return model.predict()


def analyze(rows, budget):
    def primary(sample, method=V2):
        return paired(sample, ("coverage_v1", method), ("uniform", method),
                      budget == "64" and method == V2)

    report = dict(primary=primary(rows), policies={p: policy_summary(rows, p) for p in POLICIES})
    if report["primary"]["difference"] is None:
        report["status"] = "inconclusive"
    report["role"] = "candidate_primary" if budget == "64" else "descriptive_prefix"
    report["decision"] = "inconclusive"
    report.setdefault("status", "incomplete" if len(rows) < 480 else "descriptive")
    report["assumed_bad"] = {
        m: dict(primary=primary(rows, m), policies={p: policy_summary(rows, p, m) for p in POLICIES})
        for m in map(str, RATES)}
    if budget != "64":
        return report
    missing = 360-report["primary"]["n"]
    net = report["primary"]["wins"]-report["primary"]["losses"]
    report["bounds"] = [(net-missing)/360, (net+missing)/360]
    base = ("uniform", V2)
    family = {p: paired(rows, (p, V2), base, True) for p in ("joint_v1", "adaptive", "random")}
    family.update({m: paired(rows, base, ("uniform", m), True)
                   for m in ("bayes", "path_rate_v1", "weighted_ls_v1")})
    holm(family)
    report["secondary"] = family
    report["secondary_role"] = "six pooled Holm sensitivities only"
    sessions = {}
    for i in range(12):
        sample = [row for row in rows if row[0] == i]
        checks = {}
        for policy in POLICIES:
            data = [(y, r[policy][V2]) for _, y, r in sample]
            checks[policy] = dict(healthy=detection([(y, p) for y, p in data if y == "healthy"]),
                                  faults=detection([(y, p) for y, p in data if y != "healthy"]),
                                  calibration=calibration(data))
        sessions[i] = dict(primary=primary(sample), checks=checks,
                           leave_out=primary([r for r in rows if r[0] != i])["difference"])
    report["sessions"] = sessions
    scores = {i: session["primary"] for i, session in sessions.items()}
    available = [i for i, score in scores.items() if score["n"]]
    complete = [i for i in available if scores[i]["n"] == 30]
    report["fault_sessions"] = dict(
        complete=complete, partial=[i for i in available if i not in complete],
        absent=[i for i in scores if i not in available])
    effects = [Fraction(scores[i]["wins"]-scores[i]["losses"], 30) for i in complete]
    report["uncertainty"] = uncertainty(effects)
    report["available_uncertainty"] = clustered([
        [(cell["net"], cell["n"]) for cell in scores[i]["by_fault"].values()]
        for i in available])
    primary_score = report["primary"]
    estimates = dict(equal_fault=primary_score["difference"],
                     pooled=primary_score["pooled_difference"],
                     complete=float(mean(effects)) if effects else None)
    report["estimates"] = estimates
    signs = {(x > 0)-(x < 0) for x in estimates.values() if x is not None}
    reasons = []
    if not available:
        reasons.append("no_pairs")
    if primary_score["difference"] is None:
        reasons.append("missing_fault")
    if len(available) < 2:
        reasons.append("insufficient_clusters")
    if len(signs) > 1:
        reasons.append("direction_disagreement")
    if any(sum(bool(score["by_fault"][g]["n"]) for score in scores.values()) < 2
           for g in FAULTS):
        reasons.append("unreplicated_fault")
    if report["available_uncertainty"] and report["available_uncertainty"]["undefined_draws"]:
        reasons.append("undefined_bootstrap")
    # Fixed diagnostic cutoffs match the existing 95% interval. Never authorize a claim.
    signals = {}
    if primary_score["p"] is not None:
        signals["pooled"] = primary_score["p"] <= .05
    for name, item in (("complete", report["uncertainty"]),
                       ("available", report["available_uncertainty"])):
        if item:
            signals[name+"_flip"] = item["sign_flip_p"] <= .05
            interval = item["percentile95"]
            if interval:
                signals[name+"_interval"] = interval[0] > 0 or interval[1] < 0
    report["sensitivity_signals_05"] = signals
    if len(set(signals.values())) > 1:
        reasons.append("inference_disagreement")
    if reasons:
        report["status"] = "inconclusive"
    report["limitations"] = reasons + (["missing_fault_pairs"] if missing else [])
    return report


def evaluate(root):
    builds, seeds, _ = fixture_plan(root)
    records = []
    exposures = {}
    for build in builds:
        trace = {}
        record = verified_record(root/build["id"], build, schema="synthetic-v2", verified_trace=trace)
        records.append(record)
        if "technical_failure" not in record:
            exposures[build["id"]] = {}
            for policy, snapshots in record["predictions"].items():
                losses = [lost for batch in trace[policy] for lost in batch["lost"]]
                exposures[build["id"]][policy] = dict(
                    first_loss=losses.index(True)+1 if any(losses) else None,
                    branches={b: dict(sent=s[V2]["sent"], lost=s[V2]["lost"])
                              for b, s in snapshots.items()})
                for snapshot in snapshots.values():
                    for bad in RATES:
                        snapshot[str(bad)] = sensitivity(snapshot[V2], bad)

    ledger = read(root/"ledger.json")
    validate(builds, ledger, seeds)
    samples = {b: [] for b in BUDGETS}
    failures = []
    for build, record in zip(builds, records):
        key = build["id"]
        state = ledger[key]["condition"]
        if "technical_failure" in record:
            failures.append(dict(id=key, session=build["session"], condition=state,
                                 reason=record["technical_failure"]))
            continue
        for budget in samples:
            snapshots = {p: record["predictions"][p][budget] for p in POLICIES}
            samples[budget].append((build["session"], state, snapshots))
    return dict(synthetic=True, failures=failures, exposures=exposures,
                planned_controls_per_build=768, planned_diagnostics_per_build=320,
                budgets={b: analyze(rows, b) for b, rows in samples.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    print(json.dumps(evaluate(parser.parse_args().fixture), allow_nan=False, indent=2))
