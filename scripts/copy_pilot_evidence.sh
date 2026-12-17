#!/usr/bin/env bash
# Use the terminal's sudo prompt only for reading the private pilot.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
base=runs/stage-b-candidate-01
source_dir="$base/engineering-pilot-run-01"
copy="$base/pilot-audit-copy-01"
mkdir -m 700 "$copy"
sudo tar -C "$source_dir" -cf - . |
  tar -C "$copy" --no-same-owner --no-same-permissions -xf -
sudo diff -qr --no-dereference "$source_dir" "$copy"
echo "Copy verified at $copy"
