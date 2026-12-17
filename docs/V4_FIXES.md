# Stage B offline repairs

**Collection and publication remain on hold.** The [protocol](CONFIRMATORY_PROTOCOL.md)
is a proposal. Sources are [Stage B handoff](STAGE_B_HANDOFF.md) and reviews
01-protocol, 02-scoring, 03-recovery, 04-statistics, 05-security-ml and
06-handoff under `runs/loop-v3-reviews/27bbbae4bd31d6c8`. Review 06 consolidates
01–05. No prior V4 summary was present in `runs/loop-v4/0217cedf3bad79ff`.

## Stage 1 scoring contract

Before repair, `test_conditional_fault_unit` returned 2/9 instead of 2/3
for the standalone score with one healthy and one upper truth and a uniform
conditional forecast. `test_empty_analysis` raised TypeError sorting six
missing p-values at budget 64. Both regressions are in
`tests/test_confirmatory_report.py`.

Historical standalone reports from `offline_comparison.py` used the component
mean (sum divided by 3N). Historical confirmatory reports used the vector
sum divided by N. Review 02 recorded 0.170823 and 0.512469 respectively.
Keep original values and labels with their generating code. Only for identical
complete three-component forecasts and matching weights does multiplying the
old component mean by three recover the vector score. No archive was rescored.

Both paths now expose `location_given_fault` with definition
`multiclass_sum_per_true_fault_v1`. For each valid true fault, sum the three
squared errors against its one-hot label. The numerator sums these errors
weighted by build and the denominator sums the same build weights. Unit
weights give the raw eligible count. Prior sensitivity uses 1/(6 × count
of that fault) per fault build and requires all four states. Raw `eligible`
and `excluded_healthy` counts remain separate from weights. Technical exclusions
are listed upstream in `failures`. The confirmatory scalar
`location_given_fault_brier` mirrors the nested score.

Healthy truths contribute to state and detection scores only. Unresolved
predictions, healthy decisions on faults, ties and missing-coverage abstentions
retain their probabilities and receive zero primary hit credit on faults.
Only calls enter conditional accuracy. Unknown truths or invalid required
probabilities raise ValueError. Reliability bin counts are component counts.
With no eligible builds the empty sums are zero and the score is null.
Empty state and detection scores are null too. Missing strata make the
equal-fault estimate inconclusive. No fault pairs yield null p-values and
full planned bounds [−1, 1]. Any unavailable family member leaves all Holm
adjustments null. Pooled tests with partial strata remain exploratory.

Hand checks use (1/3, 1/3, 1/3) giving 4/9 + 1/9 + 1/9 = 2/3.
For (upper, lower, shared) = (1/2, 1/4, 1/4) and two upper, one lower
and one shared truth, the errors sum to 20/8 over four builds. Prior weighting
gives (17/48)/(1/2) = 17/24. The empty temporary plan fixture retains all
480 failure entries and serializes with nonfinite numbers forbidden.

## Finding map

Paths below are relative to scripts, src/pathlens or tests. Test names identify
where to add or extend coverage. Only rows marked fixed are closed offline.

| Review | Code | Regression file | Resolution or remaining gate |
|---|---|---|---|
| 02, 04 scoring | bayes_v2_score.py, confirmatory_report.py | test_confirmatory_report.py, test_bayes_v2.py | Fixed shared eligibility, weighted normalization and unavailable scores. |
| 04 empty analysis | confirmatory_report.py analyze, holm | test_confirmatory_report.py | Fixed empty, healthy-only and incomplete-family handling. |
| 01 commitments | confirmatory_dry_run.py, confirmatory_lab.py, confirmatory_report.py | test_confirmatory_dry_run.py, test_confirmatory_lab.py | Reject synthetic plans and public fixtures at collection boundary. Test altered analysis fields, totals and digest mismatches. Independently anchor plan, source, analysis and stream commitments. Freshness and secrecy require independent review. |
| 03 records and recovery | confirmatory_dry_run.py verified_record, confirmatory_lab.py | test_confirmatory_dry_run.py, test_confirmatory_lab.py | Reject non-object results and incomplete raw, queue or cleanup evidence. Test session markers, duplicate IDs across roots, interrupted vs unstarted builds and blinded replacement reconciliation under fresh IDs. Preserve partial attempts. |
| 03 cancellation | lab/controlled.py, lab/__init__.py, lab/diamond.py | test_lab.py | Mock stalled reads, waits, signals and ownership changes. Bound command, receiver, build and session duration. Require verified ownership and stop on cleanup uncertainty. |
| 03 timing and evidence | lab/udp.py, lab/qualification.py, confirmatory_lab.py | test_qualification.py, test_confirmatory_lab.py | Test late receipts, inconsistent clocks, pacing lag and malformed queue suffixes. Freeze tolerances, record phase and estimator CPU/wall costs and independently reconcile bytes and residuals. Keep queue data audit-only. |
| 02 replay and provenance | measured.py, offline_comparison.py, confirmatory_dry_run.py | test_stage_b_replay.py, test_offline_comparison.py | Test prefix exhaustion, mutation and truth-free replay. Protect predictions independently before label join. Compare FIFO only at common completed budgets and disclose update cadence. Keep V1 planning and V2 estimation separate. |
| 04 inference and power | confirmatory_report.py, confirmatory_design.py | test_confirmatory_report.py | Test pooled vs equal-fault sign reversal, missing strata, complete-session selection and bounds. Simulate clustered power with attrition and informative missingness. Freeze minimum sessions, decision and disagreement rules, symmetry assumptions and multiplicity before collection. |
| 04 carryover | confirmatory_design.py, confirmatory_lab.py | test_confirmatory_lab.py | Test position, predecessor, reset and mapping dependence. Verify session independence separately. Keep repeated prefixes within builds. |
| 04 calibration | confirmatory_report.py | test_confirmatory_report.py | Test mixture drift, individual state reliability and session uncertainty. Label marginal Wilson intervals and fixed-history sensitivity. Predefine background, burst, mapping and replanning scenarios. |
| 05 robustness | security_analysis.py, loss_patterns.py | test_security_analysis.py, test_loss_patterns.py | Freeze training transforms and centroids. Test grouped drift, weaker effects, route and allocation changes, bursts and unknown mixed faults. Match abstention coverage and report per-class recall, selective accuracy, paired session intervals and clean alarms. QoS intent is unidentified. |
| 06 presentation | confirmatory_report.py, security_analysis.py | test_confirmatory_report.py, test_security_analysis.py | Check display of provenance, missing attempts, denominators, abstentions and cluster uncertainty. Separate synthetic and measured evidence. Distinguish lower-path impairment from class-gap alarms. |

Independent adjudication, infrastructure qualification and separate explicit
collection and publication authorizations remain outstanding. Pilot and Stage A
observations stay outside confirmatory scoring.

## Stage 7 offline regression

**Collection and publication remain on hold. No signoff.** The finding map
above records the Stage 1 starting point. The six summaries in
`runs/loop-v4/0217cedf3bad79ff` now cover scoring, evidence, recovery,
timing, statistical sensitivity and grouped synthetic evaluation. See also
[Evidence](STAGE_B_EVIDENCE.md), [Recovery](STAGE_B_RECOVERY.md),
[Protocol](CONFIRMATORY_PROTOCOL.md) and [Loss evaluation](LOSS_EVALUATION.md).

### Reproducer and repair

In temporary scratch, move a valid plan, fixture stream file or synthetic
result outside its fixture directory and put a symbolic link at the old
path. The previous reader followed it (a linked JSON object decoded as
`{}`). A later measured inventory check could not protect earlier reads.
`scripts/confirmatory_evidence.py` now checks the final entry with lstat
before opening JSON or sender JSONL. `scripts/confirmatory_dry_run.py` and
`scripts/confirmatory_session.py` use that check for raw plan and ledger
inputs too. `tests/test_confirmatory_dry_run.py` exercises linked inputs,
restored plans and invalid-attempt classification. This assumes stable
offline directories. Parent links and concurrent substitution still require
independent custody controls.

### Repeat offline

From the root with the existing environment, no bytecode and fresh scratch,
run the following. Treat preview output as text only.

```sh
unset PATHLENS_LIVE
export PYTHONPATH=src
d=$(mktemp -d) || exit 1
export TMPDIR="$d"
py=.venv/bin/python
"$py" -B - <<'PY'
import sys, unittest
def guard(event, args):
    if event in ("subprocess.Popen", "os.system", "socket.__new__", "os.exec", "os.posix_spawn"):
        raise RuntimeError(event)
sys.addaudithook(guard)
def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item
tests = cases(unittest.defaultTestLoader.discover("tests"))
safe = unittest.TestSuite(t for t in tests if not t.id().endswith(".test_gate_and_stop"))
sys.exit(not unittest.TextTestRunner(verbosity=2).run(safe).wasSuccessful())
PY
for i in a b; do
    "$py" -B -m pathlens.cli plan --count 400 > "$d/$i.cli"
    "$py" -B -m pathlens.lab.diamond preview > "$d/$i.diamond"
    "$py" -B -m scripts.confirmatory_dry_run "$d/$i" --plan-only \
        --order 9284711 --endpoint 2735482 --policy 6351827
    "$py" -B -m scripts.confirmatory_lab "$d/$i" --session 0 --dry-run > "$d/$i.session"
done
diff -qr "$d/a" "$d/b"
for s in cli diamond session; do cmp "$d/a.$s" "$d/b.$s"; done
"$py" -B scripts/audit_pilot.py > "$d/audit"
cmp "$d/audit" docs/results/pilot-audit.json
"$py" -B -m pathlens.measured_verify runs/controlled-nWR69gsh/study
sha256sum --quiet -c docs/results/stage-a/evidence.sha256 docs/results/pilot-original.sha256
```

- 139 passed, including adversarial JSON, timing, queue, replay, session,
  statistical and grouped loss fixtures. Of 140 selected, only
  `test_lab.LabTests.test_live` skipped (opt-in VM). Separately excluded
  `test_confirmatory_lab.py::test_gate_and_stop` because it sets a mocked
  live flag. No full synthetic collection or measured study was run.
- Both public plan trees and all three preview outputs matched byte for byte.
  Plan SHA-256 was `f68787e38d1061a8b295849f78b5ddcbfd69a7222f1cd9aa8e9ec4f633e4c330`.
  Session zero returned the first 40 builds with live false. Independent
  counts across 12 sessions × four conditions found ten orders per cell,
  each policy twice per position and each directed adjacency twice.
  There were 120 healthy and 360 nominal 25% faults. Planned exposure
  remains 480 × (768 + 320) = 522,240 with batches of eight and checkpoints
  8/16/32/64. The primary comparison remains equal-fault V2 coverage_v1
  minus uniform at 64. Session still plans with the original Model.
  V2 defaults remain healthy mass 0.5, each fault 1/6, rates 0.005 and
  0.25. Batch, rate baseline, replay and historical synthetic checks passed.
  No drift detected against protocol and fixtures. Git has no HEAD here,
  so historical source equivalence cannot be established by diff.
- Pilot audit matched byte for byte and controlled study replay passed.
  All 820 Stage A and 228 pilot entries matched before and after. All four
  ZIPs and the PYZ passed ZipFile.testzip(). Sorted regular-file SHA-256
  listings under runs, outputs and docs/results matched across the interval
  (7,718 files). Excluding the two loop trees reproduces the 7,704-file
  [handoff](STAGE_B_HANDOFF.md) digest exactly. The six V3 report listing
  digest was `7b29cc51d2e4e7ceb291ded0ee7a48519a51c2d6a8cc473c08c536d849c3389c`
  (repository-relative paths sorted in C order, sha256sum lines hashed
  together). V3 and V4 comparisons cover this interval only.
- Both scans lacked access to `runs/stage-a-51000-01`,
  `runs/controlled-nWR69gsh/raw` and `runs/live-nUi5w84W/diamond`.
  Contents remain unverified. No permissions were changed.

### Remaining decisions

Keep independent freeze, registry and statistical choices unset pending
review. Resolve seed custody, blinded failure and replacement adjudication,
minimum usable sessions, symmetry, attrition, disagreement, multiplicity
and the measured decision rule. Qualify pacing and timing limits, queue
accounting, branch stability, signal handling and teardown races only under
separate authorization. Synthetic robustness and pilot replay establish no
measured superiority or intent. Publication requires its own approval.
