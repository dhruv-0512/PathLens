"""Linux-only, isolated M1 topology. Commands are argv arrays throughout."""

from contextlib import contextmanager
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

from .timing import remaining

STATE = Path("/run/pathlens-m1")
TOOLS = "ip tc ping sysctl".split()


def doctor():
    paths = {name: shutil.which(name) for name in TOOLS + ["tcpdump", "nft", "git"]}
    linux = platform.system() == "Linux"
    return dict(
        os=platform.system(),
        kernel=platform.release(),
        python=sys.version.split()[0],
        root=linux and os.geteuid() == 0,
        tools=paths,
        prerequisites=linux and all(paths[k] for k in TOOLS),
    )


def run(args, allowed=(0,)):
    p = subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=remaining(150),
        env={**os.environ, "LC_ALL": "C"},
    )
    if p.returncode not in allowed:
        raise RuntimeError(f"{args} failed ({p.returncode}) {p.stderr.strip()}")
    return p.stdout


def names(token):
    return [f"pathlens-{token}-{role}" for role in ("host-a", "router-1", "host-b")]


def setup(token):
    a, r, b = nodes = names(token)
    for node in nodes:
        yield ["ip", "netns", "add", node]
        yield ["ip", "-n", node, "link", "set", "lo", "up"]
    for i, host in enumerate((a, b), 1):
        port = f"lan{i}"
        yield [
            "ip",
            "-n",
            r,
            "link",
            "add",
            port,
            "type",
            "veth",
            "peer",
            "name",
            "eth0",
            "netns",
            host,
        ]
        for node, dev, suffix in [(r, port, 1), (host, "eth0", 2)]:
            yield [
                "ip",
                "-n",
                node,
                "addr",
                "add",
                f"10.77.{i}.{suffix}/24",
                "dev",
                dev,
            ]
            yield ["ip", "-n", node, "link", "set", dev, "up"]
        yield [
            "ip",
            "-n",
            host,
            "route",
            "add",
            f"10.77.{3-i}.0/24",
            "via",
            f"10.77.{i}.1",
        ]
    yield ["ip", "netns", "exec", r, "sysctl", "-w", "net.ipv4.ip_forward=1"]


def loss(token, clear=False):
    prefix = ["ip", "netns", "exec", names(token)[1], "tc", "qdisc"]
    if clear:
        return prefix + ["del", "dev", "lan2", "root", "handle", "10:"]
    return prefix + [
        "replace",
        "dev",
        "lan2",
        "root",
        "handle",
        "10:",
        "netem",
        "loss",
        "20%",
    ]


def probe(token, count):
    return [
        "ip",
        "netns",
        "exec",
        names(token)[0],
        "ping",
        "-n",
        "-c",
        str(count),
        "-i",
        "0.05",
        "-W",
        "1",
        "10.77.2.2",
    ]


def parse(text):
    match = re.search(r"(\d+) packets transmitted, (\d+) (?:packets )?received", text)
    if not match:
        raise ValueError("Missing ping summary")
    sent, received = map(int, match.groups())
    if not 0 <= received <= sent or sent == 0:
        raise ValueError("Invalid packet counts")
    return dict(
        sent=sent,
        received=received,
        lost=sent - received,
        loss_rate=(sent - received) / sent,
    )


def active():
    result = set()
    for line in run(["ip", "netns", "list"]).splitlines():
        item = re.fullmatch(r"([A-Za-z0-9_][A-Za-z0-9_.-]*)(?: \(id: -?[0-9]+\))?", line)
        if not item or item[1] in result:
            raise RuntimeError("Ambiguous namespace inventory")
        result.add(item[1])
    return result


def cleanup(owned):
    errors = []
    for node in reversed(owned):
        try:
            if node in active():
                run(["ip", "netns", "del", node])
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            errors.append(str(exc))
    if errors:
        raise RuntimeError("Cleanup incomplete: " + " | ".join(errors))


def up():
    token = secrets.token_hex(5)
    if set(names(token)) & active():
        raise RuntimeError("Namespace collision")
    STATE.mkdir(mode=0o700)
    owned = []
    try:
        (STATE / "token").write_text(token)
        for args in setup(token):
            run(args)
            if args[:3] == ["ip", "netns", "add"]:
                owned.append(args[3])
    except BaseException:
        cleanup(owned)
        (STATE / "token").unlink(missing_ok=True)
        STATE.rmdir()
        raise
    return dict(nodes=owned)


def execute(action, count):
    if action == "doctor":
        return doctor()
    if action == "plan":
        t = "example"
        return dict(
            up=list(setup(t)),
            ping=probe(t, count),
            inject=loss(t),
            clear=loss(t, True),
            down=[["ip", "netns", "del", n] for n in reversed(names(t))],
        )
    with locked():
        return dispatch(action, count)


@contextmanager
def locked():
    if platform.system() != "Linux" or os.geteuid() != 0:
        raise RuntimeError("Use root inside the Linux lab VM")
    import fcntl

    with open("/run/pathlens-m1.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def dispatch(action, count):
    """Perform a single action while holding the lab lock."""
    if action == "up":
        if STATE.exists():
            raise RuntimeError("Existing lab. Check status and run down first")
        return up()
    if not STATE.exists() and action in ("status", "down"):
        return dict(state="down")
    token = (STATE / "token").read_text()
    if not re.fullmatch("[a-f0-9]{10}", token):
        raise RuntimeError("Invalid lab state")
    nodes = names(token)
    if action == "down":
        cleanup(nodes)
        (STATE / "token").unlink()
        STATE.rmdir()
        return dict(state="down")
    present = active().intersection(nodes)
    if action == "status":
        return dict(
            state="up" if len(present) == 3 else "partial",
            nodes=nodes,
            forwarding=(
                run(["ip", "netns", "exec", nodes[1], "sysctl", "-n",
                     "net.ipv4.ip_forward"]).strip() if nodes[1] in present else None
            ),
            routes={
                n: json.loads(run(["ip", "-j", "-n", n, "route", "show"]))
                for n in sorted(present)
            },
            qdisc=(
                run(
                    [
                        "ip",
                        "netns",
                        "exec",
                        nodes[1],
                        "tc",
                        "qdisc",
                        "show",
                        "dev",
                        "lan2",
                    ]
                )
                if nodes[1] in present
                else None
            ),
        )
    if len(present) != 3:
        raise RuntimeError("Incomplete topology. Run down and up")
    if action in ("ping", "raw-ping"):
        raw = run(probe(token, count), (0, 1))
        return raw if action == "raw-ping" else parse(raw)
    if action in ("inject-loss", "clear-loss"):
        run(loss(token, action == "clear-loss"))
        return dict(configured_loss=0.2 if action == "inject-loss" else 0)
    raise ValueError(action)
