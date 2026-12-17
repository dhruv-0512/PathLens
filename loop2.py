"""Run from the TomoNet-X project root using python3. Standard library only."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

TASKS = [
    "Locate and read the completed Stage A results and balanced study protocol. Cross-check 39 reports and 49920 planned sends against runs/stage-a-analysis and the audit summary. Do not repeat the full audit. Stop BLOCKED if evidence is inaccessible, inconsistent or lacks a passing verdict. Document three distinct ECMP mappings, queue offsets and possible rate mismatch. Record a concise handoff in docs/STAGE_B_PROGRESS.md.",
    "Integrate standalone Bayesian V2 and existing stronger baselines with measured endpoint replay and simulated fixtures. Keep V1 and V2 planners clearly distinguished. Include healthy controls, abstention, branch-level identifiability, frozen scores and tests that predictions cannot see intervention, kernel or future evidence. Preserve nominal model assumptions.",
    "Implement the existing proposed balanced protocol as an offline plan generator and controller dry-run. Include seeded counterbalancing, paired comparisons, primary endpoint, independent held-out seeds, session grouping, healthy checks, sample size assumptions, and technical failure retention. Do not invent approvals, overwrite the protocol or execute live. Validate balance and deterministic replay.",
    "Connect the plan to the existing lab controller behind explicit opt-in live mode, default dry-run. Preserve failed attempts, inventory, cleanup and queue readbacks. Test exclusively with mocks, including interruption and malformed evidence. No live commands.",
    "Prepare offline evaluation and reporting for the planned comparison. Test on small independent synthetic fixtures only. Include paired uncertainty, session sensitivity, smaller budgets, branch coverage, detection, abstention, calibration and sensitivity to nominal loss mismatch. Never label synthetic results as measured.",
    "Prepare defensive security analysis on offline synthetic endpoint records only. Compare clean, uniform and class-dependent loss, benign QoS controls and probe/application discrepancies with matched paths, multiplicity control and uncertainty. Test for confounding. No live traffic or intent attribution.",
    "Build an offline supervised classification baseline for observable loss patterns using synthetic data only. Separate related trials and session variants across splits, exclude intervention metadata and identifiers, fit preprocessing on training only. Compare a simple classifier with statistical detection on untouched test groups and report limitations. Do not treat Stage A as labeled security data.",
    "Run offline regression checks, verify existing archives remain intact and write docs/STAGE_B_HANDOFF.md with actual results, blockers, remaining live validation, and reviewed preview commands. Keep live runs and publication on hold. Do not mark the project complete."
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
and next steps in docs/STAGE_B_PROGRESS.md. Never invent findings. Pending
live validation alone is expected. If offline work is blocked, state the
specific blocker. End your final response with one line containing exactly
STAGE_OK if implemented and offline checks passed, otherwise BLOCKED.
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--one", action="store_true", help="Run just the next pending stage")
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
    state = Path.home()/".local"/"state"/"tomonet-loop-v2"/key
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
            if args.one and i < len(TASKS):
                print("Checkpoint saved. Rerun to continue.")
                return
    print("Offline stages complete. Review docs/STAGE_B_HANDOFF.md before live testing.")


if __name__ == "__main__":
    main()

