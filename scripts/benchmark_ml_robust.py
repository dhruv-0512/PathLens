"""Frozen, fresh-session synthetic ML robustness benchmark V1."""
import argparse
from hashlib import sha256
import importlib.metadata
import json
from pathlib import Path
import platform
from random import Random
import time

from pathlens import loss_patterns
from pathlens import ml_robust_v1 as data
from pathlens.ml_robust_models import (ABSTAIN, apply_cutoff, calibrate, fit,
                                      hybrid)
from pathlens.ml_robust_v1 import features, trials, validate_splits
from pathlens.ml_robust_evaluation import (paired_delta, summarize, confusion)

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "docs/ML_ROBUSTNESS_PROTOCOL.md"
OUTPUT = ROOT / "runs/ml-robust-v1.json"
BOOTSTRAP_SEED = 1729
BOOTSTRAP_DRAWS = 2000
MODELS = ("centroid", "logistic", "random_forest", "xgboost")
TRANSFORMS = ("rate_z", "anscombe_z")
REGIMES = ("id_only", "multi_intensity")
SOURCE_FILES = (
    "scripts/benchmark_ml_robust.py",
    "src/pathlens/loss_patterns.py",
    "src/pathlens/security_analysis.py",
    "src/pathlens/ml_robust_v1.py",
    "src/pathlens/ml_robust_models.py",
    "src/pathlens/ml_robust_evaluation.py",
    "src/pathlens/ml_v6/models.py",
    "src/pathlens/ml_v6/evaluation.py",
    "docs/ML_ROBUSTNESS_PROTOCOL.md",
)


def source_hash():
    digest = sha256()
    for relative in SOURCE_FILES:
        digest.update(relative.encode())
        digest.update(b"\0")
        digest.update((ROOT / relative).read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def protocol_hash():
    return sha256(PROTOCOL.read_bytes()).hexdigest()


def package_version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def metadata():
    return dict(schema="tomonet.synthetic.ml_robust.v1", synthetic_only=True,
                mode="frozen_held_out", protocol="ML_ROBUSTNESS_PROTOCOL.md",
                protocol_sha256=protocol_hash(), source_sha256=source_hash(),
                source_files=list(SOURCE_FILES),
                splits=dict(id_only_train=[2000, 2053], multi_intensity_train=[2054, 2107],
                            id_only_dev=[2108, 2125], mixed_dev=[2126, 2143],
                            held_out=[2144, 2263]),
                train_sessions=54, development_sessions=18, evaluation_sessions=120,
                sessions_per_condition=20, draws_per_session=2,
                classes=list(loss_patterns.LABELS),
                conditions={name: dict(elevated=v[0], background=v[1], rho=v[2], sessions=20)
                            for name, v in data.CONDITIONS.items()},
                budgets={"short": 192, "full": 1536},
                training_regimes=list(REGIMES), feature_transforms=list(TRANSFORMS),
                methods=[*MODELS, "statistical", "hybrid"],
                bootstrap=dict(method="whole_session_percentile", draws=BOOTSTRAP_DRAWS,
                               seed=BOOTSTRAP_SEED),
                hybrid_rule="statistical_decision_else_calibrated_multi_intensity_anscombe_logistic",
                environment=dict(python=platform.python_version(),
                                 numpy=package_version("numpy"),
                                 scikit_learn=package_version("scikit-learn"),
                                 threadpoolctl=package_version("threadpoolctl"),
                                 xgboost=package_version("xgboost")))


def elapsed(call, *args):
    wall = time.perf_counter_ns()
    cpu = time.process_time_ns()
    value = call(*args)
    return value, dict(wall_ns=time.perf_counter_ns()-wall,
                       cpu_ns=time.process_time_ns()-cpu)


def training_rows(split, budget, transform):
    samples = []
    feature_wall = feature_cpu = 0
    for trial in trials(split, budget=budget):
        start_w, start_c = time.perf_counter_ns(), time.process_time_ns()
        x = features(trial.rows, transform)
        feature_wall += time.perf_counter_ns()-start_w
        feature_cpu += time.process_time_ns()-start_c
        samples.append((x, trial.label))
    return samples, dict(wall_ns=feature_wall, cpu_ns=feature_cpu)


def fit_regime(regime, budget, dev_trials, stat_dev, dev_features):
    split = "train_id" if regime == "id_only" else "train_multi"
    dev_split = "dev_id" if regime == "id_only" else "dev_multi"
    dev = dev_trials
    target = sum(label != ABSTAIN for label in stat_dev)
    fitted, fit_info, calibration = {}, {}, {}
    for transform in TRANSFORMS:
        samples, feature_time = training_rows(split, budget, transform)
        xs = [x for x, _ in samples]
        for method in MODELS:
            try:
                model, clock = elapsed(fit, method, transform, samples)
            except (ImportError, OSError) as exc:
                fitted[method, transform] = None
                fit_info[method, transform] = dict(unavailable=getattr(exc, "name", None) or type(exc).__name__)
                continue
            scores, prediction_clock = elapsed(model.predict_features, dev_features[transform])
            decisions, confidence = scores
            threshold = calibrate(confidence, target)
            fitted[method, transform] = model
            fit_info[method, transform] = dict(
                train_sessions=54, train_examples=len(samples),
                feature_fit_wall_ns=feature_time["wall_ns"], feature_fit_cpu_ns=feature_time["cpu_ns"],
                model_fit_wall_ns=clock["wall_ns"], model_fit_cpu_ns=clock["cpu_ns"])
            calibration[method, transform] = dict(
                development_split=dev_split, eligible=len(dev), detector_decisions=target,
                cutoff=threshold["cutoff"], accepted=threshold["accepted"],
                detector_abstentions=len(dev)-target,
                prediction_wall_ns=prediction_clock["wall_ns"],
                prediction_cpu_ns=prediction_clock["cpu_ns"])
    return fitted, fit_info, calibration, target


def add_runtime(report, preprocess, predict, cases):
    report["runtime"] = dict(
        feature_wall_us_per_case=preprocess["wall_ns"]/cases/1000,
        feature_cpu_us_per_case=preprocess["cpu_ns"]/cases/1000,
        model_wall_us_per_case=predict["wall_ns"]/cases/1000,
        model_cpu_us_per_case=predict["cpu_ns"]/cases/1000)
    return report


def fixture_rows(budget):
    groups = {}
    for name, session_ids in data.EVAL_RANGES.items():
        group = list(trials("held_out", session_ids, budget))
        if len(group) != 200 or len({r.session for r in group}) != 20:
            raise ValueError("evaluation cell is incomplete")
        groups[name] = group
    return groups


def summarize_report(group, prediction, seed):
    return summarize(confusion(group, prediction), BOOTSTRAP_DRAWS, Random(seed))


def build(*, preflight=False):
    validate_splits()
    meta = metadata()
    # Only development endpoint observations are used to choose confidence cutoffs.
    # Budget-specific endpoint rows are generated separately; no held-out data
    # are touched until all transformations, fits, and cutoffs are frozen.
    dev_by_budget = {
        budget: {regime: list(trials("dev_id" if regime == "id_only" else "dev_multi",
                                     budget=budget))
                 for regime in REGIMES}
        for budget in ("short", "full")
    }
    dev_features, stat_dev = {}, {}
    for budget in ("short", "full"):
        dev_features[budget] = {}
        stat_dev[budget] = {}
        for regime in REGIMES:
            group = dev_by_budget[budget][regime]
            dev_features[budget][regime] = {
                transform: [features(t.rows, transform) for t in group]
                for transform in TRANSFORMS
            }
            stat_dev[budget][regime] = [loss_patterns.statistical(t.rows) for t in group]
    if preflight:
        return dict(metadata=meta, preflight=dict(split_validation="passed",
                    protocol_frozen=True, held_out_scored=False,
                    development_examples={b:{r:len(g) for r,g in regimes.items()}
                                         for b,regimes in dev_by_budget.items()}))

    results = {}
    condition_names = tuple(data.CONDITIONS)
    for budget_index, budget in enumerate(("short", "full")):
        held = fixture_rows(budget)
        all_models, fit_timing, calibration = {}, {}, {}
        for regime in REGIMES:
            fitted, fit_info, cuts, _ = fit_regime(
                regime, budget, dev_by_budget[budget][regime],
                stat_dev[budget][regime], dev_features[budget][regime])
            all_models[regime] = fitted
            fit_timing[regime] = {f"{m}/{f}": v for (m,f),v in fit_info.items()}
            calibration[regime] = {f"{m}/{f}": v for (m,f),v in cuts.items()}

        by_condition = {}
        for condition_index, (condition, group) in enumerate(held.items()):
            bootstrap_seed = BOOTSTRAP_SEED + 100*condition_index + 10*budget_index
            raw_features, feature_times = {}, {}
            for transform in TRANSFORMS:
                start_w, start_c = time.perf_counter_ns(), time.process_time_ns()
                raw_features[transform] = [features(t.rows, transform) for t in group]
                feature_times[transform] = dict(wall_ns=time.perf_counter_ns()-start_w,
                                                cpu_ns=time.process_time_ns()-start_c)

            stat_decisions, stat_clock = elapsed(
                lambda rows: [loss_patterns.statistical(t.rows) for t in rows], group)
            model_results, session_matrices = {}, {}
            prediction_cache, prediction_times = {}, {}
            for regime in REGIMES:
                model_results[regime] = {}
                for method in MODELS:
                    model_results[regime][method] = {}
                    session_matrices[regime, method] = {}
                    for transform in TRANSFORMS:
                        model = all_models[regime][method, transform]
                        if model is None:
                            model_results[regime][method][transform] = {"unavailable": True}
                            continue
                        predictions, prediction_clock = elapsed(
                            model.predict_features, raw_features[transform])
                        decisions, confidence = predictions
                        prediction_cache[regime, method, transform] = (decisions, confidence)
                        prediction_times[regime, method, transform] = prediction_clock
                        cutoff = calibration[regime][f"{method}/{transform}"]["cutoff"]
                        modes = {"raw": decisions,
                                 "calibrated": apply_cutoff(decisions, confidence, cutoff)}
                        for mode, values in modes.items():
                            report = summarize_report(group, values, bootstrap_seed)
                            add_runtime(report, feature_times[transform], prediction_clock, len(group))
                            model_results[regime][method][transform, mode] = report
                            session_matrices[regime, method, transform, mode] = {
                                s: report_matrix for s, report_matrix in
                                ((item["session"], item["confusion"]) for item in report["session_confusion"])}
                        model_results[regime][method][transform] = {
                            mode: model_results[regime][method][transform, mode]
                            for mode in ("raw", "calibrated")}
                        for mode in ("raw", "calibrated"):
                            del model_results[regime][method][transform, mode]

            stat_report = summarize_report(group, stat_decisions, bootstrap_seed)
            stat_report["runtime"] = dict(fit_wall_ns=0, fit_cpu_ns=0,
                                          predict_wall_us_per_case=stat_clock["wall_ns"]/len(group)/1000,
                                          predict_cpu_us_per_case=stat_clock["cpu_ns"]/len(group)/1000)
            stat_sessions = {item["session"]: item["confusion"] for item in stat_report["session_confusion"]}

            hybrid_scores = prediction_cache["multi_intensity", "logistic", "anscombe_z"]
            hybrid_cut = calibration["multi_intensity"]["logistic/anscombe_z"]["cutoff"]
            start_w, start_c = time.perf_counter_ns(), time.process_time_ns()
            hybrid_prediction = hybrid(stat_decisions, hybrid_scores[0], hybrid_scores[1], hybrid_cut)
            hybrid_clock = dict(wall_ns=time.perf_counter_ns()-start_w,
                                cpu_ns=time.process_time_ns()-start_c)
            hybrid_report = summarize_report(group, hybrid_prediction, bootstrap_seed)
            logistic_runtime = prediction_times["multi_intensity", "logistic", "anscombe_z"]
            hybrid_report["runtime"] = dict(
                statistical_wall_us_per_case=stat_clock["wall_ns"]/len(group)/1000,
                logistic_wall_us_per_case=logistic_runtime["wall_ns"]/len(group)/1000,
                routing_wall_us_per_case=hybrid_clock["wall_ns"]/len(group)/1000,
                total_wall_us_per_case=(stat_clock["wall_ns"]+logistic_runtime["wall_ns"]+
                    hybrid_clock["wall_ns"])/len(group)/1000,
                total_cpu_us_per_case=(stat_clock["cpu_ns"]+logistic_runtime["cpu_ns"]+
                    hybrid_clock["cpu_ns"])/len(group)/1000)
            hybrid_sessions = {item["session"]: item["confusion"] for item in hybrid_report["session_confusion"]}
            both_decided = sum(s != ABSTAIN and m != ABSTAIN
                               for s,m in zip(stat_decisions,hybrid_scores[0],strict=True))
            disagreements = sum(s != ABSTAIN and m != ABSTAIN and s != m
                                for s,m in zip(stat_decisions,hybrid_scores[0],strict=True))
            routing = dict(statistical_decisions=sum(x != ABSTAIN for x in stat_decisions),
                           ml_fallback_decisions=sum(s == ABSTAIN and h != ABSTAIN
                               for s,h in zip(stat_decisions,hybrid_prediction,strict=True)),
                           unresolved=sum(x == ABSTAIN for x in hybrid_prediction),
                           ml_statistical_disagreements=disagreements,
                           joint_decisions=both_decided)

            paired = {}
            for method in MODELS:
                paired[method] = {}
                for transform in TRANSFORMS:
                    paired[method][transform] = {}
                    for mode in ("raw", "calibrated"):
                        left = session_matrices.get(("id_only",method,transform,mode))
                        right = session_matrices.get(("multi_intensity",method,transform,mode))
                        if left is not None and right is not None:
                            paired[method][transform][mode] = paired_delta(
                                left, right, BOOTSTRAP_DRAWS, Random(bootstrap_seed))
            paired["hybrid_vs_statistical"] = paired_delta(
                stat_sessions, hybrid_sessions, BOOTSTRAP_DRAWS, Random(bootstrap_seed))

            # Flatten the internal maps into a stable, versioned JSON schema.
            models_json = {"statistical": {"shared": {"endpoint": {"raw": stat_report}}},
                           "hybrid": {"multi_intensity": {"anscombe_z": {"hybrid": hybrid_report}}}}
            for regime in REGIMES:
                for method in MODELS:
                    modes = model_results[regime][method]
                    models_json.setdefault(method, {})[regime] = {
                        transform: modes[transform] for transform in TRANSFORMS}
            environment = data.CONDITIONS[condition]
            by_condition[condition] = dict(sessions=20,
                session_ids=[int(x) for x in data.EVAL_RANGES[condition]],
                environment=dict(elevated=environment[0], background=environment[1], rho=environment[2]),
                models=models_json, paired_improvements=paired, hybrid_routing=routing)
        results[budget] = dict(calibration=calibration, fit_runtime=fit_timing,
                               conditions=by_condition)
    return dict(metadata=meta, results=results)


def encode(payload):
    return json.dumps(payload, sort_keys=True, allow_nan=False, separators=(",", ":"))


def checksum(payload):
    return sha256(encode(payload).encode()).hexdigest()


def run(output=OUTPUT):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"refusing to overwrite {output}")
    result = build()
    result["sha256"] = checksum(result)
    payload = encode(result)
    with output.open("x", encoding="utf8") as stream:
        stream.write(payload+"\n")
    return output, len(payload), result["sha256"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true",
                        help="print frozen hashes and split checks without scoring held-out data")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.preflight:
        print(json.dumps(build(preflight=True), sort_keys=True, indent=2))
    else:
        path, size, digest = run(args.output)
        print(json.dumps(dict(path=str(path.relative_to(ROOT)), bytes=size, sha256=digest)))
