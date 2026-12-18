# R1 evidence runs

All runs on 2026-12-18 (UTC) on one Anthropic sandbox (Ubuntu 24.04.5, 2 cores, 8 GB, kernel 6.18), each in a
new empty directory with its own Cargo home and Mathlib download. Code: commit `5f5154f`; the build-identity
controls in each `controls/` were run again afterwards with commit `92db095` (scratch paths removed from the
output, and negatives reported BLOCKED when the positive control fails). The in-run controls from `5f5154f` are
kept in `controls-at-5f5154f/`: 17 of 17 detected in `noble-B` and `noble-C`.

| Directory | Environment | Procedure | Outcome |
|---|---|---|---|
| `noble-B` | registered R1 image (`container/Dockerfile`, default arguments) | `container.sh run … --fresh-kernel` | 55 PASS, 0 FAIL, 3 BLOCKED (registered), exit 0; both registered executable digests; controls 17/17 |
| `noble-C` | same image, second clean run | same | byte-identical `results.jsonl`, `inventory.csv`, `summary.json`, `comparison-001a.json`, `controls/controls-r1.jsonl` |
| `vps-emulation-r1` | `jammy-emulation` image: Ubuntu 22.04, GCC 11.4.0, GNU ld 2.38, glibc 2.35 | `RLT_R1_TAG=rlt-leanqec-r1:jammy-emulation container.sh run … --fresh-kernel` (Rust 1.97.0 enforced) | 41 PASS, 3 FAIL, 11 INCONCLUSIVE, 3 BLOCKED, exit 1; Nanoda `ddd38910…` (= VPS), OxiLean `47b474c3…`; controls BLOCKED behind a failed positive control |
| `vps-emulation-001a-procedure/001a-acceptance` | `jammy-emulation`, default Rust set to 1.100.0 as on the VPS | 001A `bootstrap.sh` and `acceptance.sh --fresh-kernel` from commit `6bc9705`, unchanged | reproduces the VPS failure: Nanoda `ddd38910…`, OxiLean `464c463a…` (both = VPS), `FAIL ID-nanoda-build`, then the same `MissingDependency` traceback, exit 1, no `results.jsonl` |
| `vps-emulation-001a-procedure/r1-acceptance-same-tree` | same work tree | `acceptance-r1.sh` (no `--fresh-kernel`) | no traceback: 37 PASS, 6 FAIL, 14 BLOCKED, 1 NOT_RUN, exit 1, all 58 rows written |

The `jammy-emulation` image was built with
`--build-arg BASE=ubuntu:22.04@sha256:f8094bc50f643efc04935a4bc01e4050c7e117cfaefc6653c8215aa876f7762f --build-arg APT_SNAPSHOT=20261217T000000Z`;
its record is in `vps-emulation-r1/container/` and `vps-emulation-001a-procedure/image-inspect.json`. For the
001A-procedure run the container ran as root, installed Rust 1.100.0 inside the container with
`rustup toolchain install 1.100.0 --profile minimal`, made it the container's default, and unset `RUSTUP_TOOLCHAIN`
(see `001a-acceptance/toolchains.txt`).

`run-status.json` in the first three directories records the exits of the original run, including its in-run controls.
