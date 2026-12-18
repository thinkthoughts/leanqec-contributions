#!/usr/bin/env bash
# RLT-LEANQEC-CONTRIB-001A-R1: fetch and build everything at the 001A pins, with the registered Rust toolchain
# enforced for every Rust build and no earlier build reused.
#
#   bash research/rlt-leanqec-contrib-001a-r1/scripts/bootstrap-r1.sh WORKDIR
#
# WORKDIR must not exist, or be empty. Exit 0: built and recorded. Exit 1: a build failed. Exit 64: usage.
# Exit 65: preflight refused (wrong toolchain, non-empty WORKDIR, cargo configuration, missing tool).
#
# What it adds to the unchanged 001A bootstrap.sh, which it calls:
#   - RUSTUP_TOOLCHAIN=1.97.0 for every cargo and rustc call (001A left the OxiLean build on the default toolchain);
#     `rustc -V` and `cargo -V` are checked before anything is built. The default toolchain is never changed.
#   - Variables that change Rust output (RUSTFLAGS, CARGO_ENCODED_RUSTFLAGS, CARGO_PROFILE_*, CARGO_BUILD_*, ...)
#     are removed; Cargo configuration files that Cargo would read are refused.
#   - A fresh WORKDIR, so no cached executable can satisfy acceptance (001A skipped a build when its output existed).
#   - WORKDIR/r1-build-record.json: toolchain, build environment and the digest of every executable just built.
#     accept_r1.py refuses executables that this record does not describe.
# It never registers a digest. Needs what 001A needs (git, python3 >= 3.10, elan, rustup with 1.97.0, network).
set -euo pipefail
[ $# -eq 1 ] || { sed -n '2,20p' "$0" >&2; exit 64; }
HERE=$(cd "$(dirname "$0")" && pwd)
ORIG="$HERE/../../rlt-leanqec-contrib-001/scripts/bootstrap.sh"
TOOLCHAIN=1.97.0
WANT_RUSTC='rustc 1.97.0 (2d8144b78 2026-07-07)'
refuse() { echo "bootstrap-r1: REFUSED: $*" >&2; exit 65; }

# ---- fresh work directory
if [ -e "$1" ]; then
  [ -d "$1" ] || refuse "$1 exists and is not a directory"
  [ -z "$(ls -A "$1")" ] || refuse "$1 is not empty. Use a new directory: earlier builds are never reused"
fi
mkdir -p "$1"; W=$(cd "$1" && pwd)

# ---- environment: remove what changes Rust output, pin the toolchain
removed=()
for v in $(compgen -e); do
  case $v in
    RUSTFLAGS|RUSTDOCFLAGS|CARGO_ENCODED_RUSTFLAGS|CARGO_ENCODED_RUSTDOCFLAGS|CARGO_INCREMENTAL|CARGO_TARGET_DIR|CARGO_BUILD_*|CARGO_PROFILE_*|CARGO_TARGET_*|CARGO_HOST_*|RUSTC|RUSTC_WRAPPER|RUSTC_WORKSPACE_WRAPPER|RUSTC_BOOTSTRAP|RUSTC_LINKER|CARGO_UNSTABLE_*|CC|CFLAGS|LDFLAGS|LIBRARY_PATH|LD_LIBRARY_PATH|LD_PRELOAD|SOURCE_DATE_EPOCH_OVERRIDE)
      removed+=("$v"); unset "$v" ;;
  esac
done
export RUSTUP_TOOLCHAIN=$TOOLCHAIN
export PATH="$HOME/.elan/bin:$HOME/.cargo/bin:$PATH"
for t in git python3 elan cargo rustc gcc readelf; do command -v "$t" >/dev/null || refuse "$t is required"; done
got=$(rustc -V 2>&1 || true)
[ "$got" = "$WANT_RUSTC" ] || refuse "with RUSTUP_TOOLCHAIN=$TOOLCHAIN, rustc reports '$got', not '$WANT_RUSTC'. Install it without changing your default: rustup toolchain install $TOOLCHAIN --profile minimal"
cgot=$(cargo -V 2>&1 || true)
case $cgot in "cargo 1.97.0 "*) ;; *) refuse "cargo reports '$cgot', not cargo 1.97.0" ;; esac

# ---- Cargo configuration that would be read from WORKDIR's ancestors or CARGO_HOME
cfgs=()
d=$W
while :; do
  for f in "$d/.cargo/config.toml" "$d/.cargo/config"; do [ -f "$f" ] && cfgs+=("$f"); done
  [ "$d" = / ] && break; d=$(dirname "$d")
done
for f in "${CARGO_HOME:-$HOME/.cargo}/config.toml" "${CARGO_HOME:-$HOME/.cargo}/config"; do [ -f "$f" ] && cfgs+=("$f"); done
if [ ${#cfgs[@]} -gt 0 ]; then
  refuse "Cargo would read configuration that can change the executables: $(printf '%s ' "${cfgs[@]}" | tr ' ' '\n' | sort -u | tr '\n' ' ')- move it aside for this run"
fi

echo "bootstrap-r1: $got; $cgot; RUSTUP_TOOLCHAIN=$RUSTUP_TOOLCHAIN; removed: ${removed[*]:-none}; work: $W"

# ---- the 001A bootstrap, unchanged, in the controlled environment
bash "$ORIG" "$W"

# ---- record
python3 -I -B - "$W" "$HERE" "${removed[*]:-}" <<'PY'
import json, subprocess, sys
from pathlib import Path
w, here, removed = Path(sys.argv[1]), sys.argv[2], sys.argv[3].split()
sys.path.insert(0, here)
import r1lib
exes = {"oxilean": w / "oxi/oxilean-verify", "nanoda": w / "nanoda/rlt-oxi-nanoda-perdecl",
        "rlt": w / "rlt/target/release/rlt", "lean4export": w / "lean4export/.lake/build/bin/lean4export"}
one = lambda *c: subprocess.run(c, capture_output=True, text=True).stdout.strip()
rec = {"format": r1lib.BUILD_RECORD_FORMAT, "workdir_was_empty": True,
       "toolchain": {"RUSTUP_TOOLCHAIN": "1.97.0", "rustc": one("rustc", "-V"), "rustc_vv": one("rustc", "-Vv"), "cargo": one("cargo", "-V"),
                     "rustup_active": one("rustup", "show", "active-toolchain")},
       "environment_variables_removed": sorted(removed), "build_environment": r1lib.build_environment(),
       "executables": {k: r1lib.sha256(p) for k, p in exes.items() if p.is_file()}}
(w / r1lib.BUILD_RECORD).write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
for k, v in rec["executables"].items():
    reg = r1lib.REG["executables"].get(k, {}).get("sha256")
    print(f"{k:<12} {v}  " + ("" if reg is None else "matches registered" if v == reg else f"DIFFERS from registered {reg[:16]}..."))
f = r1lib.environment_findings(rec["build_environment"])
print("build environment: " + ("matches the registered reference" if not f else "DIFFERS: " + "; ".join(f)))
PY
echo "bootstrap-r1 complete: $W"
