# PathLens — Probabilistic Network Tomography and Adaptive Fault Localization

PathLens uses packets sent and received at trusted endpoints to locate loss inside a network whose routers it cannot trust.<br>
It builds multipath networks in Linux, ranks likely faults with Bayesian inference and chooses the next probes by expected information gain.<br>
A local dashboard lets you explore measured packet loss, replayed predictions and separate synthetic tests of machine learning detectors.

**[Quick start](#quick-start) · [Architecture](#architecture) · [Results](#results) · [Repository structure](#repository-structure) · [Experiment guide](docs/EXPERIMENT_GUIDE.md)**

## The problem

Suppose packets sent through the upper branch of a network disappear while packets on the lower branch arrive. Can the sender and receiver tell which link failed?

```mermaid
flowchart LR
    A([A · Sender]) --> L{L · ECMP}
    L --> U[U · Upper]
    L --> D[D · Lower]
    U --> R[R · Merge]
    D --> R
    R --> B([B · Receiver])
```

Each node runs in its own Linux network namespace. Each arrow represents a virtual Ethernet pair. Router **L** uses equal-cost multipath routing (ECMP) to select a branch. Changing the UDP source port lets the sender sample different routes. Controlled branch blocks before and after diagnosis check which flows consistently use each branch.

**The limit is what the paths reveal.** Every upper-branch packet crosses both L–U and U–R. Either link can produce the same endpoint observations. More probes on those routes can strengthen the case for the upper branch while leaving the exact link ambiguous. PathLens reports that ambiguity. The extended simulation adds observation points to test what changes when those links become distinguishable.

## Quick start

Python 3.10+ · Research build 0.3.0 · No elevated privileges needed for the dashboard or plan preview

```sh
git clone https://github.com/dhruv-0512/PathLens.git
cd PathLens
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/pathlens plan --count 400
sh scripts/dashboard.sh
```

Open **[127.0.0.1:8765](http://127.0.0.1:8765/)**. The plan previews commands. The dashboard serves a read-only snapshot and starts no network experiments. Stop it with Ctrl+C and restart to refresh the snapshot.

A fresh clone includes [published reports and figures](docs/results/) and [bundled dashboard data](dashboard/data_v6/). Raw run archives stay local in `runs/`. Views that depend on missing archives may be unavailable. See the [dashboard data catalog](docs/DASHBOARD.md) for sources and denominators.

## Architecture

```mermaid
flowchart TB
    subgraph Lab["Linux measurement"]
        C["Experiment controller"] --> N["Namespaces · ECMP · netem"]
        N --> E["Sender and receiver logs"]
        E --> J["Join packet IDs and calibrate flows"]
    end
    subgraph Diagnosis["Fault localization"]
        J --> I["Path voting · rate baselines · Bayesian inference"]
        I --> P["Adaptive planner"]
        P -->|Next probe batch| C
        I --> F["Saved predictions and abstentions"]
    end
    S["Seeded route simulation"] -->|Simulated observations| I
    F --> V["Replay and evaluation"]
    T["Intervention ledger"] -->|Scoring only| V
    M["Synthetic loss profiles"] --> H["Statistical · supervised · hybrid detectors"]
    H --> Q["Held-out classification metrics"]
    V --> D["Read-only dashboard"]
    Q --> D
    J --> A["Measurement audit"]
    A --> D
```

| Step | Engineering decision | Implementation |
|---|---|---|
| Measure | Match sender and receiver records by probe ID. Check path stability, delivery and recovery. | [UDP endpoints](src/pathlens/lab/udp.py) · [Diamond lab](src/pathlens/lab/diamond.py) |
| Infer | Compare path scores with Bayesian updates. On the diamond, Bayesian V2 considers healthy, upper, lower and shared states. | [Inference](src/pathlens/inference.py) · [Bayesian V2](src/pathlens/bayes_v2.py) |
| Choose the next batch | Estimate how much a delivery or loss would reduce uncertainty, averaging over both possible outcomes. Compare schedules at equal budgets. | [Planning](src/pathlens/planning.py) · [Batch selection](src/pathlens/batch_planning.py) |
| Verify | Save predictions before scoring against the intervention ledger. Replay from endpoint records. Kernel counters support the audit and stay out of inference. | [Replay](src/pathlens/measured_verify.py) · [Scoring](src/pathlens/measured_score.py) |
| Test generalization | Vary loss intensity, background loss and correlation across disjoint synthetic sessions. Count abstentions when reporting all-case accuracy. | [Models](src/pathlens/ml_robust_models.py) · [Evaluation](src/pathlens/ml_robust_evaluation.py) |

## Results

### Linux measurements

[Stage A](docs/STAGE_A_RESULTS.md) qualified endpoint loss counts and branch attribution across **39 builds and 49,920 UDP sends**. All 4,992 baseline and 4,992 recovery packets arrived. At 25% configured loss, each branch lost 168 of 768 exposed probes (21.9%). Sender stalls limit conclusions about precise timing.

[![Observed endpoint loss by configured loss rate and fault location](docs/results/stage-a/rates.png)](docs/results/stage-a/figures.pdf)

[Rate estimates](docs/results/stage-a/cells.csv) · [All attempts](docs/results/stage-a/attempts.csv) · [Vector figures](docs/results/stage-a/figures.pdf)

The [three-trial localization pilot](docs/PILOT_AUDIT.md) exposed tied baseline scores and a no-loss abstention. It sampled no shared fault. **Stage B confirmatory collection remains on hold.** The live evidence does not establish which probing strategy performs best.

### Synthetic experiments

| Research question | Observed result | Scope |
|---|---|---|
| Does adaptive probing help? | At 32 probes, Bayesian top-one accuracy reached **93% adaptive**, 74% random and 62% cyclic. | [100 simulated trials with extra observation points](docs/RESULTS.md). The paired interval against random included zero. |
| Can a detector distinguish intent? | Benign QoS and selective degradation each triggered 100 alarms in 100 trials. | [Matched loss controls](docs/RESULTS.md). Identical loss laws leave intent unobservable. |
| Does training intensity matter? | Logistic regression rose from **20% to 91.5%** when training covered varied conditions. The statistical detector scored 78% and the hybrid 83%. | [Weak independent loss, 1,536 transmissions, rate features](docs/ML_ROBUSTNESS_RESULTS.md). These are synthetic classification scores, separate from link localization. |

## Repository structure

The tree groups related files by responsibility. Follow the directory links below for individual scripts, tests and reports.

```text
PathLens/
├── README.md                         Project overview and entry points
├── M1.md                             Single-router lab guide
├── pyproject.toml                    Packaging, dependencies and CLI entry points
├── src/pathlens/
│   ├── cli.py                        Command plans and lab entry point
│   ├── lab/
│   │   ├── validate.py               Single-path acceptance checks
│   │   ├── diamond.py, udp.py        ECMP topology and endpoint I/O
│   │   └── controlled.py, qualification.py, timing.py
│   ├── measured.py, measured_import.py, measured_verify.py, measured_score.py
│   ├── inference.py, rate_baselines.py, bayes_v2.py, bayes_v2_score.py
│   ├── planning.py, batch_planning.py
│   ├── simulation.py, bench.py, replay.py, offline_comparison.py
│   ├── evaluation.py, stats.py, charts.py
│   ├── loss_patterns.py, security_analysis.py
│   ├── ml_v6/                        Original synthetic models and evaluation
│   └── ml_robust_v1.py, ml_robust_models.py, ml_robust_evaluation.py
├── dashboard/
│   ├── data.py, server.py            Evidence loading and local HTTP API
│   ├── data_v6/                      Bundled synthetic data and legacy sources
│   ├── web/                          HTML, CSS and JavaScript
│   └── test_*.py, web_test.js        API, data and browser logic tests
├── scripts/
│   ├── check.sh, dashboard.sh        Offline checks and dashboard launcher
│   ├── live.sh, controlled.sh, import-measured.sh
│   ├── benchmark.sh, benchmark_*.py  Simulation and ML studies
│   ├── audit_*.py, plot_stage_a.py   Evidence checks and figures
│   ├── confirmatory_*.py, stage_b_prepare.py
│   └── legacy_loops/                 Archived development runners
├── tests/                            Lab safeguards, inference and replay tests
├── docs/
│   └── results/                       Reports, figures, tables and checksums
├── work/                             Packaging and release helpers
├── runs/                             Local experiment archives (ignored)
└── outputs/                          Local build artifacts (ignored)
```

[Core package](src/pathlens/) · [Dashboard](dashboard/) · [Scripts](scripts/) · [Tests](tests/) · [Documentation](docs/) · [Build tools](work/)

## Reproduce the work

From the repository root, install the research dependencies and run the offline checks.

```sh
.venv/bin/python -m pip install '.[research,test]'
bash scripts/check.sh
PYTHONPATH=src .venv/bin/python -m unittest discover -s dashboard
```

- **Simulation and replay** — The [experiment guide](docs/EXPERIMENT_GUIDE.md) covers benchmark commands, seeds, raw records, scoring and measured pilot replay.
- **Machine learning** — Read the [generalization investigation](docs/ML_GENERALIZATION_ANALYSIS.md), [frozen protocol](docs/ML_ROBUSTNESS_PROTOCOL.md) and [hybrid decision rule](docs/HYBRID_DETECTOR.md).
- **Linux lab** — Start with the [single-router guide](M1.md) on a dedicated Linux VM. Live commands require elevated privileges and create temporary namespaces.
- **Study integrity** — Review the [methodology](docs/METHODOLOGY.md), [confirmatory proposal](docs/CONFIRMATORY_PROTOCOL.md), [recovery procedures](docs/STAGE_B_RECOVERY.md) and [source freeze requirements](docs/MIGRATION.md).
