# Automation progress

## 2026-12-15 · Stage 1 · Offline baseline passed

Created the [audit plan](AUTOMATION_PLAN.md) and this log after reviewing the README, status, measured protocol, pilot audit, controller, prediction and replay code, scoring and tests. Changes are documentation only.

Ran the plan's Bash commands with the existing Python 3.12.3 virtual environment. Unittest discovered 42 tests. 41 passed and only the opt-in live test skipped. The M1 plan and diamond preview succeeded. The independent audit matched the saved JSON byte for byte. Default measured verification reproduced the controlled study features and report. All 228 listed SHA-256 checks passed before and after the checks.

Git was unavailable, so this baseline identifies the working tree by package version, without a commit or Git diff. Checksums cover the listed accessible files only. Private originals were not compared. No live operations or new studies ran. Schema 2 queue behavior remains fixture-tested only.

Next, address saved queue evidence validation and failed-attempt retention with offline fixtures before developing a separate balanced protocol. Keep the larger study on hold pending independent live qualification and a frozen analysis plan.

## 2026-12-15 · Stage 2 · Stage A qualification tooling

Added `src/pathlens/lab/qualification.py` and fixture tests in `tests/test_qualification.py`. The default preview is equivalent to `--dry-run`. Collection requires explicit `--live`, a fresh output directory and a dedicated Linux VM with the existing lab prerequisites. No prediction or scoring code runs in qualification.

The default plan repeats 13 fresh builds per seed for three consecutive UDP plan seeds starting at 51000. Seeds specify endpoint schedules only. Each block includes healthy and 5/10/25/50% on upper u/tor, lower d/tor and shared a/tol. Each build uses clean and paired 100% block controls (32 ports × 4 sends per window), 256 alternating sends per branch cycling through calibrated ports, clean recovery and repeat blocks. Exact per-port labels must agree. Collection stops on technical failure, retaining partial evidence and failure status. Inspect report.json for cleanup and completion before interpreting endpoints.

Queue configuration and statistics are saved separately for all three devices before, during and after each window. The report compares netem packet and drop deltas with exposed endpoint counts, including lower alone for d/tor and both paths for a/tol. Extra traffic such as ARP can affect counters. Discrepancies and nominal rates outside endpoint intervals trigger review only. Endpoint summaries include per-flow and branch Wilson 95% intervals, lag-one correlation, loss runs and adjacent upper/lower pair diagnostics. Constant series have undefined correlations. Intervals assume independent packets and are descriptive under dependence. Completion does not establish qualification.

Checks ran from the repository root with PATHLENS_LIVE and PYTHONOPTIMIZE unset, PYTHONDONTWRITEBYTECODE=1 and PYTHONPATH=src:tests.

- `.venv/bin/python -m unittest test_qualification test_measured test_lab` ran 26 tests, 25 passed and the opt-in live test skipped. Fixtures exercised two full seed blocks, unequal port pools, lower counter discrepancy, correlated losses, queue errors, drift, recovery failure, duplicate diagnostics and teardown.
- `.venv/bin/python -m pathlens.lab.qualification --dry-run` succeeded. The default preview contains 39 attempts.
- `sha256sum -c --quiet docs/results/pilot-original.sha256` passed.

No live operations ran. Git remains unavailable. Next, independently validate the expected veth noqueue and netem text formats, counter accounting, flow stability, recovery and cleanup on the isolated VM. Review lower discrepancies and loss dependence across seeds before considering expansion. The pilot discrepancy remains unresolved.

## 2026-12-15 · Stage 3 · Bayesian V2

Added standalone `pathlens.bayes_v2.BayesV2`, offline `bayes_v2_score.calibration` and synthetic tests. V1, sessions, planning, archived runs and raw data remain unchanged. Call update(branch, lost) on calibrated diagnostic endpoints and predict() at each prefix. Only the separate scorer accepts frozen predictions paired with state labels. Neither module uses queue evidence.

Design choices made independently of pilot outcomes

- Default healthy mass is 1/2 with 1/6 each for shared, upper and lower. Custom priors must be positive and normalized. Fixed baseline and exposed probabilities follow the existing model defaults of 0.005 and 0.25. Counts produce log likelihood ratios against healthy. Separate maximum shifts preserve conditional group probabilities even when fault probability underflows.
- Detection compares total fault mass with healthy, abstaining on empty input or a tie. Localization requires fault detection, both branches sampled, some loss and a unique conditional maximum. Absolute tie tolerance is 1e-10. No exact link is inferred.
- Reliability reports include abstentions, four-state summed Brier loss, binary detection Brier loss and mean one-vs-rest Brier loss across three location events per true fault. Five equal-width bins report counts, mean probability and observed frequency. Location counts are dependent events. Empty scores are undefined. These are model probabilities under stable paths and independent losses. Empirical calibration remains unverified.

With PATHLENS_LIVE and PYTHONOPTIMIZE unset, ran `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests .venv/bin/python -m unittest test_bayes_v2 test_measured test_research`. Corrected a hand-summed fixture denominator from 0.78 to 0.75 and reran all 27 tests successfully. Coverage includes empty, zero-loss, underflow, tied, sparse and localized cases and reliability scoring. `sha256sum -c --quiet docs/results/pilot-original.sha256` passed. Git was unavailable. No live work ran.

Next, freeze assumptions and assess reliability on independent labeled data after qualification. Account for study prevalence and repeated prefixes when interpreting calibration.

## 2026-12-15 · Stage 4 · Eight-probe scheduling

Added batch_planning.py and opt-in measured.Session policies listed alongside the originals in BATCH_POLICIES. Use plan(8) before observing each completed batch. The original POLICIES, one-step adaptive selector, replay and controlled study defaults remain unchanged.

joint_v1 maximizes mutual information in nats across all nine splits using one frozen V1 link posterior and independent binomial branch counts. coverage_v1 uses the same objective with the smallest positive floor of one packet per branch per batch. Within 1e-12 nats prefer balance, then seeded random tie breaking. Packet order is shuffled with the session RNG. No pilot fitting, intervention labels or queue inputs. Optimality applies only to the next batch under the model.

With PATHLENS_LIVE and PYTHONOPTIMIZE unset, PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests .venv/bin/python -m unittest test_batch_planning test_measured test_research test_bayes_v2 passed all 29 tests. The independent oracle enumerated 256 ordered outcomes per split using expected posterior entropy. Fixtures included symmetry, asymmetric weights, both concentrated extrema, coverage constraints, a degenerate prior, seeded repeatability and cumulative timing. sha256sum -c --quiet docs/results/pilot-original.sha256 passed.

Session planner_ns includes posterior computation, allocation search and ordering where applicable, excluding updates and ranking. One local sample of 100 plan(8) calls per policy at the unchanged initial posterior with seed 9 averaged 0.97, 2.25, 50.84, 320.46 and 277.72 microseconds per batch for uniform, random, adaptive, joint_v1 and coverage_v1 respectively. These are machine-dependent observations from one run. Both new policies evaluate all nine splits.

Git unavailable. No live validation ran. Next, after qualification, compare equal budgets and cumulative planning costs under a separately frozen protocol.

## 2026-12-15 · Stage 5 · Diamond rate baselines

Added standalone pathlens.rate_baselines.RateBaselines and tests/test_rate_baselines.py. Feed update(branch, lost) only calibrated diagnostic branch names and boolean outcomes. Call predict() at any prefix. Both methods use losses divided by all sends, including successes. No truth, queue evidence or pilot fitting. Existing algorithms, naive and vote controls, sessions and archived replay remain unchanged.

Both rules use the existing model assumptions of 0.005 background and 0.25 exposed loss. Empty input, either missing branch (rate None) or zero total losses yields no choice, in that order. Neither rule identifies exact links.

- path_rate_v1 compares each rate to the arithmetic midpoint 0.1275. One above selects that branch, both above select shared, both below abstain. A boundary value abstains and lists possible fault groups, excluding the below-threshold abstention outcome.
- weighted_ls_v1 minimizes the sum of branch send counts times squared rate residuals against (upper, lower) templates shared (0.25, 0.25), upper (0.25, 0.005) and lower (0.005, 0.25). Equal minima abstain. Absolute tolerance is 1e-10 for threshold comparisons and SSE ties. This assumes one fault and can favor a sparsely sampled branch even at low rates. Neither method establishes fault detection accuracy.

With PATHLENS_LIVE and PYTHONOPTIMIZE unset, PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests .venv/bin/python -m unittest test_rate_baselines test_measured test_bayes_v2 test_research passed all 31 tests. Synthetic cases covered invalid inputs, prefix isolation, missing coverage, successes changing choices, hand-calculated unequal weights and ties. sha256sum -c --quiet docs/results/pilot-original.sha256 passed. Git unavailable. No live validation ran.

Next, freeze these rules before independent comparison on identical diagnostic prefixes after qualification. Report abstentions and branch coverage alongside group accuracy.

## 2026-12-15 · Stage 6 · Separate offline comparison

Added pathlens.offline_comparison and tests/test_offline_comparison.py. Existing algorithms, runner, runs and raw data were untouched. Reserved synthetic smoke seeds 860001 and 860002 independently of pilot outcomes. Each block shuffles healthy, shared, upper and lower once. Independent branch streams use 0.005 background and 0.25 exposed Bernoulli loss. Policies consume paired draws by branch occurrence with independent planner seeds 73000 and 73001. All five Session policies plan eight probes before observing outcomes. Naive, vote, Bayes V1, Bayes V2 and both rate rules share prefixes at 8, 16, 32 and 64 probes.

Run PYTHONPATH=src .venv/bin/python -m pathlens.offline_comparison NEW_DIRECTORY. Replay with --replay and the same directory. Replay uses only endpoint traces and fixed scheduling conventions to rebuild predictions and verify plans. The initial run saves deterministic predictions before scoring reads separate truth. Case order aligns the files. Keep them together and in order. Replay checks prediction equality, not truth integrity.

Report entries separate policies and budgets. Localization accuracy averages the three fault groups equally, counting abstentions as unsuccessful. Only V2 has detection decisions. False positives and negatives exclude separately counted undecided cases. V2 Brier and reliability summaries include abstentions. Costs average cumulative replay planning, combined estimator updates and combined ranking nanoseconds per session, plus branch sends. Timing excludes simulation and file access and varies by machine.

With PATHLENS_LIVE and PYTHONOPTIMIZE unset and bytecode disabled, the module smoke run in a temporary directory and --replay succeeded. PYTHONPATH=src:tests .venv/bin/python -m unittest test_offline_comparison test_rate_baselines test_bayes_v2 test_batch_planning passed all 15 tests. Fixtures checked on-disk freeze at scoring, replay after removing truth, prediction mismatch, metadata and plan rejection, and hand-counted errors and abstentions. sha256sum -c --quiet docs/results/pilot-original.sha256 passed. Git unavailable.

Eight synthetic cases with model-matched losses and dependent prefixes support software checks only. No performance or calibration conclusion, tuning or live validation. Next, retain the qualification hold and prespecify independent evaluation seeds and model mismatch cases before broader comparison.

## 2026-12-15 · Stage 7 · Offline regression and live handoff

Reviewed the stage notes, protocol, pilot audit, qualification and endpoint code, prediction and replay boundaries and tests. Added [NEXT_LIVE.md](NEXT_LIVE.md) with the preview, future VM command, estimated costs, acceptance and recovery checks and outstanding decisions. No offline regression surfaced requiring a source change. Only documentation changed.

Ran the [baseline commands](AUTOMATION_PLAN.md) in the existing virtual environment with live opt-in and optimization unset and bytecode disabled. Unittest discovered 64 tests, 63 passed and only the live test skipped. The 400-probe plan and diamond preview passed. The independent pilot audit matched the saved JSON byte for byte and default measured verification passed on the archived controlled study. Both checksum passes covered 228 listed files. Also checked the documented dry-run matrix against all 39 ordered cells and ran pathlens.offline_comparison followed by --replay in a fresh temporary directory. Both succeeded.

Git was unavailable for diff review. Checks cover accessible artifacts only. Synthetic replay checks prediction reproducibility, not live behavior. No live study ran. Runtime and storage allowances remain estimates. Next, keep expansion on hold pending separately authorized VM qualification and review of the lower discrepancy, queue accounting, dependence and cleanup.
