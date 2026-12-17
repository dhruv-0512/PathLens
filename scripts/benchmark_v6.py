"""Offline synthetic benchmark. Run from root with python -m scripts.benchmark_v6."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
from random import Random

from pathlens import ml_v6 as ml
from pathlens.ml_v6 import models, evaluation

ROOT = Path(__file__).resolve().parents[1]
BUDGETS = {"short": 192, "full": 1536}


def settings(smoke):
    files = [Path(__file__), ROOT / "docs/V6_ML_PROTOCOL.md",
             ROOT / "src/pathlens/loss_patterns.py", ROOT / "src/pathlens/security_analysis.py",
             *sorted(Path(ml.__file__).parent.glob("*.py"))]
    digest = sha256(b"".join(p.read_bytes() for p in files)).hexdigest()
    return dict(schema="tomonet.synthetic.v6.1", source_sha256=digest,
                python=platform.python_version(), synthetic_only=True,
                mode="development_smoke" if smoke else "exploratory_held_out",
                train_sessions=2 if smoke else 40, development_sessions=1 if smoke else 10,
                evaluation_sessions=1 if smoke else 80, draws=2, budgets=BUDGETS,
                protocol="V6_ML_PROTOCOL.md", bootstrap_seed=603,
                session_resamples=0 if smoke else 1000)


def interval(rows, predictions, count):
    if not count:
        return None
    hits = {}
    for row, pred in zip(rows, predictions, strict=True):
        hits[row.session] = hits.get(row.session, 0) + (row.label == pred)
    rng = Random(603)
    values = tuple(hits.values())
    samples = sorted(sum(rng.choices(values, k=len(values))) / len(rows)
                     for _ in range(count))
    return [samples[24], samples[974]]


def evaluate(rows, suite, count):
    truth = [r.label for r in rows]
    raw = suite.predict(rows, calibrated=False)
    calibrated = suite.predict(rows)
    reports = {}
    for name, preds in raw.items():
        for mode, p in [("raw", preds), ("calibrated", calibrated[name])]:
            if name == "statistical" and mode == "calibrated":
                continue
            report = evaluation.metrics(truth, p)
            report["accuracy_ci95"] = interval(rows, p, count)
            if name != "statistical":
                common = evaluation.common_decisions(truth, raw["statistical"], p)
                report["common"] = dict(n=common["common"],
                                        statistical=common["left"]["accuracy"],
                                        model=common["right"]["accuracy"])
            reports.setdefault(name, {})[mode] = report
    return reports


def benchmark(meta, smoke):
    groups = [ml.DEV[1:2]] if smoke else [ml.HELD[i:i+20] for i in range(0, 80, 20)]
    results = {}
    for budget in BUDGETS:
        suite = models.train(budget, ml.TRAIN[:2], ml.DEV[:1]) if smoke else models.train(budget)
        conditions = {}
        for group in groups:
            rows = [r for r in ml.trials("development" if smoke else "held_out", group)
                    if r.budget == budget]
            assert len(rows) == len(group)*10 and all(len(r.rows) == BUDGETS[budget] for r in rows)
            conditions[ml.condition(group[0])] = dict(
                sessions=len(group), models=evaluate(rows, suite, meta["session_resamples"]))
        results[budget] = dict(calibration=suite.calibration, unavailable=suite.unavailable,
                               conditions=conditions)
    return dict(metadata=meta, results=results)


def encode(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, indent=2)


def checksum(data):
    return sha256(encode(data).encode()).hexdigest()


def validate(data, meta):
    payload = dict(metadata=data["metadata"], results=data["results"])
    if data != dict(payload, sha256=checksum(payload)) or payload["metadata"] != meta:
        raise ValueError("checksum or protocol mismatch")
    if "/" in encode(data) or "\\" in encode(data) or "@" in encode(data):
        raise ValueError("unsafe export")
    smoke = meta["mode"] == "development_smoke"
    for budget in BUDGETS:
        result = data["results"][budget]
        groups = result["conditions"]
        if set(groups) != ({"id"} if smoke else {"id", "weak", "burst", "route_mix"}):
            raise ValueError("missing condition")
        for group in groups.values():
            n = 10 if smoke else 200
            required = {"statistical", "centroid", "logistic"} | set(result["calibration"])
            if group["sessions"]*10 != n or set(group["models"]) != required:
                raise ValueError("incomplete group")
            for name, modes in group["models"].items():
                for mode in (["raw"] if name == "statistical" else ["raw", "calibrated"]):
                    m = modes[mode]
                    if m["eligible"] != n or m["accuracy"] != m["correct"]/n or m["coverage"] != m["decisions"]/n:
                        raise ValueError("invalid metrics")


def save(path, smoke):
    meta = settings(smoke)
    path.parent.mkdir(parents=True, exist_ok=True)
    def version(i):
        return path if i == 1 else path.with_name(f"{path.stem}.v{i}{path.suffix}")
    for i in range(1, 1001):
        p = version(i)
        if p.is_file() and not p.is_symlink():
            try:
                validate(json.loads(p.read_text()), meta)
                return p
            except (ValueError, KeyError, TypeError, OSError, RecursionError):
                continue
    target = next(version(i) for i in range(1, 1001)
                  if not version(i).exists() and not version(i).is_symlink())
    data = benchmark(meta, smoke)
    data["sha256"] = checksum(data)
    validate(data, meta)
    with target.open("x") as f:
        f.write(encode(data) + "\n")
    validate(json.loads(target.read_text()), meta)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    default = "synthetic-smoke.json" if args.smoke else "synthetic.json"
    print(save(args.output or ROOT / "dashboard/data_v6" / default, args.smoke).name)
