# PathLens repository structure

The tree groups related files by responsibility. Follow the directory links below for individual scripts, tests and reports.

```text
PathLens/
├── LICENSE                           MIT license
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
│   └── confirmatory_*.py, stage_b_prepare.py
├── tests/                            Lab safeguards, inference and replay tests
├── docs/
│   ├── screenshots/                  Terminal captures
│   └── results/                       Reports, figures, tables and checksums
├── work/                             Packaging and release helpers
├── runs/                             Local experiment archives (ignored)
└── outputs/                          Local build artifacts (ignored)
```

[Core package](../src/pathlens/) · [Dashboard](../dashboard/) · [Scripts](../scripts/) · [Tests](../tests/) · [Documentation](../docs/) · [Build tools](../work/)
