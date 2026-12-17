#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv --without-pip .venv
fi
export PYTHONPATH="$PWD/src"
unset PATHLENS_LIVE
export PYTHONDONTWRITEBYTECODE=1
.venv/bin/python - <<'PYTHON'
from pathlib import Path
for directory in ("src", "tests", "work", "scripts", "dashboard"):
    for source in Path(directory).rglob("*.py"):
        compile(source.read_bytes(), str(source), "exec")
PYTHON
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pathlens.cli plan --count 400 >/dev/null
.venv/bin/python -m pathlens.lab.diamond preview >/dev/null
