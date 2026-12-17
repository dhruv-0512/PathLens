#!/bin/sh
set -eu
# The server reads a snapshot at startup. Restart it to load new reports.
cd "$(dirname "$0")/.."
exec .venv/bin/python -B -m dashboard.server "$@"
