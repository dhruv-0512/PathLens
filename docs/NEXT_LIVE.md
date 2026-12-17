# Archived pre-run checklist · Stage A engineering qualification

**Historical document.** See [Stage A results](STAGE_A_RESULTS.md) for the completed review and [the proposed follow-up](CONFIRMATORY_PROTOCOL.md). The commands below describe the original collection. No rerun is needed.

**Expansion remains on hold.** No Stage A live result exists in this review. The next decision is whether the lab can deliver and document controlled loss. Qualification runs no estimators and cannot establish accuracy or policy superiority.

## Evidence boundary

- **Archived live evidence.** The [pilot audit](PILOT_AUDIT.md) reconstructed one upper and two lower builds, with no shared case. Uniform and random together lost 15/127 lower probes on the targeted path at a requested 25%. This exploratory discrepancy lacks saved kernel readbacks. Retain both trials. Replay cannot recover the installed rate.
- **Offline only.** Mock queue tests exercise controller logic. The eight synthetic comparison cases use model-matched Bernoulli losses. Neither checks Linux behavior. Keep simulated outputs separate from measurements. In any later prediction study, use only pre-calibrated endpoint observations and independent planning randomness. Freeze predictions before evaluation accesses truth or queue evidence. Keep intervention settings, IDs, seeds and post-controls out of predictor features.

## Preview now

From the repository root in Bash, run without privileges. This prints JSON and creates no lab or output directory.

```bash
unset PATHLENS_LIVE PYTHONOPTIMIZE
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -m pathlens.lab.qualification --dry-run --seed 51000 --repeats 3
```

Expect three consecutive endpoint schedules (51000–51002). Each has healthy once, then upper u/tor, lower d/tor and shared a/tol each at 5, 10, 25 and 50 percent in that order. Seeds do not fix kernel loss draws or ECMP assignments.

## Budget for one complete pass

| Item | Per fresh build | All 39 builds |
|---|---:|---:|
| Receiver windows | 7 | 273 |
| Control sends (6 × 32 ports × 4 repeats) | 768 | 29,952 |
| Alternating diagnostic sends (256 per branch) | 512 | 19,968 |
| Total UDP probes | 1,280 | 49,920 |
| Queue snapshots per file (7 × 4 stages × 3 devices) | 84 | 3,276 |

Six namespaces per build, one build at a time. Receiver timers in udp.py allow 6 × 3.64 + 3.81 = 25.65 seconds per build, about 16.7 minutes total before process startup, topology, readback and cleanup overhead. Reserve 30–45 minutes and 100 MiB free as planning allowances, assuming roughly 1 KiB of endpoint logs per send plus evidence and filesystem overhead. These are estimates, unmeasured on the target VM. No retries included.

## Future operator only · requires separate live authorization

Use a dedicated disposable Linux VM with the reviewed trusted checkout and Python 3.12 environment, iproute2 (ip and tc), sysctl, network namespaces, veth, ECMP and sch_netem available. Review [lab precautions](../M1.md). Use an already authorized root shell there. Keep the VM idle and record VM/session identity, code revision, kernel, Python and iproute2 versions. Start at the repository root with a writable runs directory and a previously unused output path. Preserve the printed inventories and exit status in the session log.

```bash
(
  set -eu
  umask 077
  unset PATHLENS_LIVE PYTHONOPTIMIZE
  export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
  out="$PWD/runs/stage-a-51000-01"
  test -d runs && test -w runs || exit 1
  test ! -e "$out"
  uname -r
  .venv/bin/python --version
  ip -V
  tc -V
  ip netns list
  trap 'ip netns list' EXIT
  .venv/bin/python -m pathlens.lab.qualification --live --seed 51000 --repeats 3 "$out"
)
```

## Acceptance and cleanup

1. Compare protocol.json to the preview. Require attempt-0000 through attempt-0038 in order with matching manifest settings, routes, ownership records, seven sender/receiver pairs, endpoints.json, both queue files and report.json. Missing evidence, an exception or incomplete cleanup blocks acceptance. The controller stops at the first technical failure.
2. Check planned IDs, tags, ports and counts with zero duplicate, late or unmatched events. Baseline and recovery must be lossless. Each port must lose all four sends under exactly one of the two 100% blocks and none under the other, both branches populated. Require identical pre/post labels, stable true and 256 diagnostic sends per branch cycling through its calibrated ports.
3. Inspect queue-config.json and queue-stats.json together for every window. Require clean root noqueue before and after, matching installed/end headers, only the intended root netem rate during blocks or impairment and clean other devices. Healthy stays clean. Require parseable, nondecreasing active counters. For impaired diagnostics compare forwarded plus dropped deltas to 256 exposed sends (512 shared), and drops to losses on those paths only. Check lower against d/tor alone.
4. Review every report review flag and inspect unaffected and healthy losses. Compare branch and flow rates, Wilson intervals, loss runs, lag-one and adjacent-pair correlations across builds. Constant series can have undefined correlation. Intervals assume independence and repeated checks can flag chance deviations. Investigate ARP or other traffic before attributing counter differences to probes. Keep unusual outcomes. Never filter or retune by loss or accuracy. Hold expansion for unexplained discrepancies even if status is complete.
5. Teardown normally removes owned namespaces in reverse order. On interruption allow cleanup to finish. Require cleaned true in manifest and report, status complete for success, and unchanged namespace inventory. After any failure preserve private partial files and record the reason and missing cells. Compare each owned.json and manifest node list with the initial and final inventories. For leftovers, stop and have the authorized operator verify exact ownership and running processes before removing only confirmed orphans and rechecking inventory. Never use wildcard cleanup. If ownership is uncertain, isolate the VM for recovery. Any approved rerun needs a new path and a separate record.

## Open decisions

Does this VM emit the expected noqueue and netem text, including 100% blocks? Do fixed exposures reproduce the lower discrepancy, and can non-probe traffic explain counter offsets? Are assignments stable and are losses dependent across packets, flows or sessions? Fixed condition order can confound time trends. Document the engineering review before considering expansion. A separate balanced controller, independent seeds, healthy evaluation, exclusion criteria, paired analysis and power assumptions still need to be frozen and approved. Do not extend the pilot script as a substitute.
