# Offline dashboard · Stage 8

For V6 launch checks and outstanding browser verification see the [V6 handoff](V6_HANDOFF.md).

See the [Stage 8 handoff](DASHBOARD_HANDOFF.md) for startup, regression results and verification limits. Stage B remains on hold.

Use Python 3.10+ from the project virtual environment on Linux. The adapter needs only the standard library. Flask, FastAPI, Streamlit and Plotly were absent from this environment. The API runs in one Python process using a loopback-only standard-library HTTP server. No collection, research imports, study execution, package installs or CDN are needed.

From the repository root run `.venv/bin/python -m unittest discover -s dashboard -t .`. To inspect availability without printing report contents run

```sh
.venv/bin/python -B -c 'from dashboard.data import load_dashboard; print([(s["id"], s["status"], len(s["records"])) for s in load_dashboard()["sources"]])'
```

## Contract

`dashboard.data.load_dashboard()` returns a JSON-compatible object with `schema_version` 1 and a `sources` array. Each source has a stable `id`, `evidence_kind`, repository-relative `path`, `status` and `records`. Use the ID to select a source. Never accept a path or root from a request. The optional root is for trusted test code.

Records identify a metric by source ID, metric name and dimensions. Each value is a fraction with a positive denominator and named population. Numerators appear only where counts or individual outcomes were available. Low and high are source interval endpoints where mapped. Numeric budgets count probes. The ML budget is categorical. Keep trials, packets, seeds, decisions and cases separate. Never sum overlapping budgets, replay views or paired policies. Identical observations within a source collapse. Conflicting values for one identity invalidate that source.

Available means the mapped fields parsed. It does not certify completeness of an experiment. Partial retains the validated prefix before a schema failure. Flag it and exclude it from aggregate comparisons. Missing, unreadable and invalid sources have no usable observations. Display unavailable values as unknown. Do not retry with elevated permissions. Each read is confined to a catalog path, rejects symlink components and accepts only regular UTF-8 files up to 1 MiB. The adapter excludes raw logs, arbitrary labels, error details and unselected fields. Render labels as text.

## Source mappings

Exact paths are in `dashboard/data.py` under `CATALOG`. All sources below were readable during Stage 1.

| ID | Evidence and fields |
|---|---|
| stage_a | Measured Stage A audit JSON. Delivery uses received/sent across all windows including deliberate blocks. Diagnostic loss uses diagnostic_queue_totals.udp_lost/exposed. Optional windows.csv adds unaffected_delivery and block_absence after reconciliation. |
| builds | Measured Stage A attempts CSV. Complete, cleaned and stable counts use all distinct recorded attempts. Duplicate attempt IDs or malformed flags invalidate the report. |
| cells | Stage A cells CSV. Loss uses lost/n by condition and nominal percent with rate cross-check and low/high bounds. |
| pilot | Measured pilot audit. For each trial and policy use losses/sent by branch and retain target. Exclude historical replay. |
| scores | Controlled pilot report metrics. Correct, abstain, exact and optional exact_abstain use rate, low, high and n checked against trials by policy, method and budget. Small pilot without shared interventions cannot rank policies reliably. |
| icmp | Measured ICMP phases baseline, impaired and recovered. Use lost/sent, rate and wilson95. The archived docs copy matched the replay result icmp.json byte for byte. Read it once. |
| replay | Measured replay group_hits.json. Each recorded or rescheduled method and budget has a Boolean hit on one trace. These outcomes share evidence. |
| dev, validation, stress | Separate simulation localization arrays. Map schedule to policy and retain method and budget for top1, top3 and abstain rate, n, low and high. |
| controls | Simulation security array. Alarm rate, n and bounds by scenario, recognition and reported metric label. |
| security | Synthetic any-path counts from the Synthetic case table in STAGE_B_PROGRESS.md. Read the seed denominator from the preceding Counts out of sentence. Excess, bulk versus probe and application versus probe are distinct alarms. Route mix and benign QoS complicate interpretation. Alarms cannot establish intent. |
| ml | Synthetic Short budget replay table in LOSS_EVALUATION.md. Parse each count pair for coverage, abstention, correct, all-case error, wrong among decisions and correct among common decisions. Preserve detector pairing. Common decisions are a selected subset. |

The security and ML scripts emit JSON on execution. No saved detailed JSON was identified in the inspected summary locations. The adapter also reads selected replay prose as described below. Path-specific alarm descriptions, detailed splits and stress narratives remain in [the evaluation notes](LOSS_EVALUATION.md). No per-case predictions, confusion matrices or fresh validation are implied. Private originals were outside scope. See [Stage A](STAGE_A_RESULTS.md) and [pilot limitations](PILOT_AUDIT.md) for provenance and interpretation.

## Local API

Run `.venv/bin/python -m dashboard.server --port 8765` from the repository root.
Open `http://127.0.0.1:8765/`. Use the numeric address and exact port.
Only GET is supported. Requests with foreign Host or Origin headers are rejected.
There is no authentication between local users. Stop with Ctrl+C. Restart to
refresh the startup snapshot. No reports are collected or written.

| Route | JSON response |
|---|---|
| `/api/health` | Server status and schema version. Report availability is separate. |
| `/api/catalog` | Schema version and sources with opaque ID, evidence kind, status and record count. |
| `/api/experiments/<id>` | Catalog entry with schema version and normalized records. Use an exact catalog ID without query parameters. The pilot branch dimension is called `branch`. |
| `/api/summary` | Schema version, source counts by status and available record counts by evidence kind. Absent categories have zero entries. These count observations, not independent trials. |

Unknown IDs return 404. Known missing reports return 200 with status `missing`
and empty records. Partial records appear only in detail and catalog counts.
The API omits source filenames and paths.

## Dashboard

The server maps `/` directly to `dashboard/web/index.html`. Node and npm were
unavailable offline, so the UI uses a native ES module, CSS and accessible SVG.
Use a modern browser. No build step, CDN, polling or live collection is involved.
Stage B remains on hold.

Stage A is the latest measured qualification in this catalog. The selector
prefers its available audit, then its loss cells, then another available
measured report. The catalog has no timestamps for automatic date ordering.
The qualification view shows the audit, attempts and cell statuses separately.
Build counts refer to recorded attempts. Completion is not a gate decision.
The exported all-window delivery includes deliberate blocks. Overview uses
exposed diagnostic loss and pooled healthy and unaffected delivery. The adapter
checks unique attempt/phase pairs, seven phases per attempt, packet balances,
window count, clean-window sends and overall audit totals. It subtracts exposed
sends and losses from diagnostic sends and losses to obtain the unaffected
population. Pre/post block absences appear separately. Missing or inconsistent
window evidence leaves both supplemental counts unknown. Full delivery in this
sample cannot establish a zero underlying loss probability.

Read plots left to right. Loss cells share a scale rounded up to the next
20 percentage points covering estimates, targets and interval endpoints.
Other rate plots span 0–100%. Squares above the
measurement mark configured loss. Teal circles mark measured observations or
replay outcomes. Indigo diamonds mark synthetic or simulated results.
The adjacent columns give rates, recorded bounds and sample sizes. Scroll
within the table on narrow screens. Partial reports show validated rows only.
Retry reads the same startup snapshot. Restart the server after report changes.
The frontend behavior test uses a small DOM substitute and skips when the
local JavaScriptCore GTK 4.1 library is absent.

Place local HTML, CSS, JS, SVG, PNG, ICO and WOFF2 assets directly
in `dashboard/web/` with alphanumeric, underscore or hyphen filename segments
separated by dots. Assets must be regular files of at most 1 MiB. Symlinks,
subdirectories, inline scripts and inline styles are unsupported.

## Measurement paths

Stage A and Loss cells show the exposed route for the injected condition
and configured percentage. Shared cells pool both routes. The cell denominator
counts exposed packets across builds. It is not a selectable probe budget.
The full table shows pointwise 95% Wilson intervals. Use the brush slider
with arrow keys, activate a condition button, drag across rows, or select a
diamond branch to update the same selection. Solid shared ends indicate the
shared target. The brush indexes aggregate rows in file order and has no
time interpretation. Calibration assigns paths to flows and cannot establish
individual packet routes. Stage A supplies no estimator decision.

Choose **Pilot branches** for trial, policy, branch, saved probe budget and
estimator controls. **Trace replay** covers a separate historical intervention
and includes rescheduled policies on the same trace. Click U or D or use Tab
and the native selectors with arrow keys. Solid edges show the selected route.
The route table lists indistinguishable pairs. Neither branch observations nor
a group decision resolve individual links. Use **Reveal evaluation truth** for
the pilot injection or historical group hit. The replay hit report does not
identify the injected link. Truth is hidden in the interface only and remains
in the local API. No group is inferred from the target or from a loss rate.

Pilot and replay experiment responses also include optional `checkpoints` and
`unavailable_series`. The adapter reads only the three catalogued pilot trial
frozen.json files and the replay result frozen.json (see FROZEN). These are
additional views of existing evidence, excluded from catalog counts. It checks
cumulative sends, losses and budgets, matches pilot final counts to the audit
and restricts historical checkpoints to report budgets. A missing, unreadable
or inconsistent series leaves summary data available. Historical hit outcomes
require revealing truth. The slider steps through ordered cumulative snapshots
within one policy, never interpolated packets, wall time or independent trials.
A budget counts probes across both branches. Zero branch sends leave loss
undefined. Mean UDP delay in milliseconds uses receive time minus sender start
for received probes on that branch through the checkpoint (see
`src/pathlens/lab/udp.py` and `src/pathlens/measured.py`). No RTT is derived.
ICMP phases and aggregate score reports lack matching diamond branch counts.

## Inference and strategy comparison

Select **Pilot inference**, **Synthetic development**, **Synthetic validation**
or **Synthetic stress**. Choose an estimator and outcome to compare uniform,
random and adaptive at each saved probe budget. Expand **All scored observations**
for the original rate plots. Missing outcomes stay unreported. Partial reports
allow inspection only. Each n counts scored trials for that cell. The reports
do not estimate a cluster-adjusted effective sample size. The marginal 95%
Wilson intervals do not quantify paired policy differences.

- The online V1 pilot scores group calls over all trials. Group abstention,
  exact-link accuracy and exact-link abstention come from separate fields.
  A correct group can coexist with an exact-link abstention. See the
  [pilot audit](PILOT_AUDIT.md) for the missing shared condition.
- The [synthetic studies](RESULTS.md) score links. Top-1 and top-3 require
  a decision and at least one true link within the selected rank cutoff.
  Study designs and fault counts differ. No synthetic group rate is derived.
- Under **Trace replay**, expand **Reveal historical strategy outcomes**
  to compare saved V1 hits, including recorded order. This reveals evaluation
  outcomes independently of the topology truth button. A single reused trace
  gives no between-trial uncertainty. Budgets can differ after FIFO exhaustion.

The catalog has no scored live V2 study. V1 localization on fault trials
cannot establish V2 detection performance against healthy controls. Neither
Stage A calibration, decision-only confidence bins nor proposed Stage B
endpoints supply estimator outcomes. Private run directories were unavailable
and are outside the dashboard catalog.

## Security and ML

**Security cases** uses the synthetic [any-path table](STAGE_B_PROGRESS.md).
Each cell counts seeds with at least one alarm of that type over tested seeds.
Excess measures pooled degradation within path. Bulk and application gaps
compare each class separately with probes on the same path. A route mix
can produce a pooled difference without any within-path difference.
Benign QoS can look identical to selective loss. No alarm establishes intent.
**Alarm controls** shows a separate [simulation](RESULTS.md) with trial counts,
recognition probabilities and marginal bounds. Never pool these populations.

**ML decisions** uses [synthetic replay](LOSS_EVALUATION.md). The optional
experiment field `test_sessions` counts the inclusive historical session range.
Cases within sessions share draws. Policies and budgets reuse evidence.
Short-budget coverage, abstention, correct and error divide by all cases.
Errors include unresolved cases. Wrong divides by decisions. Common accuracy
divides by decisions shared within that pair. This subset cannot establish
matched test coverage. Calibration targets development coverage only.

The optional full-budget paragraph supplies forced and detector correct counts,
threshold abstentions and both threshold-pair common scores. Only the recognized
wording with consistent counts is mapped. The detector's overall score and
paired score refer to the same method. Missing fields and zero denominators
have no rate. No confusion matrix or measured classifier validation is available.
Expand the observations for individual rates. Partial sources omit comparisons.

## Launch and browse history

From the repository root run `scripts/dashboard.sh` and open
[the local dashboard](http://127.0.0.1:8765/). Stop with Ctrl+C.
The launcher uses the existing project `.venv`, Python standard library
and bundled browser assets. It installs nothing. If the interpreter is missing,
check the repository location and existing environment. For a busy port use
`scripts/dashboard.sh --port 8766` and change the URL port to match.
For HTTP 403 use the exact numeric loopback address in a fresh tab.
Missing or unreadable data stays unavailable. Retry cannot change the snapshot.

Choose a sidebar section, then select a report within that section. On narrow
screens use **Menu** to expand navigation. **Dark mode** saves the preference
in browser storage when available. Open **History** to filter by evidence kind. Each link shows
the catalog status and observation count. Report links retain the filter
even when the selected report falls outside the results. Copy the address or a history link
to reopen a source and filter, for example `/#cells/measured`. Refresh
restores both from the fragment. Within-report controls and truth disclosures
reset. Unknown IDs use the usual catalog default. Use Tab to reach links,
controls and scrollable tables, Enter to follow links or expand definitions,
and arrow keys to adjust selectors or scroll focused tables. The branch
selector provides keyboard access to topology choices. Charts are static.

**Metric definitions** lists outcomes and denominators for the selected
source. On the combined Stage A view select Build attempts or Loss cells
separately for their definitions and exports. For available nonempty sources
`/downloads/<id>.json` and `/downloads/<id>.csv` contain all normalized
observations for that source, independent of display controls. Pilot and replay
exports can disclose targets and outcomes. JSON keeps nested dimensions.
CSV flattens them, leaves absent values blank and prefixes formula-like
text with an apostrophe. Neither includes checkpoint series, private paths,
raw files or arbitrary report fields. Partial reports have no downloads.

## Stage 3 comparisons

In Inference, choose an outcome and estimator to compare policies across
probe budgets. Select one policy to put estimators in adjacent columns.
Choose a budget to isolate one row. Reset comparison restores the defaults.
Copy the URL to reopen the selection. The fragment fields after the source
are evidence filter (possibly empty), estimator, outcome, policy and budget.

Each matrix uses one available report. Duplicate cells and incompatible
units or populations are excluded. Rate plots share a 0–100% axis. Read
Wilson intervals as marginal uncertainty. Overlapping trials and prefixes
prevent treating cells as independent. Replay reports individual binary
outcomes. Serial links with identical path exposure require different
measurement paths for link-level identification.

Security shows any-path seed frequencies. Select Inspect for a definition
and counts. White indicates observed zero and dashed indicates missing.
The four teal bands end at 25%, 50%, 75% and 100%. Different traffic
mixes across routes can distort pooled comparisons. Benign QoS and
class-dependent loss have identical alarm counts here, so these alarms
cannot identify intent. Original observations remain under each table.

### Earlier synthetic ML sources

The earlier aggregate benchmark remains available as #benchmark and the
historical replay as #ml. These source IDs and their archived values are
preserved. Neither estimates performance on real networks.

Choose budget, stress case and model variant. Raw learned models force
a classification. Calibrated variants may abstain. The statistical
detector retains its own abstentions. Compare coverage alongside accuracy.
Equal decision counts need not mean identical cases. The confusion table
uses actual classes as rows and predictions as columns. Unresolved counts
are abstentions. Undefined precision is unreported.

The read-only /api/experiments/benchmark and /downloads/benchmark.json
and .csv use aggregate records. The benchmark’s canonical payload digest is
pinned. Invalid files have no download.

### Full synthetic ML v6.1 dataset

The preserved historical ML source is #ml_full, read from the immutable aggregate
`runs/ml-full.json`. It is separately cataloged as `synthetic_v6_1_full`
version `v6.1-full`; the previous #benchmark source remains available as
`synthetic_v6_1_original`. Both keep schema `tomonet.synthetic.v6.1` and are
synthetic exploratory evidence, not network measurements.

The adapter validates the artifact digest, source/protocol metadata, all
four held-out stress conditions, both budgets, all five methods, expected
raw/calibrated variants, confusion counts and derived metrics before making
it available. Select short (192)
or full (1,536) outcomes, condition (ID, weak, burst or route mix), and model
variant. It displays accuracy with the artifact’s 95% whole-session bootstrap
interval, macro F1, coverage, abstention rate, selective accuracy, confusion
counts and per-class scores. Learned models have raw and development-cutoff
calibrated results; the statistical detector has raw results only.

Accuracy intervals use 1,000 bootstrap resamples of 20 evaluation sessions
within each condition, conditional on the fitted model. The aggregate does
not include session-level confusion matrices, so macro-F1 intervals cannot
be reconstructed and are marked unavailable. The dashboard does not treat
case-level observations as independent paired session evidence or infer
operational effectiveness. Source and payload digests are pinned in
`dashboard/data.py`; a changed aggregate is rejected until independently
reviewed and deliberately versioned.

### ML generalization V1

The default ML source is now `#ml_robust`, backed by the separately versioned
synthetic artifact `runs/ml-robust-v1.json` (`tomonet.synthetic.ml_robust.v1`).
The V6.1 full benchmark, earlier V6.1 benchmark and historical replay remain
cataloged as separate datasets. The adapter validates the V1 payload checksum,
frozen source and protocol hashes, six conditions, two budgets, all method
variants, confusion identities, per-session reconstruction, derived metrics
and confidence bounds. Its session confusion evidence stays in the local
artifact and is not exposed by dashboard APIs/downloads.

The view provides budget, condition, method, training-regime, feature and
decision-policy selectors; raw/calibrated outcomes; paired multi-intensity
minus ID-only contrasts; accuracy, balanced accuracy, macro precision/recall/F1,
coverage and abstention; whole-session intervals; per-class recall; interactive
confusion counts; and software timing. The experiment and evidence limits are
documented in [ML robustness results](ML_ROBUSTNESS_RESULTS.md). Everything in
this view is synthetic and does not change Stage B's hold status.
