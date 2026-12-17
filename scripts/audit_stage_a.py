"""Read-only Stage A evidence audit. Standard library only. No project imports."""
import csv
import hashlib
import json
import re
from collections import Counter
from itertools import groupby
from math import comb, isclose, sqrt
from pathlib import Path
from random import Random
from statistics import NormalDist, correlation, mean, stdev

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT/"runs/stage-a-analysis"
OUT = ROOT/"docs/results/stage-a"
BRANCHES = ("upper", "lower")
DEV = {"upper": ("u", "tor"), "lower": ("d", "tor"), "shared": ("a", "tol")}
RATES = (5, 10, 25, 50)
PHASES = ["baseline", "pre-upper", "pre-lower", "diagnostic", "recovery", "post-upper", "post-lower"]
STAGES = ("before", "installed", "end", "cleared")


def check(value, context):
    if not value:
        raise ValueError(f"Audit discrepancy: {context}")


def inventory():
    expected = (OUT/"evidence.sha256").read_text()
    files = sorted(RAW.rglob("*"))
    actual = "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(ROOT)}\n"
                     for f in files if f.is_file())
    check(expected == actual, "file list or SHA-256")


def table(name, rows):
    with (OUT/(name+".csv")).open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def wilson(k, n):
    z = NormalDist().inv_cdf(.975)
    p = k/n
    half = z*sqrt(p*(1-p)/n + (z/(2*n))**2)
    mid = p + z*z/(2*n)
    return [max(0., (mid-half)/(1+z*z/n)), min(1., (mid+half)/(1+z*z/n))]


def corr(a, b):
    return correlation(a, b) if len(set(a)) > 1 and len(set(b)) > 1 else None


def summary(bits):
    runs = [len(list(g)) for k, g in groupby(bits) if k]
    n, k = len(bits), sum(bits)
    return dict(sent=n, received=n-k, lost=k, rate=k/n, wilson95=wilson(k,n),
                lag1=corr(bits[:-1], bits[1:]), loss_runs=len(runs),
                longest_loss_run=max(runs, default=0))


def match(x, y):
    if isinstance(x, dict):
        return x.keys() == y.keys() and all(match(x[k], y[k]) for k in x)
    if isinstance(x, list):
        return len(x) == len(y) and all(match(a, b) for a, b in zip(x, y))
    if isinstance(x, float):
        return isclose(x, y, abs_tol=1e-12)
    return x == y


def exact_runs(bits):
    """Two-sided conditional total-runs test, doubled smaller inclusive tail."""
    a, b = sum(bits), len(bits)-sum(bits)
    if not a or not b:
        return None
    observed = 1+sum(x != y for x, y in zip(bits, bits[1:]))
    counts = Counter()
    for k in range(1, min(a,b)+1):
        x, y = comb(a-1,k-1), comb(b-1,k-1)
        counts[2*k] = 2*x*y
        counts[2*k+1] = comb(a-1,k)*y + x*comb(b-1,k)
    total = comb(a+b, a)
    check(sum(counts.values()) == total, "runs distribution")
    tails = [sum(v for j,v in counts.items() if j <= observed),
             sum(v for j,v in counts.items() if j >= observed)]
    return min(1., 2*min(tails)/total)


def fisher(k, n, j, m):
    t = k+j
    weights = {i: comb(n,i)*comb(m,t-i) for i in range(max(0,t-m),min(n,t)+1)}
    return sum(w for w in weights.values() if w <= weights[k])/sum(weights.values())


def exact_rate(k, n, pct):
    weights = [comb(n,i)*pct**i*(100-pct)**(n-i) for i in range(n+1)]
    return sum(w for w in weights if w <= weights[k])/100**n


def holm(rows, key, new):
    for r in rows:
        r[new] = None
    valid = sorted((r for r in rows if r[key] is not None), key=lambda r:r[key])
    prev = 0
    for i, r in enumerate(valid):
        prev = max(prev, min(1, r[key]*(len(valid)-i)))
        r[new] = prev


def queue(folder, read, phases, labels, case, out):
    configs, stats = read("queue-config"), read("queue-stats")
    check(len(configs) == len(stats) == 84, folder)
    index = 0
    for phase in PHASES:
        target, rate = "healthy", 0
        if phase == "diagnostic":
            target, rate = case["condition"], case["percent"]
        elif "-" in phase:
            target, rate = phase.split("-")[1], 100
        snapshots = {}
        for stage in STAGES:
            for branch, (role, dev) in DEV.items():
                exp = rate if branch == target and stage in ("installed","end") else 0
                meta = dict(phase=phase, stage=stage, role=role, device=dev, expected=exp)
                cfg, stat = configs[index], stats[index]
                index += 1
                for record in (cfg, stat):
                    check(record == dict(meta, raw=record["raw"]), (folder, meta))
                lines = stat["raw"].splitlines()
                check(cfg["raw"].splitlines() == lines[:1] and len(lines) == 3, meta)
                pattern = (rf"qdisc netem [0-9a-f]+: root refcnt \d+ limit 1000 loss {exp}(?:\.0+)?%"
                           if exp else r"qdisc noqueue 0: root refcnt \d+")
                check(re.fullmatch(pattern, lines[0].strip()), (meta, lines))
                counts = re.fullmatch(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+), overlimits 0 requeues 0\)",
                                      lines[1].strip())
                check(counts and lines[2].strip() == "backlog 0b 0p requeues 0", (meta, lines))
                values = tuple(map(int, counts.groups()))
                if exp:
                    snapshots[stage] = (lines[0], values)
                else:
                    check(not any(values), (folder, meta, values))
        if not rate:
            continue
        header, start = snapshots["installed"]
        header2, end = snapshots["end"]
        check(header == header2 and all(a<=b for a,b in zip(start,end)), (phase, snapshots))
        octets, sent, drops = (b-a for a,b in zip(start,end))
        exposed = [p for p in phases[phase] if target == "shared" or labels[p["sport"]] == target]
        ok = [p for p in exposed if not p["lost"]]
        lost = len(exposed)-len(ok)
        residual = octets-sum(p["size"]+42 for p in ok)
        out.append(dict(attempt=folder.name[-4:], phase=phase, target=target, percent=rate,
                        exposed=len(exposed), udp_lost=lost, tc_forwarded=sent, tc_drops=drops,
                        tc_bytes=octets, extra_forwarded=sent-len(ok), extra_drops=drops-lost,
                        extra_bytes=residual, min_lost_frame=min((p["size"]+42 for p in exposed
                                                                if p["lost"]), default=None)))


def audit():
    inventory()
    cases = [dict(seed=s, condition=c, percent=p) for s in range(51000,51003)
             for c,p in [("healthy",0)]+[(g,v) for g in DEV for v in RATES]]
    check(json.loads((RAW/"protocol.json").read_text()) ==
          dict(per_branch=256, controls=[32,4], phases=PHASES, attempts=cases), "protocol")
    check(sorted(p.name for p in RAW.iterdir() if p.is_dir()) ==
          [f"attempt-{i:04d}" for i in range(39)], "attempts")
    names, tags = set(), set()
    attempts, windows, queues, streams, pairs, flows = [], [], [], [], [], []
    delays, slips, jitter = [], [], []
    maps = {}
    last = 0
    for i, case in enumerate(cases):
        folder = RAW/f"attempt-{i:04d}"
        def read(name):
            return json.loads((folder/(name+".json")).read_text())
        m, report = read("manifest"), read("report")
        check(len(list(folder.iterdir())) == 21, folder)
        check(m["source"] == "stage-a" and all(m[k] == v for k,v in case.items())
              and m["cleaned"] is True and report["cleaned"] is True and report["stable"] is True
              and report["status"] == "complete" and "error" not in report, folder)
        owned = read("owned")
        check(owned == list(m["nodes"].values()) and len(set(owned)) == 6
              and not names.intersection(owned) and set(m["nodes"]) == set("aludrb"), folder)
        names.update(owned)
        routes = read("routes")
        hops = next(r["nexthops"] for r in routes["l"] if r["dst"]=="10.78.6.0/30")
        check(len(hops)==2 and {(h["dev"],h["weight"],h["gateway"]) for h in hops}
              == {("tou",1,"10.78.2.2"),("tod",1,"10.78.3.2")}, folder)
        for role, dev in (("a","tol"),("u","tor"),("d","tor"),("r","tob")):
            check(any(r["dst"] == "10.78.6.0/30" and r["dev"] == dev for r in routes[role]), folder)
        check(list(m["tags"]) == PHASES and set(m["diagnostics"]) == set(PHASES), folder)
        phases = {}
        for phase in PHASES:
            tag = m["tags"][phase]
            check(tag not in tags and re.fullmatch("[0-9a-f]{16}",tag), tag)
            tags.add(tag)
            tx = [json.loads(line) for line in (folder/f"{phase}.sender.jsonl").read_text().splitlines()]
            rx = read(phase+".receiver")
            diagnostic = phase == "diagnostic"
            rng = Random(case["seed"])
            ports = rng.sample(range(20000,35000), 512 if diagnostic else 32)
            check(len(tx) == (512 if diagnostic else 128), (folder,phase))
            before = len(delays)
            timing = []
            for seq,p in enumerate(tx):
                check((p["id"],p["tag"],p["src"],p["dst"],p["dport"],p["size"],p["kind"],
                       p["transport"],p["offset_ms"]) ==
                      (seq,tag,"10.78.1.1","10.78.6.2",39001,rng.randint(80,512),"probe","udp",5*seq)
                      and (diagnostic or p["sport"] == ports[seq%32]), (folder,phase,seq))
                check(p["start_ns"] > last, "nonmonotonic time")
                last = p["start_ns"]
                timing.append(p["sent_ms"]-5*seq)
                slips.append(timing[-1])
                p["lost"] = True
            for r in rx:
                check(0 <= r["id"] < len(tx), (folder, phase, r))
                p = tx[r["id"]]
                check(p["lost"] and all(p[k] == r[k] for k in ("tag","src","size","sport")),
                      (folder,phase,r))
                delay = (r["received_ns"]-p["start_ns"])/1e6
                check(0 <= delay <= 1000, (folder,phase,r))
                delays.append(delay)
                p["lost"] = False
            check(m["diagnostics"][phase] == dict(duplicates=0,unmatched=0,late=0), phase)
            windows.append(dict(attempt=i,phase=phase,sent=len(tx),received=len(rx),lost=len(tx)-len(rx),
                                start_utc=tx[0]["utc"],last_send_utc=tx[-1]["utc"],
                                max_lag_ms=max(timing),lag_over_5ms=sum(t>5 for t in timing),
                                lag_over_100ms=sum(t>100 for t in timing),
                                max_receive_delay_ms=max(delays[before:])))
            phases[phase] = tx
            if not diagnostic:
                check(match(summary([int(p["lost"]) for p in tx]),report["controls"][phase]),phase)
        check(all(not p["lost"] for k in ("baseline","recovery") for p in phases[k]),folder)
        labels = {}
        for prefix in ("pre","post"):
            for a,b in zip(phases[prefix+"-upper"],phases[prefix+"-lower"]):
                branch = "upper" if a["lost"] else "lower"
                check(a["lost"] != b["lost"] and labels.setdefault(a["sport"],branch) == branch,folder)
            check(report[prefix] == {str(p):b for p,b in labels.items()},folder)
        maps.setdefault(case["seed"],set()).add(tuple(sorted(labels.items())))
        pools = [sorted(p for p,b in labels.items() if b==key) for key in BRANCHES]
        tx = phases["diagnostic"]
        check(all(pools) and [p["sport"] for p in tx] ==
              [pool[j%len(pool)] for j in range(256) for pool in pools],folder)
        queue(folder,read,phases,labels,case,queues)
        bits = [[int(p["lost"]) for p in tx[j::2]] for j in range(2)]
        up, down = bits
        data = read("endpoints")
        flags = []
        c,pct = case["condition"],case["percent"]
        affected = []
        for b,x in zip(BRANCHES,bits):
            stats = summary(x)
            check(match(stats,data["branches"][b]),(folder,b))
            active = c in (b,"shared")
            if active:
                affected.extend(x)
            lo,hi = stats["wilson95"]
            if not lo <= (pct/100 if active else 0) <= hi:
                flags.append(f"{b} outside nominal interval")
            if not active:
                check(not sum(x), (folder, b))
            else:
                streams.append(dict(attempt=i,condition=c,percent=pct,stream=b,**stats,
                                    runs_p=exact_runs(x)))
        for port,b in labels.items():
            x = [int(p["lost"]) for p in tx if p["sport"] == port]
            check(match(summary(x), data["flows"][str(port)]),(folder,port))
            flows.append(dict(attempt=i,condition=c,percent=pct,port=port,branch=b,
                              exposed=c in (b,"shared"),sent=len(x),lost=sum(x),
                              p=exact_rate(sum(x),len(x),pct) if c in (b,"shared") else None))
        targeted = [p for p in tx if c in (labels[p["sport"]],"shared")]
        stalled = [p for p in targeted if p["sent_ms"]-p["offset_ms"] > 100]
        if stalled:
            k, n = sum(p["lost"] for p in stalled), len(stalled)
            j, m2 = sum(affected)-k, len(affected)-n
            jitter.append(dict(attempt=i,condition=c,percent=pct,lagged_loss=k,lagged_sent=n,
                               other_loss=j,other_sent=m2,fisher_p=fisher(k,n,j,m2)))
        both = sum(a*b for a,b in zip(up,down))
        check(match(corr(up,down),data["adjacent_pair_correlation"]) and both == data["both_lost"],folder)
        if c == "shared":
            x = [int(p["lost"]) for p in tx]
            streams.append(dict(attempt=i,condition=c,percent=pct,stream="wire",**summary(x),
                                runs_p=exact_runs(x)))
            pairs.append(dict(attempt=i, percent=pct, both_lost=both, rho=corr(up,down),
                              p=fisher(both,sum(up),sum(down)-both,256-sum(up))))
        if pct:
            q = next(q for q in queues if q["attempt"]==folder.name[-4:] and q["phase"]=="diagnostic")
            delta = q["extra_forwarded"]+q["extra_drops"]
            check(dict(exposed=len(affected),endpoint_lost=sum(affected),forwarded=q["tc_forwarded"],
                       dropped=q["tc_drops"],excess_packets=delta, excess_drops=q["extra_drops"])
                  == report["accounting"], folder)
            if delta or q["extra_drops"]:
                flags.append("Queue and endpoint counts differ")
        check(flags==report["review"],(folder,flags))
        attempts.append(dict(attempt=i,**case,complete=True,cleaned=True,stable=True,
                             kernel=m["kernel"],seconds=m["elapsed_seconds"],upper_ports=len(pools[0]),
                             lower_ports=len(pools[1]),upper_lost=sum(up),lower_lost=sum(down),
                             diag_lost=sum(up+down),review=" | ".join(flags)))
    cells = []
    for c in DEV:
        for pct in RATES:
            counts = [r["diag_lost"] for r in attempts if r["condition"]==c and r["percent"]==pct]
            n = 512 if c=="shared" else 256
            k = sum(counts)
            lo,hi = wilson(k,n*3)
            half = 4.30265273*stdev(counts)/n/sqrt(3)
            cells.append(dict(condition=c,percent=pct,seed_51000=counts[0],seed_51001=counts[1],
                              seed_51002=counts[2],lost=k,n=3*n,rate=k/(3*n),low=lo,high=hi,
                              build_t_low=mean(counts)/n-half,build_t_high=mean(counts)/n+half,
                              p=exact_rate(k,n*3,pct)))
    holm(flows,"p","holm_p")
    holm(cells,"p","holm_p")
    holm(streams,"runs_p","holm_p")
    holm(pairs,"p","holm_p")
    for name, rows in dict(attempts=attempts,windows=windows,queues=queues,streams=streams,
                           pairs=pairs,flows=flows,cells=cells,jitter=jitter).items():
        table(name,rows)
    def quantiles(values):
        values = sorted(values)
        return dict(min=values[0],median=values[len(values)//2],p99=values[int(.99*len(values))],
                    max=values[-1])
    residuals = [r for r in queues if r["phase"]=="diagnostic"]
    pilot = ROOT/"runs/controlled-nWR69gsh/study"
    old = []
    for folder in sorted(pilot.glob("trial-*")):
        if json.loads((folder/"truth.json").read_text())["link"] == "dr":
            for policy in ("uniform","random"):
                old.append(json.loads((folder/"frozen.json").read_text())[policy]["64"]["features"]["lower"])
    previous = sum(r["lost"] for r in old), sum(r["sent"] for r in old)
    lower = next(r for r in cells if r["condition"]=="lower" and r["percent"]==25)
    joint = [r for r in cells if r["percent"]==25 and r["condition"]!="shared"]
    combined = sum(r["lost"] for r in joint),sum(r["n"] for r in joint)
    info = dict(previous=previous,previous_wilson=wilson(*previous),
                lower_pilot_fisher=fisher(*previous,lower["lost"],lower["n"]),
                single_branch_25_exploratory=dict(counts=combined,interval=wilson(*combined),
                                                  exact_p=exact_rate(*combined,25)),
                distinct_maps_per_seed={k:len(v) for k,v in maps.items()},
                sender_slip_ms=quantiles(slips),receive_delay_ms=quantiles(delays),
                active_queue_windows=len(queues),
                baseline_recovery_sent=sum(r["sent"] for r in windows if r["phase"] in ("baseline","recovery")),
                diagnostic_queue_totals={k:sum(q[k] for q in residuals)
                                         for k in ("exposed","udp_lost","tc_forwarded","tc_drops",
                                                   "extra_forwarded","extra_drops","extra_bytes")},
                forwarded_residual_below_minimum_lost_frame=all(
                    0 <= r["extra_bytes"] < r["min_lost_frame"] and
                    min(r["extra_drops"],r["extra_forwarded"])>=0 for r in residuals),
                sent=len(slips),received=len(delays),namespaces=len(names),windows=len(tags))
    (OUT/"audit.json").write_text(json.dumps(info,indent=2)+"\n")
    for a in (delays,slips):
        a.sort()
        print("n/min/median/p99/max (ms)",len(a),a[0],a[len(a)//2],a[int(.99*len(a))],a[-1])
    print(len(tags),len(names),sum(r["seconds"] for r in attempts), windows[0], windows[-1])
    print("Pilot vs Stage A, descriptive Fisher", info["lower_pilot_fisher"])
    inventory()


if __name__ == "__main__":
    audit()
