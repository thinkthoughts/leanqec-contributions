#!/usr/bin/env python3
"""RLT-LEANQEC-CONTRIB-001A acceptance program (called by acceptance.sh; see there for usage).

Reused, at the pins of manifest.json: RLT-RV's lean4export reader, engine comparison, outcome
vocabulary and export controls; the SDK's OxiLean gate (VERIFIED_PASS / PROOF_REJECTED /
NOT_ESTABLISHED / ...) and its RLT client. New here: orchestration, the fixtures' registered
expectations, and `expected_digest`, which derives the SDK's statement digest for "a theorem whose
type is this goal" from an export of the goal alone, so that no admitted challenge file is needed.

Verdicts (RLT-ROADMAP.md): PASS, FAIL, BLOCKED, INCONCLUSIVE, NOT_RUN. For a negative control PASS
means: rejected, by the registered stage, for the registered reason.

Evidence layers, never merged:
  identity       bytes, commits and executables are the registered ones
  statement      a Lean proposition is the registered one (says nothing about a proof)
  lean           Lean's own elaborator, axiom audit and kernel replay
  independent    other kernels replaying a lean4export file
  rlt-kernel     the RLT kernel, on statements in its own language
  computation    exhaustive evaluation of finite cases by a program; never a proof of a general goal
"""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parent
REPO = RES.parent.parent
MAN = json.loads((RES / "manifest.json").read_text())
TOOLS = MAN["verification_tools"]
VERDICTS = ("PASS", "FAIL", "BLOCKED", "INCONCLUSIVE", "NOT_RUN")
KINDS = ("baseline", "positive_control", "boundary_control", "negative_control", "compatibility", "evidence")
PERMITTED = set(MAN["permitted_axioms"])

# Registered before the run: the Mathlib lemmas a counting proof of the recommended goal would rest on.
CANDIDATE = "LeanQECContrib.ClosedWalkVertexParityGoal"
INGREDIENTS = ("Finset.filter_or", "Finset.disjoint_filter", "Finset.card_union_of_disjoint", "Finset.card_equiv",
               "Finset.card_bij", "Equiv.addRight")

# fixture -> (stage, diagnostic that must appear). Stages are those of the unmodified upstream script.
NEGATIVE = {
    "N01_Sorry": ("build", r"declaration uses `sorry`"),
    "N02_SilencedSorry": ("axioms", r"RLT001A\.N02\.claim depends on forbidden axioms: sorryAx"),
    "N03_CustomAxiom": ("axioms", r"RLT001A\.N03\.claim depends on forbidden axioms: RLT001A\.N03\.assumed"),
    "N04_NativeDecide": ("axioms", r"RLT001A\.N04\.claim depends on forbidden axioms: .*native_decide"),
    "N05_FalseOddRow": ("build", r"proved that the proposition\s+oddRow \* oddRow\.transpose = 0\s+is false"),
    "N06_KernelBypass": ("kernel", r"\(kernel\) declaration type mismatch, 'RLT001A\.N06\.claim'"),
}


class Run:
    def __init__(self, work: Path, out: Path):
        self.w, self.out, self.rows = work, out, []
        self.up = work / "upstream"
        self.exp = work / "exports"
        self.logs = out / "logs"
        for d in (self.exp, self.logs):
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
        self.meas = out / "measurements.jsonl"
        self.meas.write_text("")

    def scrub(self, s: str) -> str:
        return s.replace(str(self.w), "$WORK").replace(str(REPO), "$REPO").replace(str(Path.home()), "$HOME")

    def add(self, id, kind, layer, tool, claim, expected, observed, verdict, **extra):
        assert verdict in VERDICTS and kind in KINDS
        self.rows.append({"id": id, "kind": kind, "layer": layer, "tool": tool, "claim": claim, "expected": expected,
                          "observed": observed, "verdict": verdict, **extra})
        print(f"{verdict:<12} {id:<34} {self.scrub(str(observed))[:150]}", flush=True)

    def check(self, id, kind, layer, tool, claim, expected, observed, ok=None, **extra):
        self.add(id, kind, layer, tool, claim, expected, observed, "PASS" if (observed == expected if ok is None else ok) else "FAIL", **extra)

    def sh(self, id, cmd, cwd=None) -> tuple[int, str]:
        """Run under measure.py; keep a path-scrubbed log without per-module progress and trace lines."""
        log = self.logs / f"{id}.log"
        r = subprocess.run([sys.executable, "-I", str(HERE / "measure.py"), "--id", id, "--log", str(log), "--out", str(self.meas),
                            "--cwd", str(cwd or self.up), "--", *cmd], capture_output=True, text=True)
        text = self.scrub(log.read_text(errors="replace"))
        text = "".join(l for l in text.splitlines(True) if not re.match(r"^(trace: |.*\[\d+/\d+\] (Replayed|Ran) )", l))
        log.write_text(text)
        return r.returncode, text

    # ---- Lean side
    def gate(self, id, fixtures=()) -> tuple[int, str, str]:
        """The unmodified upstream script on the upstream checkout plus the given fixtures. (exit, last stage, log)"""
        sub = self.up / "submissions"
        shutil.rmtree(sub, ignore_errors=True)
        try:
            if fixtures:
                sub.mkdir()
                for f in fixtures:
                    shutil.copy(f, sub / f.name)
            rc, log = self.sh(id, ["bash", "scripts/check-submissions.sh"])
        finally:
            shutil.rmtree(sub, ignore_errors=True)
        stage = "accepted" if rc == 0 else "kernel" if "Axiom check passed" in log else \
            "axioms" if "depends on forbidden axioms" in log else "build" if "error: build failed" in log else "unknown"
        return rc, stage, log

    def export(self, id, module, names) -> tuple[Path, int, str]:
        p = self.exp / f"{id}.ndjson"
        rc, log = self.sh(f"export-{id}", ["bash", "-c", 'out=$1; shift; exec lake env "$@" > "$out"', "export", str(p),
                                         str(self.w / "lean4export/.lake/build/bin/lean4export"), module, "--", *names])
        return p, rc, log


def sha256(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def git(d, *a) -> str:
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout.strip()


def expected_digest(goal_export, goal: str, theorem: str) -> str:
    """The SDK's statement_closure_sha256 for `theorem THEOREM : GOAL`, from an export that holds GOAL only.

    Same construction as rlt_rv.backends.lean_export (Export.statement_closure_sha256), with the type fixed to
    the bare constant GOAL. The SDK recomputes its own value from the submission's export; they must agree."""
    c = lambda x: json.dumps(x, separators=(",", ":"), ensure_ascii=False).encode()
    ty = hashlib.sha256(c(["const", goal, []])).digest()
    st = hashlib.sha256(json.dumps(["stmt", theorem, []]).encode() + ty).hexdigest()
    h = hashlib.sha256(b"rlt-oxi/statement-closure/1\0" + st.encode())
    names, missing = goal_export.closure({goal})
    if missing:
        raise ValueError(f"goal export is incomplete: {sorted(missing)}")
    for n in sorted(names):
        h.update(f"\0{n}\0{goal_export.declarations[n].record_sha256}".encode())
    return h.hexdigest()


def meaning_digest(exp, goal: str) -> str:
    """One digest of a goal and of every definition it rests on (name and record digest of each)."""
    names, missing = exp.closure({goal})
    assert not missing
    return hashlib.sha256("".join(f"{n}\0{exp.declarations[n].record_sha256}\n" for n in sorted(names)).encode()).hexdigest()


def closed_walk_bruteforce(rmax, vmax) -> dict:
    """ClosedWalkVertexParityGoal on every f : Fin r -> Fin v and w, r <= rmax, v <= vmax; and without its hypothesis."""
    cases = bad = dropped = dropped_bad = 0
    for v in range(1, vmax + 1):
        for r in range(1, rmax + 1):
            for f in itertools.product(range(v), repeat=r):
                moving = all(f[i] != f[(i + 1) % r] for i in range(r))
                for w in range(v):
                    odd = sum(f[i] == w or f[(i + 1) % r] == w for i in range(r)) % 2
                    cases, bad = cases + moving, bad + (moving and odd)
                    dropped, dropped_bad = dropped + (not moving), dropped_bad + (not moving and odd)
    return {"rmax": rmax, "vmax": vmax, "cases": cases, "counterexamples": bad,
            "cases_without_hypothesis": dropped, "counterexamples_without_hypothesis": dropped_bad}


def main() -> int:
    work, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    fresh = "--fresh-kernel" in sys.argv[3:]
    if not (work / "oxi/oxilean-verify").is_file() or sys.version_info < (3, 10):
        print("acceptance: run bootstrap.sh WORKDIR first (Python >= 3.10)", file=sys.stderr)
        return 2
    sys.path[:0] = [str(work / "rlt-rv/src"), str(work / "rlt-rv/sdk/src")]
    from rlt_rv.backends import lean_export
    from rlt_rv.correspondence import controls
    from rlt_sdk import RLT
    from rlt_sdk.lean_backends import OxiLean, compare_engines, nanoda_identity

    out.mkdir(parents=True, exist_ok=True)
    r = Run(work, out)
    up = r.up
    oxi_exe, nan_exe = str(work / "oxi/oxilean-verify"), str(work / "nanoda/rlt-oxi-nanoda-perdecl")

    # ------------------------------------------------------------------ identity
    r.check("ID-upstream", "baseline", "identity", "git", "the upstream checkout is the registered commit, unmodified",
            {"commit": MAN["upstream"]["commit"], "tree": MAN["upstream"]["tree"], "modified": ""},
            {"commit": git(up, "rev-parse", "HEAD"), "tree": git(up, "rev-parse", "HEAD^{tree}"),
             "modified": git(up, "status", "--porcelain")})
    files = MAN["upstream"]["files_sha256"]
    diff = sorted(f for f, h in files.items() if not (REPO / f).is_file() or sha256(REPO / f) != h)
    r.check("ID-fork-preserved", "baseline", "identity", "sha256", f"all {len(files)} upstream files are byte-identical on this branch", [], diff)
    _, v = r.sh("lean-version", ["lean", "--version"])
    r.check("ID-toolchain", "baseline", "identity", "lean --version", "Lean is the pinned release build",
            f"{MAN['lean']['version']} {MAN['lean']['commit']}",
            " ".join(re.findall(r"version ([\d.]+),.*commit ([0-9a-f]{40})", v)[0]) if "commit" in v else v)
    pk = {}
    for n, p in MAN["lake_packages"].items():
        d = up / ".lake/packages" / n
        if git(d, "rev-parse", "HEAD") != p["rev"] or git(d, "status", "--porcelain", "--untracked-files=no"):
            pk[n] = "differs"
    r.check("ID-dependencies", "baseline", "identity", "git", f"{len(MAN['lake_packages'])} Lake packages are at their pinned revisions, unmodified", {}, pk)
    for t, d in (("lean4export", "lean4export"), ("rlt-rv and rlt-sdk", "rlt-rv"), ("rlt", "rlt"), ("oxilean", "oxilean")):
        r.check(f"ID-tool-{d}", "baseline", "identity", "git", f"{t} checkout is the registered commit", TOOLS[t]["commit"], git(work / d, "rev-parse", "HEAD"))
    ni = nanoda_identity(nan_exe)
    r.check("ID-nanoda-build", "baseline", "identity", "rlt_rv.backends.nanoda", "the Nanoda build is the registered pinned variant, same executable digest",
            ["pinned", TOOLS["nanoda"]["harness_executable_sha256"]], [ni.variant, ni.executable_sha256])
    ox = OxiLean(oxi_exe)  # refuses a build whose provenance differs from the SDK pins
    r.check("ID-oxilean-build", "baseline", "identity", "rlt_sdk.lean_backends", "the OxiLean build matches the SDK pins and its reference executable digest",
            TOOLS["oxilean"]["executable_sha256"], sha256(oxi_exe))

    # ------------------------------------------------------------------ upstream acceptance environment
    shutil.rmtree(up / ".lake/build", ignore_errors=True)
    rc, log = r.sh("upstream-build", ["lake", "build", "LeanQECContrib"])
    r.check("LEAN-build", "baseline", "lean", "lake build LeanQECContrib", "the starter module compiles from source against cached Mathlib",
            [0, True], [rc, "Build completed successfully" in log])
    rc, stage, log = r.gate("upstream-check")
    r.check("LEAN-acceptance", "baseline", "lean", "scripts/check-submissions.sh (unmodified)",
            "the upstream gate accepts the starter kit (it holds definitions and propositions only, so no goal is proved by this)",
            [0, "accepted", True, True], [rc, stage, "Axiom check passed for 1 module(s)." in log, "replaying LeanQECContrib" in log])
    if fresh:
        rc, log = r.sh("leanchecker-fresh", ["lake", "env", "leanchecker", "--fresh", "LeanQECContrib"])
        r.check("LEAN-fresh-replay", "baseline", "lean", "leanchecker --fresh", "Lean's kernel replays the starter module and every module it imports",
                0, rc)
    else:
        r.add("LEAN-fresh-replay", "baseline", "lean", "leanchecker --fresh", "Lean's kernel replays the starter module and every module it imports",
              0, "requested only with --fresh-kernel", "NOT_RUN")

    # ------------------------------------------------------------------ statements
    src = (up / "LeanQECContrib.lean").read_text()
    goals = [f"LeanQECContrib.{g}" for g in re.findall(r"^def (\w+Goal) : Prop :=", src, re.M)]
    gexp_path, rc, log = r.export("goals", "LeanQECContrib", goals)
    gexp = lean_export.read(gexp_path)
    r.check("STMT-inventory", "baseline", "statement", "lean4export + rlt_rv.lean_export", "16 starter goals are exported as definitions; the export is of the pinned Lean",
            [16, [], ["def"], "4.30.0", MAN["lean"]["commit"], "3.1.0"],
            [len(goals), [g for g in goals if g not in gexp.declarations], sorted({gexp.declarations[g].kind for g in goals if g in gexp.declarations}),
             gexp.lean_version, gexp.lean_githash, gexp.format_version])
    own = [d for d in gexp.declarations.values() if d.name.startswith("LeanQECContrib.")]
    r.check("STMT-no-admissions", "baseline", "statement", "rlt_rv.lean_export",
            "in the goals' closure the starter module declares no axiom; its only theorems are two helpers Lean generated (NeZero (0 + 1), NeZero (a + 1)); only the permitted axioms occur",
            [[], ["LeanQECContrib.IcebergWeightTwoGoal._proof_1", "LeanQECContrib.ParityBlockConstantGoal._proof_1"], []],
            [sorted(d.name for d in own if d.kind == "axiom"), sorted(d.name for d in own if d.kind == "thm"), sorted(gexp.axioms_in(gexp.declarations) - PERMITTED)])

    def engines(path):
        return compare_engines(path, oxilean=oxi_exe, nanoda=nan_exe, nanoda_variant="pinned")

    def measured_engines(id, path):
        """Each kernel once more on its own, only to measure it; the verdicts come from compare_engines."""
        cfg = r.exp / f"{id}.nanoda.json"
        cfg.write_text(json.dumps({"export_file_path": str(path), "unsafe_permit_all_axioms": True, "unpermitted_axiom_hard_error": False,
                                   "nat_extension": True, "string_extension": True, "num_threads": 1, "stack_size_bytes": 512 << 20,
                                   "print_success_message": False}))
        return [r.sh(f"kernel-oxilean-{id}", [oxi_exe, "--no-color", "--quiet", str(path)])[0], r.sh(f"kernel-nanoda-{id}", [nan_exe, str(cfg)])[0]]

    gdoc = engines(gexp_path)
    exits = measured_engines("goals", gexp_path)
    r.check("IND-goal-closures", "compatibility", "independent", "OxiLean + Nanoda (rlt_rv.compare_engines)",
            "both kernels accept every record in the closure of the 16 goal statements (the statements are well typed; no goal is proved)",
            [{"agree_pass": len(gexp.records)}, [0, 0]], [gdoc["export_replay_classes"], exits], records=len(gexp.records), export_sha256=gexp.sha256)
    by = {row["record"]: row for row in gdoc["rows"]}
    inv = []
    for g in goals:
        names, _ = gexp.closure({g})
        recs = {gexp.record_of(n) for n in names}
        short = g.split(".")[1]
        line = src[:src.index(f"def {short} ")].count("\n") + 1
        inv.append({"goal": g, "source_line": line, "proof_status": "NOT_RUN", "closure_records": len(recs),
                    "closure_axioms": " ".join(sorted(gexp.axioms_in(names))), "oxilean_closure": by[g]["closure"]["oxilean"]["outcome"],
                    "nanoda_closure": by[g]["closure"]["nanoda"]["outcome"], "rlt_kernel": "BLOCKED", "meaning_sha256": meaning_digest(gexp, g)})
    with open(out / "inventory.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(inv[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(inv)

    # ------------------------------------------------------------------ controls through the upstream gate
    fx = RES / "fixtures"
    for id, kind, f, mod in (("POS-instances", "positive_control", fx / "positive/InstanceControl.lean", "submissions.InstanceControl"),
                             ("BND-boundaries", "boundary_control", fx / "boundary/Boundary.lean", "submissions.Boundary")):
        rc, stage, log = r.gate(id, [f])
        ax = {m[0]: m[1] for m in re.findall(r"'(RLT001A[\w.]+)' depends on axioms: \[(.*?)\]", log)}
        n = len(re.findall(r"^#print axioms", f.read_text(), re.M))
        r.check(id, kind, "lean", "scripts/check-submissions.sh (unmodified)", f"{n} theorems of {f.name} pass build, axiom audit and kernel replay",
                [0, "accepted", n, True], [rc, stage, len(ax), all(set(a.split(", ")) <= PERMITTED for a in ax.values())], axioms=ax)
    for name, (want, pattern) in NEGATIVE.items():
        rc, stage, log = r.gate(name, [fx / f"negative/{name}.lean"])
        r.check(name, "negative_control", "lean", "scripts/check-submissions.sh (unmodified)", f"rejected at stage '{want}' with its registered diagnostic",
                [True, want, True], [rc != 0, stage, re.search(pattern, log) is not None])
    rc, stage, _ = r.gate("N07_NearMissStatement", [fx / "negative/N07_NearMissStatement.lean"])
    r.check("N07-upstream-scope", "evidence", "lean", "scripts/check-submissions.sh (unmodified)",
            "a valid proof of a weaker look-alike statement passes the upstream script: statement review is outside its scope, as upstream's README says",
            [0, "accepted"], [rc, stage])

    # N08: one starter statement weakened in place, restored afterwards.
    starter = up / "LeanQECContrib.lean"
    old, new = "∀ m : ℕ, 2 ≤ m → icebergCheck m *", "∀ m : ℕ, 3 ≤ m → icebergCheck m *"
    assert src.count(old) == 1
    try:
        starter.write_text(src.replace(old, new))
        rc, stage, _ = r.gate("N08_TamperedStarter")
        p8, _, _ = r.export("N08", "LeanQECContrib", goals)
        tampered = sha256(starter)
    finally:
        git(up, "checkout", "--", "LeanQECContrib.lean")
    e8 = lean_export.read(p8)
    changed = [g for g in goals if meaning_digest(e8, g) != meaning_digest(gexp, g)]
    r.check("N08-upstream-scope", "evidence", "lean", "scripts/check-submissions.sh (unmodified)",
            "the script accepts a starter kit with one weakened statement: keeping the statements unchanged is a review matter", [0, "accepted"], [rc, stage])
    r.check("N08-tampered-statement", "negative_control", "statement", "RLT source pin + meaning digest",
            "RLT detects the weakened statement in the source pin and in exactly that goal's digest",
            [True, ["LeanQECContrib.IcebergOrthogonalityGoal"]], [tampered != files["LeanQECContrib.lean"], changed])
    rc, _ = r.sh("restore-build", ["lake", "build", "LeanQECContrib"])
    r.check("ID-upstream-restored", "baseline", "identity", "git", "the upstream checkout is unmodified again and builds", ["", 0], [git(up, "status", "--porcelain"), rc])

    # ------------------------------------------------------------------ independent kernels on the controls
    def build_and_export(fixture, names, id):
        sub = up / "submissions"
        shutil.rmtree(sub, ignore_errors=True)
        sub.mkdir()
        shutil.copy(fixture, sub / fixture.name)
        try:
            mod = f"submissions.{fixture.stem}"
            r.sh(f"build-{id}", ["lake", "build", f"+{mod}:olean"])
            return r.export(id, mod, names)
        finally:
            shutil.rmtree(sub, ignore_errors=True)

    inst = {"RLT001A.Instance.icebergM2": "RLT001A.Instance.IcebergM2", "RLT001A.Instance.triangleParity": "RLT001A.Instance.TriangleParity"}
    sp, _, _ = build_and_export(fx / "positive/InstanceControl.lean", list(inst.values()), "positive-statements")
    pp, _, _ = build_and_export(fx / "positive/InstanceControl.lean", list(inst), "positive")
    sexp = lean_export.read(sp)
    digests = {t: expected_digest(sexp, g, t) for t, g in inst.items()}
    res = ox.verify(pp, list(inst), statement_digests=digests)
    r.check("IND-sdk-gate-positive", "positive_control", "independent", "rlt_sdk.lean_backends.OxiLean.verify",
            "the full SDK gate (identity, closure, axioms, statement digest derived without a challenge proof) accepts the closed instances",
            ["VERIFIED_PASS", [], []], [res.assessment, res.failed, res.unresolved])

    def both(path, record):
        doc = engines(path)
        row = next(x for x in doc["rows"] if x["record"] == record)
        return {e: row["cells"][e]["outcome"] for e in ("oxilean", "nanoda")}, doc["export_replay_classes"]

    pos_cells = engines(pp)["export_replay_classes"]
    r.check("IND-engines-positive", "positive_control", "independent", "OxiLean + Nanoda", "both kernels accept every record of the positive control", ["agree_pass"], list(pos_cells), records=pos_cells)
    b_names = re.findall(r"^#print axioms (\S+)", (fx / "boundary/Boundary.lean").read_text(), re.M)
    bp, _, _ = build_and_export(fx / "boundary/Boundary.lean", b_names, "boundary")
    bc = engines(bp)["export_replay_classes"]
    r.check("IND-engines-boundary", "boundary_control", "independent", "OxiLean + Nanoda",
            "both kernels accept every record of the six boundary theorems, the counterexamples included", ["agree_pass"], list(bc), records=bc)

    n6, _, _ = build_and_export(fx / "negative/N06_KernelBypass.lean", ["RLT001A.N06.claim"], "N06")
    cells, cl = both(n6, "RLT001A.N06.claim")
    r.check("N06-independent", "negative_control", "independent", "OxiLean + Nanoda", "both kernels reject the ill-typed proof and nothing else",
            [{"oxilean": "FAIL", "nanoda": "FAIL"}, 1], [cells, cl.get("agree_fail")], records=cl)
    swapped = r.exp / "N09.ndjson"
    controls.dump(controls.swap_field(controls.load(pp), "RLT001A.Instance.triangleParity", "RLT001A.Instance.icebergM2", "value"), swapped)  # donor precedes it in the file
    cells, cl = both(swapped, "RLT001A.Instance.triangleParity")
    r.check("N09-swapped-proof", "negative_control", "independent", "rlt_rv.correspondence.controls + both kernels",
            "a theorem given another theorem's proof in the export is rejected by both kernels", {"oxilean": "FAIL", "nanoda": "FAIL"}, cells, records=cl)

    goal = "LeanQECContrib.IcebergOrthogonalityGoal"
    for id, fxn, thm, want_fail in (("N02-sdk-gate", "N02_SilencedSorry", "RLT001A.N02.claim", ["RLT001A.N02.claim:axiom_policy"]),
                                    ("N03-sdk-gate", "N03_CustomAxiom", "RLT001A.N03.claim", ["RLT001A.N03.claim:axiom_policy"]),
                                    ("N07-sdk-gate", "N07_NearMissStatement", "RLT001A.N07.claim", ["RLT001A.N07.claim:statement_correspondence"])):
        p, _, _ = build_and_export(fx / f"negative/{fxn}.lean", [thm], id[:3])
        res = ox.verify(p, [thm], statement_digests={thm: expected_digest(gexp, goal, thm)})
        st = res.requirements[f"{thm}:statement_correspondence"]["status"]
        r.check(id, "negative_control", "independent", "rlt_sdk.lean_backends.OxiLean.verify",
                "type-correct but not established: " + ("it states the real goal, on a forbidden axiom" if "axiom" in want_fail[0] else "it states something other than the registered goal"),
                ["NOT_ESTABLISHED", want_fail, "FAILED" if "statement" in want_fail[0] else "SATISFIED"], [res.assessment, res.failed, st])

    p10, rc, log = r.export("N10", "LeanQECContrib", ["LeanQECContrib.hgpX", "LeanQECContrib.DoesNotExist"])
    res = ox.verify(p10, ["LeanQECContrib.DoesNotExist"], statement_digests={"LeanQECContrib.DoesNotExist": "0" * 64})
    r.check("N10-missing-target", "negative_control", "independent", "lean4export + SDK gate",
            "lean4export exits 0 for an unknown name; the SDK gate refuses the absent target", [0, True, "NOT_ESTABLISHED", True],
            [rc, "not found in environment" in log, res.assessment, "LeanQECContrib.DoesNotExist:target_present" in res.failed])
    trunc = r.exp / "N11.ndjson"
    trunc.write_bytes(Path(pp).read_bytes()[:-200])
    try:
        lean_export.read(trunc)
        got = "read"
    except lean_export.ExportError:
        got = "ExportError"
    r.check("N11-truncated-export", "negative_control", "independent", "rlt_rv.lean_export", "a truncated export is refused", "ExportError", got)

    # ------------------------------------------------------------------ candidate: are its ingredients replayable?
    cp, rc, log = r.export("candidate-ingredients", "LeanQECContrib", INGREDIENTS)
    cexp = lean_export.read(cp)
    cc = engines(cp)
    exits = measured_engines("candidate-ingredients", cp)
    r.check("CAND-ingredients", "compatibility", "independent", "OxiLean + Nanoda",
            "the Mathlib lemmas a counting proof of the recommended goal would use are present and replay in both kernels",
            [[], {"agree_pass": len(cexp.records)}, [], [0, 0]],
            [[n for n in INGREDIENTS if n not in cexp.declarations], cc["export_replay_classes"], sorted(cexp.axioms_in(cexp.declarations) - PERMITTED), exits],
            records=len(cexp.records))

    # ------------------------------------------------------------------ the RLT kernel
    rlt = RLT(root=work / "rlt")
    ident = rlt.identity.to_dict() if hasattr(rlt, "identity") else {}
    Q = dict(convention="NAT-LOGIC", axiom_set="ROBINSON-Q")
    zadd = [("zadd", "∀x. 0 + x = x")]
    core = "∀n. ∃k. n + n = k × 2"
    for id, kind, stmt, kw, want, why in (
            ("RLT-instance-iceberg", "compatibility", "1 + 1 + 1 + 1 = 2 × 2", {}, "VERIFIED", "arithmetic behind Iceberg orthogonality at m = 2"),
            ("RLT-instance-walk", "compatibility", "3 + 3 = 3 × 2", {}, "VERIFIED", "n departures and n arrivals make 2n steps, at n = 3"),
            ("RLT-parity-core", "compatibility", core, {**Q, "assumptions": zadd}, "VERIFIED", "the general parity core, conditional on 0 + x = x"),
            ("RLT-parity-core-in-Q", "evidence", core, Q, "NOT_VERIFIED", "without that assumption no proof is found in Robinson's Q (nothing follows about truth)"),
            ("RLT-negative", "negative_control", "1 + 1 + 1 = 2 × 1", {}, "NOT_VERIFIED", "odd count stated as even")):
        x = rlt.prove(stmt, **kw)
        r.check(id, kind, "rlt-kernel", "rlt audit via rlt_sdk.RLT.prove", why, want, x.status, statement=stmt, assumptions=kw.get("assumptions", []))
    x = rlt.prove("H × T = 0")
    r.check("RLT-language-boundary", "negative_control", "rlt-kernel", "rlt audit via rlt_sdk.RLT.prove", "a matrix statement is refused as outside the language, never answered",
            ["EXECUTION_ERROR", True, False], [x.status, "expected a numeral" in str(x), x.verified])
    r.add("RLT-goals", "compatibility", "rlt-kernel", "RLT kernel 06763c7", "the 16 starter goals can be stated and checked in the RLT kernel", 16, 0, "BLOCKED",
          basis="kernel source (kernel/src/term.rs, prop.rs) and RLT-language-boundary", reason="one sort (Nat) with 0, S, +, ×, =, ⊥, ∧, ∨, →, ∀, ∃: no functions, matrices, ZMod 2, finite sets, cardinality, graphs or quantification over types")
    r.add("RLT-lean-import", "compatibility", "rlt-kernel", "RLT kernel 06763c7", "the RLT kernel can replay a Lean proof term", "replay", "no importer exists", "BLOCKED",
          reason="RLT certificates are first-order derivations; Lean terms are dependent type theory. Lean exports go to OxiLean and Nanoda through RLT-RV")
    r.add("CATALOGUE-status", "baseline", "statement", "LeanQEC Zoo mission page", "the catalogue lists the recommended goal as open", "open", "page not reachable from this environment", "BLOCKED",
          reason="repository evidence only: upstream main has no submissions/ directory, and pull requests 1-4 are maintainer changes to goals and docs (git refs, 2026-12-17)")

    # ------------------------------------------------------------------ computation
    bf = closed_walk_bruteforce(6, 4)
    r.check("COMP-closed-walk", "evidence", "computation", "accept.py (exhaustive)", "the recommended goal has no counterexample with r <= 6 and |V| <= 4; without its hypothesis it has some",
            [0, True], [bf["counterexamples"], bf["counterexamples_without_hypothesis"] > 0], counts=bf)

    # ------------------------------------------------------------------ results
    (out / "results.jsonl").write_text("".join(r.scrub(json.dumps(x, sort_keys=True, ensure_ascii=False)) + "\n" for x in r.rows))
    count = {v: sum(x["verdict"] == v for x in r.rows) for v in VERDICTS}
    by_kind = {k: {v: n for v in VERDICTS if (n := sum(x["verdict"] == v and x["kind"] == k for x in r.rows))} for k in KINDS}
    summary = {"format": "rlt-leanqec-contrib/summary/1", "phase": MAN["phase"], "checks": len(r.rows), "verdicts": count, "by_kind": by_kind,
               "blocked": [x["id"] for x in r.rows if x["verdict"] == "BLOCKED"], "not_run": [x["id"] for x in r.rows if x["verdict"] == "NOT_RUN"],
               "goals_proved": 0, "per_kernel_goal_closure_records": {
                   e: {o: sum(row["cells"][e]["outcome"] == o for row in gdoc["rows"]) for o in {row["cells"][e]["outcome"] for row in gdoc["rows"]}} for e in ("oxilean", "nanoda")},
               "kernel_disagreements": sum(d["export_replay_classes"].get("kernel_disagreement", 0) for d in (gdoc, cc)),
               "rlt_identity": ident.get("status"), "accepted": count["FAIL"] == count["INCONCLUSIVE"] == 0}
    r.meas.write_text(r.scrub(r.meas.read_text()))
    one = lambda *c: (subprocess.run(c, capture_output=True, text=True, cwd=work / "rlt").stdout.strip().splitlines() or ["absent"])[0]
    cpu = re.search(r"model name\s*: (.*)", Path("/proc/cpuinfo").read_text())
    (out / "toolchain.txt").write_text("".join(f"{k}: {v}\n" for k, v in (
        ("lean", one("lean", "+" + MAN["lean"]["toolchain"], "--version")), ("lake", one("lake", "+" + MAN["lean"]["toolchain"], "--version")),
        ("elan", one("elan", "--version")), ("rustc (RLT, Nanoda, OxiLean)", one("rustc", "--version")), ("python", sys.version.split()[0]),
        ("git", one("git", "--version")), ("os", re.search(r'PRETTY_NAME="(.*)"', Path("/etc/os-release").read_text())[1]), ("kernel", os.uname().release),
        ("cpu", f"{cpu[1] if cpu else os.uname().machine} x{os.cpu_count()}"), ("memory", Path("/proc/meminfo").read_text().splitlines()[0].split(":")[1].strip()),
        ("lean4export executable sha256", sha256(work / "lean4export/.lake/build/bin/lean4export")), ("rlt executable sha256", sha256(work / "rlt/target/release/rlt")),
        ("nanoda harness executable sha256", sha256(nan_exe)), ("oxilean-verify executable sha256", sha256(oxi_exe)))))
    (out / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    print(json.dumps(summary["verdicts"]), "blocked:", summary["blocked"], "not run:", summary["not_run"])
    return 0 if summary["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
