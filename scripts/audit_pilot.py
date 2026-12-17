"""Read-only independent check of this pilot. Standard library, no project imports."""
from collections import Counter
import json
from math import comb, prod, log, isclose, sqrt
from pathlib import Path
from random import Random
from statistics import mean, NormalDist

ROOT = Path(__file__).resolve().parents[1] / "runs"
STUDY = ROOT / "controlled-nWR69gsh/study"
HISTORY = ROOT / "live-nUi5w84W/endpoint-copy"
REPLAY = ROOT / "replay-9PgWOcS7/result"
BRANCHES = ("upper", "lower")
GROUPS = ("shared", *BRANCHES)
LINKS = {"entry": "shared", "exit": "shared", "lu": "upper", "ur": "upper",
         "ld": "lower", "dr": "lower"}


def read(path):
    return json.loads(path.read_text())


def records(folder, manifest):
    phases, delays, tags = {}, [], set()
    for name, tag in manifest["tags"].items():
        assert tag not in tags
        tags.add(tag)
        tx = [json.loads(line) for line in (folder/f"{name}.sender.jsonl").read_text().splitlines()]
        rx = read(folder/f"{name}.receiver.json")
        assert [p["id"] for p in tx] == list(range(len(tx)))
        assert all(p["tag"] == tag and p["src"] == "10.78.1.1" and p["dst"] == "10.78.6.2"
                   and p["dport"] == 39001 and p["kind"] == "probe" for p in tx)
        assert all(a["start_ns"] < b["start_ns"] for a, b in zip(tx, tx[1:]))
        seen = set()
        for e in rx:
            i = e["id"]
            assert 0 <= i < len(tx) and i not in seen
            assert all(e[k] == tx[i][k] for k in ("tag", "sport", "src", "size"))
            delay = e["received_ns"] - tx[i]["start_ns"]
            assert 0 <= delay <= 10**9
            delays.append(delay)
            seen.add(i)
        phases[name] = [(p["sport"], p["id"] not in seen, p["start_ns"]) for p in tx]
    assert all(not any(d.values()) for d in manifest["diagnostics"].values())
    assert len(list(folder.glob("*.sender.jsonl"))) == len(phases) == len(tags)
    assert len(list(folder.glob("*.receiver.json"))) == len(phases)
    return phases, len(delays), max(delays)/1e6


def label(phases, keys, repeats):
    baseline, up, down = (phases[k] for k in keys)
    ports = [p for p, _, _ in baseline]
    assert len(ports) == 32*repeats and len(set(ports)) == 32
    assert not any(lost for _, lost, _ in baseline)
    assert [p for p, _, _ in up] == ports == [p for p, _, _ in down]
    labels = {}
    for (p, a, _), (_, b, _) in zip(up, down):
        assert a != b
        group = "upper" if a else "lower"
        assert labels.setdefault(p, group) == group
    assert set(Counter(ports).values()) == {repeats}
    return labels


def likelihood(branch, group):
    return .25 if group in ("shared", branch) else .005


def predictions(rows):
    n = Counter(k for k, lost in rows)
    loss = Counter(k for k, lost in rows if lost)
    rates = {k: loss[k]/n[k] for k in n}
    worst = [k for k in rates if rates[k] == max(rates.values())]
    weights = {g: prod(likelihood(k, g) if lost else 1-likelihood(k, g)
                       for k, lost in rows) for g in GROUPS}
    return {"bayes": {g: v/sum(weights.values()) for g, v in weights.items()},
            "vote": dict(shared=sum(loss.values()), upper=loss["upper"], lower=loss["lower"]),
            "naive": {g: sum(g in ("shared", k) for k in worst) for g in GROUPS}}


def gain(k, posterior):
    # Direct joint-distribution mutual information, independent of entropy implementation.
    result = 0
    for y in (0, 1):
        p = {g: abs(1-y-likelihood(k, g)) for g in GROUPS}
        marginal = sum(p[g]*posterior[g] for g in GROUPS)
        result += sum(posterior[g]*p[g]*log(p[g]/marginal) for g in GROUPS)
    return result


def batch_gain(upper, posterior):
    """Mutual information of the joint pair of binomial counts for eight probes."""
    def mass(n, k, p):
        return comb(n, k) * p**k * (1-p)**(n-k)

    total = 0
    for u in range(upper+1):
        for d in range(9-upper):
            conditional = {
                g: mass(upper, u, likelihood("upper", g)) *
                mass(8-upper, d, likelihood("lower", g)) for g in GROUPS}
            marginal = sum(posterior[g]*v for g, v in conditional.items())
            total += sum(posterior[g]*v*log(v/marginal) for g, v in conditional.items())
    return total


def check(rows, snapshot):
    choices = {}
    for method, scores in predictions(rows).items():
        pred = snapshot["predictions"][method]
        tied = [g for g in GROUPS if max(scores.values())-scores[g] < 1e-10]
        choice = tied[0] if len(tied) == 1 and any(lost for _, lost in rows) else None
        assert pred["group_ties"] == tied and pred["group_choice"] == choice
        assert all(isclose(pred["group_scores"][g], scores[g], abs_tol=1e-12) for g in GROUPS)
        assert set(pred["link"]["tied"]) == {k for k, g in LINKS.items() if g in tied}
        assert pred["link"]["abstain"]
        for k, g in LINKS.items():
            expected = scores[g] / (2 if method == "bayes" else 1)
            assert isclose(pred["link"]["scores"][k], expected, abs_tol=1e-12)
        choices[method] = choice
    return choices


def trial(folder, seed, features):
    m = read(folder/"manifest.json")
    assert m["seed"] == seed and m["cleaned"]
    assert set(read(folder/"owned.json")) == set(m["nodes"].values())
    routes = read(folder/"routes.json")
    hops = next(r["nexthops"] for r in routes["l"] if r["dst"] == "10.78.6.0/30")
    assert {(h["dev"], h["gateway"], h["weight"]) for h in hops} == {
        ("tou", "10.78.2.2", 1), ("tod", "10.78.3.2", 1)}
    for role, dev in (("a", "tol"), ("u", "tor"), ("d", "tor"), ("r", "tob")):
        assert any(r["dst"] == "10.78.6.0/30" and r["dev"] == dev for r in routes[role])
    phases, rx, max_delay = records(folder, m)
    assert len(phases) == 30
    labels = label(phases, ["pre-baseline", "pre-upper", "pre-lower"], 4)
    assert labels == label(phases, ["post-baseline", "post-upper", "post-lower"], 4)
    assert Counter(labels.values()) == m["branch_counts"]
    order = ["uniform", "random", "adaptive"]
    Random(f"order:{seed}").shuffle(order)
    assert order == m["order"]
    frozen = read(folder/"frozen.json")
    last = phases["pre-lower"][-1][2]
    result = {}
    for policy in order:
        rows, batches = [], []
        rng = Random(seed)
        used = Counter()
        for stop in range(8, 65, 8):
            batch = phases[f"{policy}-{stop}"]
            assert len(batch) == 8 and batch[0][2] > last
            last = batch[-1][2]
            posterior = predictions(rows)["bayes"]
            gains = {k: gain(k, posterior) for k in BRANCHES}
            joint = [batch_gain(n, posterior) for n in range(9)]
            for port, lost, _ in batch:
                branch = labels[port]
                pool = sorted(p for p in labels if labels[p] == branch)
                assert port == pool[used[branch] % len(pool)]
                used[branch] += 1
                if policy == "uniform":
                    assert branch == BRANCHES[len(rows) % 2]
                elif policy == "random":
                    assert branch == rng.choice(BRANCHES)
                else:
                    assert gains[branch] >= max(gains.values())-1e-12
                rows.append((branch, lost))
            batches.append(dict(stop=stop, upper=sum(labels[p]=="upper" for p, _, _ in batch),
                                losses=sum(lost for _, lost, _ in batch), gain_nats=gains,
                                batch_information_nats_by_upper_count=joint))
            if str(stop) in frozen[policy]:
                s = frozen[policy][str(stop)]
                check(rows, s)
                assert features[policy, stop] == s["features"]
                for b in BRANCHES:
                    assert s["features"][b]["sent"] == used[b]
                    assert s["features"][b]["lost"] == rows.count((b, True))
        result[policy] = dict(sent=used, losses={k: rows.count((k, True)) for k in BRANCHES},
                              batches=batches)
    assert last < phases["post-baseline"][0][2]
    return dict(flows=m["branch_counts"], received=rx, max_delay_ms=max_delay, policies=result)


def history():
    m = read(HISTORY/"manifest.json")
    phases, rx, delay = records(HISTORY, m)
    labels = label(phases, ["baseline", "block_upper", "block_lower"], 10)
    assert labels == label(phases, ["recovery", "repeat_upper", "repeat_lower"], 10)
    trace = [(labels[p], lost) for p, lost, _ in phases["impaired"]]
    ledger = read(HISTORY/"truth.json")
    assert ledger["impaired"] == ["u", 25]
    frozen = read(REPLAY/"frozen.json")
    hits = read(REPLAY/"group_hits.json")
    for policy, data in frozen["policies"].items():
        rows = []
        rng = Random(42)
        pools = {k: [r for r in trace if r[0] == k] for k in BRANCHES}
        for i, r in enumerate(trace):
            if policy == "recorded":
                rows.append(r)
            else:
                if policy == "adaptive":
                    posterior = predictions(rows)["bayes"]
                    branch = max(rng.sample(BRANCHES, 2), key=lambda k: gain(k, posterior))
                elif policy == "uniform":
                    branch = BRANCHES[i % 2]
                else:
                    branch = rng.choice(BRANCHES)
                if not pools[branch]:
                    break
                rows.append(pools[branch].pop(0))
            if str(i+1) in data["snapshots"]:
                choices = check(rows, data["snapshots"][str(i+1)])
                assert hits[policy][str(i+1)] == {k: v=="upper" for k,v in choices.items()}
        assert len(rows) == data["consumed"]
    return dict(received=rx, max_delay_ms=delay, flows=Counter(labels.values()),
                losses={k: trace.count((k, True)) for k in BRANCHES})


def main():
    if not __debug__:
        raise RuntimeError("Checks require assertions enabled")
    report = read(STUDY/"report.json")
    protocol = read(STUDY/"protocol.json")
    features = [json.loads(line) for line in (STUDY/"features.jsonl").read_text().splitlines()]
    assert len(features) == 36 and len(report["metrics"]) == 36
    trials = sorted(STUDY.glob("trial-*"))
    assert len(trials) == protocol["trials"] == 3
    output = {}
    for i, folder in enumerate(trials):
        output[folder.name] = trial(folder, protocol["seed"]+i, {
            (r["policy"], r["budget"]): r["features"] for r in features if r["split_group"] == i})
    rng = Random(read(STUDY/"scoring-seed.json")["seed"])
    for folder in trials:
        target = rng.choice(("ur", "dr", "entry"))
        assert read(folder/"truth.json") == dict(link=target, configured_loss=.25)
        output[folder.name]["target"] = target
    for metric in report["metrics"]:
        hits, abstentions, briers = [], [], []
        for folder in trials:
            g = LINKS[output[folder.name]["target"]]
            pred = read(folder/"frozen.json")[metric["policy"]][str(metric["budget"])]["predictions"][metric["method"]]
            hits.append(pred["group_choice"] == g)
            abstentions.append(pred["group_choice"] is None)
            briers.append(sum((v-(k == g))**2 for k, v in pred["group_scores"].items()))
        for key, outcomes in (("correct", hits), ("abstain", abstentions)):
            p = mean(outcomes)
            z = NormalDist().inv_cdf(.975)
            center = (p+z*z/6)/(1+z*z/3)
            radius = z*sqrt(p*(1-p)/3+z*z/36)/(1+z*z/3)
            assert metric[key]["rate"] == p
            assert abs(metric[key]["low"] - center+radius) < 1e-12
            assert abs(metric[key]["high"] - center-radius) < 1e-12
        assert metric["exact"]["rate"] == 0 and metric["exact_abstain"]["rate"] == 1
        if metric["method"] == "bayes":
            assert isclose(metric["group_brier"], mean(briers), abs_tol=1e-16)
    output["historical"] = history()
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
