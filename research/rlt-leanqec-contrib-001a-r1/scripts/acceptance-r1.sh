#!/usr/bin/env bash
# RLT-LEANQEC-CONTRIB-001A-R1 acceptance. Run bootstrap-r1.sh first; this step is offline.
#
#   bash research/rlt-leanqec-contrib-001a-r1/scripts/acceptance-r1.sh WORKDIR OUTDIR [--fresh-kernel]
#
# Exit 0: every check ran and passed, apart from the three registered BLOCKED rows (and LEAN-fresh-replay,
#         NOT_RUN without --fresh-kernel).
# Exit 1: some check gave FAIL or INCONCLUSIVE. An independent-kernel result from an executable whose identity is
#         not established is INCONCLUSIVE, never PASS.
# Exit 3: nothing failed, but checks that should have run were BLOCKED or NOT_RUN.
# Exit 2: could not start (OUTDIR/summary.json still says why).
# In every case OUTDIR receives results.jsonl and summary.json.
set -uo pipefail
[ $# -ge 2 ] || { sed -n '2,14p' "$0" >&2; exit 2; }
export PATH="$HOME/.elan/bin:$HOME/.cargo/bin:$PATH"
export RUSTUP_TOOLCHAIN=1.97.0
exec python3 "$(cd "$(dirname "$0")" && pwd)/accept_r1.py" "$@"
