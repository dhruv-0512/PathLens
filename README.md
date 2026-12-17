# PathLens — Probabilistic Network Tomography and Adaptive Fault Localization

Endpoint-based network fault localization using Bayesian inference, adaptive probing and machine learning over Linux network namespaces and ECMP routing.

**v0.3.0 research build** · Python 3.10+ · Linux Mint 22.3 target for the live lab

**Stage B remains on hold.** The dashboard reads saved evidence offline. Opening it starts no experiments.

## Install PathLens and open the dashboard

Run these commands from the repository root on Linux with Python 3.10 or newer.
The distribution and import name are `pathlens`. The GitHub repository name is
`PathLens`. The [migration notes](docs/MIGRATION.md) describe historical data
compatibility and the required Stage B freeze regeneration.

```sh
test -x .venv/bin/python || python3 -m venv .venv
python3 -m pip --python .venv install .
.venv/bin/pathlens --help
.venv/bin/pathlens plan --count 400
sh scripts/dashboard.sh
```

The plan command prints a preview. The dashboard uses the standard library
and can run directly from the checkout. Use pip 22.3+ for the `--python`
option. For this Mint VM with system setuptools and wheel, the offline
installation command is `python3 -m pip --python .venv install --no-index
--no-deps /path/to/pathlens.whl` using a wheel built as described in the
[migration notes](docs/MIGRATION.md). Install the research dependencies
with `python3 -m pip --python .venv install '.[research]'` for ML and plotting.
After editing source, reinstall or use `PYTHONPATH=src` for module commands.
The other installed commands are `pathlens-bench` and `pathlens-replay`.

Open [the local dashboard](http://127.0.0.1:8765/) in a modern browser. Use Ctrl+C to stop. Restart to refresh the snapshot. Use Tab to reach controls and scrollable tables, arrow keys inside selectors and Escape to close the narrow menu. Each report offers CSV and JSON downloads when available.

## Architecture and provenance

```text
PathLens Linux endpoint outcomes -> audit and replay reports --+
Seeded topology simulations     -> saved policy estimates ----+-> dashboard/data.py
Synthetic session profiles      -> frozen ML aggregate -------+          |
                                                                          v
Browser with local static assets <- loopback HTTP and exports <- dashboard/server.py
```

The [source catalog](docs/DASHBOARD.md) describes the mapped metrics and denominators. Local run archives are ignored by Git. A checkout without them can show missing reports. Missing evidence stays unknown. The dashboard's default ML view is the separately versioned, fresh-session synthetic robustness run in `runs/ml-robust-v1.json`; historical `runs/ml-full.json`, the earlier aggregate and replay remain separate.

## Measured findings

The first Linux ICMP trace recorded 0/400, 94/400 and 0/400 losses. The [three-trial pilot audit](docs/PILOT_AUDIT.md) found a no-loss abstention and systematic baseline ties. No shared fault was sampled. The pilot cannot establish policy superiority.

## Live loss qualification

[Stage A passed for endpoint loss counts](docs/STAGE_A_RESULTS.md) across 39 builds and 49,920 recorded sends. The lower branch lost 168/768 targeted probes at nominal 25%, equal to upper. Sender stalls limit timing claims. See the [vector figures](docs/results/stage-a/figures.pdf) and [proposed confirmatory protocol](docs/CONFIRMATORY_PROTOCOL.md). The confirmatory study has not started.

## Measured M4–M6

See the [measured-data protocol and actual ICMP results](docs/MEASURED_VALIDATION.md). Verify the preserved pilot without starting a network experiment.

    .venv/bin/python scripts/audit_pilot.py
    PYTHONPATH=src .venv/bin/python -m pathlens.measured_verify runs/controlled-nWR69gsh/study

The importer replays recorded outcomes. The controlled pilot chooses new packets in batches, then verifies predictions before scoring against the intervention ledger.

[Methodology and architecture](docs/METHODOLOGY.md) · [Milestone status](docs/IMPLEMENTATION_STATUS.md) · [Transfer audit](docs/TECHNICAL_AUDIT.md)

## Synthetic findings

The [simulation study](docs/RESULTS.md) includes 1,305 replayed runs. On the extended simulated topology, Bayesian top-one accuracy at 32 probes was 93% adaptive, 74% random and 62% cyclic. On the basic diamond every method abstained.

The V6 [ML generalization audit](docs/ML_GENERALIZATION_ANALYSIS.md) traced a full-budget weak-impairment collapse to training only at high impairment intensity. The follow-up [frozen robustness experiment](docs/ML_ROBUSTNESS_RESULTS.md) used disjoint synthetic training, development and held-out sessions, tested variable intensity/background/correlation, and compared the statistical detector, four supervised learners and an endpoint-only hybrid. It improved weak-IID generalization for several learners, while centroid feature interactions and correlated loss remain limitations. All findings are synthetic and do not identify intent or establish performance on measured traffic. Stage B remains on hold.

## Reproduce offline checks

Run the commands in the [V6 handoff](docs/V6_HANDOFF.md). The [frozen protocol](docs/V6_ML_PROTOCOL.md) and [benchmark instructions](docs/V6_ML_RESULTS.md) document seeds, grouped splits, stored result reuse and optional dependencies. Viewing results requires no retraining.

## Original study quick start

From the repository root run the following as a normal user. The scripts create a local standard-library virtual environment when needed. The complete offline tests require the research dependencies.

    bash scripts/check.sh
    bash scripts/benchmark.sh

The first command runs offline tests and builds both command plans. The second repeats the checks, profiles development, runs the held-out, stress and control studies sequentially, and replays each from raw records. Allow roughly 150 MiB per study. Results go under runs/ in a fresh directory. Use an explicit fresh path as the first benchmark argument to choose a destination.

For the live experiment review the source and [M1 guide](M1.md) on a dedicated Linux Mint VM with Python 3.12, iproute2, iputils-ping, procps, veth and sch_netem. In its normal terminal run

    bash scripts/live.sh

This prompts through sudo only for lab operations. It stops on failed M1 acceptance before creating the diamond. Successful M2/M3 runs also replay endpoint joins. M1 writes user-readable JSON. Diamond files are root-private by default. Use sudo cat with the specific path to inspect them. Do not run the legacy v0.2 archives for this procedure.

For individual commands below use

    export PYTHONPATH="$PWD/src"
    source .venv/bin/activate

## M1 | Single routed path

Start with [M1.md](M1.md). Verify baseline, impairment, recovery and teardown.
M1 ping measures round-trip success. It cannot locate a link by itself.

## M2 and M3 | Diamond routing and one-way UDP

    PYTHONPATH=src python3 -m pathlens.lab.diamond run01
    sudo /usr/bin/env PYTHONPATH="$PWD/src" /usr/bin/python3 -P -s -B -m pathlens.lab.diamond run01 --live --seed 42 --flows 32 --repeats 10

The first command prints the plan. The second creates six temporary namespaces.
Never run in production. Inspect the source first. Use a new destination each time.

| Subnet under 10.78 | .1 | .2 |
|---|---|---|
| 1.0/30 | A | L |
| 2.0/30 | L | U |
| 3.0/30 | L | D |
| 4.0/30 | U | R |
| 5.0/30 | D | R |
| 6.0/30 | R | B |

Each row is a veth pair. ip assigns addresses and adds private routes.
Namespace-local sysctl enables forwarding on L, U, D and R and disables reverse
path filtering inside the isolated lab for asymmetric routes. L uses equal-cost
next hops U and D with IPv4 layer-4 hashing. One UDP source port identifies each
flow. A stable tuple should stay on one branch. R forwards to B. The return
route goes via U, but delivery is recorded directly at B without acknowledgments.

The controller starts B's receiver, waits for readiness and runs A's sender.
It repeats identical tuples across seven phases. tc netem blocks U, then D,
in separate calibration windows. Perfect baseline and recovery plus loss only
during one branch block allow a branch label. Inconsistent flows remain unknown.
A second pair of block windows checks stability. The diagnostic window has 25% configured loss on U's egress. No interior counters
enter inference. Confirm diverse=true, nonzero upper loss, negligible lower
loss, few unknowns, and cleaned=true. Hash seeds can change between lab builds.
No diversity means the experiment is inconclusive. Check kernel hash support,
flow count and routes. Scheduling jitter or receiver timeouts can mimic loss.

manifest.json records versions and node IDs. routes.json records route tables.
Each phase JSON contains endpoint records keyed by phase and id. UTC timestamps
are descriptive. Monotonic offsets describe pacing. One-way observations have
no RTT. predictions.json holds labels, counts and rankings. truth.json describes
the injected conditions. The controller stops the receiver and deletes owned
namespaces on normal exit or exceptions. After a forced kill inspect owned.json
and sudo ip netns list. Verify each name before sudo ip netns del NAME.
Never delete by wildcard. A fresh disposable VM is safest if ownership is unclear.

## M4 to M6 | Offline localization

These commands generate data.
They do not require a Linux VM. Use initial seeds for development and reserve
a separate range for final comparison. Freeze settings before the held-out run.

    python -m pathlens.bench dev --seed 1 --trials 5 --uncertainty 0 --topology diamond
    python -m pathlens.bench validation --seed 10000 --trials 50 --budgets 32 64 128 256 512
    python -m pathlens.bench stress --seed 20000 --trials 30 --failures 2 --intensity 0.03 --uncertainty 0.4

Use --intensity 1 for a hard outage. Each trial stores the declared path
mixtures, raw JSONL, a manifest, predictions at each budget and a separate
evaluation ledger. A new synthetic flow independently samples a route per
observation. The extended topology adds trusted attachment points to break
ties between serial edges. These extra monitors exist only in simulation.

Naive scoring selects the worst empirical path loss and credits its possible
links. Voting accumulates expected exposure for each lost packet. Bayesian
inference starts with a uniform prior on one impaired edge and updates in log
space with P(loss) = 0.005 + (0.25 - 0.005) P(edge on path). This fixed model
is deliberately misspecified for low loss, simultaneous faults and clean runs.
Identical exposures cannot distinguish serial links. Ties at first place and
no-loss runs abstain. Lower-ranked ties use alphabetical order.

Random, cyclic and adaptive schedules use the same trial seed and budget.
Adaptive selection maximizes predictive binary entropy minus posterior-weighted
conditional entropy. Planner time excludes measurement and posterior updates.
report.json includes Wilson intervals, accuracy, top-three precision and recall,
abstentions, calibration bins, Brier scores and first sampled budget reaching
80% average top-one accuracy. Missing entries never reached the target.
An observed crossing is exploratory. Compare uncertainty before claiming savings.
Calibration uses forced top scores even on abstentions. Interpret multiclass
Brier scores only under a single fault. accuracy.svg (or accuracy.png with Matplotlib) plots results.

## M7 and M8 | Synthetic selective loss

    python -m pathlens.bench controls --suite security --trials 30 --budgets 512 --seed 30000

Paired observations alternate randomized class order within a declared route
mixture. A single upper branch link is affected. Clean and shared degradation
provide false alarm controls. Benign QoS and selective forwarding intentionally
have the same conditional drop law. A QoS alarm quantifies the risk of falsely
attributing intent. Probe-aware runs spare a fraction of probes from 0 to 1
in 0.25 steps. recognition.svg (or recognition.png with Matplotlib) shows discrepancy alarms with Wilson intervals.
Application samples are synthetic. Random port and size metadata are illustrative.
Recognition is a Bernoulli model, not a trained traffic recognizer.

The final budget only is tested. Fisher exact tests compare classes within
matched mixtures. A binomial test checks pooled loss against 0.005. Bonferroni
adjustment covers both tests, mixtures and nine scenarios per replicate.
Replicates estimate rates. No correction spans arbitrary repeated user runs.
Intervals use Wilson bounds. The approximate 80% power effect size uses a normal
approximation at observed pooled loss and is unreliable near boundaries.
A uniform label means pooled degradation without detected class dependence.
It does not establish equality. Correlation, changing routes, sparse real
traffic and benign scheduling policies can all confound interpretation.

## Design boundaries

Schema 2 uses JSON or JSONL for UDP and synthetic studies. Bump the version for breaking changes. The
estimator accepts declared flows and observations only. The simulator knows
the intervention. Only evaluation reads the truth file after predictions
are written. This module boundary is not OS-level access isolation.
Do not infer compromise from traffic. Fresh VM qualification, real application capture,
production validation and robust inference under forged evidence are future work.
