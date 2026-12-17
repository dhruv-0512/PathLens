# V6 progress

## Stage 1 · Dashboard shell

The prior summary directory was empty. Reviewed the V5 dashboard handoff,
dashboard guide, source adapter, snapshot server, launcher and UI tests.
Stage B remains on hold.

The unchanged scripts/dashboard.sh launches dashboard.server with the local
virtual environment on loopback port 8765 by default. dashboard.data maps
archived reports into the startup snapshot. All 13 catalog entries reported
available in the offline adapter check. No study or API changes.

dashboard/web/index.html, app.js and style.css retain native controls, SVG
and the existing JavaScript renderers. Overview groups qualification and
build attempts. Paths groups loss cells, pilot branches and ICMP. Inference
groups pilot scores and simulation splits. Probe strategies opens trace replay.
Security includes alarm controls and cases. ML opens decisions. History uses
#history with an optional evidence filter. Existing #source/filter links still
open individual reports. The mobile menu collapses at 760px. Theme preference
uses local storage with an in-page fallback. Updated docs/DASHBOARD.md.

Checks from the repository root passed.

- `.venv/bin/python -B -m unittest discover -s dashboard -t .` ran 34 tests,
  including dashboard/test_v6.py with the JavaScriptCore DOM harness.
- `sh -n scripts/dashboard.sh` passed.

No server started. Real HTTP, browser rendering, keyboard traversal and
theme persistence across actual browser sessions were not exercised.

## Stage 2 · Overview and interactive diamond

Reviewed the Stage 1 navigation summary, dashboard guide, Stage A results,
adapter, server projections, native SVG views and offline tests. Stage B
remains on hold. No launcher, study settings, algorithms or evidence changed.

- dashboard/data.py optionally reconciles archived windows.csv against the
  Stage A audit. The two additional aggregate rows flow through the existing
  snapshot and downloads. The current archive yields 7,680/7,680 healthy and
  unaffected deliveries, 2,703/12,288 exposed losses and 9,984 absences in
  19,968 pre/post calibration sends. The all-window metric remains available.
- dashboard/web/app.js and style.css compact the overview, identify source
  statuses by name, separate path, target and inference, and link the diamond,
  brush, selectors and all-cell table with scaled Wilson whiskers. Playback
  remains restricted to saved checkpoints. Updated docs/DASHBOARD.md.
- Updated dashboard/web_test.js fixture population and dashboard/test_v6.py.
  From the repository root, .venv/bin/python -B -m unittest discover -s dashboard -t .
  passed all 38 tests including all 12 archived cell selections, pooled
  delivery, shared, missing, partial and invalid denominator cases.
  sh -n scripts/dashboard.sh passed.

Checks used in-memory snapshots and JavaScriptCore GTK. No server started.
Firefox was present but geckodriver, Selenium and Playwright were unavailable.
No real HTTP session, 1366×768 screenshot, browser pointer drag or physical
keyboard traversal was tested. No model dependencies were needed.

## Stage 3 · Experiment comparison and security

Reviewed both prior summaries, dashboard guide, saved security table,
adapter and dashboard tests. Extended dashboard/web/app.js and style.css
with single-source policy and estimator comparisons, probe budget filters,
fixed rate axes, intervals, denominators, abstention context, fragment
restoration and reset. Added selectable security heatmap cells and explained
serial ambiguity, route mix and intent. Preserved ML, controls and raw
record views. Documented usage in docs/DASHBOARD.md.

Added regression cases in dashboard/test_v6.py. An initial replay test
caught wording overlapping its result marker. Clarified the group
localization explanation and reran the suite. From the project root,
.venv/bin/python -B -m unittest discover -s dashboard -t . passed 40 tests
and sh -n scripts/dashboard.sh passed. Used JavaScriptCore GTK and in-memory
snapshots. No browser rendering, physical input, server or HTTP checks.
No model runs required. Evidence and algorithms unchanged. Stage B on hold.

## Stage 4 · Exploratory synthetic ML groups

Reviewed prior stage summaries, LOSS_EVALUATION.md, loss_patterns,
loss_evaluation and security_analysis. Wrote docs/V6_ML_PROTOCOL.md before
fixture checks. Added src/pathlens/ml_v6/__init__.py with reserved session
and seed validation, paired synthetic profiles and nested budgets. Uses
the historical six-rate extractor from the checkout. Added tests/test_ml_v6.py.

Root checks passed with .venv/bin/python -B -m unittest discover -s tests
using -p test_ml_v6.py (4 tests) and -p 'test_loss*.py' (11 historical
regressions). V6 used sessions 1000 and 1040 plus isolated unit seed 42.
Only V6 held-out manifest metadata checked. No V6 fitting or held-out
comparisons. Reserve comparisons for stage 6. No optional dependencies
or browser needed. Stage B remains on hold.

## Stage 5 · Offline training and evaluation

Reviewed prior summaries, V6 protocol and fixtures, loss_patterns and
loss_evaluation. Added models.py and evaluation.py in src/pathlens/ml_v6,
tests/test_ml_v6_models.py and Stage 5 protocol details. Reused historical
centroid and statistical functions. No changes to historical evidence.
The venv lacks pip. Direct module checks found no NumPy, sklearn,
threadpoolctl or xgboost. Skipped random forest and XGBoost execution.
Verified standard-library multinomial logistic regression.

Root checks with .venv/bin/python -B -m unittest discover -s tests passed
10 tests with -p 'test_ml_v6*.py' and 11 with -p 'test_loss*.py'.
Ran models.train for both budgets with default training and development
groups. Centroid and logistic accepted 96/100 short and 100/100 full
development cases, matching detector counts. No held-out fitting,
calibration or comparison. No artifacts saved. Stage B remains on hold.

## Stage 6 · Synthetic benchmark

Reviewed stage summaries 1–5, progress, frozen protocol and ML modules.
No prior benchmark or aggregate found. Added scripts/benchmark_v6.py,
tests/test_ml_v6_benchmark.py and docs/V6_ML_RESULTS.md. All 12 tests
under test_ml_v6*.py passed and CLI development smoke passed before one
held-out run. Selected dashboard/data_v6/synthetic.json. Verified reuse
with computation disabled, reconstructed all 40 metric reports from
confusion counts, checked interval bounds and reviewed exported keys and
strings for paths, secrets and raw data. No such content found.
Full Weak exposed poor learned accuracy (20%). Skipped optional trees
due to missing NumPy and omitted permutation analysis as discussed in
the results. No browser or server needed. Stage B remains on hold.

## Stage 7 · Dashboard benchmark integration

Reviewed prior summaries, protocol context, benchmark output, evaluation
code and dashboard projections. Updated dashboard/data.py, server.py,
web/app.js and docs/DASHBOARD.md. Added dashboard/test_benchmark.py.
The selected Stage 6 digest is pinned. Fresh results expose 1,893 aggregate
rows separately from historical replay. JavaScriptCore DOM checks compared
all 40 rendered matrices, class supports and comparison counts to source
JSON, including unavailable models, undefined precision and unequal coverage.
Verified invalid input rejection and JSON/CSV metadata.

Root .venv/bin/python -B -m unittest discover passed 43 tests with
-s dashboard -t . and 12 with -s tests -p 'test_ml_v6*.py'.
No browser layout or server run. No retraining. Random forest and XGBoost
remain unavailable in the saved experiment (missing NumPy). Stage B on hold.

## Stage 8 · Polish and documentation

Reviewed summaries 1–7, the existing dashboard, progress and benchmark results.
Adjusted scale labels and endpoint alignment, keyboard menu dismissal, focus
visibility, narrow controls and dark native controls. Added DOM, palette and
snapshot export checks. Updated README and linked docs/V6_HANDOFF.md for exact
commands and gaps. Passed 46 dashboard, 12 ML and 11 loss tests plus launcher
syntax and help. Socket permission denied and approval request failed. Browser
layout and HTTP checks remain open. No screenshots or packaging build.
Stage B remains on hold.
