#!/usr/bin/env bash
# RLT-LEANQEC-CONTRIB-001A acceptance. Run bootstrap.sh first; this step is offline.
#
#   bash research/rlt-leanqec-contrib-001/scripts/acceptance.sh WORKDIR OUTDIR [--fresh-kernel]
#
# Exit 0: every check that ran gave PASS. Exit 1: some check gave FAIL or INCONCLUSIVE. Exit 2: could not start.
# BLOCKED and NOT_RUN rows never turn into PASS; they are counted and printed.
# --fresh-kernel also replays every imported Mathlib and core module with `leanchecker --fresh` (about 5 minutes).
set -euo pipefail
[ $# -ge 2 ] || { sed -n '2,10p' "$0" >&2; exit 2; }
export PATH="$HOME/.elan/bin:$HOME/.cargo/bin:$PATH"
exec python3 "$(cd "$(dirname "$0")" && pwd)/accept.py" "$@"
