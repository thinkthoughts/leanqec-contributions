# RLT-LEANQEC-CONTRIB-001A-R1 evidence

Report: [RLT-LEANQEC-CONTRIB-001A-R1.md](../../RLT-LEANQEC-CONTRIB-001A-R1.md). The 001A evidence in
[`../rlt-leanqec-contrib-001/`](../rlt-leanqec-contrib-001/) is unchanged; R1 imports its acceptance helpers and
calls its bootstrap.

| Path | Content |
|---|---|
| `registry.json` | reference build environment, lockfile digests, the 001A executable digests (cited, unchanged), section digests used for diagnosis, the VPS digests (observed, never accepted) |
| `container/Dockerfile` | the pinned build and acceptance environment: base image by digest, Ubuntu packages by archive snapshot, rustup-init and elan by SHA-256, Rust 1.97.0, Lean 4.30.0 |
| `scripts/container.sh` | builds that image and runs bootstrap, acceptance and controls inside it |
| `scripts/bootstrap-r1.sh` | the 001A bootstrap with Rust 1.97.0 enforced, output-changing variables removed, a fresh work directory required, and `r1-build-record.json` written |
| `scripts/acceptance-r1.sh`, `scripts/accept_r1.py` | the acceptance run: every 001A check, identity split into eight evidence levels, kernel rows gated on executable identity, no uncaught exception |
| `scripts/controls_r1.py` | 17 build-identity controls (1 positive, 16 negative) |
| `scripts/r1lib.py` | identity, environment and gating rules shared by the two programs above |
| `experiments/` | root-cause experiments: 14 controlled builds, their digests and ELF section comparisons |
| `evidence/` | one directory per acceptance run (see the report for which run is which) |
| `vps-failure/` | the independent VPS failure as reported, kept as evidence |
| `SHA256SUMS` | digests of every file above; run `sha256sum -c` from the repository root |

Deterministic files of a run (`results.jsonl`, `inventory.csv`, `summary.json`, `comparison-001a.json`,
`controls/controls-r1.jsonl`) hold no timings and no host paths. `diagnostics.json`, `r1-build-record.json`,
`measurements.jsonl` and `logs/` describe the machine and vary.
