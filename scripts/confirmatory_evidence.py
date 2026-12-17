"""Strict Stage B evidence readers. Queue and cleanup data are audit-only."""
import json
import math
import re
import stat
from datetime import datetime, timedelta

from pathlens.lab import qualification as lab
from pathlens.lab.diamond import nodes
from pathlens.lab.timing import BUILD_SECONDS
from pathlens.lab.udp import join, plans
from pathlens.measured import calibrate


def require(ok, message="Malformed evidence"):
    if not ok:
        raise ValueError(message)


def decode(text):
    def unique(items):
        obj = dict(items)
        require(len(items) == len(obj), "Duplicate JSON key")
        return obj

    def finite(value):
        number = float(value)
        require(math.isfinite(number), "Nonfinite number")
        return number

    return json.loads(text, object_pairs_hook=unique, parse_float=finite, parse_constant=finite)


def read_bytes(path):
    # Reject linked or special entries before opening offline evidence.
    require(stat.S_ISREG(path.lstat().st_mode), "Expected regular evidence file")
    return path.read_bytes()


def read(path):
    return decode(read_bytes(path).decode("utf8"))


def match(actual, expected, message="Evidence mismatch"):
    # JSON equality must distinguish false, 0 and 0.0.
    def canonical(value):
        return json.dumps(value, sort_keys=True, allow_nan=False)
    require(canonical(actual) == canonical(expected), message)


def utc(value):
    require(isinstance(value, str) and "T" in value
            and datetime.fromisoformat(value).utcoffset() == timedelta(0))


def checked_rows(folder, phase, tag, expected, rows, diagnostics, *, clocks=None, pacing=None):
    require(re.fullmatch("[0-9a-f]{16}", tag))
    raw = read_bytes(folder/f"{phase}.sender.jsonl").decode("utf8")
    sent = [decode(line) for line in raw.splitlines()]
    receiver = read(folder/f"{phase}.receiver.json")
    require(type(receiver) is dict and receiver.get("tag") == tag
            and set(receiver) == {"tag", "events", "opened_ns", "deadline_ns", "closed_ns"})
    deadline, closed = receiver["deadline_ns"], receiver["closed_ns"]
    events = receiver["events"]
    require(type(deadline) is type(closed) is int and 0 < deadline <= closed
            and type(events) is list and sent)
    origin = sent[0]["origin_ns"]
    require(type(origin) is int and origin > 0)
    opened = receiver["opened_ns"]
    duration = 1_290_000_000 if len(expected) == 8 else 3_640_000_000
    require(type(opened) is int and 0 < opened <= origin and deadline == opened + duration
            and closed - deadline <= 1_000_000_000, "Invalid receiver window")
    if clocks is not None:
        require(not clocks or clocks[-1] < opened, "Overlapping captures")
        clocks.extend((opened, closed))
    previous = 0
    lags = []
    for packet, row in zip(expected, sent, strict=True):
        start, end = row["start_ns"], row["sent_ns"]
        require(type(start) is type(end) is int and previous < start <= end < deadline
                and origin + packet["offset_ms"] * 1_000_000 <= start,
                "Invalid pacing or send time")
        lags.append(start - origin - packet["offset_ms"] * 1_000_000)
        utc(row["utc"])
        match(row, dict(packet, tag=tag, origin_ns=origin, start_ns=start, sent_ns=end,
                        sent_ms=(end-origin)/1_000_000, utc=row["utc"]), "Invalid sender")
        previous = end
    previous = 0
    for event in events:
        index, received = event["id"], event["received_ns"]
        require(type(index) is int and 0 <= index < len(sent)
                and type(received) is int and previous <= received < deadline
                and sent[index]["start_ns"] <= received)
        utc(event["received_utc"])
        identity = {k: sent[index][k] for k in ("id", "tag", "src", "sport", "size")}
        match(event, dict(identity, received_ns=received, received_utc=event["received_utc"]))
        previous = received
    replay, counts = join(sent, events)
    require(not any(counts.values()), "Endpoint accounting failed")
    match(diagnostics, counts)
    if rows is not None:
        match(rows, replay)
    if pacing is not None:
        pacing.update(lag_ns=lags, missed_slots=sum(x >= 5_000_000 for x in lags),
                      min_spacing_ns=min(b["start_ns"]-a["start_ns"]
                                         for a, b in zip(sent, sent[1:])))
    return [dict(sport=r["sport"], lost=r["lost"]) for r in replay]


def audit_timing(records, phases, elapsed):
    labels = []
    for phase in phases:
        policy, _, batch = phase.rpartition("-")
        diagnostic = batch.isdigit()
        if diagnostic:
            labels.append("plan-"+phase)
        labels.extend(("install-"+phase, phase, "clear-"+phase))
        if diagnostic:
            labels.append("observe-"+phase)
        if batch == "7":
            for end in range(8, 65, 8):
                labels.append(f"replan-{policy}-{end}")
                steps = ("update", "rank") if end in (8, 16, 32, 64) else ("update",)
                for step in steps:
                    for group in ("v1", "v2", "rates"):
                        labels.append(f"{step}-{group}-{policy}-{end}")
    labels.append("cleanup")
    require(type(records) is list)
    previous = 0
    bounds = {}
    for label, record in zip(labels, records, strict=True):
        start, end, cpu = (record[k] for k in ("start_ns", "end_ns", "cpu_ns"))
        require(all(type(t) is int for t in (start, end, cpu))
                and 0 < start < end and previous <= start and cpu >= 0)
        match(record, dict(label=label, start_ns=start, end_ns=end, cpu_ns=cpu))
        bounds[label] = start, end
        previous = end
    require(previous - records[0]["start_ns"] <= elapsed * 1e9)
    return bounds


def audit_measured(folder, build, trace, *, collected=None):
    """Cross-check after endpoint replay. No audit fields enter the estimator."""
    manifest = read(folder/"manifest.json")
    if collected is None:
        require(all(f.is_file() and not f.is_symlink() for f in folder.iterdir()))
        match(read(folder/"report.json"), dict(status="complete", cleaned=True))
    before = read(folder/"before.json")
    require(type(before) is list and all(type(x) is str and re.fullmatch(
            r"[A-Za-z0-9_][A-Za-z0-9_.-]*", x) for x in before)
            and sorted(set(before)) == before)
    match(read(folder/"after.json"), before)
    names = manifest["nodes"]
    token = re.fullmatch(r"(pathlens|tnx)-([0-9a-f]{10})-a", names["a"])
    require(token and set(before).isdisjoint(names.values()))
    # Historical names are accepted only in offline evidence, never by live agents.
    expected = {role: f"{token[1]}-{token[2]}-{role}" for role in nodes(token[2])}
    match(names, expected)
    order = list(expected.values())
    match(read(folder/"owned.json"), order)
    ownership = read(folder/"ownership.json")
    initial, owned = ownership["before"], ownership["owned"]
    match(read(folder/"creation.json"), dict(pending=None, owned=owned))
    require(type(initial) is type(owned) is dict and sorted(initial) == before
            and set(owned) == set(order))
    identities = [*initial.values(), *owned.values()]
    require(all(type(pair) is list and len(pair) == 2 and
                all(type(x) is int and x > 0 for x in pair) for pair in identities)
            and len(set(map(tuple, identities))) == len(identities))
    match(ownership, dict(before=initial, during={**initial, **owned}, owned=owned, pending=None, after=initial,
                          removed=[[name, owned[name]] for name in reversed(order)]))
    routes = read(folder/"routes.json")
    require(type(routes) is dict and routes.keys() == names.keys()
            and all(type(group) is list and group and all(type(r) is dict and r for r in group)
                    for group in routes.values()))
    elapsed = manifest["elapsed_seconds"]
    require(type(elapsed) in (float, int) and 0 < elapsed <= BUILD_SECONDS)
    assignment = manifest["assignment"]
    target = assignment["condition"]
    require(target in ("healthy", *lab.EGRESS))
    rate = 0 if target == "healthy" else 25
    match(assignment, dict(condition=target, percent=rate))
    labels = calibrate(*trace["pre"])
    phases = {}
    for prefix, clean, key in (("pre-", "baseline", "pre"), ("post-", "recovery", "post")):
        if key == "post":
            for policy in build["order"]:
                for i, batch in enumerate(trace[policy]):
                    rows = [dict(sport=p, lost=x) for p, x in zip(batch["ports"], batch["lost"], strict=True)]
                    phases[f"{policy}-{i}"] = (rows, target, rate)
        phases[clean] = (trace[key][0], "healthy", 0)
        for i, branch in enumerate(lab.BRANCHES, 1):
            phases[prefix+branch] = (trace[key][i], branch, 100)
    tags, diagnostics, deltas = (manifest[k] for k in ("tags", "diagnostics", "deltas"))
    match(manifest, dict(source="stage-b", build_id=build["id"], assignment=assignment,
                         cleaned=True, nodes=names, elapsed_seconds=elapsed,
                         tags=tags, diagnostics=diagnostics, deltas=deltas))
    require(all(type(m) is dict and m.keys() == phases.keys() for m in (tags, diagnostics, deltas))
            and len(set(tags.values())) == len(phases))
    if collected is None:
        config, stats = (read(folder/f"queue-{kind}.json") for kind in ("config", "stats"))
        timings = read(folder/"timing.json")
    else:
        config, stats, timings = collected
    bounds = audit_timing(timings, phases, elapsed)
    review, continuity = {}, {}
    require(type(config) is type(stats) is list and len(config) == len(stats) == 12*len(phases))
    snapshots = iter(zip(config, stats, strict=True))
    clocks = []
    for phase, (rows, branch, percent) in phases.items():
        packets = plans(build["endpoint"], 8, 1) if len(rows) == 8 else plans(build["endpoint"], 32, 4)
        for packet, row in zip(packets, rows, strict=True):
            packet["sport"] = row["sport"]
        pacing = {}
        match(checked_rows(folder, phase, tags[phase], packets, None, diagnostics[phase],
                           clocks=clocks, pacing=pacing), rows)
        start, end = bounds[phase]
        require(start <= clocks[-2] < clocks[-1] <= end, "Capture outside timed phase")
        review[phase] = audit_queue(snapshots, phase, branch, percent, deltas[phase],
                                    labels, packets, rows, continuity)
        review[phase].update(pacing)
    require(clocks[-1] - clocks[0] <= elapsed * 1e9, "Inconsistent build duration")

    if collected is None:
        match(read(folder/"review.json"), review, "Queue review mismatch")
        expected = {name+".json" for name in (
            "started", "evidence", "manifest", "report", "before", "after", "owned",
            "ownership", "creation", "routes", "trace", "result", "timing", "review",
            "queue-config", "queue-stats")}
        expected.update(f"{p}.{suffix}" for p in phases for suffix in ("sender.jsonl", "receiver.json"))
        require({p.name for p in folder.iterdir()} == expected, "Unexpected attempt inventory")
    return review


def audit_queue(snapshots, phase, branch, percent, delta, labels, packets, rows, continuity):
    active = []
    installed_counts = {}
    changes = {}
    for stage in ("before", "installed", "end", "cleared"):
        for name, (role, device) in lab.EGRESS.items():
            rate = percent if name == branch and stage in ("installed", "end") else 0
            meta = dict(phase=phase, stage=stage, role=role, device=device, expected=rate)
            config, stats = next(snapshots)
            for entry in (config, stats):
                require(type(entry["raw"]) is str)
                match(entry, dict(meta, raw=entry["raw"]))
            require(config["raw"].splitlines() == stats["raw"].splitlines()[:1])
            counts = lab.queue_counts(stats["raw"], rate)
            if name in continuity:
                last_rate, header, old = continuity[name]
                if rate == last_rate:
                    require(header == config["raw"] and all(
                        a <= b for a, b in zip(old, counts)), "Queue continuity failure")
            continuity[name] = rate, config["raw"], counts
            if stage == "installed":
                installed_counts[name] = counts
            if stage == "end":
                changes[name] = [b-a for a, b in zip(installed_counts[name], counts)]
            if rate:
                active.append(counts)
    if not percent:
        match(delta, {})
        return dict(endpoint_losses=sum(r["lost"] for r in rows), counters=changes)
    size, sent, dropped = (b-a for a, b in zip(*active))
    match(delta, dict(forwarded=sent, dropped=dropped))
    exposed = [(p, r) for p, r in zip(packets, rows, strict=True)
               if branch in ("shared", labels[p["sport"]])]
    forwarded = [p for p, r in exposed if not r["lost"]]
    missing = [p["size"] + 42 for p, r in exposed if r["lost"]]
    residual = size - sum(p["size"] + 42 for p in forwarded)
    # A zero packet delta cannot carry bytes. Other discrepancies need review.
    require(sent or not size, "Bytes without forwarded packets")
    return dict(endpoint_losses=sum(r["lost"] for r in rows), counters=changes, exposed=len(exposed),
                missing=len(missing), forwarded_bytes=size, residual_bytes=residual,
                residual_packets=sent-len(forwarded), residual_drops=dropped-len(missing),
                smallest_missing_bytes=min(missing, default=None),
                could_include_missing=bool(missing and residual >= min(missing)))
