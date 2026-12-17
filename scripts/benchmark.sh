#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/check.sh
export PYTHONPATH="$PWD/src"
root=${1:-runs/study-$(date -u +%Y%m%dT%H%M%SZ)}
mkdir -p "$(dirname "$root")"
mkdir "$root"
run_study() {
    local target="$root/$1"
    shift
    .venv/bin/python -m pathlens.bench "$target" "$@"
    .venv/bin/python -m pathlens.replay "$target"
}
.venv/bin/python -m cProfile -o "$root/profile.bin" -m pathlens.bench "$root/dev" --seed 1 --trials 5 --topology diamond --uncertainty 0
.venv/bin/python -m pathlens.replay "$root/dev"
.venv/bin/python -c 'import pstats,sys; pstats.Stats(sys.argv[1]).strip_dirs().sort_stats("cumulative").print_stats(25)' "$root/profile.bin" > "$root/profile.txt"
run_study validation --seed 10000 --trials 100 --budgets 32 64 128 256 512
run_study stress --seed 20000 --trials 30 --failures 2 --intensity .03 --uncertainty .4
run_study controls --suite security --seed 30000 --trials 100 --budgets 512
echo "Study complete in $root"
