#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
run=${1:-runs/live-nUi5w84W}
[[ -d "$run/diamond" ]] || { echo "Missing $run/diamond" >&2; exit 1; }
mkdir -p runs
out=$(mktemp -d "$PWD/runs/replay-XXXXXXXX")
echo "Replay output in $out"
if [[ ! -d "$run/endpoint-copy" && ! -x "$run/diamond" ]]; then
    tmp=$(mktemp -d "$run/.copy-XXXXXXXX")
    sudo /usr/bin/tar -C "$run/diamond" -cf - . | /usr/bin/tar --no-same-owner -C "$tmp" -xf -
    mv -T "$tmp" "$run/endpoint-copy"
fi
[[ -x .venv/bin/python ]] || python3 -m venv --without-pip .venv
PYTHONPATH=src .venv/bin/python -m pathlens.measured_import "$run" "$out/result"
