"""Run from the TomoNet-X project root using python3. Standard library only."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

TASKS = [
    "Audit the latest code, docs/PILOT_AUDIT.md if present, and tests. Establish an offline test baseline. Write docs/AUTOMATION_PLAN.md with verified gaps and test commands. Preserve all previous results.",
    "Implement Stage A qualification tooling for the isolated Linux lab. Include healthy, upper, lower and shared conditions, 5/10/25/50 percent loss, fixed equal branch exposure, repeated seeds, recovery, cleanup, dry-run, separate queue configuration/statistics evidence and endpoint intervals. Check lower-branch accounting, flow stability and correlated loss diagnostics. Test with fixtures only.",
    "Implement separately versioned Bayesian V2 with healthy, shared, upper and lower hypotheses, explicit normalized priors, stable likelihood updates, separate detection and localization decisions, calibrated uncertainty reporting and tests of zero-loss, tied and sparse observations. Keep V1 unchanged.",
    "Add joint eight-probe batch information gain and a separate minimum-coverage policy alongside the original greedy, uniform and random schedulers. Test against independent enumeration, including symmetric priors and concentrated allocations. Account for planning overhead.",
    "Add independently specified path-rate and weighted least-squares baselines using both successes and losses. Keep existing baselines. Handle unobserved branches, ties and abstentions. Test without fitting to pilot results.",
    "Integrate new methods into a separate offline comparison with held-out synthetic seeds, healthy controls, grouped scoring, detection errors, calibration, abstentions, and per-policy costs. Run only small offline smoke tests. Verify predictions freeze before scoring and replay without truth.",
    "Review the changes, run the offline regression suite, fix regressions, and write docs/NEXT_LIVE.md with exact dry-run and qualification commands, estimated costs, acceptance checks, cleanup, and unresolved questions. Separate live evidence from simulation. Do not start a live study."
]
RULES = """Work inside the existing TomoNet-X repository. Read the relevant docs,
source, existing progress and tests before editing. Complete only the assigned
stage. Keep existing user work, archived runs, original algorithms and raw data
intact. Never tune to pilot outcomes. Keep ground truth and queue evidence out
of prediction inputs. No sudo, privileged operations, live traffic, new network
namespaces, system changes, external services, publishing, commits or nested
Codex invocations. Do not edit this runner or its checkpoint directory.
Use the existing project virtual environment if available. Run targeted offline
tests and fix failures within scope. Record changes, actual checks, limitations
and next steps in docs/AUTOMATION_PROGRESS.md. Never invent findings. Pending
live validation alone is expected. If offline work is blocked, state the
specific blocker. End your final response with one line containing exactly
STAGE_OK if implemented and offline checks passed, otherwise BLOCKED.
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if not Path("src/tomonet").is_dir() or not Path("pyproject.toml").is_file():
        raise SystemExit("Run from your TomoNet-X repository root.")
    if args.preview:
        for i, task in enumerate(TASKS, 1):
            print(i, task)
        return
    if os.name != "posix" or os.geteuid() == 0:
        raise SystemExit("Use your regular Linux Mint account without sudo.")
    import fcntl
    if not shutil.which("codex"):
        raise SystemExit("Codex CLI missing from PATH.")
    key = hashlib.sha256(str(Path.cwd().resolve()).encode()).hexdigest()[:16]
    state = Path.home()/".local"/"state"/"tomonet-loop"/key
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = (state/"lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("Another runner is active.")
    print("Checkpoints:", state, flush=True)
    for i, task in enumerate(TASKS, 1):
        checkpoint = state/f"stage-{i}.txt"
        if checkpoint.exists():
            continue
        print(f"Stage {i}/{len(TASKS)}: {task}", flush=True)
        with tempfile.TemporaryDirectory(dir=state) as tmp:
            reply = Path(tmp)/"reply.txt"
            prompt = RULES + f"\nStage {i}: " + task
            cmd = ["codex", "exec", "--sandbox", "workspace-write",
                   "--skip-git-repo-check", "-o", str(reply), prompt]
            try:
                result = subprocess.run(cmd, stdin=subprocess.DEVNULL, timeout=1800)
            except subprocess.TimeoutExpired:
                raise SystemExit("30-minute stage limit reached. Review partial changes.")
            message = reply.read_text().strip() if reply.exists() else ""
            if result.returncode or not message or message.splitlines()[-1].strip() != "STAGE_OK":
                print(message or "No completion message received.")
                raise SystemExit(f"Stopped at stage {i}. Resolve the issue and rerun to resume.")
            reply.replace(checkpoint)
    print("Offline stages complete. Review docs/NEXT_LIVE.md before live testing.")


if __name__ == "__main__":
    main()
