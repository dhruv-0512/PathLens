"""One-way endpoint measurements. Run only inside the M2 endpoint namespaces."""

import json
import os
import re
import socket
import sys
import time
from datetime import datetime, timezone
from random import Random

SOURCE = "10.78.1.1"
TARGET = "10.78.6.2"
PORT = 39001


def plans(seed: int | str, count: int, repeats: int) -> list[dict]:
    rng = Random(seed)
    ports = rng.sample(range(20000, 35000), count)
    return [
        dict(
            id=i,
            src=SOURCE,
            dst=TARGET,
            sport=ports[i % count],
            dport=PORT,
            transport="udp",
            size=rng.randint(80, 512),
            kind="probe",
            offset_ms=5 * i,
        )
        for i in range(count * repeats)
    ]


def require_endpoint(namespace, role):
    if not re.fullmatch(r"pathlens-[0-9a-f]{10}-" + role, namespace):
        raise RuntimeError("Invalid lab endpoint")
    if not os.path.samefile("/proc/self/ns/net", "/run/netns/" + namespace):
        raise RuntimeError("Process is outside its lab namespace")


def send(seed: int | str, count: int, repeats: int, tag: str, namespace: str, ports=None) -> None:
    require_endpoint(namespace, "a")
    if ports is not None and (len(ports) != count*repeats or
                              any(not 20000 <= port < 35000 for port in ports)):
        raise ValueError("Invalid calibrated port plan")
    origin = time.monotonic_ns()
    start = origin / 1e9
    for p in plans(seed, count, repeats):
        if ports is not None:
            p["sport"] = ports[p["id"]]
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((SOURCE, p["sport"]))
            time.sleep(max(0, start + p["offset_ms"] / 1000 - time.monotonic()))
            p["start_ns"] = time.monotonic_ns()
            sock.sendto(
                (bytes.fromhex(tag) + p["id"].to_bytes(4, "big")).ljust(p["size"], b"x"), (TARGET, PORT)
            )
            if isinstance(seed, str):
                p["sent_ns"] = time.monotonic_ns()
                p["origin_ns"] = origin
                p["sent_ms"] = (p["sent_ns"] - origin) / 1_000_000
            else:
                p["sent_ms"] = (time.monotonic() - start) * 1000
            p["tag"] = tag
            p["utc"] = datetime.now(timezone.utc).isoformat()
            print(json.dumps(p))


def receive(seed: int | str, count: int, repeats: int, tag: str, namespace: str, ports=None) -> None:
    require_endpoint(namespace, "b")
    expected = plans(seed, count, repeats)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((TARGET, PORT))
        opened = time.monotonic_ns()
        deadline = opened + (1_250_000_000 if ports else 3_000_000_000) + len(expected)*5_000_000
        print("ready", flush=True)
        events = []
        while (left := deadline - time.monotonic_ns()) > 0:
            sock.settimeout(left / 1e9)
            try:
                data, addr = sock.recvfrom(65535)
            except TimeoutError:
                break
            received = time.monotonic_ns()
            events.append(dict(tag=data[:8].hex(), id=int.from_bytes(data[8:12], "big"),
                               src=addr[0], sport=addr[1], size=len(data),
                               received_utc=datetime.now(timezone.utc).isoformat(),
                               received_ns=received))
        if isinstance(seed, str):
            events = dict(tag=tag, events=events, opened_ns=opened, deadline_ns=deadline,
                          closed_ns=time.monotonic_ns())
        print(json.dumps(events))


def join(sent, events):
    """Replay the endpoint join without any scenario or branch labels."""
    records = {(p["tag"], p["id"]): dict(p, lost=True, received_utc=None) for p in sent}
    if not sent or len(records) != len(sent):
        raise ValueError("Empty or duplicate sender IDs")
    counts = dict(duplicates=0, unmatched=0, late=0)
    for event in events:
        row = records.get((event["tag"], event["id"]))
        if not row or any(row[k] != event[k] for k in ("src", "sport", "size")):
            counts["unmatched"] += 1
        elif not row["lost"]:
            counts["duplicates"] += 1
        else:
            delay = event["received_ns"] - row["start_ns"]
            if delay > 1_000_000_000:
                counts["late"] += 1
            row.update(received_utc=event["received_utc"], lost=False, delay_ns=delay)
    return list(records.values()), counts


if __name__ == "__main__":
    mode, seed, count, repeats, tag, *options, namespace = sys.argv[1:]
    ports = json.loads(options[0]) if options else None
    # Preserve Stage B's string RNG stream, including all-digit digests.
    seed = seed[2:] if re.fullmatch(r"b:[0-9a-f]{64}", seed) else int(seed)
    {"send": send, "receive": receive}[mode](seed, int(count), int(repeats), tag, namespace, ports)
