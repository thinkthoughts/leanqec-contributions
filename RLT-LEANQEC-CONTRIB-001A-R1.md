# RLT-LEANQEC-CONTRIB-001A-R1: reproducibility remediation of 001A

**Status:** remediation complete in a pinned container, 2026-12-17. The VPS replay is a separate open obligation, still to be performed.
**Branch:** `rlt-leanqec-contrib-001a-r1`, from `rlt-leanqec-contrib-001a` at `6bc9705`. All 001A evidence is byte-identical (`sha256sum -c research/rlt-leanqec-contrib-001/SHA256SUMS`).
**Evidence:** [`research/rlt-leanqec-contrib-001a-r1/`](research/rlt-leanqec-contrib-001a-r1/). Evidence runs used code commit `5f5154f`; the build-identity controls were rerun with `92db095` ([`evidence/README.md`](research/rlt-leanqec-contrib-001a-r1/evidence/README.md)).

## Summary

The VPS failure has two causes, both reproduced byte for byte in a controlled emulation of the VPS:

1. **OxiLean was built with Rust 1.100.0.** 001A's bootstrap pinned the toolchain for Nanoda and the RLT kernel and left OxiLean on the machine's default. The SDK refused that build correctly; 001A's acceptance program then stopped on the uncaught exception.
2. **The executables' bytes carry the build machine's C runtime version.** rustc links through its bundled `rust-lld`, which merges the `.comment` section of `crtbeginS.o`/`crtendS.o` into the executable. On Ubuntu 22.04 that section reads `GCC: (Ubuntu 11.4.0-1ubuntu1~22.04.5) 11.4.0`, against `13.3.0-6ubuntu2~24.04.1` on the registered machine, and the build ID (a hash over the file) follows. Every loadable section is identical.

R1 enforces Rust 1.97.0 for every build, ships a container pinned down to the Ubuntu package versions, and reworks acceptance so that executable identity has to hold on its own, whatever the semantic replay shows. In that container both registered digests reproduce, in two clean runs in distinct directories, with results byte-identical to each other. Every registered digest stays as 001A registered it.

| | 001A, original machine | 001A procedure, VPS | 001A procedure, VPS emulation | R1, pinned container (×2) | R1, VPS emulation |
|---|---|---|---|---|---|
| Checks | 49 | stopped after 9 | stopped after 9 | 58 | 58 |
| PASS / FAIL / INCONCLUSIVE | 46 / 0 / 0 | — | 8 / 1 / 0 printed, then stopped | 55 / 0 / 0 | 41 / 3 / 11 |
| BLOCKED / NOT_RUN | 3 / 0 | — | — | 3 / 0 | 3 / 0 |
| Nanoda digest | registered | `ddd38910…` | `ddd38910…` | registered | `ddd38910…` |
| OxiLean digest | registered | `464c463a…` | `464c463a…` | registered | `47b474c3…` |
| Exit | 0 | traceback | same traceback (exit 1) | 0 | 1 |
| Build-identity controls | — | — | — | 17 of 17 detected | BLOCKED: the positive control fails there, as it must |

"VPS emulation" is a container built from the same Dockerfile on `ubuntu:22.04` with GCC 11.4.0, GNU ld 2.38 and glibc 2.35, the toolchain the VPS reported. It is an emulation on Anthropic's infrastructure: **cross-machine reproduction on independent hardware is still pending.** Instructions for the owner's VPS are [below](#vps-replay-r8).

## R1. Baseline preserved

- `sha256sum -c research/rlt-leanqec-contrib-001/SHA256SUMS`: 48 of 48 OK. Nothing under `research/rlt-leanqec-contrib-001/`, nor `RLT-LEANQEC-CONTRIB-001A.md`, nor any upstream file, changed (`git diff 6bc9705 -- research/rlt-leanqec-contrib-001 RLT-LEANQEC-CONTRIB-001A.md` is empty).
- The registered executable digests stay as 001A registered them. [`registry.json`](research/rlt-leanqec-contrib-001a-r1/registry.json) cites them from the 001A manifest; the VPS digests appear there under `observed_not_registered` and are never accepted.
- R1 reuses 001A's acceptance helpers by importing them, and 001A's bootstrap by calling it, so every 001A check runs with its original claim and expectation. In the pinned container all 49 rows give the same verdict and the same observation as in 001A, and `inventory.csv` is byte-identical to 001A's.
- The VPS failure is kept as [`vps-failure/vps-failure.json`](research/rlt-leanqec-contrib-001a-r1/vps-failure/vps-failure.json), transcribed from the assignment. R1 worked from that transcription; the VPS logs themselves stay with the owner.

## R2. Root causes

Fourteen controlled builds, one variable at a time: [`experiments/`](research/rlt-leanqec-contrib-001a-r1/experiments/README.md).

### Confirmed

| Cause | Effect | Evidence |
|---|---|---|
| 001A's `bootstrap.sh` calls OxiLean's `baseline.sh` without `RUSTUP_TOOLCHAIN`, and the OxiLean checkout leaves the toolchain to the machine (it has no `rust-toolchain.toml`) | OxiLean is built with the machine's default Rust. On the VPS that is 1.100.0; the SDK refuses the provenance (`['rust_toolchain']`) | E11 reproduces the VPS OxiLean digest `464c463a…` exactly; E03 shows 1.100.0 changes 20 ELF sections |
| `rust-lld` merges the C runtime objects' `.comment` into the executable | The `GCC: (Ubuntu …)` string, and hence `.note.gnu.build-id`, depends on the installed libgcc-N-dev package | E09 reproduces the VPS Nanoda digest `ddd38910…` exactly; only `.comment` and `.note.gnu.build-id` differ from the registered build |
| 001A's `accept.py` constructs `OxiLean()` outside any handler | `MissingDependency` ended the run after 9 rows with no `results.jsonl` | the 001A procedure in the VPS emulation stops at the same row with the same exception and message (`evidence/vps-emulation-001a-procedure/001a-acceptance/acceptance.log`) |
| 001A's `bootstrap.sh` skips a build when its output directory already holds one | A stale executable from an earlier toolchain would satisfy acceptance unseen | read from the script; R1 control NC-R05 |
| The registered environment moved on 2026-12 | Ubuntu 24.04's gcc-13 security update `13.3.0-6ubuntu2~24.04.2` changes the `GCC:` string, so a fully updated 24.04 host now produces different digests for both executables | E05, E06 |

### Ruled out by experiment

| Hypothesis | Experiment | Result |
|---|---|---|
| GNU ld 2.38 versus 2.42 | `.comment` of every build | not used: rustc 1.97.0 links with its bundled LLD 22.1.6 |
| glibc's start files (`Scrt1.o`, `crti.o`, `crtn.o`) | `crt_object_comments_host_noble`; E05 (libc6-dev `8.13`) | they carry no `.comment`; libc6-dev `8.12` and `8.13` give the same bytes |
| Build path | E04 (other checkout path), E01 against E07 (different temporary directories) | no effect: both build scripts remap paths |
| Cached `target/` | E04 (cache left by a 1.100.0 build, rebuilt with 1.97.0) | no effect: Cargo rebuilds on a toolchain change |
| Cargo dependency resolution | `--locked` builds; `ID-lockfiles` | lockfiles fixed; OxiLean's TCB has no external crates |
| Kernel version, CPU | E09 and E11 ran on a 6.18 kernel and reproduced the VPS digests from a 6.8 kernel | no effect |

### Shown possible, not shown on the VPS

Environment variables can change the bytes when set: `CARGO_ENCODED_RUSTFLAGS` overrides the scripts' path remapping (E12), `CARGO_PROFILE_*` changes the profile (E13). The two exact reproductions account for the VPS digests in full, and R1 removes these variables before building.

### Remaining discrepancies

- **Kernel executables: none unexplained.** Both VPS digests are reproduced exactly by named causes.
- **RLT kernel executable.** Its digest varies with the Cargo home path (`/w/home/.cargo/registry/...` appears in the binary): the RLT build has no path remapping. 001A recorded `e66a75a1…` in `toolchain.txt` but never registered or checked it, and R1 does not either; RLT identity rests on its source commit (level 1). Two R1 container runs gave ``28a7a23a…`, the VPS emulation `a9399db0…``.
- **Prediction to test on the VPS.** With Rust 1.97.0 enforced on the VPS host itself, the emulation predicts OxiLean `47b474c3…` and Nanoda `ddd38910…`. A different digest would be a new discrepancy.

## R3. Deterministic toolchain selection

[`bootstrap-r1.sh`](research/rlt-leanqec-contrib-001a-r1/scripts/bootstrap-r1.sh) wraps the unchanged 001A bootstrap:

- sets `RUSTUP_TOOLCHAIN=1.97.0` for every Rust build and refuses to start unless `rustc -V` prints `rustc 1.97.0 (2d8144b78 2026-07-07)` and `cargo -V` prints 1.97.0. The default toolchain is never touched;
- removes `RUSTFLAGS`, `CARGO_ENCODED_RUSTFLAGS`, `CARGO_PROFILE_*`, `CARGO_BUILD_*`, `RUSTC_WRAPPER` and similar, and refuses Cargo configuration files that Cargo would read;
- requires an empty work directory, so every executable comes from this build;
- writes `r1-build-record.json`: toolchain, removed variables, build environment (C runtime packages included) and the digest of every executable just built. Acceptance refuses executables that this record does not describe.

## R4. Reproducible build environment

[`container/Dockerfile`](research/rlt-leanqec-contrib-001a-r1/container/Dockerfile), driven by [`container.sh`](research/rlt-leanqec-contrib-001a-r1/scripts/container.sh):

| Input | Pin |
|---|---|
| Base image | `ubuntu:noble-20261120.1@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391` |
| Ubuntu packages | archive snapshot `snapshot.ubuntu.com/ubuntu/20261201T000000Z` (apt checks the snapshot's signed Release files) |
| C runtime | gcc-13 / libgcc-13-dev `13.3.0-6ubuntu2~24.04.1`, libc6-dev `2.39-0ubuntu8.12`, binutils `2.42-4ubuntu2.11`: the 001A machine's versions |
| Rust | rustup-init 1.29.4 (SHA-256 `dd881cd2…`), toolchain 1.97.0 (`2d8144b78`), linker rust-lld 22.1.6 |
| Lean | elan v4.5.0 (SHA-256 `797beeb1…`), `leanprover/lean4:v4.30.0` (`d024af0`) |
| Lockfiles | OxiLean `7a4e22b0…`, RLT `d24d9822…`, Nanoda harness `cba56cdc…`, Lake manifest `7148956e…` |
| Python | 3.12.3 (001A used 3.13.18; no output depends on it, see the comparison below) |

The full package list of the image is in each run's `container/dpkg-packages.tsv`.

**Clean rebuilds in distinct directories.** Two complete runs (`evidence/noble-B`, `evidence/noble-C`), each from an empty work directory with its own Cargo home and Mathlib cache, produced the registered Nanoda `49091e5c…` and OxiLean `f6b54318…`, and byte-identical `results.jsonl`, `inventory.csv`, `summary.json`, `comparison-001a.json` and `controls-r1.jsonl`. Experiments E07/E08 gave the same digests in a third and fourth build. Image IDs differ between machines (layer timestamps); what is pinned is the content above, which each run records.

## R5. Evidence levels

Every R1 row carries one level; `summary.json` reports each level's weakest verdict.

| Level | Rows | Pinned container | VPS emulation |
|---|---|---|---|
| 1 Source identity | `ID-upstream`, `ID-fork-preserved`, `ID-tool-*` (4), `ID-tool-clean`, `ID-upstream-restored` | PASS | PASS |
| 2 Dependency identity | `ID-dependencies`, `ID-lockfiles` | PASS | PASS |
| 3 Toolchain identity | `ID-toolchain` (Lean), `ID-rust-toolchain` | PASS | PASS |
| 4 Build provenance | `ID-nanoda-provenance`, `ID-oxilean-provenance`, `ID-build-record`, `ID-build-environment` | PASS | FAIL (`ID-build-environment`: libgcc-11-dev) |
| 5 Executable byte identity | `ID-nanoda-build`, `ID-oxilean-build` | PASS | FAIL (both) |
| 6 Exported proof-object identity | `ID-goal-export` (the 3,072-record export equals 001A's), `N11-truncated-export` | PASS | PASS |
| 7 Independent kernel acceptance | `IND-*` (4), `N02/N03/N07-sdk-gate`, `N06-independent`, `N09`, `N10`, `CAND-ingredients` | PASS | INCONCLUSIVE (all 11) |
| 8 Statement correspondence | `STMT-inventory`, `STMT-no-admissions`, `STMT-meaning-digests`, `N08-tampered-statement` | PASS | PASS |

Lean's own gate, the RLT kernel and the computation rows sit outside this chain and keep their 001A layers.

**Gating.** A level-7 row is PASS only when every kernel it uses has established identity: levels 3, 4 and 5 all hold for that kernel, and the R1 build record describes it. A kernel that ran without established identity gives INCONCLUSIVE when its result matched, FAIL when it did not; a kernel the SDK refuses gives BLOCKED. The ELF diagnosis in `diagnostics.json` explains a byte mismatch (for the VPS emulation: only `.comment` and the build ID differ) and changes no verdict.

The SDK checks are used unchanged. R1 adds three checks the SDK leaves out: the executable's bytes against the registered digest (the SDK compares only against the local provenance), refusal of a Nanoda build without a build record (the SDK offers it as "unidentified"), and refusal of a comparison from which `compare_engines` dropped an unavailable engine.

## R6. Acceptance behaviour

- Every check sits in a section; a missing dependency turns that section's rows into BLOCKED, an unexpected error into INCONCLUSIVE (the traceback goes to `errors.log`), and any row never reached into NOT_RUN. `results.jsonl` and `summary.json` are always written, also when the work directory is missing (exit 2, all 58 rows BLOCKED with the reason).
- Exit codes: 0 every check ran and passed apart from the registered BLOCKED rows; 1 some FAIL or INCONCLUSIVE; 3 nothing failed but checks that should have run did not; 2 could not start.
- Replayed on the exact VPS failure (001A procedure in the VPS emulation, OxiLean built with 1.100.0), R1 acceptance writes all 58 rows without a traceback: 37 PASS; 6 FAIL (both executables, `ID-rust-toolchain`, `ID-oxilean-provenance`, `ID-build-record`, `ID-build-environment`); 14 BLOCKED (the 11 kernel rows, because the SDK refuses OxiLean, and the 3 registered); 1 NOT_RUN (`LEAN-fresh-replay`, not requested); exit 1 (`evidence/vps-emulation-001a-procedure/r1-acceptance-same-tree`).

## R7. Negative controls

All 16 negative-control rows of 001A are kept and still PASS, with the same observations as in 001A: the six upstream-gate controls `N01`–`N06`, `N08-tampered-statement`, the eight independent-kernel and SDK-gate controls (`N02/N03/N07-sdk-gate`, `N06-independent`, `N09`, `N10`, `N11`) and `RLT-negative`, `RLT-language-boundary`.

[`controls_r1.py`](research/rlt-leanqec-contrib-001a-r1/scripts/controls_r1.py) adds build-identity controls. Each alters a copy of a real build and runs the code acceptance runs; a control passes only when the registered row fails for the registered reason and every other identity row still passes.

| Control | Defect | Detected by, for this reason |
|---|---|---|
| PC-R00 | none (positive control) | all identity rows PASS, identity established for both kernels |
| NC-R01a | OxiLean provenance says Rust 1.100.0 | `ID-rust-toolchain`; `ID-oxilean-provenance`: "differs from the SDK pins on ['rust_toolchain']" |
| NC-R01b | only Rust 1.100.0 reachable | `bootstrap-r1.sh` exits 65 before building: "rustc reports 'rustc 1.100.0 …'" |
| NC-R02 | OxiLean bytes altered, its own records updated to match | `ID-oxilean-build` alone |
| NC-R03a/b/c | OxiLean provenance names another commit; Nanoda record names another harness; Nanoda record deleted | `ID-oxilean-provenance`; `ID-nanoda-provenance` "differs from the pins … ['harness_sha256']"; `ID-nanoda-provenance` "unidentified" |
| NC-R04a/b | OxiLean `Cargo.lock` altered; provenance records another lockfile | `ID-lockfiles` on that file alone; `ID-oxilean-provenance` "['cargo_lock_sha256']" |
| NC-R05a/b/c | registered executables without an R1 build record (an earlier bootstrap); executable swapped after the build; bootstrap pointed at a used directory | `ID-build-record` "not built by bootstrap-r1.sh"; "differs from the one recorded at build time"; exit 65 "is not empty" |
| NC-R06 | Nanoda absent | kernel row BLOCKED without running; exit code 3 |
| NC-R07a/b/c | build record of a GCC 11.4.0 C runtime; Nanoda carrying the GCC 11.4.0 string | `ID-build-environment` naming `crtbeginS.o`; `ID-nanoda-build`; diagnosis names `.comment` and GCC 11.4.0 |
| NC-R08 | every kernel result as expected, Nanoda bytes not registered | kernel row INCONCLUSIVE with `executable_identity: NOT_ESTABLISHED`; not accepted; exit 1 |

Result in both pinned-container runs: **17 of 17 detected** (`evidence/noble-*/controls/`).

## VPS replay (R8)

Run as your normal user, in new directories. Nothing here upgrades the OS, installs a Rust toolchain or changes your Rust default; `~/leanqec-001a` and `~/leanqec-001a-out` are not touched.

**Prerequisites.** Docker Engine usable by your user (`docker run hello-world` works without sudo), or Podman with `export RLT_R1_ENGINE=podman`. If neither is installed, installing `docker.io` (`sudo apt-get install docker.io` and adding yourself to the `docker` group) is a package install, not an OS upgrade, and is your decision. Route B also needs what 001A needed: git, Python ≥ 3.10, elan, and Rust 1.97.0 installed alongside your default (it is, per your report). About 25 GB free disk (image 5 GB, each run about 4 GB, Mathlib download), 8 GB RAM (largest single process 5.1 GiB, the N06 control). Network to GitHub, crates.io, snapshot.ubuntu.com, static.rust-lang.org, releases.lean-lang.org, the Mathlib cache and Docker Hub. Expected time on a 2-core machine: image 5–10 min, Route A 20–25 min, Route B 20–25 min.

```sh
# 0. Record the machine (changes nothing)
mkdir ~/leanqec-001a-r1-logs && { uname -a; cat /etc/os-release; rustup toolchain list; rustc -V; cargo -V; ld --version | head -1; gcc --version | head -1; ldd --version | head -1; docker --version; df -h ~; free -g; nproc; } > ~/leanqec-001a-r1-logs/machine.txt 2>&1

# 1. Fresh checkout of this branch, evidence verified
git clone https://github.com/thinkthoughts/leanqec-contributions ~/leanqec-001a-r1-repo
cd ~/leanqec-001a-r1-repo && git checkout rlt-leanqec-contrib-001a-r1
git log -1 --format=%H | tee ~/leanqec-001a-r1-logs/commit.txt
sha256sum -c research/rlt-leanqec-contrib-001/SHA256SUMS     | tail -1
sha256sum -c research/rlt-leanqec-contrib-001a-r1/SHA256SUMS | tail -1
S=research/rlt-leanqec-contrib-001a-r1/scripts

# 2. Route A: the pinned container (expected to reproduce the registered digests)
#    If Docker Hub refuses with a rate limit, first:  export RLT_R1_BASE=mirror.gcr.io/library/ubuntu@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
bash $S/container.sh image 2>&1 | tee ~/leanqec-001a-r1-logs/image.log
bash $S/container.sh run ~/leanqec-001a-r1-run ~/leanqec-001a-r1-out --fresh-kernel 2>&1 | tee ~/leanqec-001a-r1-logs/route-a.log; echo "route A exit ${PIPESTATUS[0]}"

# 3. Route B: your host, Rust 1.97.0 enforced (expected: identity FAIL, kernel rows INCONCLUSIVE, exit 1)
bash $S/bootstrap-r1.sh ~/leanqec-001a-r1-host 2>&1 | tee ~/leanqec-001a-r1-logs/route-b-bootstrap.log
bash $S/acceptance-r1.sh ~/leanqec-001a-r1-host ~/leanqec-001a-r1-host-out --fresh-kernel 2>&1 | tee ~/leanqec-001a-r1-logs/route-b.log; echo "route B exit ${PIPESTATUS[0]}"

# 4. Compare with the registered baseline
E=research/rlt-leanqec-contrib-001a-r1/evidence/noble-B
for f in results.jsonl inventory.csv summary.json comparison-001a.json controls/controls-r1.jsonl; do cmp -s $E/$f ~/leanqec-001a-r1-out/$f && echo "A identical: $f" || echo "A DIFFERS: $f"; done
cmp -s research/rlt-leanqec-contrib-001/inventory.csv ~/leanqec-001a-r1-host-out/inventory.csv && echo "B inventory identical to 001A" || echo "B inventory DIFFERS"
grep -h '"id": "ID-\(nanoda\|oxilean\)-build"' ~/leanqec-001a-r1-out/results.jsonl ~/leanqec-001a-r1-host-out/results.jsonl | python3 -c 'import sys,json; [print(r["id"], r["verdict"], r["observed"]) for r in map(json.loads, sys.stdin)]'
python3 -c 'import json,sys; [print(p, json.load(open(p))["verdicts"]) for p in sys.argv[1:]]' ~/leanqec-001a-r1-out/summary.json ~/leanqec-001a-r1-host-out/summary.json

# 5. Package the evidence and bring it back
tar czf ~/leanqec-001a-r1-vps-evidence.tgz -C ~ leanqec-001a-r1-logs leanqec-001a-r1-out leanqec-001a-r1-host-out
sha256sum ~/leanqec-001a-r1-vps-evidence.tgz
```

**Reading the outcome.** Route A succeeds if step 4 prints `A identical` five times and the route exits 0. Any `A DIFFERS` is a new discrepancy: send the archive. Route B is expected to exit 1 with `ID-nanoda-build` `ddd38910…`, `ID-oxilean-build` `47b474c3…` (the emulation's prediction), `ID-build-environment` naming `libgcc-11-dev`, every level-7 row INCONCLUSIVE, and `inventory.csv` identical to 001A. Route B exits 65 without building if `~/.cargo/config.toml` exists: move it aside for the run or skip Route B.

## Trust boundaries and assumptions

- **Shared exporter.** OxiLean and Nanoda read the same `lean4export` output. Their agreement covers the exported bytes; `lean4export`'s faithfulness to the compiled modules stays assumed, as in 001A. `ID-goal-export` adds that the export is byte-identical to 001A's.
- **Mathlib** arrives as a compiled cache; `leanchecker --fresh` rechecks it; its match to source rests on the cache service.
- **Pinned container inputs** rest on Docker Hub (or a mirror) serving the base image by digest, the Ubuntu snapshot service and its archive signing key, rustup's signed channel manifests, the elan release asset, and the Lean release server. A different snapshot date or base image is a different environment.
- **Not independent.** The 001A machine and this R1 machine are the same class of Anthropic sandbox, and the same agent wrote both. The container runs and the VPS emulation show determinism and explain the failure; independence comes only from the VPS replay.
- **The registered digests are environment-bound.** They reproduce only with the 24.04.1 GCC runtime. Reproducing them elsewhere needs the container; a host build differs in `.comment` even when every loadable section is identical. R1 reports such a build as a failed byte-identity check with a diagnosis, never as a pass.
- **The RLT kernel executable** is identified by source commit only (no path remapping in its build).

## Companion repositories: proposed changes, not applied

| Repository | Change | Why |
|---|---|---|
| `thinkthoughts/oxilean` `rlt-oxi-001/baseline.sh` | export `RUSTUP_TOOLCHAIN=1.97.0` and check `rustc -V`, as `rlt-rv/backends/nanoda/build.sh` does | root cause 1 |
| `thinkthoughts/rlt-rv` SDK | record the C runtime package (or the `.comment` strings) in both build provenances; let `compare_engines` refuse instead of dropping an unavailable engine; make an unidentified Nanoda unavailable for `variant="pinned"`; compare OxiLean bytes with `OXILEAN_REFERENCE_EXECUTABLE_SHA256` | R5 gaps R1 works around |
| `thinkthoughts/rlt` | build with `--remap-path-prefix` for the checkout and Cargo home | byte-stable RLT kernel executable |

## Recommendation on 001B

**001B can proceed, with one condition.** Build and accept inside the R1 container (or with `bootstrap-r1.sh` + `acceptance-r1.sh`), rather than the 001A scripts, which take whatever Rust toolchain the machine defaults to. The mathematical layer is unaffected: the statements, their meaning digests and the 3,072-record export are the same as in 001A, and nothing in the failure touched a proof or a statement. What stays open is cross-machine independence. If 001B's acceptance should count as independently reproduced, run the VPS replay above first; if Route A on the VPS gives `A DIFFERS`, stop and investigate before 001B relies on these kernels.

## Attribution

Statements and gate: the VerifiedQC authors (Apache 2.0). Kernels: Nanoda (ammkrn), OxiLean (cool-japan). Independent RLT research; no upstream pull request or contact. Scripts, container and this report were written by Claude (Anthropic) under the direction of Dan Hawkley, following the [RLT research policy](https://github.com/thinkthoughts/rlt/blob/main/POLICY.md).
