# Architecture and methodology

## Trust boundary

Trusted endpoints observe send and receive events. Intermediate devices can affect delivery. Only the experiment controller configures interventions. The estimator accepts declared paths and endpoint outcomes. A clean replay can run after deleting every synthetic truth file. Separate Python modules help review data flow, but do not isolate processes with filesystem access.

```mermaid
flowchart LR
  P[Planner] -->|flow| S[Simulation]
  T[Scenario and seed] --> S
  S -->|observation| I[Inference]
  I -->|posterior| P
  L[Linux endpoint agents] --> J[Join by tag and ID]
  J -->|calibrated flows| I
  I --> F[Frozen predictions]
  F --> E[Evaluation]
  T -->|scoring ledger| E
  E --> R[Reports and intervals]
```

## M1–M3 · Measurement

See [M1](../M1.md) for ICMP routing, acceptance and cleanup. In the diamond each line is a separate veth subnet. The two middle branches are equal-cost routes.

```text
             U
           /   \
A ------- L     R ------- B
           \   /
             D
```

The controller creates six named namespaces and six veth pairs directly inside them. It runs ip -n for addressing and routes, ip netns exec for namespace-local forwarding, reverse-path settings, layer-4 multipath hashing and tc netem. A sends to B through L, U or D, then R. B records UDP receipt without an acknowledgment. Route tables and commands are inspectable through the preview and routes.json. No host default routes are required.

Each fixed source port defines a flow. The seeded plan repeats identical tuples every window at 5 ms spacing. A 64-bit run/phase tag and 32-bit sequence number precede padding. Each endpoint verifies its network namespace before opening a socket. The receiver waits for the planned duration plus three seconds. Event times use a shared VM monotonic clock. Delay includes process scheduling and socket overhead. An event after one second is flagged as late. Events after the observation window and kernel socket drops cannot be distinguished from path loss.

Baseline and recovery must be clean. Two 100% branch-block windows assign a branch when exactly one block eliminates all delivery. The 25% impairment affects U's exit toward R. Two further block windows test label repeatability. Require both branches, no unknown or unstable flows, zero lower loss, nonzero upper loss consistent with 25% under a 99% Wilson interval, clean endpoint diagnostics and successful cleanup. This conservative acceptance rule can reject valid small samples. Path labels are retrospective and intervention-assisted. They cannot prove the route of every packet. Kernel hash randomness can change allocation across lab builds.

## M4–M6 · Inference

Let x(f,e) be the total path probability through edge e for flow f. The simulator draws a new path for each synthetic outcome. With exactly one impaired edge, conditional loss is p(f,e) = 0.005 + 0.245 x(f,e). A fixed unknown route repeated across probes would instead require marginalizing the product of likelihoods over that route. The live lab uses calibrated deterministic labels and excludes unknown flows.

Naive scoring credits edges on the worst observed flow. Voting adds exposure for each loss. Both can favor common edges. Bayesian inference starts uniform, adds log p on loss and log(1−p) on success, and normalizes after subtracting the maximum log weight. All methods abstain on no loss or a tie for first. Equivalent columns are reported. Top-three summaries include ordinary alphabetical tie breaking and expected precision averaged over random boundary ties.

For posterior weights w, the greedy planner chooses the largest H(sum w p) − sum w H(p). H is binary entropy in nats. This is expected one-step information gain. Random and cyclic policies share the same fault, draw seed and packet budget. Timings count planning only. Brier is the sum of squared errors against one-hot truth. Calibration bins use forced winners even on abstentions. A Wilson interval describes each binary rate. For paired accuracy differences in [−1,1], the Hoeffding radius is sqrt(2 log(40)/n) at 95%. Neither scanning several budgets nor selecting a favorable topology establishes generalization.

## M7–M8 · Synthetic controls

Each pair shares a declared path mixture with randomized class order and independent path draws. A two-sided Fisher test sums fixed-margin tables at least as unlikely as observed. A one-sided binomial tail tests pooled excess over 0.005. The per-test threshold is 0.05 divided by two tests, the count of mixtures and nine scenarios. Final budgets must be multiples of four with at least ten observations per class per mixture. The approximate minimum detectable difference uses observed pooled variance and is omitted at zero or full loss. The pooled label cannot prove equality. Under correlated loss or time trends, use a dependence-aware design before interpreting these tests on real traffic.

Recognition spares a Bernoulli fraction of synthetic probes. Randomized port and size fields are illustrative metadata and do not drive recognition. The controls quantify detection power and false alarms only.

## M9 · Reproduction and failure handling

Use the scripts in the README. Each study writes a fresh directory, protocol, per-trial declared paths, raw JSONL, hashes, environment, scoring ledger and predictions. Schema 2 applies to synthetic and UDP records. M1 retains its independent schema 1. Reproduction targets observations and predictions. Timestamps, timings, namespace names and kernel behavior vary. The SHA-256 checks detect accidental changes and provide no protection against a party rewriting the manifest.

On interruption the controllers attempt reverse-order deletion of owned names. After a hard kill compare the M1 token or diamond owned.json with the actual namespace inventory. Never remove an unrelated name. Retain negative results and incomplete runs separately. Before publishing, independently repeat the live gates and inspect raw records on a fresh VM.
