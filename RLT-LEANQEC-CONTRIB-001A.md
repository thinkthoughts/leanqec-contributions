# RLT-LEANQEC-CONTRIB-001A: independent baseline and candidate selection

**Status:** baseline established, 2026-12-17. Awaiting independent replay on a second machine.
**Branch:** `rlt-leanqec-contrib-001a`, from fork `main` at `5f79bfe`. All 10 upstream files are byte-identical to upstream.
**Upstream:** [VerifiedQC/leanqec-contributions](https://github.com/VerifiedQC/leanqec-contributions) at `357574e7a7c98ccbf3476e774c7e5091009bd9de` (still upstream's `main` on 2026-12-17).
**Toolchain:** Lean 4.30.0 (`d024af0`), Mathlib `c5ea003` (v4.30.0), Lean-QEC `3ecc502`. All 16 Lake packages are pinned in [`manifest.json`](research/rlt-leanqec-contrib-001/manifest.json).

## Result

| | Count | Rows |
|---|---|---|
| PASS | 46 | includes 16 negative controls, each rejected or detected for its registered reason |
| FAIL, INCONCLUSIVE, NOT_RUN | 0 | |
| BLOCKED | 3 | `RLT-goals`, `RLT-lean-import`, `CATALOGUE-status` |

**Starter goals proved: 0 of 16.** Proofs belong to Phase 001B. What 001A establishes is that the statements are pinned, the upstream gate reproduces, and a future proof can be checked by two kernels independent of Lean's.

**Per-kernel counts** on the dependency closure of the 16 goal statements (3,072 records, one shared export):

| Kernel | PASS | FAIL | Other |
|---|---|---|---|
| OxiLean 0.1.7 | 3,072 | 0 | 0 |
| Nanoda `7aa17cf` (pinned variant) | 3,072 | 0 | 0 |
| Lean 4.30.0 `leanchecker --fresh` | starter module and every import replayed, exit 0 | | |

**Disagreements between kernels:** none.

**Recommended for 001B:** `LeanQECContrib.ClosedWalkVertexParityGoal` ([reasons](#candidate-for-phase-001b)).

## What each layer establishes

| Layer | Content here | Evidence |
|---|---|---|
| Original mathematical statement | The informal claim in upstream's docstrings and README, e.g. "a face check and a vertex check overlap in an even number of edges" | Read and compared by hand; one scope note [below](#scope-note-on-the-recommended-goal) |
| Lean formalization | 16 definitions of type `Prop`. Each has a registered `meaning_sha256` covering the goal and every definition under it | `STMT-*`, [`inventory.csv`](research/rlt-leanqec-contrib-001/inventory.csv) |
| Kernel-checked proof | 8 control theorems: 2 finite instances and 6 boundary facts. They rest only on `propext`, `Classical.choice`, `Quot.sound` | `POS-*`, `BND-*`, `IND-*` |
| Computational evidence | Exhaustive search of the recommended goal for `r ≤ 6`, `\|V\| ≤ 4`: 4,758 cases, 0 counterexamples. Dropping its hypothesis gives 5,462 counterexamples in 20,616 further cases | `COMP-closed-walk`. Finite cases only |

## Objectives

**1. Pins and requirements.** The upstream requirements are: statements unchanged; no `sorry`, `admit`, `native_decide` or new axioms; `#print axioms` in each submission; warnings treated as errors; a kernel replay. All are recorded in the manifest or exercised by a control.

**2. Upstream acceptance environment.** `lake build LeanQECContrib` and the unmodified `scripts/check-submissions.sh` both exit 0. The starter kit holds definitions only, so this acceptance concerns well-formed statements.

**3. Contribution tasks.** See [the candidate section](#candidate-for-phase-001b).

**4. RLT kernel and RLT-RV.**

| Component | Verdict | Finding |
|---|---|---|
| RLT-RV export reader, engine comparison, export controls | PASS | Read Lean 4.30.0 exports (format 3.1.0) unchanged |
| RLT SDK `OxiLean.verify` gate | PASS | Accepts the positive controls as `VERIFIED_PASS`; returns `NOT_ESTABLISHED` for a forbidden axiom, a look-alike statement and a missing target |
| RLT kernel on arithmetic behind the goals | PASS | Verifies `1 + 1 + 1 + 1 = 2 × 2` and `3 + 3 = 3 × 2`. Verifies `∀n. ∃k. n + n = k × 2` **under the assumption** `∀x. 0 + x = x`, which takes induction and lies beyond Robinson's Q |
| RLT kernel on the goals themselves | BLOCKED | Its language has one sort, the natural numbers. The goals need matrices, `ZMod 2`, finite sets, cardinality or graphs |
| RLT kernel on Lean proof terms | BLOCKED | RLT has no importer for Lean's type theory. That role belongs to OxiLean and Nanoda, through RLT-RV |

**5. Independent kernel checking is available.** `lean4export` has a `v4.30.0` tag emitting the format both kernels read. Both kernel builds reproduced their registered executable digests byte for byte.

**6. Reproducible acceptance.** See [Reproduce](#reproduce).

## Negative controls

| Control | Defect | Caught by |
|---|---|---|
| N01 | `sorry` | upstream build |
| N02 | `sorry` with its warning silenced | upstream axiom audit; SDK gate |
| N03 | new axiom behind a helper lemma | upstream axiom audit; SDK gate |
| N04 | `native_decide` | upstream axiom audit |
| N05 | false statement: odd row length | upstream build (`decide` proves it false) |
| N06 | false statement, ill-typed proof added with Lean's kernel check switched off | upstream `leanchecker`; OxiLean; Nanoda |
| N07 | valid proof of a weaker look-alike statement | SDK statement digest |
| N08 | starter statement weakened in place (`2 ≤ m` to `3 ≤ m`) | RLT source pin; meaning digest of exactly that goal |
| N09 | one theorem given another's proof inside the export | OxiLean; Nanoda |
| N10 | export of a name that does not exist | SDK target check |
| N11 | truncated export | RLT-RV reader |
| RLT | odd count stated as even; matrix statement | RLT kernel (`NOT_VERIFIED`); RLT parser |

N01 to N03 contain `sorry` or an `axiom` on purpose. All fixtures live under `research/`, outside every Lake target and outside `submissions/`.

**Scope of the upstream gate.** N07 and N08 pass `check-submissions.sh`. This matches upstream's README, which says a green check leaves the theorem statement to review. For 001B, RLT's digest check covers that part mechanically.

**Boundary facts, all kernel-checked** ([`Boundary.lean`](research/rlt-leanqec-contrib-001/fixtures/boundary/Boundary.lean)):

| Altered statement | Classification |
|---|---|
| All-ones row of odd length 3 is self-orthogonal | false |
| Closed-walk parity without "consecutive vertices differ" | false (constant walk of length 1) |
| Connected-edge parity without connectedness | false (two isolated vertices) |
| Iceberg orthogonality at `m = 1` | outside the stated domain, and true |
| Closed-walk parity at `r = 1` | vacuous: the hypothesis is unsatisfiable |

## Candidate for Phase 001B

**`LeanQECContrib.ClosedWalkVertexParityGoal`**: a closed walk whose consecutive vertices differ has an even number of steps at each vertex.

- **Substance.** It is the reason vertex checks and face checks commute for a surface code on any tessellation, and it holds for every vertex type and every length.
- **Size.** The expected proof is a counting argument. Steps leaving `w` and steps entering `w` are disjoint sets, and `i ↦ i + 1` matches them one to one. The proof itself is untested.
- **Checkability.** The six Mathlib lemmas such an argument would use replay in both independent kernels (3,733 records).
- **Controls ready.** Its hypothesis is necessary, shown by a kernel-checked counterexample.
- **RLT link.** Its arithmetic core, `n + n = k × 2`, is the conditional result above.

| Alternative | Assessment |
|---|---|
| `IcebergOrthogonalityGoal` | The roadmap's suggested start, and the easiest. Its content is `2m = 0` in `ZMod 2`. A good fallback, or a warm-up for the pipeline |
| `HypergraphProductOrthogonalityGoal` | Substantial, with public prior art: `hgp_orthogonal` in [QCL-SUAT/QECCertificates](https://github.com/QCL-SUAT/QECCertificates) `3a9cda5` (Lean 4.34.0) proves orthogonality for arbitrary binary matrices, using its own definitions |
| `RotatedOrthogonalityGoal` | Substantial and useful, with a longer case analysis. Suits a later phase |
| `ConnectedEdgeParityGoal` | Short induction along a walk. A sound second choice |

This departs from the roadmap's "start with Iceberg". The request for 001A asked for a mathematically substantive candidate, and the choice is yours to confirm.

**Prior art found for the recommended goal:** Mathlib's `SimpleGraph.Walk.IsTrail.even_countP_edges_iff` is a relative. It concerns trails in a simple graph, which repeat no edge; the goal allows repeated and backtracking steps. A text search of QECCertificates and lean-pool found no version of the goal.

### Scope note on the recommended goal

The goal counts **steps**, while upstream's docstring speaks of **edges**. The two agree when a face walk uses each edge at most once. A walk `0, 1, 0` satisfies the hypothesis and has 2 steps at vertex 0 along 1 undirected edge (kernel-checked in `closedWalk_counts_steps_not_edges`). With matrix entries taken as multiplicities mod 2, the doubled edge cancels and commutation still holds. 001B should state this reading beside the theorem.

## Runtime and memory

Intel Xeon 2.10 GHz, 2 cores, 8 GB RAM, Ubuntu 24.04. Full list: [`measurements.jsonl`](research/rlt-leanqec-contrib-001/measurements.jsonl).

| Step | Wall time | CPU time | Largest process |
|---|---|---|---|
| Mathlib cache (download already on disk) | 93.4 s | 108.0 s | 965 MiB |
| Build RLT kernel | 30.0 s | 55.9 s | 395 MiB |
| Build Nanoda | 20.4 s | 35.0 s | 326 MiB |
| Build OxiLean | 49.3 s | 51.4 s | 986 MiB |
| `lake build LeanQECContrib` | 6.0 s | 5.2 s | 2.48 GiB |
| `check-submissions.sh` on the starter kit | 11.9 s | 11.5 s | 4.13 GiB |
| `leanchecker --fresh` | 297.6 s | 295.1 s | 2.56 GiB |
| Export 16 goal statements | 5.7 s | 4.0 s | 2.40 GiB |
| OxiLean, 3,072 records | 1.2 s | 1.1 s | 32 MiB |
| Nanoda, 3,072 records | 0.4 s | 0.4 s | 18 MiB |

The first, uncached Mathlib download took 125.9 s. The heaviest step was `N06_KernelBypass`, at 4.48 GiB.

"Largest process" is the peak resident memory of the biggest single process. Memory-mapped `.olean` files count toward it.

## Unresolved gaps

1. **Independent replay is pending.** Developer run and replay used one machine and one author session, so they show determinism. Independence needs the VPS.
2. **Catalogue status is BLOCKED.** The LeanQEC Zoo mission page was unreachable from here. Repository evidence shows no submissions: upstream has no `submissions/` directory, and its four pull requests are maintainer changes to goals and docs. Please check the [mission page](https://verifiedqc.github.io/leanqec-prove2me/missions.html) before 001B.
3. **Mathlib arrives as a compiled cache.** `leanchecker --fresh` rechecks the proofs inside those files. Their match to Mathlib's source rests on the cache service.
4. **The independent kernels share one exporter.** Agreement covers the exported bytes; `lean4export`'s faithfulness to the compiled module stays a trust assumption.
5. **`lean4export` exits 0 for an unknown name**, printing a panic message only. Any later script must test that its targets are present, as N10 does.
6. **RLT kernel coverage stops at arithmetic.** An unconditional parity core would need an induction principle in RLT.

## Corrections made during development

The first full run had three FAIL rows. All three were wrong expectations in the new acceptance program, and each was diagnosed before the expectation changed:

- Lean generates two `NeZero` helper theorems inside goal definitions, where zero theorems had been registered.
- The N09 export had a forward reference, so both kernels refused the file before checking. The donor proof now precedes its use, and both kernels reject it as a proof.
- The RLT SDK reports an unreadable statement as `EXECUTION_ERROR`, where `INVALID_REQUEST` had been registered.

Drafts of N05, N06 and one boundary theorem also failed on a typing slip in the fixture. Controls therefore match on the diagnostic as well as the exit code.

## Reproduce

```sh
git clone https://github.com/thinkthoughts/leanqec-contributions && cd leanqec-contributions
git checkout rlt-leanqec-contrib-001a
sha256sum -c research/rlt-leanqec-contrib-001/SHA256SUMS

R=research/rlt-leanqec-contrib-001
bash $R/scripts/bootstrap.sh  ~/leanqec-001a                                   # network; about 4 minutes
bash $R/scripts/acceptance.sh ~/leanqec-001a ~/leanqec-001a-out --fresh-kernel # offline; about 10 minutes

for f in results.jsonl inventory.csv summary.json; do cmp $R/$f ~/leanqec-001a-out/$f; done
```

Requirements: Linux x86_64, git, Python 3.10+, [elan](https://github.com/leanprover/elan), [rustup](https://rustup.rs), 8 GB RAM, about 8 GB of disk. Upstream's own check alone:

```sh
cd ~/leanqec-001a/upstream && bash scripts/check-submissions.sh
```

## Attribution

Statements, starter kit and gate: the VerifiedQC authors, Apache 2.0. Kernels: Nanoda (ammkrn), OxiLean (cool-japan). This is independent RLT research; no upstream endorsement is implied, and no upstream pull request or contact was made. Fixtures, scripts and this report were written by Claude (Anthropic) under the direction of Dan Hawkley, following the [RLT research policy](https://github.com/thinkthoughts/rlt/blob/main/POLICY.md).
