#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export PYTHONPATH="$PWD/src"
[[ -x .venv/bin/python ]] || python3 -m venv --without-pip .venv
if [[ ${1:-} != --live ]]; then
    .venv/bin/python -m pathlens.lab.controlled preview "$@"
    exit
fi
shift
if (( EUID == 0 )); then echo 'Run as the ordinary VM user' >&2; exit 1; fi
bash scripts/check.sh
mkdir -p runs
out=$(mktemp -d "$PWD/runs/controlled-XXXXXXXX")
echo "Study in $out"
sudo /usr/bin/env PYTHONPATH="$PWD/src" /usr/bin/python3 -P -s -B -m pathlens.lab.controlled "$out/raw" --live "$@"
mkdir "$out/study"
sudo /usr/bin/tar -C "$out/raw" -cf - . | /usr/bin/tar --no-same-owner -C "$out/study" -xf -
.venv/bin/python -m pathlens.measured_verify "$out/study" --write-new
echo "Report in $out/study/report.json"
