# Stage B progress

## 2026-12-15 · Stage 1 · Evidence handoff

[Stage A results](STAGE_A_RESULTS.md) give a **PASS** for fixed-exposure endpoint UDP loss counts and branch attribution on this VM. Precise pacing, nominal-rate equivalence and estimator performance remain unverified.

A read-only Python check matched all 39 complete reports (0000–0038) in `runs/stage-a-analysis` to the protocol and [attempt table](results/stage-a/attempts.csv). Each build planned six 128-send controls and 512 diagnostic sends. All [window counts](results/stage-a/windows.csv) matched the plan. The [audit summary](results/stage-a/audit.json) agrees on 273 windows, 49,920 sends and 37,233 receives.

- Pre/post ECMP maps agreed. Seeds 51000, 51001 and 51002 each reused one map for 13 builds, with 14/18, 17/15 and 16/16 upper/lower ports respectively. Only three maps were distinct.
- Impaired diagnostic queues counted 20 extra forwards (1,372 bytes) and eight extra drops relative to exposed UDP endpoints. Residual bytes stayed below the smallest missing frame per window. Extra traffic was unidentified. Keep endpoint loss at 2,703/12,288 and reserve counters for audit.
- At nominal 25%, each single branch lost 168/768 (21.88%). Treat the possible common shortfall as exploratory model mismatch. Retain the frozen 25% setting and all builds.

Only this handoff changed. The summary check passed and `.venv/bin/python -B -m unittest tests.test_stage_a_audit` passed all three tests. No full audit or live run was repeated.

Next, use the [balanced proposal](CONFIRMATORY_PROTOCOL.md) for offline controller tests covering 12 blocks × four conditions × ten orders, with fresh port schedules. Exclude pilot and Stage A samples. Freeze endpoint-only predictions before joining ground truth and keep queue evidence separate. Live collection requires a frozen analysis and explicit authorization.

## 2026-12-15 · Stage 2 · Offline endpoint comparison

Measured FIFO replay and simulated batch verification now share ComparisonSession. It feeds the original naive, vote and Bayesian V1 methods, standalone Bayes V2, path_rate_v1 and weighted_ls_v1 the same ordered diagnostic branch and boolean loss observations. Timing features stay separate. The original Session and controlled archive verification remain unchanged.

Adaptive, joint_v1 and coverage_v1 plan with the V1 single-fault model only. No V2 planner was introduced. V2 retains healthy prior 0.5 and 1/6 per fault, with nominal rates 0.005 and 0.25. Measured replay preserves recorded order and the original single-step alternatives. Joint and coverage consume complete eight-probe FIFO batches. Simulation retains eight-probe batches for all five policies. These schedules differ for adaptive replay.

The historical importer reads back frozen.json before opening the intervention ledger and writes scores.json alongside group_hits.json in a fresh output directory. Group calls retain both compatible links and abstain on exact identity. Healthy controls distinguish V2 detection from silence by a localizer. Simulated reports now include healthy group calls per method.

Passed 29 offline tests with `.venv/bin/python -B -m unittest tests.test_stage_b_replay tests.test_measured tests.test_offline_comparison tests.test_bayes_v2 tests.test_rate_baselines tests.test_batch_planning`. New tests cover healthy and three fault fixtures, missing coverage, metadata exclusion, future outcome changes, and identical recorded versus simulated predictions. A temporary import of the existing runs/live-nUi5w84W endpoint copy also passed with six methods at every available checkpoint. No archived files were changed.

FIFO exhaustion limits common budgets. Replays of one trace are dependent and cannot establish policy advantage. No live validation or rate fitting was performed. Next, test the balanced controller and schedule integrity offline under the proposed protocol before any separately authorized collection.

## 2026-12-16 · Stage 3 · Balanced offline controller

Extended scripts/confirmatory_dry_run.py and tests/test_confirmatory_dry_run.py. The existing proposal remains unchanged. Generate a fresh synthetic directory with the following command, omitting --plan-only to exercise the controller.

    PYTHONPATH=src .venv/bin/python -B -m scripts.confirmatory_dry_run NEW_DIRECTORY --plan-only --order 9284711 --endpoint 2735482 --policy 6351827

These are separate fixture seeds held apart from earlier runs. The fixture stores them for replay alongside separate hashes and an evaluation ledger. They are public test values and unsuitable for collection. Order changes leave endpoint and planner streams fixed by session and slot. Each session shuffles all 40 cells. Each condition uses ten orders with every position and directed adjacency represented twice per policy or pair. Validation checks seeded replay and 480 distinct port sets.

The plan records the six secondary contrasts, session resampling settings and independent-pair power scenarios for 360 fault pairs, a 0.10 difference and two-sided alpha 0.05. At 64 packets the primary comparison pairs V2 group hits for coverage_v1 minus uniform within build and averages the three fault effects equally. Only correct group calls score one. Reports include paired counts, session effects, missing-pair bounds and separate V2 false alarms, healthy decisions and undecided counts on 120 controls.

Evaluation checks seed commitments and replays saved controls, ordered ports, batch outcomes and predictions before loading the intervention ledger. Missing, unfinished or inconsistent attempts retain their assigned cells and failure reasons without rewriting the evidence. No automatic replacement occurs.

Passed 14 tests with PYTHONPATH=src .venv/bin/python -B -m unittest tests.test_confirmatory_dry_run tests.test_stage_b_replay tests.test_offline_comparison tests.test_batch_planning. A full temporary synthetic run with the seeds above yielded 360 fault pairs, 120 healthy records and zero technical failures. A second evaluation of all saved traces matched the report exactly. Separate plan-only generation produced byte-identical plan and ledger files.

This checks software behavior only. The controller uses synthetic losses and timing templates. No live packets, kernel checks or performance claims. Power scenarios omit clustering and exclusions. Next, independently verify scoring and interruption recovery, assess session sensitivity and freeze the analysis and fresh private seed commitments. Live work requires separate authorization.

## 2026-12-16 · Stage 4 · Lab adapter

Added scripts/confirmatory_lab.py and tests/test_confirmatory_lab.py. Preview one session from a Stage 3 plan directory with `PYTHONPATH=src .venv/bin/python -B -m scripts.confirmatory_lab PLAN_DIRECTORY --session 0`. The default validates all 480 assignments and commitments and prints the selected 40 builds without inspecting namespaces. Collection requires the exact --live flag and a fresh output directory on a dedicated Linux VM. The adapter uses the Stage 3 file layout, including fixture-seeds.json. It cannot establish seed freshness or authorization. Keep public fixtures offline.

Each build reuses controlled.topology, qualification.window and the Stage 3 controller. Six controls and 40 diagnostic batches use separate tags and queue snapshots for all three egresses. Only calibrated ports and endpoint losses enter the controller. The intervention selects the queue. Saved logs are rejoined and checked against the schedule. Stage B uses a prefixed string seed in lab/udp.py to reproduce the exact planner packet template. lab/diamond.py accepts the accompanying receiver timing envelope while retaining legacy list logs. Send completion must precede the receiver deadline.

The session stops on the first error, including inventory drift or incomplete cleanup. Exclusive attempt directories retain started records, available raw logs, partial traces, queue evidence and failure reports. Before and after inventories bracket each topology. A hard kill can leave only partial files. No retries or scoring were added.

Passed 20 offline tests with `PYTHONPATH=src .venv/bin/python -B -m unittest tests.test_confirmatory_lab tests.test_confirmatory_dry_run tests.test_qualification tests.test_stage_b_replay`. Mocks covered default isolation, full build replay, interrupted capture, malformed queues, duplicate events, early receiver deadline, cleanup failure, inventory drift and both receiver formats. No live commands or traffic. Kernel behavior, signal delivery and timing remain unverified. Next, independently audit the archived evidence and scoring, freeze the analysis and private commitments, and obtain separate authorization before live validation.

## 2026-12-16 · Stage 5 · Offline comparison report

Added scripts/confirmatory_report.py and tests/test_confirmatory_report.py. For a Stage 3 synthetic directory, print the JSON report with the following command.

    PYTHONPATH=src .venv/bin/python -B -m scripts.confirmatory_report FIXTURE_DIRECTORY

The reader validates commitments and seeded assignments, replays each available attempt with the existing verifier and computes sensitivity predictions before reading the ledger. It retains assigned failures and marks output synthetic. No archives, original estimators or controller code changed.

- At 8, 16, 32 and 64 packets the report pairs V2 coverage_v1 minus uniform within builds and weights the three fault differences equally. It records branch sends and losses, both-branch coverage, one-based first loss, planned overhead, six methods' group hits, coverage, abstentions, accuracy among calls and healthy group calls. Every group call leaves two possible links. No exact-link credit.
- At 64 it adds missing-pair bounds, two-sided exact McNemar under independent exchangeable discordances, and Holm correction across the six protocol secondaries. Policy comparisons subtract uniform. Estimator comparisons subtract the named method from V2 under uniform. Session effects and leave-one-out estimates accompany the complete-case result. Only sessions with all 30 fault pairs enter the separately reported complete-session effect, exact two-sided sign flips under symmetry and paired percentile interval (50,000 session draws, seed 783401). With fewer than two such sessions uncertainty is null. Missing strata yield null equal-weight effects. Incomplete sessions can change the population between summaries.
- V2 fault calls on healthy controls are false alarms and healthy calls on faults are misses. Undecided counts stay separate. Wilson 95% intervals are marginal and ignore clustering. Session-specific detection and calibration at 64 show variation. Calibration includes abstentions, four-state and detection Brier scores and conditional three-group Brier on true faults. Five bins per event run from low to high in steps of 0.2 with 1 in the last bin. Counts are raw. Prior weighting assigns healthy half and each fault one sixth, unavailable if any state is absent.
- Exploratory mismatch checks assume 20% and 30% affected loss symmetrically around the frozen 25% on identical branch counts and losses. They change only the V2 likelihood. They neither fit observed outcomes nor estimate what different interventions would produce.

Passed 10 tests with `PYTHONPATH=src .venv/bin/python -B -m unittest tests.test_confirmatory_report tests.test_confirmatory_dry_run`. Hand examples checked paired counts, exact tails, adjustment, session resampling, calibration, abstention and fixed-history mismatch. Four independent synthetic builds (one per state) in a temporary plan matched the Stage 3 paired counts and bounds with 476 unattempted assignments. No full collection or measured performance evaluation occurred.

Next, review the analysis assumptions before freezing. The dry-run format lacks separate CPU/wall phase timings and schedule lag. Raw capture and queue audits, timing instrumentation, full-session validation and private commitments remain outstanding before separately authorized live work.

## 2026-12-16 · Stage 6 · Synthetic endpoint controls

Added scripts/security_analysis.py and tests/test_security_analysis.py. Ran both commands offline in the project environment. All 15 tests passed and the JSON report completed.

    PYTHONPATH=src .venv/bin/python -B -m unittest tests.test_security_analysis tests.test_research
    PYTHONPATH=src .venv/bin/python -B -m scripts.security_analysis

Only path, traffic class and Boolean endpoint loss enter analysis. No archive reads, queue evidence, pilot fitting, live traffic or original algorithm changes. Synthetic independent sends use the existing 0.005 clean baseline and a fixed illustrative 0.20 impaired probability. Each class sends 256 per path except in the route-mix control, where probes use upper/lower 448/64 and bulk and application each use 64/448. Only lower is impaired there. Uniform affects every class on both paths. Class-dependent and benign QoS affect bulk identically with shared draws. The application gap affects application alone.

Each seed has one fixed analysis with Bonferroni family alpha 0.05 across six cases × two paths × three tests. Within path, an upper binomial tail checks pooled excess and two two-sided Fisher tests compare bulk and application separately against probes. The report gives first-seed counts, signed rate differences, raw and adjusted p-values and marginal Wilson 95% intervals for cell rates. Across seeds 62000–62099 it gives any-path alarm fractions with marginal Wilson 95% intervals. Counts out of 100 follow.

| Synthetic case | Excess | Bulk vs probe | Application vs probe |
|---|---:|---:|---:|
| Clean | 1 | 0 | 0 |
| Uniform | 100 | 0 | 0 |
| Class-dependent | 100 | 100 | 0 |
| Benign QoS | 100 | 100 | 0 |
| Application gap | 100 | 0 | 100 |
| Route mix | 100 | 0 | 0 |

A hand-built confounding test gave pooled application vs probe Fisher p below 0.001 but zero difference and p = 1 on each matched path. Missing class cells fail closed. Identical QoS and class-dependent observations preclude intent attribution. An absent alarm cannot establish equality. Cases share random draws and intervals are descriptive, without simultaneous coverage. Correction applies per seed. Known stable paths and independent losses limit generalization. Next, review sensitivity to correlated losses and path drift on separate synthetic fixtures before considering separately authorized validation.

## 2026-12-16 · Stage 7 · Synthetic loss pattern classification

Added scripts/loss_patterns.py and tests/test_loss_patterns.py. Reproduced the JSON comparison and passed 20 offline tests in the project environment.

    PYTHONPATH=src .venv/bin/python -B -m scripts.loss_patterns
    PYTHONPATH=src .venv/bin/python -B -m unittest tests.test_loss_patterns tests.test_security_analysis tests.test_research

Each synthetic session s groups two trials seeded 73000 + 2s and 73001 + 2s. Sessions 0–39 train and 40–59 test. All shared-draw cases, full samples and their first 32 sends per path/class stay together. Stage 6 benign QoS duplicates class-dependent observations exactly, so bulk-only excess represents both once. Other targets are baseline, both paths impaired across classes, lower path only and application-only excess. No Stage A, pilot, archive, queue or live data used. Existing algorithms unchanged.

One Euclidean nearest-centroid model uses six endpoint loss fractions in fixed path/class order. Training alone supplies means, population scales (one for constant columns) and class centroids across both budgets. No identifiers, allocations, budget, intervention settings or labels enter prediction. No model selection or threshold fitting. Both methods score identical untouched test groups. JSON includes confusion matrices and recall.

Stage 6 tests retain the 36-test Bonferroni correction per analysis. A significant positive bulk or application gap on either path takes priority. Otherwise pooled excess on neither, lower or both paths maps to the corresponding pattern. Two gap alarms or upper-only excess are unresolved and count as errors.

| Sample | Centroid correct | Statistical correct | Statistical unresolved |
|---|---:|---:|---:|
| First 32 per cell | 198/200 | 132/200 | 11 |
| Full | 200/200 | 200/200 | 0 |

Each pattern contributes 40 examples per budget, so accuracy equals balanced accuracy. Short-sample statistical recall was 6/40 for each class-specific gap. The classifier learned the fixed synthetic rates and always chooses a known pattern. The statistical tests require evidence against a null and have no equivalent training advantage. No alarm does not establish equality. Shared draws and overlapping samples preclude independent-row uncertainty estimates. Sessions are grouping units without simulated session drift. Large fixed contrasts, stable paths and independent sends limit generalization. These results establish neither intent nor real-world performance. Next, evaluate the frozen model on fresh synthetic groups with weaker contrasts, correlated losses and path drift.

## 2026-12-16 · Stage 8 · Offline regression and handoff

Added [Stage B handoff](STAGE_B_HANDOFF.md) with commands, archive coverage and remaining gates. Documentation only. With PATHLENS_LIVE unset, PYTHONPATH=src and the existing virtual environment, unittest discovery passed 93 tests and skipped the opt-in live test. Both project previews passed. The default and explicit dry-run session previews matched byte for byte (40 builds, live false). Pilot audit output matched the saved JSON and measured verification succeeded.

Before and after checks matched all 820 Stage A and 228 pilot hashes and identical listings of 7,704 accessible files. All five output archives passed CRC checks. Permissions excluded runs/stage-a-51000-01, runs/controlled-nWR69gsh/raw and runs/live-nUi5w84W/diamond from inspection. No offline regression failures remain.

Next, review scoring and recovery independently, address timing and evidence audit gaps, reassess clustering and freeze the design and private commitments. Kernel behavior, capture, pacing and cleanup still require separately authorized live validation. Live runs and publication remain on hold. The project remains open.
