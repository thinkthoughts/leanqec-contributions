#!/usr/bin/env bash
# RLT-LEANQEC-CONTRIB-001A: fetch and build everything the acceptance needs, at the pins of manifest.json.
#
#   bash research/rlt-leanqec-contrib-001/scripts/bootstrap.sh WORKDIR
#
# Needs network access (GitHub, the Mathlib cache, crates.io), git, python3 >= 3.10, elan and rustup.
# Writes only below WORKDIR, apart from what elan, rustup, cargo and the Mathlib cache keep in their homes.
set -euo pipefail
[ $# -eq 1 ] || { sed -n '2,8p' "$0" >&2; exit 64; }
HERE=$(cd "$(dirname "$0")" && pwd); MAN="$HERE/../manifest.json"
mkdir -p "$1"; W=$(cd "$1" && pwd)
export PATH="$HOME/.elan/bin:$HOME/.cargo/bin:$PATH"
pin() { python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1]))
for k in sys.argv[2].split("/"): d=d[k]
print(d if isinstance(d,str) else " ".join(d))' "$MAN" "$1"; }
for t in git python3 elan cargo; do command -v "$t" >/dev/null || { echo "bootstrap: $t is required" >&2; exit 1; }; done

fetch() { # URL COMMIT DIR
  if [ ! -d "$3/.git" ]; then git init -q "$3"; git -C "$3" remote add origin "$1"; fi
  git -C "$3" cat-file -e "$2^{commit}" 2>/dev/null || git -C "$3" fetch -q --depth 1 origin "$2"
  git -C "$3" -c advice.detachedHead=false checkout -q "$2"
  [ "$(git -C "$3" rev-parse HEAD)" = "$2" ] || { echo "bootstrap: $3 is not at $2" >&2; exit 1; }
}
T=verification_tools
fetch "$(pin upstream/repository)" "$(pin upstream/commit)" "$W/upstream"
fetch "$(pin $T/lean4export/repository)" "$(pin $T/lean4export/commit)" "$W/lean4export"
fetch "$(pin "$T/rlt-rv and rlt-sdk/repository")" "$(pin "$T/rlt-rv and rlt-sdk/commit")" "$W/rlt-rv"
fetch "$(pin $T/rlt/repository)" "$(pin $T/rlt/commit)" "$W/rlt"
fetch "$(pin $T/oxilean/repository)" "$(pin $T/oxilean/commit)" "$W/oxilean"

: > "$W/bootstrap-measurements.jsonl"
run() { # ID DIR CMD...
  local id=$1 dir=$2; shift 2; echo "== $id"
  python3 -I "$HERE/measure.py" --id "$id" --log "$W/$id.log" --out "$W/bootstrap-measurements.jsonl" --cwd "$dir" -- "$@" \
    || { tail -20 "$W/$id.log" >&2; exit 1; }
}
# shellcheck disable=SC2046
run mathlib-cache "$W/upstream" lake exe cache get $(pin mathlib_cache_modules)
run lean4export-build "$W/lean4export" lake build
run rlt-kernel-build "$W/rlt" cargo build --release --locked
[ -f "$W/nanoda/nanoda-provenance.json" ] || run nanoda-build "$W/rlt-rv" sh backends/nanoda/build.sh pinned "$W/nanoda"
[ -f "$W/oxi/build-provenance.json" ] || run oxilean-build "$W/oxilean" bash rlt-oxi-001/baseline.sh "$W/oxi" --skip-tests
echo "bootstrap complete: $W"
