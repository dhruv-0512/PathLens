#!/usr/bin/env bash
# Run as your ordinary VM user. Only the lab controllers need root.
set -euo pipefail
cd "$(dirname "$0")/.."
if (( EUID == 0 )); then echo 'Run as a regular user' >&2; exit 1; fi
bash scripts/check.sh
mkdir -p runs
root=$(mktemp -d "$PWD/runs/live-XXXXXXXX")
echo "Saving reports in $root"
controller() {
    sudo /usr/bin/env PYTHONPATH="$PWD/src" /usr/bin/python3 -P -s -B -m "$@"
}
controller pathlens.lab.validate > "$root/m1.json"
.venv/bin/python -c 'import sys,json; print(json.load(open(sys.argv[1]))["samples"])' "$root/m1.json"
controller pathlens.lab.diamond "$root/diamond" --live --flows 32 --repeats 10 --seed 42
controller pathlens.replay "$root/diamond"
