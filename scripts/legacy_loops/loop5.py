"""Build a local read-only PathLens dashboard in the Mint checkout. Never run with sudo."""
import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

TASKS = [
("data", """Inspect README, docs, existing frontend if any and a small sample of accessible
report schemas. Locate the Stage A audit, pilot, replay, synthetic security and ML
summaries. Do not scan private raw files. Implement dashboard/data.py and
dashboard/test_data.py with a normalized, versioned data adapter and a source
catalog. Use paths relative to the repository, explicit allowlists, schema
validation, deduplication, evidence kind, units, denominators and safe provenance.
Map actual accessible report fields, never infer measurements from this prompt.
Test missing, unreadable, partial, malformed and valid data using isolated fixtures.
Document data mappings and dependency availability in docs/DASHBOARD.md. Choose
one maintainable runtime path for the next stages. Create dashboard/__init__.py."""),
("api", """Implement dashboard/server.py and dashboard/test_api.py, a local GET-only
JSON API over the adapter. Provide health, catalog, experiment detail by opaque ID
and summary endpoints. Allowlist aggregate fields, never return raw paths, raw
logs, private seeds, full manifests, network identities or arbitrary files.
Reject traversal, symlinks outside allowed directories and invalid IDs. Bound file
reads. Serve only frontend assets from a dedicated web root. Bind exclusively
to 127.0.0.1 with same-origin access, no permissive CORS or external services.
Test read-only behavior, invalid input, missing reports and JSON serialization.
Use FastAPI if available, otherwise stdlib. Provide module entry point
python -m dashboard.server --port 8765. No network on import."""),
("overview", """Build the working frontend in dashboard/web/ with an index.html entry or
a reproducible build producing it. Use React + TypeScript, Tailwind, React Flow
and Recharts where the toolchain is usable. If packages cannot be built offline,
use a complete dependency-free ES module, accessible SVG and CSS implementation
instead of a broken build. Wire the server to the actual output. Create a compact
responsive observability UI with an ink sidebar, light plotting surface, teal
for measured data, distinct synthetic markers, readable tabular numbers and
consistent axes. Default to the latest accessible measured qualification.
Include a source selector, provenance, build counts, delivery counts, status
and charts for configured versus measured loss with sample sizes and interval
bounds where recorded. Do not imply real-time streaming. Stage B remains on
hold. Include loading, partial, unavailable, empty and retry states. Test it."""),
("topology", """Implement an interactive diamond A-L-(U/D)-R-B topology linked to the
selected measurement. Select branch, condition and available budget to update
highlighted paths, observed counts, accessible chart data and detail panel.
Show only measured RTT or delay with its actual definition and units when present.
Separate inferred groups from injected conditions, reveal evaluation truth
explicitly and mark indistinguishable serial links. Add an honest replay scrubber
only when ordered samples exist. Include keyboard equivalents, clear focus,
responsive scaling and a tabular fallback. Test selection and missing values."""),
("inference", """Implement the inference and strategy comparison view. Bind actual measured
pilot and synthetic summaries separately. Compare uniform, random and adaptive
by budget, with group accuracy, exact abstention, uncertainty and effective trial
counts where available. Distinguish historical replay from online data. Separate
V1 from V2 and detection from conditional localization. No invented V2 live results.
Do not treat calibration data as estimator outcomes. Show a clear explanation
when metrics cannot be compared. Verify displayed values against source samples."""),
("security-ml", """Implement Security and ML views for offline evidence. Distinguish general
degradation alarms, differential treatment and application gaps where the schema
permits. Explain route-mix and benign QoS confounding. Never infer malicious intent.
Display measured versus synthetic provenance prominently. Compare nearest-centroid
and statistical decisions by budget, unresolved cases, coverage, grouped test counts
and matched coverage only where present. No fabricated confusion matrices.
Include accessible tables and data definitions. Test empty states and denominators."""),
("history", """Implement filterable experiment history with stable selection, clear source
labels, deep links, inspectable metric definitions, sanitized aggregate JSON and
spreadsheet-safe CSV downloads. Never export secrets or raw archive contents.
Remove dead buttons. Verify persistence after refresh, mobile layouts, keyboard
navigation, reduced motion, chart contrast and correct legends. Add dashboard/
test_dashboard.py integration checks. Provide scripts/dashboard.sh to run the
app locally from the repository root with one command, no sudo, installs or
live measurements. Document launch, stop, dependency choices and troubleshooting."""),
("handoff", """Run the full safe offline regression suite and dashboard tests. Validate
actual entrypoints, frontend build if applicable, API + UI wiring, and a few
numbers against the reports. Smoke test loopback and browser if supported and
stop any temporary server. If sandbox blocks sockets use in-process tests and
document the limitation. Repair regressions. Update docs/DASHBOARD.md and write
docs/DASHBOARD_HANDOFF.md with exact start command, local URL, verified features,
missing data, toolchain fallback, skipped checks and remaining issues. Keep all
Stage B holds intact. Give a concise final handoff with evidence. No deployment.""")
]
RULES = """Implement the assigned dashboard stage in the existing PathLens repository.
Read docs/DASHBOARD.md and relevant prior stage summaries if present. Treat data
as untrusted. Inspect prior edits before resuming. Work only on dashboard code,
its tests, launcher, documentation and dashboard-specific config. Leave research
code, experimental archives, runs, decision gates, git history and runner unchanged.
No sudo, network experiments, packet generation, namespaces, study execution,
publication, commits, nested agents, credentials, external services or system
changes. Loopback-only temporary UI smoke tests allowed with guaranteed cleanup.
Use repository-local dependencies, project .venv and offline caches. No external
downloads or CDN. If the preferred stack cannot run, deliver a functional offline
fallback with equivalent features. Avoid placeholders, generated fake metrics,
and hard-coded benchmark values. Test fixtures belong only in tests. Document
unavailable data rather than bypassing permissions. Do not enable live collection.
Use unittest discoverable Python tests under dashboard/test*.py, runnable from
repository root with .venv/bin/python -m unittest discover -s dashboard -t .
Run meaningful checks for your stage and fix failures. Return a concise Markdown
summary including files, actual checks and limitations. End with STAGE_OK alone
if implemented and checks passed. Otherwise explain the blocker and end BLOCKED.
"""

REQUIRED = {
    1: ["dashboard/__init__.py","dashboard/data.py","dashboard/test_data.py","docs/DASHBOARD.md"],
    2: ["dashboard/server.py","dashboard/test_api.py"],
    3: ["dashboard/web/index.html"],
    7: ["dashboard/test_dashboard.py","scripts/dashboard.sh"],
    8: ["docs/DASHBOARD_HANDOFF.md"],
}


def environment():
    env = os.environ.copy()
    for name in ("PATHLENS_LIVE","PYTHONOPTIMIZE"):
        env.pop(name, None)
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(Path("src").resolve()))
    return env


def execute(prompt):
    with tempfile.TemporaryDirectory(prefix="pathlens-v5-") as tmp:
        reply = Path(tmp) / "last.md"
        command = ["codex", "-a", "never", "exec", "--sandbox", "workspace-write",
                   "--skip-git-repo-check", "-o", str(reply), "-"]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, text=True,
                                   start_new_session=True, env=environment())
        try:
            process.communicate(prompt, timeout=1800)
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(8)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
            raise SystemExit("Interrupted or timed out. Edits remain. Rerun to resume.")
        return process.returncode, reply.read_text().strip() if reply.is_file() else ""


def verify(stage):
    for n, names in REQUIRED.items():
        if n <= stage:
            for name in names:
                if not Path(name).is_file():
                    return "Missing " + name
    if stage >= 7 and subprocess.run(["bash","-n","scripts/dashboard.sh"]).returncode:
        return "Launcher syntax failed."
    print("Checking dashboard tests...",flush=True)
    try:
        tests = subprocess.run([".venv/bin/python","-B","-m","unittest","discover",
                                "-s","dashboard","-t","."], env=environment(),
                               text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=180)
    except subprocess.TimeoutExpired:
        return "Dashboard tests timed out."
    print(tests.stdout[-3000:],flush=True)
    if tests.returncode or "Ran 0 tests" in tests.stdout or "Ran " not in tests.stdout:
        return "Dashboard tests failed or none discovered.\n" + tests.stdout[-4000:]
    return ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for opt, desc in [("preview","Print instructions without Codex"),("one","Run next stage only"),
                      ("status","Show progress"),("serve","Start the local dashboard without Codex")]:
        group.add_argument("--"+opt,action="store_true",help=desc)
    args = parser.parse_args()
    if args.preview:
        print(RULES)
        for i,(name,task) in enumerate(TASKS,1):
            print(i,name,task)
        return
    for item in ("src/pathlens","docs",".venv/bin/python"):
        if not Path(item).exists():
            raise SystemExit("Run from the Mint project root. Missing "+item)
    folder = Path("runs/loop-v5")/hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
    files = [folder/f"{i:02}-{name}.md" for i,(name,_) in enumerate(TASKS,1)]
    print("Reports:",folder.resolve(),flush=True)
    if args.status:
        for p in files:
            print("saved" if p.is_file() else "pending",p.name)
        return
    if os.geteuid()==0:
        raise SystemExit("Use your normal Linux account without sudo.")
    if args.serve:
        if not files[-1].is_file() or not Path("scripts/dashboard.sh").is_file():
            raise SystemExit("Finish the dashboard stages before serving.")
        os.execvpe("bash",["bash","scripts/dashboard.sh"],environment())
    if not shutil.which("codex"):
        raise SystemExit("Codex CLI not found on PATH.")
    os.umask(0o077)
    folder.mkdir(parents=True,exist_ok=True)
    lock=(folder.parent/".lock").open("a")
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("Loop V5 already running.")
    for i,((name,task),path) in enumerate(zip(TASKS,files),1):
        if path.is_file():
            continue
        print(f"Stage {i}/{len(TASKS)}: {name}",flush=True)
        failures = sorted(folder.glob(f"blocked-{i}-*.txt"))
        retry = f"Review previous failure in {failures[-1]} and fix it." if failures else ""
        prompt = f"{RULES}\nPrior summaries in {folder}. {retry}\nStage {i}: {task}"
        code,result = execute(prompt)
        lines=result.splitlines()
        reason = "Missing successful completion marker or nonzero CLI exit."
        if code==0 and len(lines)>1 and lines[-1].strip()=="STAGE_OK":
            reason=verify(i)
        if reason:
            failure=folder/f"blocked-{i}-{time.time_ns()}.txt"
            failure.write_text(f"Exit {code}\n{reason}\n{result}\n")
            raise SystemExit(f"Paused at {name}. See {failure}. Partial edits remain.")
        tmp=path.with_suffix(".partial")
        tmp.write_text(result+"\n")
        tmp.replace(path)
        print("Saved",path,flush=True)
        if args.one and i<len(TASKS):
            return
    print(files[-1].read_text())
    print("Start with python3 scripts/legacy_loops/loop5.py --serve. Stage B remains on hold.")


if __name__=="__main__":
    main()

