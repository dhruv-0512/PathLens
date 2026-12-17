# Stage B execution preparation

**Historical instructions for candidate 01. Stage B remains on hold.**
The four-build pilot has already run. Preserve candidate 01 for replay only.
The PathLens migration changed both version hashes. Provision a new approved
candidate, seed commitments, registry and freeze before future collection.
See [migration notes](MIGRATION.md). Do not rerun the old collection examples.
No privileged experiments ran during this preparation. Historical evidence is unchanged.

## Decisions still required

STAGE_B_DECISIONS.md explicitly remains a proposal: no statistical choices were
approved in the inspected documents. STATISTICS, FREEZE and REGISTRY remain unset.
Approve equal-fault weighting, the 12-session independent-cluster/sign-symmetry
assumptions, exact sign-flip plus bootstrap agreement, and descriptive secondaries.
Decide whether requiring every one of 480 builds is feasible. Blinded technical
adjudication, replacements, independent seed/freeze custody and live authorization
also remain decisions. Changing source or deployment paths requires a new hash.
The existing statistical code supplies diagnostics; the measured confirmatory
verdict still needs to be bound to the approved choices before deployment.

## Offline commands (repository root)

```sh
unset PATHLENS_LIVE
export PYTHONPATH=src
.venv/bin/python -m scripts.stage_b_prepare hashes
.venv/bin/python -m scripts.stage_b_prepare pilot runs/stage-b-candidate-01/engineering-pilot-fixture
.venv/bin/python -m unittest discover -s tests
```

The current VM already has runs/stage-b-candidate-01. For a fresh candidate use
`.venv/bin/python -m scripts.stage_b_prepare prepare runs/stage-b-candidate-02`.
Preparation creates a private, exclusive directory with fresh 128-bit independent
seed streams, plan.json, ledger.json, candidate.json (source/analysis/plan/ledger
hashes and commitments), an empty registry, separate engineering fixture seeds,
and pilot-protocol.json. Seeds are never printed. Have an independent custodian
record commitments before collection and protect the seed files and intervention
ledger from the inference operator. The local candidate still needs independent custody and a recorded commitment.
The current candidate supports pilot preparation only. Setting deployment
constants changes the source digest. Provision the approved paths and statistics
first, then prepare a fresh candidate under independent custody. The custodian
can create the external file from the reviewed choices with
`.venv/bin/python -m scripts.stage_b_prepare freeze "$PLAN" "$CHOICES" "$FREEZE"`
where PLAN points at that new directory, CHOICES contains the approved statistics
object and FREEZE is the approved external file path. The command rejects
changed commitments and existing destinations. It grants no live authorization. Reusing the same destination fails.
The source freeze now binds the preparation tool and the analysis hash binds
STAGE_B_DECISIONS.md as well as the prior protocol and analysis code.

## Engineering pilot, only after separate live authorization

Start with four builds: healthy, upper, lower, shared. These use separate seeds
and are excluded from all confirmatory analysis. Command for the Linux Mint
terminal after approval (sudo authenticates in your terminal):

```sh
sudo env PYTHONPATH="$PWD/src" "$PWD/.venv/bin/python" -m scripts.stage_b_prepare pilot \
  runs/stage-b-candidate-01/engineering-pilot-fixture \
  --output runs/stage-b-candidate-01/engineering-pilot-run-01 \
  --builds 4 --execute-engineering-pilot
```

If those builds pass integrity replay and operator review, use a fresh
engineering-pilot-run-02 directory and --builds 40 for the separate session
qualification. Do not reuse either directory. No automatic escalation occurs.
Each build preserves raw logs, queue configuration/counters, timing, mapping,
namespace ownership/creation/deletion journals and replay evidence. The existing
measured-v2 audit verifies deadlines, routes, mapping controls, queue continuity,
frame accounting and cleanup. qualification.json reports replay/integrity only;
it deliberately remains INCONCLUSIVE until pacing/queue residual tolerances and
real interruption tests have been adjudicated. Fixtures do not qualify a kernel.
Exercise SIGINT/setup interruption and child termination separately, never in
confirmatory assignments. Any uncertain namespace ownership stops collection;
never delete names based only on their prefix.

## Cluster power and attrition

The saved synthetic sensitivity is docs/results/stage-b-preparation/power.json.
With 1,000 simulations, discordance .4 and effect .10, exact sign-flip rejection
rates with no attrition were .755, .413 and .179 at within-session correlations
0, .05 and .20. Null rejection rates were .033, .042 and .027 respectively.
Monte Carlo standard error is at most .016. These simulations cover only the
sign-flip component, not the joint sign-flip/CI rule, and assume homogeneous
fault effects. They do not establish adequate clustered power. The joint simulation below also tests heterogeneous fault effects.

Run `.venv/bin/python -m scripts.confirmatory_power` to reproduce
[the joint simulation](results/stage-b-preparation/joint-power.json) with NumPy.
Each of 1,000 synthetic studies per scenario has 12 sessions of 30 paired
fault builds with discordance .4. Each pair copies a shared session uniform
with probability sqrt(rho). Its thresholds give the specified fault effect.
Correlation equals rho for identical marginal distributions. For heterogeneous
effects it varies across fault pairs. The analysis requires a positive estimate,
two-sided exact sign flip p ≤ .05 and a positive lower bound from 50,000
whole-session bootstrap draws. The 1,250th ordered sum must be positive.
All scenarios condition on these generator assumptions.

| Effects by fault group (points) | rho 0 | rho .05 | rho .20 |
|---|---:|---:|---:|
| 0, 0, 0 | 2.4% | 2.3% | 2.3% |
| −10, 0, +10 | 1.3% | 2.1% | 2.0% |
| +10, +10, +10 | 76.0% | 42.0% | 19.7% |
| 0, +10, +20 | 76.2% | 45.7% | 26.0% |

Entries count positive decisions under complete collection. At rho .05 and
+10 points throughout, independent failure probability .001 reduces the
unconditional chance of a positive decision to 26.0%. At .005 it falls to
3.8%. The VM's true correlation and failure rate remain unknown. If 80%
power for ten points matters, reconsider the number of independent sessions
before freezing. The four-build pilot cannot estimate those parameters reliably.

Under independent per-build failures, probability of completing all 480 builds
is (1-p)^480: 61.9% at p=.001, 9.0% at .005 and 0.80% at .01. Correlated failures
can change these probabilities. Do not silently substitute available cases for
the planned population. Partial data remain descriptive under the proposed rule.

## Runtime and disk

Six control windows at 3.64 s and forty diagnostic windows at 1.29 s imply a
73.44-second nominal capture floor per build: about 5 minutes for four builds,
49 minutes for 40 and 9.8 hours for 480, excluding setup, process launch,
readbacks, computation and teardown. Budget 15–40 minutes for the initial pilot,
1–4 hours per full engineering session and 12–48 hours for 12 study sessions.
These are planning ranges, not measured completion promises. Current cooperative
limits are 600 seconds/build and four hours/session; teardown adds separate
allowances and blocked kernel/filesystem operations can exceed them.

21 GiB was available at preparation. Provision at least 5 GiB as a provisional
reserve, then measure the separate pilot with `du -sk` and use twice
480 times the maximum pilot build size plus space for a second evidence copy.
Do not start confirmation until the pilot establishes actual disk/time use.

## Confirmation and recovery

The complete 480-build command remains intentionally gated until the independent
freeze is installed and STATISTICS/FREEZE/REGISTRY are provisioned and rehashed.
After that deployment, the existing per-session invocation is:

```sh
sudo env PYTHONPATH="$PWD/src" "$PWD/.venv/bin/python" -m scripts.confirmatory_lab \
  runs/stage-b-candidate-01 --session 0 --output APPROVED_REGISTRY/block-00 --live
```

APPROVED_REGISTRY is an explicit placeholder for the independently provisioned
registry. Schedule sessions separately; do not automatically launch all twelve.
Claims reserve all 40 assignments before creating a block. New sessions cannot
skip an incomplete or unresolved prior block.

After interruption, preserve all files and registry claims. Inspect without
privilege:

```sh
.venv/bin/python -m scripts.stage_b_prepare inspect runs/stage-b-candidate-01 APPROVED_REGISTRY/block-00
```

The new --resume option on confirmatory_lab passes the same deployment preflight,
checks the original claim and kernel, verifies all earlier registered blocks,
locks the registry, and continues only absent/unstarted attempts. Every existing
attempt must verify complete. Interrupted, failed, invalid or cleanup-unresolved
attempts block resume; no files or claims are overwritten. Such attempts require
blinded independent adjudication, and any replacement requires a revised freeze.
A gap in the completed prefix or 40 completed attempts without a seal
requires adjudication. After independent clearance to continue untouched
assignments, append `--resume` to the exact original live command. Root-owned
0700 evidence requires an authorized readable copy or privileged read-only
inspection. Preserve the original. For an interrupted engineering pilot,
retain pilot.json, all build folders and the per-build audit files. Stop
if qualification.json is missing or any ownership status is uncertain.
Engineering pilots are never automatically resumed or pooled into the study.
