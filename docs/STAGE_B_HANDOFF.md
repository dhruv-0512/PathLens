# Stage B handoff · 2026-12-16

**Offline regression passed. Live collection and publication remain on hold.** The [confirmatory protocol](CONFIRMATORY_PROTOCOL.md) is still a proposal. No confirmatory measurements or policy superiority claims follow from these checks.

## Stage 8 results

From the repository root with Python 3.12.3 in the existing virtual environment, PATHLENS_LIVE unset and PYTHONPATH=src, these checks succeeded.

```sh
.venv/bin/python -B -m unittest discover -s tests
.venv/bin/python -B scripts/audit_pilot.py
.venv/bin/python -B -m pathlens.measured_verify runs/controlled-nWR69gsh/study
sha256sum --quiet -c docs/results/stage-a/evidence.sha256 docs/results/pilot-original.sha256
```

- Discovery ran 94 tests in 8.141 seconds. 93 passed and only the opt-in Linux VM test in tests/test_lab.py skipped. Lab integration used mocks. Stage 8 exercised fixtures without repeating the full Stage 3 synthetic run.
- Pilot audit stdout matched docs/results/pilot-audit.json byte for byte. Controlled pilot replay succeeded. These checks establish reproducibility only. No pilot outcomes informed settings.
- All 820 Stage A and 228 pilot manifest entries matched before and after regression. All four ZIP files and the PYZ under outputs passed Python ZipFile.testzip().
- Sorted SHA-256 listings of 7,704 accessible regular files under runs, outputs and docs/results were identical before and after. The listing digest was `2cbc1fd2423e9d9fa1711b370ab5735eb4c02dffb77f3ae953f06ff7c973dca6`. Outside existing manifests this comparison covers only the check interval.
- Permissions prevented both scans from descending into `runs/stage-a-51000-01`, `runs/controlled-nWR69gsh/raw` and `runs/live-nUi5w84W/diamond`. Their contents remain unverified. No access changes were attempted. No offline test failures remain.

## Reviewed offline previews

Run from the repository root. Keep printed plans as text. The public fixture seeds are for offline testing only. The plan generator writes into a fresh temporary directory.

```sh
unset PATHLENS_LIVE
export PYTHONPATH=src
.venv/bin/python -B -m pathlens.cli plan --count 400
.venv/bin/python -B -m pathlens.lab.diamond preview
d=$(mktemp -d) || exit 1
.venv/bin/python -B -m scripts.confirmatory_dry_run "$d/fixture" --plan-only --order 9284711 --endpoint 2735482 --policy 6351827
.venv/bin/python -B -m scripts.confirmatory_lab "$d/fixture" --session 0 --dry-run
```

Both project previews succeeded. The session preview validated the 480-build schedule and commitments, then returned 40 session-zero builds with live set to false. Omitting --dry-run produced byte-identical JSON. The adapter returns before system inventory or collection in both cases.

## Remaining gates

1. Independently review scoring, failure adjudication, interruption recovery, missing-pair bounds and session sensitivity. Reassess clustered power before freezing analysis, tolerances, source hashes and fresh private seed commitments. Exclude pilot and Stage A observations.
2. Close gaps in phase and estimator CPU/wall timing, schedule lag and independent raw-log and queue audits. Keep queue evidence audit-only. Replay each action from preceding endpoint history and freeze predictions before joining ground truth for scoring. The current synthetic report cannot establish measured performance.
3. Obtain separate authorization before any live work. On a dedicated VM validate kernel queue behavior, stable branch mapping, clean controls, capture completeness, receiver deadlines, pacing, signal interruption and cleanup across a full session. Stop on ownership or cleanup failure and retain partial attempts. Stage A qualified endpoint counts and branch attribution only.
4. Keep publication on hold pending evidence review and explicit approval. See [progress](STAGE_B_PROGRESS.md) for earlier synthetic results and limitations.

## Focused recovery hardening · 2026-12-16

`confirmatory_session.classify()` now checks cleanup evidence before accepting
either a failed or complete attempt. It reconciles the pending-creation
journal, owned namespace list, before/during/after inventories, namespace
identities and reverse-order removal records. Missing, partial, contradictory
or uncertain cleanup evidence returns `cleanup-unresolved`; it cannot count as
safely cleaned or satisfy session completion. Adversarial tests cover pending
creation, ownership disagreement, missing removal entries, uncertain
inventories and missing cleanup records. See [recovery procedure](STAGE_B_RECOVERY.md).

The earlier temporary-directory errors did not reproduce in this VM:
`TMPDIR` was unset, Python selected writable `/tmp`, and a disk-backed
`TemporaryDirectory` probe succeeded. The full suite was rerun with a fresh
private `TMPDIR` below `/tmp` to avoid runner-specific scratch configuration.
The historical cause cannot be determined from the prior log.

The complete offline `unittest` discovery ran **141 tests: 140 passed, one
opt-in Linux live test skipped**. This includes disk-backed temporary-directory
tests; no live network test was enabled. Proposed statistical choices and
human approval gates are documented in [Stage B statistical decisions](STAGE_B_DECISIONS.md).
The proposed freeze remains unset, and collection and publication remain on
hold.
