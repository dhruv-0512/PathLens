# PathLens offline dashboard handoff

**Stage B remains on hold.** This review changes no decision gates. Live collection stays disabled.

From the repository root run

```sh
scripts/dashboard.sh
```

Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/). Stop with Ctrl+C. Restart to refresh the snapshot. Use a trusted local machine because other local users can access the server. See [dashboard documentation](DASHBOARD.md) for alternate ports, controls and evidence definitions.

The launcher uses the project virtual environment and Python's standard library. The offline fallback serves bundled HTML, CSS, SVG and native JavaScript directly. Node and npm were unavailable. No frontend build or installation is required.

## Stage 8 verification

Run with PATHLENS_LIVE unset. The following checks passed from the repository root.

```sh
env -u PATHLENS_LIVE PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests
.venv/bin/python -m unittest discover -s dashboard -t .
sh -n scripts/dashboard.sh
scripts/dashboard.sh --help
.venv/bin/python -B -m dashboard.server --help
```

- Repository suite ran 141 tests. 140 passed and the opt-in live Linux VM test was skipped. All 31 dashboard tests passed.
- In-process HTTP checks covered the page and assets, health, catalog, summary, experiment details, CSV and JSON downloads, request restrictions and mocked loopback binding. JavaScriptCore with a substitute DOM exercised UI interactions including history, topology, strategy comparisons and security and ML views.
- All 13 catalog sources were available. The summary counted 182 measured observations, 72 measured replay outcomes, 47 synthetic observations and 306 simulation observations. Pilot and replay reported no missing checkpoint series. These counts include repeated views of evidence.
- Compared the Stage A API with [audit.json](results/stage-a/audit.json). Delivery was 37,233 of 49,920 packets including deliberate blocks. Diagnostic loss was 2,703 of 12,288 exposed packets. All 39 rows in [attempts.csv](results/stage-a/attempts.csv) had complete, cleaned and stable flags set, matching the three API counts.

## Remaining limits

The sandbox denied socket creation before binding. No temporary server started. Real loopback HTTP, browser rendering, responsive layout and keyboard navigation remain unverified. The in-process tests cannot detect browser-specific layout or module loading problems.

Private raw runs remain outside scope. No scored live V2 study, detailed security and ML case files, confusion matrix or complete full-budget ML breakdown was available through the catalog. Historical replay reuses one trace. The pilot lacks shared interventions. These results cannot establish a policy ranking or release Stage B.

## Stage 9 · Full synthetic ML benchmark

The default ML view now uses `ml_full`, backed by `runs/ml-full.json` and
catalogued separately as `synthetic_v6_1_full` (`v6.1-full`). The prior
`benchmark` aggregate and historical replay remain accessible and unchanged.
This dataset is synthetic exploratory evidence and leaves Stage B on hold.

The view includes short/full budgets, ID/weak/burst/route-mix conditions,
Nearest Centroid, Logistic Regression, Random Forest, XGBoost and the
statistical detector; raw and calibrated learned variants; accuracy and
macro-F1, accuracy intervals, coverage, abstention, confusion matrices and
per-class scores. Accuracy intervals are 1,000 whole-session bootstrap
resamples conditional on the fitted models. Macro-F1 intervals are not in the
artifact and are shown as unavailable.

The pinned artifact digest and generator source digest passed. Validation
covered all 72 condition × budget × model-variant summaries, confusion totals,
class metrics and accuracy/coverage calculations. Dashboard tests verify the
default ML selection, filters, panels and aggregate-only exports. Re-run
`PYTHONPATH=src .venv/bin/python -B -m unittest discover -s dashboard -t .`
for the dashboard suite. No archived evidence was overwritten.

### Stage 9 regression

The dashboard suite ran **50 tests, all passed**. The repository suite ran
**153 tests: 152 passed and one opt-in live test skipped**. The catalog
contains 15 available sources in this VM; `ml_full` contributes 3,628
normalized rows while the previous `benchmark` source remains available with
1,893 rows. The artifact and dashboard exports contain aggregate counts only;
they do not expose training data, source hashes or per-case predictions.

## Stage 10 · ML generalization benchmark V1

The dashboard now opens `ml_robust` by default. It reads the separate
`runs/ml-robust-v1.json` synthetic dataset and preserves `runs/ml-full.json`,
the original `benchmark`, and historical replay as independent sources. V1
includes six held-out loss conditions, two budgets, paired ID-only versus
multi-intensity training comparisons, the statistical detector, four
supervised learners and an endpoint-only hybrid. Whole-session confidence
intervals and per-session confusion matrices were computed; only aggregate
projections are exposed through API/download routes.

The parser revalidates the artifact checksum and frozen source/protocol hashes,
all 25,616 projected rows, confusion totals, reconstructed session matrices,
and metric calculations. The dashboard view exposes condition and budget
filters, model/regime/feature/policy selectors, accuracy/F1/coverage/abstention,
paired deltas, class recall, interactive confusion matrices and computation
timings. See [ML robustness results](ML_ROBUSTNESS_RESULTS.md).

The experiment was offline and synthetic. Stage B remains on hold. Dashboard
loopback sockets and browser layout were not live-tested because the execution
sandbox does not permit socket binding; JavaScript interaction tests use the
existing JavaScriptCore DOM substitute.
