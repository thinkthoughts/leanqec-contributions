# RLT-LEANQEC-CONTRIB-001 evidence

Report: [RLT-LEANQEC-CONTRIB-001A.md](../../RLT-LEANQEC-CONTRIB-001A.md), including the reproduction commands.

| Path | Content |
|---|---|
| `manifest.json` | pinned upstream commit and file digests, Lean, 16 Lake packages, verification tools |
| `scripts/bootstrap.sh` | fetch and build everything at those pins (network) |
| `scripts/acceptance.sh`, `scripts/accept.py` | the acceptance run (offline) |
| `scripts/measure.py` | exit status, wall time, CPU time and peak memory of one command |
| `fixtures/positive`, `fixtures/boundary` | kernel-checked control theorems; no starter goal is proved |
| `fixtures/negative` | controls that must be rejected; some contain `sorry` or an `axiom` on purpose |
| `results.jsonl`, `summary.json` | one row per check; totals |
| `inventory.csv` | the 16 starter goals: closure size, axioms, per-kernel outcome, meaning digest |
| `measurements.jsonl`, `bootstrap-measurements.jsonl`, `toolchain.txt` | runtime, memory, tool versions (these vary by machine) |
| `logs/` | command logs, with local paths replaced by `$WORK`, `$REPO`, `$HOME`; commands that print nothing have no file here |
| `SHA256SUMS` | digests of all evidence; run `sha256sum -c` from the repository root |

`results.jsonl`, `inventory.csv` and `summary.json` hold no timings or paths, so a replay reproduces them byte for byte.
