# RLT-LEANQEC-CONTRIB-001 — Bounded formal proof contribution to the LeanQEC Zoo

**Status:** ROADMAP / NOT_RUN (December 15, 2026)  
**Fork:** https://github.com/thinkthoughts/leanqec-contributions  
**Upstream:** https://github.com/VerifiedQC/leanqec-contributions  
**Source baseline:** `357574e7a7c98ccbf3476e774c7e5091009bd9de` (`main`, before this roadmap)  
**Planned work branch:** `rlt-leanqec-contrib-001`

## Scope

This repository publishes fixed Lean propositions for contributors. Unlike the Lean-QEC core audit, the immediate objective is one specific, readable, independently kernel-checked mathematical contribution that meets the upstream mission statement. A proof that builds is not by itself a verification of every informal code claim.

**Boundaries and recorded facts:** The pinned lean-toolchain is Lean 4.30.0. Upstream requires the starter statements remain unchanged, forbids `sorry`, `admit`, `native_decide` and new axioms, requests `#print axioms`, and audits only `propext`, `Classical.choice` and `Quot.sound`. The normal verification script runs `lake build`, `scripts/CheckAxioms.lean` and `leanchecker`. No mission or proof has yet been completed by RLT here.

## Entry points

- [`README.md`](https://github.com/thinkthoughts/leanqec-contributions/blob/357574e7a7c98ccbf3476e774c7e5091009bd9de/README.md)
- [`LeanQECContrib.lean`](https://github.com/thinkthoughts/leanqec-contributions/blob/357574e7a7c98ccbf3476e774c7e5091009bd9de/LeanQECContrib.lean)
- [`lean-toolchain`](https://github.com/thinkthoughts/leanqec-contributions/blob/357574e7a7c98ccbf3476e774c7e5091009bd9de/lean-toolchain)
- [`lakefile.toml`](https://github.com/thinkthoughts/leanqec-contributions/blob/357574e7a7c98ccbf3476e774c7e5091009bd9de/lakefile.toml)
- [`scripts/check-submissions.sh`](https://github.com/thinkthoughts/leanqec-contributions/blob/357574e7a7c98ccbf3476e774c7e5091009bd9de/scripts/check-submissions.sh)
- [`scripts/CheckAxioms.lean`](https://github.com/thinkthoughts/leanqec-contributions/blob/357574e7a7c98ccbf3476e774c7e5091009bd9de/scripts/CheckAxioms.lean)

## Milestones

### RLT-LEANQEC-CONTRIB-001-001A — Baseline and mission selection

Pin source, toolchain and Mathlib dependencies. In a fresh clone, obtain the narrowly scoped Mathlib cache, run `lake build LeanQECContrib` and `bash scripts/check-submissions.sh`, recording all results. Inventory unchanged goal statements, then choose one tractable open mission by reviewing upstream status so we avoid duplicating an accepted proof.

**Acceptance gate:** record the exact inputs, commands and outcome; if blocked or inconclusive, preserve that classification.

### RLT-LEANQEC-CONTRIB-001-001B — First candidate proof

Start with `IcebergOrthogonalityGoal` (even-length all-ones rows multiply to zero over ZMod 2) as a bounded entry point; if already covered upstream, select a distinct open goal such as `HypergraphProductOrthogonalityGoal`, after checking existing upstream submissions. Keep the upstream `Prop` definition unchanged and implement any solution under `submissions/` in a dedicated fork branch.

**Acceptance gate:** record the exact inputs, commands and outcome; if blocked or inconclusive, preserve that classification.

### RLT-LEANQEC-CONTRIB-001-001C — Independent adversarial verification

Build and run the upstream axiom and `leanchecker` gates; record the theorem's exact type, dependencies and `#print axioms`. Try small boundary and negative-control modifications (e.g., odd length or altered assumptions) as separate rejected fixtures, making clear which statements are truly false versus outside the original domain.

**Acceptance gate:** record the exact inputs, commands and outcome; if blocked or inconclusive, preserve that classification.

### RLT-LEANQEC-CONTRIB-001-001D — RLT correspondence package

Explain, for the chosen construction, the mathematical reading, formal statement, proved relationship and physical artifacts. Include a one-page reviewer summary, exact commands, pinned versions, independent kernel counts and verbatim disagreement list. Do not overclaim code distance if only commutation is shown.

**Acceptance gate:** record the exact inputs, commands and outcome; if blocked or inconclusive, preserve that classification.

### RLT-LEANQEC-CONTRIB-001-001E — Upstream handoff

After passing locally, prepare a minimal upstream PR that contains the unchanged goal and valid proof, with provenance and test commands. Opening the PR is a separate decision; no upstream changes are authorized by this roadmap.

**Acceptance gate:** record the exact inputs, commands and outcome; if blocked or inconclusive, preserve that classification.

## RLT evaluation contract

Use four layers: **convention** (model, definitions, assumptions), **written expression** (exact Lean statement or code/fixture), **proved relationship** (kernel-checked theorem and explicit trust basis), and **physical record** (pinned toolchains, source and certificate hashes, commands, logs, artifacts). Keep the independent proof result separate from the claim that the formalization faithfully represents its source mathematics.

Verdicts: **PASS**, **FAIL**, **BLOCKED**, **INCONCLUSIVE**, **NOT_RUN**. Separately track successful compilation, kernel replay, independent checker replay, statement correspondence, and upstream acceptance. A second checker unsupported for a theorem is BLOCKED, not PASS.

## Planned evidence layout

```text
research/rlt-leanqec-contrib-001/
  README.md
  manifest.json
  toolchain.txt
  inventory.csv
  examples/
  lean/
  logs/
  results.jsonl
  SHA256SUMS
  REPORT.md
```

A reviewer-facing REPORT.md must begin with pinned commit/toolchains, verdict rules, per-kernel counts, and the disagreement list quoted as-is. Record negative controls and unsupported declarations explicitly. This is a proposed tree, not created in this change.

## Attribution and communication

Upstream work belongs to the VerifiedQC authors and contributors. Preserve their statements, license and acknowledgements. Publishing RLT assessments does not mean upstream endorsement. No proof, benchmark result, defect or acceptance is claimed here.


## Immediate action

Reproduce the upstream proof-checking gates, then check whether the Iceberg orthogonality lemma remains an unclaimed contribution before writing a proof.
