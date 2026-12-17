# PathLens

**Probabilistic Network Tomography and Adaptive Fault Localization**

PathLens locates packet loss using only what trusted endpoints send and receive.<br>
It builds multipath networks in Linux, ranks likely faults with Bayesian inference and chooses the next probes by expected information gain.<br>
A read-only dashboard separates live lab measurements from simulations and machine learning benchmarks.

[Quick start](#quick-start) · [Architecture](#architecture) · [Results](#results) · [Repository map](docs/STRUCTURE.md) · [MIT license](LICENSE)

## Quick start

With Python 3.10+ and Git installed, run the following as a regular user.

```sh
git clone https://github.com/dhruv-0512/PathLens.git
cd PathLens
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/pathlens plan --count 400
sh scripts/dashboard.sh
```

Open **[127.0.0.1:8765](http://127.0.0.1:8765/)**. The plan previews commands and the dashboard reads saved reports. Neither starts a network experiment. Press Ctrl+C to stop the server.

A fresh clone includes [published results](docs/results/) and [bundled dashboard data](dashboard/data_v6/). Some [dashboard views](docs/DASHBOARD.md) require local archives under `runs/`.

## Screenshots

| Linux prerequisite check | Stage A packet loss by branch |
|:---:|:---:|
| ![Terminal output from pathlens doctor](docs/screenshots/doctor.svg) | ![Terminal output showing configured loss, lost packets and exposed sends](docs/screenshots/stage-a.svg) |

## Architecture

### How packets travel

```mermaid
flowchart LR
    A([Sender]) --> L{ECMP router}
    L --> U[Upper branch]
    L --> D[Lower branch]
    U --> R[Merge router]
    D --> R
    R --> B([Receiver])
```

Each node runs in a Linux network namespace. Virtual Ethernet pairs connect the nodes. Changing the UDP source port samples different equal-cost routes. Controlled branch blocks check which flows take each route before and after diagnosis.

If only upper-branch packets disappear, either link on that branch could explain the loss. Sending more packets along the same paths cannot distinguish those links. PathLens can report the branch and abstain from naming an exact link.

### How PathLens makes a diagnosis

```mermaid
flowchart TD
    A[Endpoint logs] --> B[Match packet IDs and calibrate flows]
    B --> C[Rank faults with baselines and Bayesian inference]
    C --> D[Choose the next batch by information gain]
    D -->|Probe budget remains| A
    C --> E[Save predictions and abstentions]
    E --> F[Replay and score]
    G[Intervention ledger] -->|Scoring only| F
    F --> H[Read-only dashboard]
    I[Synthetic loss profiles] --> J[Statistical, ML and hybrid detectors]
    J -->|Held-out metrics| H
```

The planner favors probes expected to reduce uncertainty most. The evaluator compares saved predictions with the injected fault. Router counters support the measurement audit and stay out of inference.

## Results

| Evidence | Finding |
|---|---|
| [Linux lab](docs/STAGE_A_RESULTS.md) | Across **39 builds and 49,920 UDP sends**, every baseline and recovery packet arrived. At 25% configured loss, each branch lost 168 of 768 exposed probes. |
| [Route simulation](docs/RESULTS.md) | With extra observation points and 32 probes, Bayesian accuracy reached **93% adaptive**, 74% random and 62% cyclic. The paired interval against random included zero. |
| [Synthetic ML](docs/ML_ROBUSTNESS_RESULTS.md) | On weak independent loss at full budget, logistic regression accuracy rose from **20% to 91.5%** after training across varied conditions. |

[![Measured loss and uncertainty across upper, lower and shared paths](docs/results/stage-a/rates.png)](docs/results/stage-a/figures.pdf)

Stage A qualified endpoint loss counts and branch attribution. **Stage B remains on hold.** The synthetic findings do not establish live policy superiority or malicious intent.

## Explore further

- [Repository map](docs/STRUCTURE.md) and [methodology](docs/METHODOLOGY.md)
- [Offline tests, replay and experiments](docs/EXPERIMENT_GUIDE.md) and [Linux lab setup](M1.md)
- [ML generalization study](docs/ML_GENERALIZATION_ANALYSIS.md) and [hybrid detector](docs/HYBRID_DETECTOR.md)

Released under the [MIT License](LICENSE).
