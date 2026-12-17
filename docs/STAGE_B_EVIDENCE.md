# Stage B evidence replay, version 2

Collection and publication remain on hold. This offline contract addresses
review 03 in the [V4 finding map](V4_FIXES.md). Temporary fixtures reproduced
a result list containing "technical_failure" returned unchanged, a receipt at
11 ns with a 10 ns deadline and 12 ns closure accepted alongside 999 ms
elapsed time for a send completed at 2 ns, and a clean queue with trailing
junk and no statistics parsed as None.

## Attempt formats

The caller chooses the schema. New attempts carry evidence.json with exactly
schema and build_id. The started object must match the expected build.
Duplicate keys, nonfinite numbers, malformed objects and type substitutions
are invalid. A single nonblank technical_failure string excludes the attempt.
An absent result is unfinished. Neither case yields predictions.

- measured-v2 is the default for verified_record. A success needs complete
  raw logs, trace, frozen result, manifest, queue records, ownership list,
  route inventory, matching before and after inventories and a completed
  report with successful cleanup.
- synthetic-v2 is selected explicitly by the two fixture evaluators. It
  requires endpoint replay and exact result agreement. It makes no
  infrastructure claim.
- legacy-v1 requires explicit selection and an absent version marker.
  It checks historical endpoint traces and results only. Neither evaluator
  selects it. Historical list receivers remain confined to the older
  transport format. No failed v2 check triggers legacy replay.

## Evidence boundaries

Replay reconstructs the six controls and five policies with eight batches
of eight probes per policy. The controller sees calibrated ports and Boolean
losses. The result and complete trace must match replay before measured
audit. The fixture report uses the trace from that same verification.
Intervention, clocks, queue counters and cleanup never supply model inputs.

Each measured capture has a distinct tag including on empty receivers.
Origin, start, send completion, receipt, deadline and close use monotonic
nanoseconds. Elapsed milliseconds equal (completion − origin) / 1,000,000.
Offsets are milliseconds. Receipt may precede send syscall return but must
be at or after send start and strictly before deadline. Receipts follow
nondecreasing event time. Closure is at or after deadline. UTC is supplemental.

Each of 46 phases requires four ordered snapshots at three egresses in
both queue files. The offline check assumes untagged Ethernet, IPv4 without
options and UDP (14 + 20 + 8 bytes above payload per forwarded packet).
The replay checks configuration against statistics, device, handle,
rate and ordered counters for each continuing queue, including clean queues
across windows. Installation and removal begin new counter series. The
accepted fixture format has zero overlimits, requeues and backlog. Absent
statistics, regressing bytes or packets, and positive forwarded bytes with
zero forwarded packets on an active queue are integrity errors.

## Review without exclusions

For each phase, review.json preserves endpoint loss counts and installed-to-end
changes in bytes, forwards and drops for each egress. For the impaired queue,
replay independently subtracts delivered exposed frames and missing exposed
packets from the respective counters. It compares residual bytes with the
smallest missing frame when one exists. A sufficient residual leaves open the
possibility that a missing probe was forwarded. It does not establish that
it was. Review signed discrepancies, additional traffic, unusual diagnostic
loss and pacing flags without removing observations, changing labels or
feeding any of these fields to inference. Failed calibration and malformed
joins still stop collection. Replay requires exact agreement with the saved
review. No historical attempts were changed.

## Timing and teardown

The current measured-v2 contract requires the additional files below.
Earlier partial fixtures cannot silently substitute for complete evidence.

- timing.json records ordered monotonic start and end times and controller
  process CPU nanoseconds for installation and readbacks, capture, clearing,
  planning, observation, replay planning, estimator updates, checkpoint
  rankings and cleanup. Shared V1 work covers naive, vote and Bayes V1.
  V2 and the shared rate estimators have separate timers. Shared costs
  cannot support individual method cost claims. Child process CPU is excluded.
- Receiver opening precedes the sender origin. The deadline is exactly
  3.64 seconds after opening for controls and 1.29 seconds for diagnostics.
  Each window fits its capture span. The provisional closure grace is one
  second. The existing one-second join delay check is separate. Review
  start lag against each scheduled offset, missed five-millisecond slots
  and minimum spacing. Late starts remain in analysis. Early sends,
  overlapping windows and receipts at or beyond deadline fail verification.
- Provisional cooperative limits are 600 seconds per build and four hours
  per session. Readiness has eight seconds for the entire handshake,
  sending and receiver completion each have 15 seconds, and a killed
  receiver has five seconds to exit. Queue reset and final inventory each
  have independent 15-second budgets and topology teardown has 60 seconds.
  These engineering limits are unqualified. They cannot interrupt blocked
  filesystem operations, process creation or arbitrary Python work.
- creation.json journals pending names and confirmed identities. owned.json
  preserves creation order. ownership.json records device and inode pairs
  before setup, during the trial, at each reverse-order deletion and after
  teardown. Ambiguous creation or replacement requires recovery. Never
  delete an uncertain name. Other confirmed deletions are still attempted.
  Replay checks the complete attempt file set, routes for every role,
  matching inventories and no pending ownership. Hard termination can
  interrupt any journal write. Preserve partial records for adjudication.

## Dedicated VM gates

Collection and publication remain on hold. Before any separately authorized
study, independently review timing limits and commitments. Qualify actual
namespace identity stability, replacement races between check and deletion,
kernel queue text, handle and counter continuity, Ethernet byte accounting,
background traffic, routing and stable branch labels. Exercise startup skew,
scheduler stalls, socket loss, all receiver deadlines, real signals, child
termination, interrupted setup, failed resets and full-session cleanup.
Verify resource use and end-to-end duration under load. Fixtures establish
internal consistency only. No measured performance follows from these tests.
