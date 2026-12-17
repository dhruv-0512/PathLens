# PathLens offline audit and validation plan

Stage 1 covers the current v0.3.0 working tree. Keep the [pilot audit](PILOT_AUDIT.md) decision to hold expansion. Three builds sampled upper once and lower twice. No shared fault was sampled. Reproducing the scores cannot establish policy superiority or recover missing kernel evidence.

## Reproduce the baseline

Run from the repository root in Bash with the existing environment. These commands disable the live test, keep Python assertions enabled and compare existing outputs without writing results.

```bash
set -euo pipefail
unset PATHLENS_LIVE PYTHONOPTIMIZE
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
sha256sum -c --quiet docs/results/pilot-original.sha256
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pathlens.cli plan --count 400 >/dev/null
.venv/bin/python -m pathlens.lab.diamond preview >/dev/null
.venv/bin/python scripts/audit_pilot.py | cmp - docs/results/pilot-audit.json
.venv/bin/python -m pathlens.measured_verify runs/controlled-nWR69gsh/study
sha256sum -c --quiet docs/results/pilot-original.sha256
```

The baseline is 41 passes and one opt-in skip across five test modules. Both previews must exit successfully. The independent audit must match the saved JSON byte for byte. The verifier must reconstruct the archived features and report. Both checksum passes cover the same 228 listed files. See [progress](AUTOMATION_PROGRESS.md) for limits.

## Verified gaps and future acceptance tests

The following work is proposed only. Use synthetic fixtures in temporary directories. Preserve the original protocol, algorithms, seeds and outputs for regression checks.

1. **Queue evidence.** In `src/pathlens/lab/controlled.py`, `read_queue` checks the active root loss setting and absence of netem before and after. In `measured_score.evaluate`, schema 2 checks ordered metadata and nonempty snapshots. It does not parse the saved text again. The controller replay test in `tests/test_measured.py` even uses the string `fixture`. The separate readback test catches a wrong installed rate and exercises cleanup. Add scoring tests for malformed nonempty text, changed end rates, residual netem and swapped devices across all three targets. Preserve schema 1 replay without requiring unavailable snapshots. A separate future VM qualification would need fixed exposure on each egress. Counters alone cannot identify diagnostic packets.
2. **Failure records.** In `controlled.experiment`, queue evidence is saved after the topology context exits successfully. A collection exception can skip that save despite cleanup. Extend the teardown fixture to check preservation of partial evidence and explicit failure status without admitting failed trials to scoring. Never exclude trials based on accuracy or observed diagnostic loss.
3. **Study balance.** The controller draws targets independently and shuffles policy order by trial seed. The verifier reproduces that shuffle and the scorer reproduces those draws. A longer run cannot guarantee balance. For a separate protocol, test deterministic complete blocks containing each of three groups crossed with all six policy orders exactly once. Check missing and duplicate cells, session identifiers and replay consistency. Keep the target schedule private to collection and evaluation.
4. **Comparisons.** The ambiguity, shared dominance and no-loss fixtures document structural ties and abstention. Two paths cannot distinguish members of each identical exposure pair. Keep group and exact decisions separate. Retain naive and vote as controls. For any new baseline, prespecify ties and missing-path behavior using independent fixtures. In `measured.Session.plan`, repeated calls to `planning.select` use the same posterior until observation. A joint planner would need a separate version and exhaustive small-batch tests. Never tune against pilot results.
5. **Analysis.** The measured scorer reports paired Bayesian differences with pointwise Hoeffding bounds and repeats session timing across methods. For a future balanced study, test group-weighted paired estimates and discordant counts on hand-calculated fixtures, including all abstentions and zero discordances. Pair by build, keep prefixes together and distinguish session timing from estimator costs. Freeze the analysis before collection.

## Prediction boundary

Keep the ordering in `measured_verify.main`. Rebuild all predictions from calibrated endpoints before evaluation reads ledgers and queue evidence. Extend the existing truth-boundary test by removing both evidence and truth during reconstruction, then checking that corrupted evidence fails only at evaluation. Exclude target, intervention seed, queue text, counters, trial IDs and run metadata from predictors. Keep post-controls for stability checks only.
