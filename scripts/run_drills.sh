#!/bin/sh
# Run all live drills in sequence against the reference build.
# Each drill writes its own record under drills/<drill>/.
# Total lab time is roughly 2.5-3.5 hours (two 15-minute holds dominate).
# Run in the background and monitor drills/*/record.json as they land.
# Usage: sh scripts/run_drills.sh [path-to-postfiatd]
set -eu
cd "$(dirname "$0")/.."
BIN="${1:-$HOME/workspace/postfiatd-pin-0085a1f/build/postfiatd}"
WORK="/tmp/amendment-lab"
PY="python3 scripts/harness/drill.py --binary $BIN --work $WORK"
export PYTHONDONTWRITEBYTECODE=1

echo "drills: binary $BIN"
"$BIN" --version 2>&1 | head -2 || true
sha256sum "$BIN"

echo "=== gen-seeds ==="
$PY gen-seeds --count 3 --out "$WORK/seeds.json" --record drills/gen-seeds

echo "=== unit-suites ==="
$PY unit-suites --record drills/unit-suites

echo "=== d1-run1 (veto in time) ==="
$PY d1-run1 --record drills/d1-run1

echo "=== d1-run2 (veto too late) ==="
$PY d1-run2 --record drills/d1-run2

echo "=== d2-run1 (halt) ==="
$PY d2-run1 --record drills/d2-run1

echo "=== d2-run2 (halt) ==="
$PY d2-run2 --record drills/d2-run2

echo "=== d3-run1 (restart) ==="
$PY d3-run1 --record drills/d3-run1

echo "=== d3-run2 (restart) ==="
$PY d3-run2 --record drills/d3-run2

echo "=== d4-run1 (disable attempt) ==="
$PY d4-run1 --record drills/d4-run1

echo "=== d4-run2 (supported recoveries) ==="
$PY d4-run2 --record drills/d4-run2

echo "=== all drills complete ==="
ls drills/*/record.json
