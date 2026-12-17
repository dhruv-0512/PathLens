# Stage A · Independent engineering qualification

**PASS for fixed-exposure, endpoint-based UDP loss measurement on this VM.** The lab applied the requested queue settings, isolated losses to the intended paths, and recovered cleanly in all 39 builds. The previous severe lower-only anomaly did not recur. The audit qualifies packet counts and branch attribution. It does not certify precise timing, exact equality to nominal loss rates, independent kernel draws or the performance of any estimator.

The operator reported an empty final namespace inventory. Both cleanup fields were true in every build. A separate inventory capture was absent from the supplied directory. No live command was run for this audit. The [balanced follow-up protocol](CONFIRMATORY_PROTOCOL.md) is a proposal only.

[Three vector figures and results table (PDF)](results/stage-a/figures.pdf) · [Rate estimates (CSV)](results/stage-a/cells.csv) · [All attempts](results/stage-a/attempts.csv) · [Audit summary](results/stage-a/audit.json)

## Scope and decision rule

The audit followed the [engineering review checklist](NEXT_LIVE.md) for evidence completeness, endpoint joins, calibration, queue readbacks, residual counters, dependence, recovery and cleanup. That checklist sets no numerical equivalence margin for loss rates. Interval and counter flags trigger investigation. This PASS is an engineering judgment after review, not a retrospectively chosen significance threshold. No attempt, flagged window or packet was removed. Timing-sensitive comparisons and claims of equivalence need separate validation.

The [independent auditor](../scripts/audit_stage_a.py) uses the Python standard library and imports no TomoNet-X code. It reconstructed schedules from seeds, joined raw sender and receiver records, derived path labels from complete blocks, recomputed branch and flow summaries, and parsed kernel text separately from the recorded expected fields. It checked report and manifest settings against the protocol. All 820 files in runs/stage-a-analysis matched their [pre-audit SHA-256 inventory](results/stage-a/evidence.sha256) after the review. The root-only source directory was inaccessible. Hashes establish preservation of the supplied copy during this review, not provenance before copying.

## 1 · Completeness and delivery

The data span 15 December 2026, 16:26:36–16:45:54 UTC by sender timestamps. The kernel was 6.14.0-37-generic. Attempts 0000–0038 matched the three schedules 51000–51002, each with a healthy build and all twelve impairment combinations. Each attempt contained 21 evidence files, including seven pairs of sender and receiver logs. All reports were complete. Ownership records matched 234 distinct namespace names. All registered flows and packet IDs were accounted for.

| Window class | Sent | Received | Absent | Interpretation |
|---|---:|---:|---:|---|
| Baseline | 4,992 | 4,992 | 0 | Clean before blocks |
| Pre/post path blocks | 19,968 | 9,984 | 9,984 | Intended complete branch blocks |
| Diagnostic, exposed | 12,288 | 9,585 | 2,703 | Requested random loss |
| Diagnostic, unexposed or healthy | 7,680 | 7,680 | 0 | No spillover |
| Recovery | 4,992 | 4,992 | 0 | Clean after impairment |
| **All 273 windows** | **49,920** | **37,233** | **12,687** | **No unassigned endpoint losses** |

Each send was recorded after the UDP send call. This verifies application-level transmissions, not a physical capture. The join checked tags, sequence, address, source port, size and monotonic time. Zero duplicate, unmatched, negative-delay or over-one-second received events were found. A packet arriving after the observation window is inherently unobservable. The counter analysis below provides an independent check on the apparent losses.

All 39 route tables showed two equal-weight next hops on L and forward routes through R. All 1,248 build/port assignments had four losses under exactly one pre-block and none under the opposite block, with the same result after diagnosis. Every diagnostic window alternated 256 upper and 256 lower sends, cycling in order through the calibrated ports. Each seed reproduced one port map across its 13 builds, respectively 14/18, 17/15 and 16/16 upper/lower ports. Thus there were three distinct schedule maps, not 39 independent ECMP randomizations. Calibration cannot observe an individual packet's interior path.

Healthy diagnostics lost 0/1,536 (Wilson 95% upper bound 0.25%). Unaffected paths in single-branch runs lost 0/6,144. The combined 0/7,680 has an upper bound of 0.05% under independent draws. Neither observation proves a zero background probability.

## 2 · Configured versus observed endpoint loss

Each entry below reports lost/exposed packets, the observed percentage and its pointwise 95% Wilson interval in percent. Single-branch denominators exclude the clean companion path. Shared impairment counts both paths. Individual build counts and sensitivity intervals are in [cells.csv](results/stage-a/cells.csv).

| Configured | Upper u/tor | Lower d/tor | Shared a/tol |
|---:|---:|---:|---:|
| 5% | 34/768 · 4.43 [3.19, 6.12] | 47/768 · 6.12 [4.63, 8.04] | 82/1,536 · 5.34 [4.32, 6.58] |
| 10% | 77/768 · 10.03 [8.10, 12.35] | 79/768 · 10.29 [8.33, 12.64] | 138/1,536 · 8.98 [7.65, 10.52] |
| 25% | 168/768 · 21.88 [19.10, 24.93] | 168/768 · 21.88 [19.10, 24.93] | 387/1,536 · 25.20 [23.09, 27.43] |
| 50% | 377/768 · 49.09 [45.57, 52.62] | 391/768 · 50.91 [47.38, 54.43] | 755/1,536 · 49.15 [46.66, 51.65] |

![Measured rates, confidence intervals and deviations in percentage points](results/stage-a/rates.png)

All three egresses produced increasing loss with increasing settings. Both single-branch 25% estimates fell 3.125 percentage points below target. Their pointwise intervals narrowly exclude 25%. Each two-sided exact probability-ordered binomial test gave p = 0.0455, Holm-adjusted p = 0.546 across the 12 cells. This does not demonstrate equivalence. Pooling the two single-branch conditions after inspection gives 336/1,536, or 21.88% [19.88%, 24.01%], exploratory p = 0.00466. Preserve this possible common shortfall as a model-mismatch concern. The shared result at 25% was close to nominal.

The intervals assume independent packet outcomes. Three build means per cell are weak evidence for between-build variation. As a sensitivity check, two-sided t intervals on three build rates with two degrees of freedom include 25% for both branches (upper 15.08–28.67%, lower 17.43–26.32%). These rely on independent approximately normal build means. The same VM and fixed condition order limit generalization, and the tests here are exploratory.

## 3 · The lower-branch anomaly

The [pilot](PILOT_AUDIT.md) had 15/127 lower losses (11.81%, Wilson 7.29–18.57%) under the uniform and random schedules. Stage A measured:

| Attempt | Lower lost / 256 | Lower rate | Upper lost / 256 | Kernel drops | Extra forwarded packets |
|---|---:|---:|---:|---:|---:|
| 0007 | 60 | 23.44% | 0 | 60 | 1 |
| 0020 | 51 | 19.92% | 0 | 51 | 1 |
| 0033 | 57 | 22.27% | 0 | 57 | 1 |

The pooled rate rose **10.06 percentage points**. The nominal two-sided Fisher comparison with the historical pilot gives p = 0.00871. This comparison is descriptive because the pilot anomaly motivated the review and the designs differ. The fixed-exposure results provide no evidence of a continuing lower-specific defect. They cannot establish what was installed in the old pilot or explain its original shortfall.

![Lower pilot versus fixed-exposure Stage A results at 25 percent](results/stage-a/lower.png)

## 4 · Queue and kernel evidence

Every one of the 3,276 configuration snapshots was paired with a separate statistics snapshot. The parser checked the phase, stage, device, root queue, expected rate, handle continuity, counter direction, backlog, overlimits and requeues. All 192 active windows (156 complete blocks and 36 impaired diagnostics) showed the intended rate on the intended device at installation and end. All other sampled states showed noqueue. No residual netem or recorded backlog remained.

The controller flagged 27 diagnostic windows for review. None were discarded. Attempt 0038 also flagged the lower part of shared 50% loss, with 109/256 losses (42.58%) versus 140/256 upper. The combined 249/512 was 48.63%. Individual nominal flags are expected in repeated comparisons.

| Diagnostic queue reconciliation | Windows | Extra forwarded | Extra drops | Extra forwarded bytes |
|---|---:|---:|---:|---:|
| Exact packet and byte match | 9 | 0 | 0 | 0 |
| One additional small frame | 18 | 18 | 0 | 1,260 |
| Two additional small frames in 0005 | 1 | 2 | 0 | 112 |
| One additional drop per window | 8 | 0 | 8 | 0 |
| **All impaired windows** | **36** | **20** | **8** | **1,372** |

The active diagnostic queues counted **9,605 forwarded and 2,711 dropped** versus 9,585 delivered and 2,703 missing exposed UDP probes. Interface statistics include traffic other than the experiment. To test whether a missing probe could have been forwarded anyway, the auditor subtracted the sum of delivered UDP payload sizes plus 42 bytes per frame (Ethernet, IPv4, UDP) from forwarded byte deltas. Under the observed untagged veth layout, stable paths and one unfragmented frame per send, the residual in **each** window was nonnegative and smaller than that window's smallest missing UDP frame. In 0005 the 112-byte residual was below the 130-byte minimum missing frame. All other residuals were 70 or zero bytes. There was no drop deficit.

This explains why raw counter equality fails while endpoint attribution remains credible. The extra forwarded frames are too small to explain missing probes. The eight extra diagnostic drops and 65 extra drops in complete-block windows are compatible with non-probe traffic. Dropped frame contents were not captured. The audit cannot label them ARP, IPv6 or another protocol or exclude loss upstream of a queue with absolute certainty. Use [queue deltas](results/stage-a/queues.csv) for accounting and the matched UDP stream for inference. Never add the eight excess drops to measured probe loss.

![Queue differences and maximum schedule slippage in collection order](results/stage-a/integrity.png)

## 5 · Dependence and timing

- **Loss runs.** For 48 affected branch streams and 12 shared streams in actual transmit order, lag-one Pearson correlations ranged from −0.132 to +0.147. The longest loss run was 13 consecutive probes in 0038's shared wire order. Conditional exact two-sided runs tests used the smaller inclusive tail doubled. The minimum raw p was 0.0305 (0024 upper), with all 60 Holm-adjusted p values equal to 1. Constant clean streams have undefined correlation.
- **Adjacent paths.** Across 12 shared windows, adjacent upper/lower pair correlations ranged from −0.096 to +0.161. The smallest Fisher p was 0.0391 in 0022, adjusted to 0.469. This checks paired loss association, not all possible long-range dependence.
- **Flow variation.** The 768 exposed flow/build records had only 14–19 packets each. The smallest two-sided exact binomial p was 0.000857, with no rejection after Holm adjustment across those records. These low-powered checks cannot establish independence. Schedules repeated within seed blocks.
- **Sender stalls.** Median lag behind the planned 5 ms schedule was 0.323 ms, p99 536.75 ms, maximum 917.43 ms. Across all phases 1,693 sends were over 100 ms behind schedule, including 978 diagnostic sends. Attempts 0016, 0018, 0019 and 0023 had diagnostic stalls of that size. An exploratory within-window comparison of exposed loss above versus at or below 100 ms gave Fisher p values 0.458–0.827. Keep these windows. This check has little power, especially for 0023, with 488/512 late starts. None of the lower 25% diagnostics had this level of lag.
- **Arrival times.** Median time from pre-send monotonic timestamp to receiver processing was 0.339 ms, p99 7.55 ms and maximum 247.09 ms. These times include scheduling and application processing. They are distinct from sender lag. No received event crossed the one-second diagnostic threshold. The platform is unsuitable for claims of precise pacing from these runs.

## 6 · Reproduction and artifacts

Run offline from the project root. The first script checks the source hashes before and after reading and regenerates only derived tables. The renderer uses the VM's system Pycairo. The original run directories are read-only inputs.

```bash
sha256sum -c --quiet docs/results/stage-a/evidence.sha256
.venv/bin/python scripts/audit_stage_a.py
/usr/bin/python3 scripts/plot_stage_a.py
sha256sum -c --quiet docs/results/stage-a/evidence.sha256
```

[Attempts](results/stage-a/attempts.csv) · [Windows](results/stage-a/windows.csv) · [Active queues](results/stage-a/queues.csv) · [Flows](results/stage-a/flows.csv) · [Runs tests](results/stage-a/streams.csv) · [Path pairs](results/stage-a/pairs.csv) · [Schedule lag](results/stage-a/jitter.csv) · [Plot code](../scripts/plot_stage_a.py)

No localization performance or security claims follow from qualification. No confirmatory data have been collected.
