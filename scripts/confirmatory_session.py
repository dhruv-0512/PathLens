"""Stage B collection boundary and read-only reconciliation."""
import platform
from hashlib import sha256
from pathlib import Path

from pathlens.lab.timing import budget, remaining, SESSION_SECONDS, BUILD_SECONDS

from .confirmatory_statistics import validate_choices
from . import confirmatory_dry_run as dry
from .confirmatory_evidence import decode, match, read, read_bytes, require

ROOT = Path(__file__).resolve().parents[1]
# Deployment must independently provision and protect both paths. Study on hold.
STATISTICS = None
FREEZE = None
REGISTRY = None
PUBLIC = {9284711, 2735482, 6351827, 912311, 912312, 912313, 88,
          71401, 71402, 71403, 1, 2, 3}


def version_hashes():
    def tree(paths):
        return dry.digest({str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest()
                           for p in paths})

    scripts = ROOT/"scripts"
    return dict(source_sha256=tree([ROOT/"pyproject.toml", *(ROOT/"src/pathlens").rglob("*.py"),
                                    *scripts.glob("confirmatory_*.py"), scripts/"stage_b_prepare.py"]),
                analysis_sha256=tree([ROOT/"docs/CONFIRMATORY_PROTOCOL.md",
                                      scripts/"confirmatory_design.py",
                                      scripts/"confirmatory_report.py",
                                      scripts/"confirmatory_statistics.py",
                                      scripts/"confirmatory_dry_run.py",
                                      ROOT/"docs/STAGE_B_DECISIONS.md"]))


def preflight(root):
    require(not (root/"fixture-seeds.json").exists(), "Fixture directory")
    seeds = read(root/"study-seeds.json")
    raw = read_bytes(root/"plan.json")
    builds = dry.checked_plan(raw, seeds, measured=True)
    require(PUBLIC.isdisjoint(seeds.values()), "Public fixture stream")
    raw_ledger = read_bytes(root/"ledger.json")
    ledger = decode(raw_ledger)
    dry.validate(builds, ledger, seeds)
    require(FREEZE is not None and REGISTRY is not None, "Study on hold")
    require(not FREEZE.resolve().is_relative_to(root.resolve()),
            "Freeze must be independent")
    validate_choices(STATISTICS)
    frozen = dict(schema="stage-b-v2", statistics=STATISTICS, plan_sha256=sha256(raw).hexdigest(),
                  ledger_sha256=sha256(raw_ledger).hexdigest(),
                  commitments=dry.commitments(seeds), **version_hashes())
    match(read(FREEZE), frozen, "Independent freeze mismatch")
    return builds, ledger, frozen


def summary(builds, session, frozen):
    block = [b for b in builds if b["session"] == session]
    require(len(block) == 40 and len({b["id"] for b in block}) == 40)
    return dict(session=session, builds=block, freeze=frozen, live=True)


def classify(folder, build, assignment):
    if folder.is_symlink():
        return "invalid"
    if not folder.exists():
        return "unstarted"
    try:
        if not (folder/"result.json").exists():
            return "interrupted"
        match(read(folder/"started.json"), build)
        try:
            manifest = read(folder/"manifest.json")
        except (OSError, ValueError, TypeError, LookupError, RecursionError):
            return "cleanup-unresolved"
        if type(manifest) is not dict:
            return "cleanup-unresolved"
        match(manifest["assignment"], assignment)
        match(manifest["build_id"], build["id"])
        try:
            report = read(folder/"report.json")
        except (OSError, ValueError, TypeError, LookupError, RecursionError):
            return "cleanup-unresolved"
        if (type(manifest) is not dict or type(report) is not dict
                or manifest.get("cleaned") is not True or report.get("cleaned") is not True):
            return "cleanup-unresolved"
        try:
            before, after = read(folder/"before.json"), read(folder/"after.json")
        except (OSError, ValueError, TypeError, LookupError, RecursionError):
            return "cleanup-unresolved"
        if (type(before) is not list or not all(type(n) is str and n for n in before)
                or sorted(set(before)) != before or before != after):
            return "cleanup-unresolved"
        if not _cleanup_evidence_verified(folder, manifest, before):
            return "cleanup-unresolved"
        record = dry.verified_record(folder, build)
        if "technical_failure" in record:
            reason = record["technical_failure"]
            match(read(folder/"result.json"), dict(technical_failure=reason))
            match(report, dict(status="failed", cleaned=True, error=reason))
            return "failed"
        return "complete"
    except (OSError, ValueError, TypeError, LookupError, RecursionError):
        return "invalid"


def _cleanup_evidence_verified(folder, manifest, before):
    """Require a complete, internally consistent namespace cleanup record.

    Failed attempts can have partial measurements, but they are never safe to
    classify as cleaned unless the ownership journal proves creation and
    reverse-order removal of every namespace, with no pending creation.
    """
    try:
        creation = read(folder/"creation.json")
        ownership = read(folder/"ownership.json")
        owned_names = read(folder/"owned.json")
        nodes = manifest["nodes"]
        require(type(nodes) is dict and set(nodes) == set("aludrb")
                and all(type(n) is str and n for n in nodes.values())
                and len(set(nodes.values())) == 6, "Invalid namespace plan")
        # controlled.setup creates namespaces in this fixed role order.
        ordered = [nodes[role] for role in "aludrb"]
        require(type(owned_names) is list and all(n in ordered for n in owned_names)
                and len(set(owned_names)) == len(owned_names), "Invalid owned namespace list")
        require(type(creation) is dict and set(creation) == {"pending", "owned"}
                and creation["pending"] is None, "Namespace creation remains pending")
        require(type(ownership) is dict and set(ownership) ==
                {"before", "during", "owned", "removed", "pending", "after"}
                and ownership["pending"] is None, "Namespace ownership is unresolved")
        owned = ownership["owned"]
        require(type(owned) is dict and set(owned) == set(owned_names)
                and owned_names == [name for name in ordered if name in set(owned_names)],
                "Contradictory ownership records")
        match(creation["owned"], owned, "Contradictory ownership records")
        initial, during, after = ownership["before"], ownership["during"], ownership["after"]
        require(type(initial) is type(during) is type(after) is dict
                and sorted(initial) == before, "Namespace inventory mismatch")
        match(after, initial, "Namespace inventory mismatch")
        match(during, {**initial, **owned}, "Namespace inventory mismatch")

        def valid_id(value):
            return (type(value) is list and len(value) == 2
                    and all(type(part) is int and part > 0 for part in value))

        require(all(type(name) is str and valid_id(identity)
                    for name, identity in initial.items())
                and all(name in ordered and valid_id(identity)
                        and name not in initial for name, identity in owned.items())
                and not set(map(tuple, initial.values())).intersection(map(tuple, owned.values())),
                "Invalid namespace identities")
        removed = ownership["removed"]
        expected_removed = [[name, owned[name]] for name in reversed(owned_names)]
        require(type(removed) is list, "Namespace removal is incomplete or contradictory")
        match(removed, expected_removed, "Namespace removal is incomplete or contradictory")
        return True
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return False


def reconcile(output, header, ledger):
    """Return every scheduled ID even if the final marker was never written."""
    return {b["id"]: classify(output/b["id"], b, ledger[b["id"]])
            for b in header["builds"]}


def verify_block(output, header, ledger, *, sealed=True):
    require(output.is_dir() and not output.is_symlink(), "Missing session")
    saved = read(output/"session.json")
    require(type(saved) is dict and type(saved.get("kernel")) is str and saved["kernel"])
    match(saved, dict(header, kernel=saved["kernel"]))
    ids = [b["id"] for b in header["builds"]]
    files = {"session.json", *ids}
    marker = dict(session=header["session"], completed=ids, freeze=header["freeze"])
    if sealed:
        files.add("complete.json")
        match(read(output/"complete.json"), marker)
    require({p.name for p in output.iterdir()} == files, "Unexpected or incomplete block")
    states = reconcile(output, header, ledger)
    require(set(states.values()) == {"complete"}, "Recovery required")
    return marker


def reserve(registry, output, builds, session, frozen, ledger, *, locked=False):
    # Registry is pre-existing, dedicated and append-only. Serialize across sessions.
    import fcntl
    import os

    require(output.parent.resolve() == registry.resolve()
            and output.name.startswith("block-"), "Use a new registered block")
    fd = os.open(registry, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if not locked:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        entries = {p.name for p in registry.iterdir()}
        seen = set()
        for claim in registry.glob("claim-*.json"):
            require(not claim.is_symlink())
            data = read(claim)
            index = data["session"]
            require(type(index) is int and 0 <= index < 12 and index != session,
                    "Duplicate session")
            name = data["output"]
            require(name in entries and name.startswith("block-"))
            match(data, dict(session=index, output=name, freeze=frozen))
            require(claim.name == f"claim-{index}.json")
            previous = summary(builds, index, frozen)
            verify_block(registry/name, previous, ledger)
            seen.update(b["id"] for b in previous["builds"])
            entries.remove(name)
            entries.remove(claim.name)
        require(not entries, "Unregistered evidence requires recovery")
        header = summary(builds, session, frozen)
        require(seen.isdisjoint(b["id"] for b in header["builds"]), "Duplicate build")
        remaining(1)
        dry.write(registry/f"claim-{session}.json",
                  dict(session=session, output=output.name, freeze=frozen))
        output.mkdir(mode=0o700)
        dry.write(output/"session.json", dict(header, kernel=platform.release()))
        return header
    finally:
        os.close(fd)


@budget(SESSION_SECONDS)
def run(root, output, session, attempt):
    builds, ledger, frozen = preflight(root)
    remaining(1)
    import fcntl
    import os
    fd = os.open(REGISTRY, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        header = reserve(REGISTRY, output, builds, session, frozen, ledger, locked=True)
        for build in header["builds"]:
            key = build["id"]
            with budget(BUILD_SECONDS):
                attempt(output/key, build, ledger[key])
            require(classify(output/key, build, ledger[key]) == "complete",
                    "Attempt evidence incomplete, recovery required")
        marker = verify_block(output, header, ledger, sealed=False)
        remaining(1)
        dry.write(output/"complete.json", marker)
    finally:
        os.close(fd)


@budget(SESSION_SECONDS)
def resume(root, output, session, attempt):
    """Continue only untouched attempts after all recorded attempts verify.

    Deployment preflight remains mandatory. Partial or failed attempts are
    never retried, overwritten, excluded or silently replaced.
    """
    import fcntl
    import os
    builds, ledger, frozen = preflight(root)
    require(output.parent.resolve() == REGISTRY.resolve()
            and output.name.startswith('block-') and not output.is_symlink())
    fd = os.open(REGISTRY, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        header = summary(builds, session, frozen)
        match(read(REGISTRY/f'claim-{session}.json'),
              dict(session=session, output=output.name, freeze=frozen))
        saved = read(output/'session.json')
        match(saved, dict(header, kernel=saved['kernel']))
        require(saved['kernel'] == platform.release(), 'Kernel changed')
        expected = {'session.json', 'complete.json', *(b['id'] for b in header['builds'])}
        require({p.name for p in output.iterdir()} <= expected, 'Unexpected session evidence')
        states = reconcile(output, header, ledger)
        require(set(states.values()) <= {'complete', 'unstarted'}, 'Adjudication required')
        if (output/'complete.json').exists():
            return verify_block(output, header, ledger)
        sequence = [states[b['id']] for b in header['builds']]
        require('unstarted' in sequence, 'Unsealed complete block requires adjudication')
        require(sequence == sorted(sequence), 'Noncontiguous attempts require adjudication')
        entries = {p.name for p in REGISTRY.iterdir()}
        for claim in REGISTRY.glob('claim-*.json'):
            record = read(claim)
            index = record['session']; name = record['output']
            require(type(index) is int and 0 <= index < 12)
            require(claim.name == f'claim-{index}.json' and Path(name).name == name
                    and name.startswith('block-'))
            match(record, dict(session=index, output=name, freeze=frozen))
            if index != session:
                verify_block(REGISTRY/name, summary(builds,index,frozen), ledger)
            entries.difference_update({claim.name,name})
        require(not entries, 'Unregistered evidence requires recovery')
        for build in header['builds']:
            if states[build['id']] == 'unstarted':
                with budget(BUILD_SECONDS):
                    attempt(output/build['id'], build, ledger[build['id']])
                require(classify(output/build['id'],build,ledger[build['id']]) == 'complete',
                        'Recovery required')
        marker = verify_block(output,header,ledger,sealed=False)
        dry.write(output/'complete.json',marker)
        return marker
    finally:
        os.close(fd)
