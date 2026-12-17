#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv --without-pip .venv
fi
export PYTHONPATH="$PWD/src"
unset TOMONET_LIVE
.venv/bin/python -m compileall -q src tests work
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m tomonet.cli plan --count 400 >/dev/null
.venv/bin/python -m tomonet.lab.diamond preview >/dev/null
