# TomoNet-X implementation status · v0.3.0

| Milestone | Delivered and checked | Remaining evidence or limitation |
|---|---|---|
| M1 | Locked validator, exact binomial gate, route and queue checks, interrupted cleanup tests | Live ICMP independently replayed. Loss counts 0, 94 and 0 of 400. Cleanup confirmed in report. |
| M2 | ECMP command plan, repeated branch controls, stability and diversity gates, route archiving, fixture tests | Endpoint copy verified, 18 upper and 14 lower ports. |
| M3 | Tagged UDP, independent logs, duplicate/late/unmatched diagnostics, replay and namespace guards | Original UDP replay independently verified. Socket drops remain confounded with loss. |
| M4 | Naive and voting baselines, exposure equivalence, abstention and tie-aware precision | Diamond ambiguity reproduced. See [study](RESULTS.md). |
| M5 | Marginal likelihood, held-out calibration and single-fault Brier | V2 adds a healthy hypothesis offline. Multiple-fault posterior pending. Stress results reported separately. |
| M6 | Independent planner module, equal budgets, paired differences, timing and exhaustive gain check | Joint and coverage planners tested offline. Live comparison pending. |
| M7 | Exact tests, error control, matched simulations and QoS comparison | Identical loss laws prevent intent attribution. |
| M8 | Recognition sweep, randomized metadata, discrepancy curve | Synthetic Bernoulli recognition only. |
| M9 | Offline test and live scripts, study replay, profiler, architecture, methodology, source packaging | Independent live VM qualification and Git history unavailable. |

66 offline tests passed, one privileged test skipped. The 1,305 synthetic runs remain separate from [measured validation](MEASURED_VALIDATION.md). M4–M6 now support retrospective UDP replay and prospective batched measurement. The [three-trial live audit](PILOT_AUDIT.md) confirmed published scores. The [Stage A audit](STAGE_A_RESULTS.md) verified queue settings across 39 builds. The [balanced protocol](CONFIRMATORY_PROTOCOL.md) is proposed only.

## Original Phase Zero snapshot

The following rows record the initial gaps before the v0.3.0 changes.

Phase Zero, Linux Mint transfer. The master spec was absent from the tree and all three archives. The acceptance gates below interpret the supplied milestone brief, README and M1.md. Reconcile against the original spec when available. Code presence and cached test names do not establish validation.

| Stage | Existing implementation and purpose | Outstanding work and acceptance gate |
|---|---|---|
| M1 | Routed ICMP lab in lab/__init__.py and cli.py. Live validation pending. | Verify three namespaces, two veth pairs, both endpoint routes and router forwarding. Save full 400-packet baseline, 20% impairment and recovery samples with queue evidence. Require 0, 60–101, 0 losses respectively and repeatable teardown. Test rollback. |
| M2 | diamond.py sets up a six-node ECMP lab. Untested live. | Archive routes and per-tuple control counts. Repeat control windows to check stability, quantify branch shares and unknowns, verify both branches used, local impairment and clean recovery. Reject inconclusive runs. |
| M3 | udp.py and diamond.measure generate seeded schedules and join endpoint events. Untested live. | Preserve independent raw logs, phase/run IDs, actual timing, late and duplicate counts, uncertainty and complete manifest. Replay the join and verify identical counts under known missing records. |
| M4 | Model.predict implements naive and exposure voting. No benchmark. | Compare accuracy, coverage and top-k by equal budget on frozen trials. Verify indistinguishable columns tie and report sensitivity to tie handling. |
| M5 | Model updates a single-fault posterior. evaluation.py scores it. No held-out results. | Hand-check likelihoods and normalization. Freeze holdout seeds and model, report single-fault Brier, calibration, abstentions and misspecification stress separately. |
| M6 | Model.gain and bench.trial implement greedy, cyclic and random designs. No comparison run. | Verify gain by exhaustive small cases, compare paired trials at identical budgets with intervals on differences and measured computation cost. |
| M7 | Synthetic matched classes, Fisher and pooled tests exist. No validated error rates. | Predeclare families and power, verify clean/shared false alarms with intervals, quantify benign QoS alarms and selective detection without attributing intent. |
| M8 | Synthetic Bernoulli recognition model exists. No detection curve measured. | Compare randomized probes with application-like samples across recognition strengths including zero, report detection intervals and limits of the synthetic model. |
| M9 | Pending. Partial guides and build helper only. | Reproduce from a fresh VM, test failure recovery, profile, automate checks and experiment replay, supply architecture diagrams, methodology, release provenance and updated README. |

