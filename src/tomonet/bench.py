"""Seeded offline experiments. Nothing here configures networking."""

import argparse
import hashlib
import json
import platform
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from .planning import select
from pathlib import Path
from random import Random
from time import perf_counter
from .inference import Model, assess
from .simulation import draw, routes


def save(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf8")


def trial(root: Path, cfg: dict, family: int) -> None:
    root.mkdir()
    seed = cfg["seed"]
    rng, planner, payload = (Random(f"{seed}:{role}") for role in ("draw", "plan", "metadata"))
    flows = routes(cfg["uncertainty"], cfg["topology"])
    model = Model(flows)
    topology = [asdict(f) for f in flows]
    save(root / "paths.json", topology)
    faults = Random(f"{seed}:fault").sample(model.links, cfg["failures"])
    security = cfg["schedule"] == "matched"
    if security:
        faults = [] if cfg["scenario"] == "clean" else ["lu"]
    ledger = dict(faults=faults, **cfg)
    kinds = (
        ("application", "probe")
        if cfg["scenario"] == "aware"
        else ("bulk", "interactive")
    )
    rows = []
    estimates = {}
    overhead = 0.0
    start = perf_counter()
    with (root / "observations.jsonl").open("w", encoding="utf8") as out:
        for i in range(max(cfg["budgets"])):
            tick = perf_counter()
            if security:
                f = flows[(i // 2) % 2]
                if i % 2 == 0:
                    pair = planner.sample(kinds, 2)
                kind = pair[i % 2]
            else:
                f = select(cfg["schedule"], model, flows, i, planner)
                kind = "probe"
            overhead += perf_counter() - tick
            row = draw(
                f,
                kind,
                faults,
                cfg["scenario"],
                cfg["intensity"],
                cfg["recognition"],
                rng,
            )
            rows.append(row)
            model.update(row)
            record = dict(
                id=i,
                flow=f.name,
                kind=kind,
                lost=row.lost,
                transport="synthetic",
                offset_ms=i * 10,
                port=payload.randrange(1024, 65536),
                size=payload.randint(64, 1200),
                rtt_ms=None,
            )
            print(json.dumps(record), file=out)
            if i + 1 in cfg["budgets"]:
                estimates[i + 1] = dict(
                    rankings=model.predict(), planner_seconds=overhead
                )
    if security:
        estimates[max(cfg["budgets"])]["assessment"] = assess(rows, family)
    save(root / "predictions.json", estimates)
    save(root / "truth.json", ledger)
    save(
        root / "manifest.json",
        dict(
            schema=2,
            source="simulation",
            schedule=cfg["schedule"],
            budgets=cfg["budgets"],
            topology=cfg["topology"],
            observations_sha256=hashlib.sha256((root / "observations.jsonl").read_bytes()).hexdigest(),
            paths_sha256=hashlib.sha256((root / "paths.json").read_bytes()).hexdigest(),
            utc=datetime.now(timezone.utc).isoformat(),
            elapsed=perf_counter() - start,
            python=sys.version,
            kernel=platform.release(),
            statistics="stdlib",
            model=dict(base=0.005, bad=0.25, prior="uniform single fault"),
        ),
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument(
        "--suite", choices=["localize", "security", "all"], default="localize"
    )
    p.add_argument("--trials", type=int, default=10)
    p.add_argument("--seed", type=int, default=10000)
    p.add_argument("--budgets", type=int, nargs="+", default=[32, 128, 512])
    p.add_argument("--intensity", type=float, default=0.25)
    p.add_argument("--uncertainty", type=float, default=0.1)
    p.add_argument("--topology", choices=["diamond", "extended"], default="extended")
    p.add_argument("--failures", type=int, choices=[1, 2], default=1)
    args = p.parse_args()
    if (
        min(args.budgets) < 1
        or args.trials < 1
        or not .005 <= args.intensity <= 1
        or not 0 <= args.uncertainty <= 0.5
    ):
        p.error("Invalid budget, trial count or probability")
    if args.suite != "localize" and (max(args.budgets) < 40 or max(args.budgets) % 4):
        p.error("Security final budget must be a multiple of four and at least 40")
    args.output.mkdir(parents=True, exist_ok=False)
    save(args.output / "protocol.json", dict(schema=2, **vars(args), runtime=sys.version)
         | {"output": str(args.output)})
    scenarios = [("clean", 0), ("uniform", 0), ("qos", 0), ("selective", 0)] + [
        ("aware", r / 4) for r in range(5)
    ]
    for i in range(args.trials):
        cfg = dict(
            seed=args.seed + i,
            budgets=sorted(set(args.budgets)),
            intensity=args.intensity,
            uncertainty=args.uncertainty,
            topology=args.topology,
            failures=args.failures,
        )
        if args.suite != "security":
            for schedule in ["uniform", "random", "adaptive"]:
                trial(
                    args.output / f"{i}-{schedule}",
                    dict(cfg, schedule=schedule, scenario="uniform", recognition=0),
                    1,
                )
        if args.suite != "localize":
            for scenario, r in scenarios:
                trial(
                    args.output / f"{i}-{scenario}-{r}",
                    dict(
                        cfg,
                        schedule="matched",
                        scenario=scenario,
                        recognition=r,
                        topology="diamond",
                        failures=1,
                    ),
                    len(scenarios),
                )
    from .evaluation import evaluate

    evaluate(args.output)


if __name__ == "__main__":
    main()
