#!/usr/bin/env python3
"""RLT-LEANQEC-CONTRIB-001A-R1 acceptance (called by acceptance-r1.sh; see there for usage and exit codes).

Every 001A check is kept, with its claim, expectation and observation computed by the unchanged 001A helpers
(imported from research/rlt-leanqec-contrib-001/scripts/accept.py). R1 changes how the run is organised:

  - each row carries one evidence level (r1lib docstring), and identity is split into toolchain, provenance,
    build record, build environment and executable bytes, each its own row;
  - rows that rest on an independent kernel go through r1lib.gated_verdict: never PASS without established
    executable identity, BLOCKED when the kernel is unavailable;
  - no check can stop the run: a missing dependency gives BLOCKED rows, an unexpected error INCONCLUSIVE rows,
    a row never reached NOT_RUN; results.jsonl and summary.json are written in every case.

Nothing here registers or replaces a digest.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode = True  # never leave caches in the repository, which may be mounted read-only
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r1lib  # noqa: E402

ORIG = HERE.parent.parent / "rlt-leanqec-contrib-001"
_spec = importlib.util.spec_from_file_location("accept001a", ORIG / "scripts/accept.py")
a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(a)
MAN, TOOLS = a.MAN, a.TOOLS
REG = r1lib.REG
PHASE = "RLT-LEANQEC-CONTRIB-001A-R1"
ORIG_ROWS = [json.loads(l) for l in (ORIG / "results.jsonl").read_text().splitlines()]

# Row metadata: 001A rows as registered, then the R1 rows. Used to fill rows a run never reached.
META = {x["id"]: (x["kind"], x["layer"], x["tool"], x["claim"]) for x in ORIG_ROWS}
NEW = {
    "ID-tool-clean": ("baseline", "identity", "git", "the four tool checkouts have no modified tracked files"),
    "ID-lockfiles": ("baseline", "identity", "sha256", "the Rust lockfiles and the Lake manifest are the registered ones"),
    "ID-rust-toolchain": ("baseline", "identity", "build records", "Nanoda, OxiLean and the R1 build record name the registered Rust 1.97.0"),
    "ID-nanoda-provenance": ("baseline", "identity", "rlt_rv.backends.nanoda.identify", "the Nanoda build record matches the pinned variant and its own executable"),
    "ID-oxilean-provenance": ("baseline", "identity", "rlt_sdk.lean_backends.oxilean_status", "the OxiLean build provenance matches the SDK pins and its own executable"),
    "ID-build-record": ("baseline", "identity", "r1-build-record.json", "every executable was built by bootstrap-r1.sh in this fresh work directory with Rust 1.97.0"),
    "ID-build-environment": ("baseline", "identity", "r1-build-record.json", "the C runtime objects linked into the executables are the registered ones"),
    "ID-goal-export": ("baseline", "identity", "sha256", "the lean4export file of the 16 goal statements is byte-identical to the one 001A registered"),
    "STMT-meaning-digests": ("baseline", "statement", "meaning digest", "each goal's meaning digest equals the one 001A registered"),
}
META.update(NEW)
LEVEL = {
    "ID-upstream": 1, "ID-fork-preserved": 1, "ID-upstream-restored": 1, "ID-tool-clean": 1,
    "ID-tool-lean4export": 1, "ID-tool-rlt-rv": 1, "ID-tool-rlt": 1, "ID-tool-oxilean": 1,
    "ID-dependencies": 2, "ID-lockfiles": 2,
    "ID-toolchain": 3, "ID-rust-toolchain": 3,
    "ID-nanoda-provenance": 4, "ID-oxilean-provenance": 4, "ID-build-record": 4, "ID-build-environment": 4,
    "ID-nanoda-build": 5, "ID-oxilean-build": 5,
    "ID-goal-export": 6, "N11-truncated-export": 6,
    "IND-goal-closures": 7, "IND-sdk-gate-positive": 7, "IND-engines-positive": 7, "IND-engines-boundary": 7,
    "N06-independent": 7, "N09-swapped-proof": 7, "N02-sdk-gate": 7, "N03-sdk-gate": 7, "N07-sdk-gate": 7,
    "N10-missing-target": 7, "CAND-ingredients": 7,
    "STMT-inventory": 8, "STMT-no-admissions": 8, "STMT-meaning-digests": 8, "N08-tampered-statement": 8,
}
EXPECTED_IDS = [x["id"] for x in ORIG_ROWS] + list(NEW)
EXPECTED_UNRUN = {"RLT-goals": "BLOCKED", "RLT-lean-import": "BLOCKED", "CATALOGUE-status": "BLOCKED"}


class Blocked(Exception):
    """A prerequisite of the check is missing: the check could not run."""


class Run(a.Run):
    def __init__(self, work, out):
        super().__init__(work, out)
        self.state = {}

    def add(self, id, kind, layer, tool, claim, expected, observed, verdict, **extra):
        lvl = LEVEL.get(id, layer)
        super().add(id, kind, layer, tool, claim, expected, observed, verdict, evidence_level=lvl, **extra)

    def have(self, id) -> bool:
        return any(x["id"] == id for x in self.rows)

    def need(self, key, what):
        if key not in self.state:
            raise Blocked(f"prerequisite unavailable: {what}")
        return self.state[key]

    def unreached(self, id, verdict, why):
        if not self.have(id):
            k, l, t, c = META[id]
            self.add(id, k, l, t, c, "(not evaluated)", why, verdict)

    def kcheck(self, id, kind, tool, claim, expected, observe, needs=r1lib.KERNELS, **extra):
        """A row resting on independent kernels: BLOCKED if one is unavailable, else gated on executable identity."""
        st = self.need("kstates", "kernel identity states")
        why = r1lib.blocked_reason(st, needs)
        if why:
            self.add(id, kind, "independent", tool, claim, expected, f"not run: {why}", "BLOCKED", kernels=list(needs))
            return None
        observed, more = observe()
        verdict, gate = r1lib.gated_verdict(observed == expected, st, needs)
        self.add(id, kind, "independent", tool, claim, expected, observed, verdict, kernels=list(needs), **gate, **more)
        return observed


class Section:
    """Run a group of rows; whatever happens, every listed row ends up with a verdict."""

    def __init__(self, r: Run, ids):
        self.r, self.ids = r, ids

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if ev is None:
            for i in self.ids:
                self.r.unreached(i, "NOT_RUN", "not reached")
            return False
        from rlt_sdk.discovery import MissingDependency, SDKError
        blocked = isinstance(ev, (Blocked, MissingDependency, FileNotFoundError))
        verdict = "BLOCKED" if blocked else "INCONCLUSIVE"
        msg = f"{type(ev).__name__}: {ev}"
        (self.r.out / "errors.log").open("a").write(f"--- section {self.ids[0]}..: {msg}\n" + self.r.scrub("".join(traceback.format_exception(et, ev, tb))))
        for i in self.ids:
            self.r.unreached(i, verdict, ("could not run: " if blocked else "check did not complete: ") + msg)
        return True


def could_not_start(out: Path, why: str) -> int:
    out.mkdir(parents=True, exist_ok=True)
    rows = [{"id": i, "kind": META[i][0], "layer": META[i][1], "tool": META[i][2], "claim": META[i][3], "expected": "(not evaluated)",
             "observed": f"could not start: {why}", "verdict": "BLOCKED", "evidence_level": LEVEL.get(i, META[i][1])} for i in EXPECTED_IDS]
    (out / "results.jsonl").write_text("".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in rows))
    st = r1lib.final_status(rows, EXPECTED_IDS, EXPECTED_UNRUN)
    (out / "summary.json").write_text(json.dumps({"format": "rlt-leanqec-contrib/summary/r1", "phase": PHASE, "started": False,
                                                  "reason": why, "checks": len(rows), **st, "exit_code": 2}, indent=1, sort_keys=True) + "\n")
    print(f"acceptance-r1: could not start: {why}", file=sys.stderr)
    return 2


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    work, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    fresh = "--fresh-kernel" in sys.argv[3:]
    if sys.version_info < (3, 10):
        return could_not_start(out, "Python >= 3.10 is required")
    if not (work / "upstream").is_dir() or not (work / "rlt-rv/sdk/src").is_dir():
        return could_not_start(out, f"{work} holds no bootstrap (run bootstrap-r1.sh WORKDIR first)")
    sys.path[:0] = [str(work / "rlt-rv/src"), str(work / "rlt-rv/sdk/src")]
    try:
        from rlt_rv.backends import lean_export
        from rlt_rv.correspondence import controls
        from rlt_sdk.lean_backends import OxiLean, compare_engines
    except Exception as exc:  # the rlt-rv checkout itself is unusable
        return could_not_start(out, f"rlt-rv/rlt-sdk cannot be imported: {exc}")

    out.mkdir(parents=True, exist_ok=True)
    (out / "errors.log").write_text("")
    r = Run(work, out)
    r.state["fresh"] = fresh
    up = r.up
    oxi_exe, nan_exe = str(work / "oxi/oxilean-verify"), str(work / "nanoda/rlt-oxi-nanoda-perdecl")
    files = MAN["upstream"]["files_sha256"]
    try:
        _run(r, work, out, fresh, up, oxi_exe, nan_exe, files, lean_export, controls, OxiLean, compare_engines)
    finally:
        for i in EXPECTED_IDS:  # whatever stopped the run, every registered row gets a verdict
            r.unreached(i, "NOT_RUN", "not reached")
        code = write_results(r, work, out)
    return code


def lockfile_check(r, work: Path) -> None:
    lk = {p: (a.sha256(work / p) if (work / p).is_file() else "missing") for p in REG["lockfiles"]}
    r.check("ID-lockfiles", "baseline", "identity", "sha256", NEW["ID-lockfiles"][3], {p: v["sha256"] for p, v in REG["lockfiles"].items()}, lk)


def identity_section(r, work: Path) -> None:
    """Levels 3-5 for both kernels. Also used, on altered copies, by controls_r1.py."""
    st = r1lib.kernel_states(work)
    r.state["kstates"] = st
    try:
        rec = json.loads((work / r1lib.BUILD_RECORD).read_text())
    except (OSError, ValueError):
        rec = None
    want_tc = REG["reference_build_environment"]["rust_toolchain"]
    r.check("ID-rust-toolchain", "baseline", "identity", "build records", NEW["ID-rust-toolchain"][3],
            {"nanoda": want_tc, "oxilean": want_tc, "r1-build-record": REG["reference_build_environment"]["rustc"]},
            {"nanoda": st["nanoda"]["provenance_rust_toolchain"], "oxilean": st["oxilean"]["provenance_rust_toolchain"],
             "r1-build-record": (rec or {}).get("toolchain", {}).get("rustc")})
    r.check("ID-nanoda-provenance", "baseline", "identity", NEW["ID-nanoda-provenance"][2], NEW["ID-nanoda-provenance"][3],
            [True, "pinned"], [st["nanoda"]["provenance_ok"], st["nanoda"].get("variant")], detail=st["nanoda"]["detail"])
    r.check("ID-oxilean-provenance", "baseline", "identity", NEW["ID-oxilean-provenance"][2], NEW["ID-oxilean-provenance"][3],
            True, st["oxilean"]["available"], detail=st["oxilean"]["detail"])
    r.check("ID-build-record", "baseline", "identity", NEW["ID-build-record"][2], NEW["ID-build-record"][3], [], st["oxilean"]["build_record_findings"])
    env = (rec or {}).get("build_environment") or r1lib.build_environment()
    r.check("ID-build-environment", "baseline", "identity", NEW["ID-build-environment"][2], NEW["ID-build-environment"][3], [],
            r1lib.environment_findings(env), environment_source="r1-build-record.json" if rec else "this machine now (no build record)",
            os=env.get("os"), crt_objects={k: v.get("package") for k, v in env.get("crt_objects", {}).items()})
    r.check("ID-nanoda-build", "baseline", "identity", "rlt_rv.backends.nanoda", "the Nanoda build is the registered pinned variant, same executable digest",
            ["pinned", TOOLS["nanoda"]["harness_executable_sha256"]], [st["nanoda"].get("variant"), st["nanoda"]["sha256"]])
    r.check("ID-oxilean-build", "baseline", "identity", "rlt_sdk.lean_backends", "the OxiLean build matches the SDK pins and its reference executable digest",
            TOOLS["oxilean"]["executable_sha256"], st["oxilean"]["sha256"])
    diag = {}
    for k in r1lib.KERNELS:
        if st[k]["present"] and not st[k]["byte_identity"]:
            diag[k] = r1lib.elf_diagnosis(k, st[k]["executable"])
    r.state["diagnostics"] = {"executables": diag, "kernel_states": {k: {x: v for x, v in s.items() if x != "build_record_findings"} for k, s in st.items()}}


def _run(r, work, out, fresh, up, oxi_exe, nan_exe, files, lean_export, controls, OxiLean, compare_engines):
    # ------------------------------------------------------------------ levels 1-2: source and dependency identity
    with Section(r, ["ID-upstream", "ID-fork-preserved", "ID-toolchain", "ID-dependencies", "ID-tool-lean4export", "ID-tool-rlt-rv",
                     "ID-tool-rlt", "ID-tool-oxilean", "ID-tool-clean", "ID-lockfiles"]):
        r.check("ID-upstream", "baseline", "identity", "git", META["ID-upstream"][3],
                {"commit": MAN["upstream"]["commit"], "tree": MAN["upstream"]["tree"], "modified": ""},
                {"commit": a.git(up, "rev-parse", "HEAD"), "tree": a.git(up, "rev-parse", "HEAD^{tree}"), "modified": a.git(up, "status", "--porcelain")})
        diff = sorted(f for f, h in files.items() if not (a.REPO / f).is_file() or a.sha256(a.REPO / f) != h)
        r.check("ID-fork-preserved", "baseline", "identity", "sha256", f"all {len(files)} upstream files are byte-identical on this branch", [], diff)
        _, v = r.sh("lean-version", ["lean", "--version"])
        r.check("ID-toolchain", "baseline", "identity", "lean --version", "Lean is the pinned release build", f"{MAN['lean']['version']} {MAN['lean']['commit']}",
                " ".join(re.findall(r"version ([\d.]+),.*commit ([0-9a-f]{40})", v)[0]) if "commit" in v else v)
        pk = {}
        for n, p in MAN["lake_packages"].items():
            d = up / ".lake/packages" / n
            if not d.is_dir() or a.git(d, "rev-parse", "HEAD") != p["rev"] or a.git(d, "status", "--porcelain", "--untracked-files=no"):
                pk[n] = "differs"
        r.check("ID-dependencies", "baseline", "identity", "git", f"{len(MAN['lake_packages'])} Lake packages are at their pinned revisions, unmodified", {}, pk)
        dirty = {}
        for t, d in (("lean4export", "lean4export"), ("rlt-rv and rlt-sdk", "rlt-rv"), ("rlt", "rlt"), ("oxilean", "oxilean")):
            r.check(f"ID-tool-{d}", "baseline", "identity", "git", f"{t} checkout is the registered commit", TOOLS[t]["commit"], a.git(work / d, "rev-parse", "HEAD"))
            m = a.git(work / d, "status", "--porcelain", "--untracked-files=no")
            if m:
                dirty[d] = sorted(m.split("\n"))
        r.check("ID-tool-clean", "baseline", "identity", "git", NEW["ID-tool-clean"][3], {}, dirty)
        lockfile_check(r, work)

    # ------------------------------------------------------------------ levels 3-5: toolchain, provenance, executable bytes
    with Section(r, ["ID-rust-toolchain", "ID-nanoda-provenance", "ID-oxilean-provenance", "ID-build-record", "ID-build-environment",
                     "ID-nanoda-build", "ID-oxilean-build"]):
        identity_section(r, work)

    # ------------------------------------------------------------------ upstream acceptance environment (Lean)
    with Section(r, ["LEAN-build", "LEAN-acceptance", "LEAN-fresh-replay"]):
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
            r.check("LEAN-fresh-replay", "baseline", "lean", "leanchecker --fresh", "Lean's kernel replays the starter module and every module it imports", 0, rc)
        else:
            r.add("LEAN-fresh-replay", "baseline", "lean", "leanchecker --fresh", "Lean's kernel replays the starter module and every module it imports",
                  0, "requested only with --fresh-kernel", "NOT_RUN")

    # ------------------------------------------------------------------ statements and their export (levels 6, 8)
    with Section(r, ["STMT-inventory", "STMT-no-admissions", "ID-goal-export", "STMT-meaning-digests"]):
        src = (up / "LeanQECContrib.lean").read_text()
        goals = [f"LeanQECContrib.{g}" for g in re.findall(r"^def (\w+Goal) : Prop :=", src, re.M)]
        gexp_path, rc, log = r.export("goals", "LeanQECContrib", goals)
        gexp = lean_export.read(gexp_path)
        r.state.update(src=src, goals=goals, gexp=gexp, gexp_path=gexp_path)
        r.check("STMT-inventory", "baseline", "statement", "lean4export + rlt_rv.lean_export", "16 starter goals are exported as definitions; the export is of the pinned Lean",
                [16, [], ["def"], "4.30.0", MAN["lean"]["commit"], "3.1.0"],
                [len(goals), [g for g in goals if g not in gexp.declarations], sorted({gexp.declarations[g].kind for g in goals if g in gexp.declarations}),
                 gexp.lean_version, gexp.lean_githash, gexp.format_version])
        own = [d for d in gexp.declarations.values() if d.name.startswith("LeanQECContrib.")]
        r.check("STMT-no-admissions", "baseline", "statement", "rlt_rv.lean_export",
                "in the goals' closure the starter module declares no axiom; its only theorems are two helpers Lean generated (NeZero (0 + 1), NeZero (a + 1)); only the permitted axioms occur",
                [[], ["LeanQECContrib.IcebergWeightTwoGoal._proof_1", "LeanQECContrib.ParityBlockConstantGoal._proof_1"], []],
                [sorted(d.name for d in own if d.kind == "axiom"), sorted(d.name for d in own if d.kind == "thm"), sorted(gexp.axioms_in(gexp.declarations) - a.PERMITTED)])
        g = REG["exported_objects"]["goals"]
        r.check("ID-goal-export", "baseline", "identity", "sha256", NEW["ID-goal-export"][3], [g["sha256"], g["records"]], [gexp.sha256, len(gexp.records)])
        reg_inv = {row["goal"]: row["meaning_sha256"] for row in csv.DictReader((ORIG / "inventory.csv").open())}
        r.check("STMT-meaning-digests", "baseline", "statement", "meaning digest", NEW["STMT-meaning-digests"][3], reg_inv,
                {g_: a.meaning_digest(gexp, g_) for g_ in goals})

    # ------------------------------------------------------------------ both kernels on the goal closures (level 7)
    def engines(path):
        doc = compare_engines(path, oxilean=oxi_exe, nanoda=nan_exe, nanoda_variant="pinned")
        got = sorted(e["engine"] for e in doc["engines"] if e["engine"] != "lean")
        if got != ["nanoda", "oxilean"]:  # the SDK drops an unavailable engine silently; R1 never accepts that
            raise Blocked(f"compare_engines ran {got}, not both kernels")
        return doc

    def measured_engines(id, path):
        cfg = r.exp / f"{id}.nanoda.json"
        cfg.write_text(json.dumps({"export_file_path": str(path), "unsafe_permit_all_axioms": True, "unpermitted_axiom_hard_error": False,
                                   "nat_extension": True, "string_extension": True, "num_threads": 1, "stack_size_bytes": 512 << 20,
                                   "print_success_message": False}))
        return [r.sh(f"kernel-oxilean-{id}", [oxi_exe, "--no-color", "--quiet", str(path)])[0], r.sh(f"kernel-nanoda-{id}", [nan_exe, str(cfg)])[0]]

    with Section(r, ["IND-goal-closures"]):
        gexp, gexp_path = r.need("gexp", "goal export"), r.state["gexp_path"]

        def obs():
            gdoc = engines(gexp_path)
            r.state["gdoc"] = gdoc
            return [gdoc["export_replay_classes"], measured_engines("goals", gexp_path)], {"records": len(gexp.records), "export_sha256": gexp.sha256}
        r.kcheck("IND-goal-closures", "compatibility", "OxiLean + Nanoda (rlt_rv.compare_engines)",
                 "both kernels accept every record in the closure of the 16 goal statements (the statements are well typed; no goal is proved)",
                 [{"agree_pass": len(gexp.records)}, [0, 0]], obs)

    # inventory.csv: same columns as 001A; kernel columns say NOT_RUN when the kernels did not run
    with Section(r, []):
        src, goals, gexp = r.need("src", "starter source"), r.state["goals"], r.state["gexp"]
        by = {row["record"]: row for row in r.state["gdoc"]["rows"]} if "gdoc" in r.state else {}
        inv = []
        for g_ in goals:
            names, _ = gexp.closure({g_})
            short = g_.split(".")[1]
            inv.append({"goal": g_, "source_line": src[:src.index(f"def {short} ")].count("\n") + 1, "proof_status": "NOT_RUN",
                        "closure_records": len({gexp.record_of(n) for n in names}), "closure_axioms": " ".join(sorted(gexp.axioms_in(names))),
                        "oxilean_closure": by[g_]["closure"]["oxilean"]["outcome"] if by else "NOT_RUN",
                        "nanoda_closure": by[g_]["closure"]["nanoda"]["outcome"] if by else "NOT_RUN",
                        "rlt_kernel": "BLOCKED", "meaning_sha256": a.meaning_digest(gexp, g_)})
        with open(out / "inventory.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(inv[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(inv)

    # ------------------------------------------------------------------ controls through the upstream gate (Lean)
    fx = a.RES / "fixtures"
    with Section(r, ["POS-instances", "BND-boundaries"] + list(a.NEGATIVE) + ["N07-upstream-scope"]):
        for id, kind, f in (("POS-instances", "positive_control", fx / "positive/InstanceControl.lean"),
                            ("BND-boundaries", "boundary_control", fx / "boundary/Boundary.lean")):
            rc, stage, log = r.gate(id, [f])
            ax = {m[0]: m[1] for m in re.findall(r"'(RLT001A[\w.]+)' depends on axioms: \[(.*?)\]", log)}
            n = len(re.findall(r"^#print axioms", f.read_text(), re.M))
            r.check(id, kind, "lean", "scripts/check-submissions.sh (unmodified)", f"{n} theorems of {f.name} pass build, axiom audit and kernel replay",
                    [0, "accepted", n, True], [rc, stage, len(ax), all(set(x.split(", ")) <= a.PERMITTED for x in ax.values())], axioms=ax)
        for name, (want, pattern) in a.NEGATIVE.items():
            rc, stage, log = r.gate(name, [fx / f"negative/{name}.lean"])
            r.check(name, "negative_control", "lean", "scripts/check-submissions.sh (unmodified)", f"rejected at stage '{want}' with its registered diagnostic",
                    [True, want, True], [rc != 0, stage, re.search(pattern, log) is not None])
        rc, stage, _ = r.gate("N07_NearMissStatement", [fx / "negative/N07_NearMissStatement.lean"])
        r.check("N07-upstream-scope", "evidence", "lean", "scripts/check-submissions.sh (unmodified)",
                "a valid proof of a weaker look-alike statement passes the upstream script: statement review is outside its scope, as upstream's README says",
                [0, "accepted"], [rc, stage])

    with Section(r, ["N08-upstream-scope", "N08-tampered-statement", "ID-upstream-restored"]):
        src, goals, gexp = r.need("src", "starter source"), r.state["goals"], r.state["gexp"]
        starter = up / "LeanQECContrib.lean"
        old, new = "∀ m : ℕ, 2 ≤ m → icebergCheck m *", "∀ m : ℕ, 3 ≤ m → icebergCheck m *"
        assert src.count(old) == 1
        try:
            starter.write_text(src.replace(old, new))
            rc, stage, _ = r.gate("N08_TamperedStarter")
            p8, _, _ = r.export("N08", "LeanQECContrib", goals)
            tampered = a.sha256(starter)
        finally:
            a.git(up, "checkout", "--", "LeanQECContrib.lean")
        e8 = lean_export.read(p8)
        changed = [g_ for g_ in goals if a.meaning_digest(e8, g_) != a.meaning_digest(gexp, g_)]
        r.check("N08-upstream-scope", "evidence", "lean", "scripts/check-submissions.sh (unmodified)",
                "the script accepts a starter kit with one weakened statement: keeping the statements unchanged is a review matter", [0, "accepted"], [rc, stage])
        r.check("N08-tampered-statement", "negative_control", "statement", "RLT source pin + meaning digest",
                "RLT detects the weakened statement in the source pin and in exactly that goal's digest",
                [True, ["LeanQECContrib.IcebergOrthogonalityGoal"]], [tampered != files["LeanQECContrib.lean"], changed])
        rc, _ = r.sh("restore-build", ["lake", "build", "LeanQECContrib"])
        r.check("ID-upstream-restored", "baseline", "identity", "git", "the upstream checkout is unmodified again and builds", ["", 0], [a.git(up, "status", "--porcelain"), rc])

    # ------------------------------------------------------------------ independent kernels on the controls (level 7)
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

    def oxi():
        if "ox" not in r.state:
            r.state["ox"] = OxiLean(oxi_exe)  # raises MissingDependency when the SDK refuses the build: rows become BLOCKED
        return r.state["ox"]

    inst = {"RLT001A.Instance.icebergM2": "RLT001A.Instance.IcebergM2", "RLT001A.Instance.triangleParity": "RLT001A.Instance.TriangleParity"}
    with Section(r, ["IND-sdk-gate-positive", "IND-engines-positive"]):
        sp, _, _ = build_and_export(fx / "positive/InstanceControl.lean", list(inst.values()), "positive-statements")
        pp, _, _ = build_and_export(fx / "positive/InstanceControl.lean", list(inst), "positive")
        r.state["pp"] = pp
        digests = {t: a.expected_digest(lean_export.read(sp), g_, t) for t, g_ in inst.items()}

        def o1():
            res = oxi().verify(pp, list(inst), statement_digests=digests)
            return [res.assessment, res.failed, res.unresolved], {}
        r.kcheck("IND-sdk-gate-positive", "positive_control", "rlt_sdk.lean_backends.OxiLean.verify",
                 "the full SDK gate (identity, closure, axioms, statement digest derived without a challenge proof) accepts the closed instances",
                 ["VERIFIED_PASS", [], []], o1, needs=("oxilean",))

        def o2():
            c = engines(pp)["export_replay_classes"]
            return list(c), {"records": c}
        r.kcheck("IND-engines-positive", "positive_control", "OxiLean + Nanoda", "both kernels accept every record of the positive control", ["agree_pass"], o2)

    def both(path, record):
        doc = engines(path)
        row = next(x for x in doc["rows"] if x["record"] == record)
        return {e: row["cells"][e]["outcome"] for e in ("oxilean", "nanoda")}, doc["export_replay_classes"]

    with Section(r, ["IND-engines-boundary"]):
        b_names = re.findall(r"^#print axioms (\S+)", (fx / "boundary/Boundary.lean").read_text(), re.M)
        bp, _, _ = build_and_export(fx / "boundary/Boundary.lean", b_names, "boundary")

        def o3():
            c = engines(bp)["export_replay_classes"]
            return list(c), {"records": c}
        r.kcheck("IND-engines-boundary", "boundary_control", "OxiLean + Nanoda",
                 "both kernels accept every record of the six boundary theorems, the counterexamples included", ["agree_pass"], o3)

    with Section(r, ["N06-independent"]):
        n6, _, _ = build_and_export(fx / "negative/N06_KernelBypass.lean", ["RLT001A.N06.claim"], "N06")

        def o4():
            cells, cl = both(n6, "RLT001A.N06.claim")
            return [cells, cl.get("agree_fail")], {"records": cl}
        r.kcheck("N06-independent", "negative_control", "OxiLean + Nanoda", "both kernels reject the ill-typed proof and nothing else",
                 [{"oxilean": "FAIL", "nanoda": "FAIL"}, 1], o4)

    with Section(r, ["N09-swapped-proof"]):
        pp = r.need("pp", "positive-control export")
        swapped = r.exp / "N09.ndjson"
        controls.dump(controls.swap_field(controls.load(pp), "RLT001A.Instance.triangleParity", "RLT001A.Instance.icebergM2", "value"), swapped)

        def o5():
            cells, cl = both(swapped, "RLT001A.Instance.triangleParity")
            return cells, {"records": cl}
        r.kcheck("N09-swapped-proof", "negative_control", "rlt_rv.correspondence.controls + both kernels",
                 "a theorem given another theorem's proof in the export is rejected by both kernels", {"oxilean": "FAIL", "nanoda": "FAIL"}, o5)

    goal = "LeanQECContrib.IcebergOrthogonalityGoal"
    for id, fxn, thm, want_fail in (("N02-sdk-gate", "N02_SilencedSorry", "RLT001A.N02.claim", ["RLT001A.N02.claim:axiom_policy"]),
                                    ("N03-sdk-gate", "N03_CustomAxiom", "RLT001A.N03.claim", ["RLT001A.N03.claim:axiom_policy"]),
                                    ("N07-sdk-gate", "N07_NearMissStatement", "RLT001A.N07.claim", ["RLT001A.N07.claim:statement_correspondence"])):
        with Section(r, [id]):
            gexp = r.need("gexp", "goal export")
            p, _, _ = build_and_export(fx / f"negative/{fxn}.lean", [thm], id[:3])

            def o6(p=p, thm=thm):
                res = oxi().verify(p, [thm], statement_digests={thm: a.expected_digest(gexp, goal, thm)})
                return [res.assessment, res.failed, res.requirements[f"{thm}:statement_correspondence"]["status"]], {}
            r.kcheck(id, "negative_control", "rlt_sdk.lean_backends.OxiLean.verify",
                     "type-correct but not established: " + ("it states the real goal, on a forbidden axiom" if "axiom" in want_fail[0] else "it states something other than the registered goal"),
                     ["NOT_ESTABLISHED", want_fail, "FAILED" if "statement" in want_fail[0] else "SATISFIED"], o6, needs=("oxilean",))

    with Section(r, ["N10-missing-target"]):
        p10, rc10, log10 = r.export("N10", "LeanQECContrib", ["LeanQECContrib.hgpX", "LeanQECContrib.DoesNotExist"])

        def o7():
            res = oxi().verify(p10, ["LeanQECContrib.DoesNotExist"], statement_digests={"LeanQECContrib.DoesNotExist": "0" * 64})
            return [rc10, "not found in environment" in log10, res.assessment, "LeanQECContrib.DoesNotExist:target_present" in res.failed], {}
        r.kcheck("N10-missing-target", "negative_control", "lean4export + SDK gate",
                 "lean4export exits 0 for an unknown name; the SDK gate refuses the absent target", [0, True, "NOT_ESTABLISHED", True], o7, needs=("oxilean",))

    with Section(r, ["N11-truncated-export"]):
        pp = r.need("pp", "positive-control export")
        trunc = r.exp / "N11.ndjson"
        trunc.write_bytes(Path(pp).read_bytes()[:-200])
        try:
            lean_export.read(trunc)
            got = "read"
        except lean_export.ExportError:
            got = "ExportError"
        r.check("N11-truncated-export", "negative_control", "independent", "rlt_rv.lean_export", "a truncated export is refused", "ExportError", got)

    with Section(r, ["CAND-ingredients"]):
        cp, _, _ = r.export("candidate-ingredients", "LeanQECContrib", a.INGREDIENTS)
        cexp = lean_export.read(cp)

        def o8():
            cc = engines(cp)
            r.state["cc"] = cc
            return [[n for n in a.INGREDIENTS if n not in cexp.declarations], cc["export_replay_classes"], sorted(cexp.axioms_in(cexp.declarations) - a.PERMITTED),
                    measured_engines("candidate-ingredients", cp)], {"records": len(cexp.records)}
        r.kcheck("CAND-ingredients", "compatibility", "OxiLean + Nanoda",
                 "the Mathlib lemmas a counting proof of the recommended goal would use are present and replay in both kernels",
                 [[], {"agree_pass": len(cexp.records)}, [], [0, 0]], o8)

    # ------------------------------------------------------------------ the RLT kernel
    rlt_ids = ["RLT-instance-iceberg", "RLT-instance-walk", "RLT-parity-core", "RLT-parity-core-in-Q", "RLT-negative", "RLT-language-boundary"]
    with Section(r, rlt_ids):
        from rlt_sdk import RLT
        rlt = RLT(root=work / "rlt")
        r.state["rlt_identity"] = rlt.identity.to_dict() if hasattr(rlt, "identity") else {}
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

    with Section(r, ["COMP-closed-walk"]):
        bf = a.closed_walk_bruteforce(6, 4)
        r.check("COMP-closed-walk", "evidence", "computation", "accept.py (exhaustive)", "the recommended goal has no counterexample with r <= 6 and |V| <= 4; without its hypothesis it has some",
                [0, True], [bf["counterexamples"], bf["counterexamples_without_hypothesis"] > 0], counts=bf)


def write_results(r: Run, work: Path, out: Path) -> int:
    order = {i: n for n, i in enumerate(EXPECTED_IDS)}
    rows = sorted(r.rows, key=lambda x: order.get(x["id"], len(order)))
    (out / "results.jsonl").write_text("".join(r.scrub(json.dumps(x, sort_keys=True, ensure_ascii=False)) + "\n" for x in rows))
    expected_unrun = {**EXPECTED_UNRUN, **({} if r.state.get("fresh") else {"LEAN-fresh-replay": "NOT_RUN"})}
    st = r1lib.final_status(rows, EXPECTED_IDS, expected_unrun)
    kinds = sorted({x["kind"] for x in rows})
    gdoc, cc = r.state.get("gdoc"), r.state.get("cc")
    summary = {
        "format": "rlt-leanqec-contrib/summary/r1", "phase": PHASE, "started": True, "checks": len(rows), **st,
        "by_kind": {k: {v: n for v in r1lib.VERDICTS if (n := sum(x["verdict"] == v and x["kind"] == k for x in rows))} for k in kinds},
        "blocked": [x["id"] for x in rows if x["verdict"] == "BLOCKED"], "not_run": [x["id"] for x in rows if x["verdict"] == "NOT_RUN"],
        "inconclusive": [x["id"] for x in rows if x["verdict"] == "INCONCLUSIVE"], "failed": [x["id"] for x in rows if x["verdict"] == "FAIL"],
        "evidence_levels": r1lib.evidence_levels(rows),
        "executable_identity_established": {k: s["identity_established"] for k, s in r.state.get("kstates", {}).items()},
        "goals_proved": 0,
        "per_kernel_goal_closure_records": {e: {o: sum(row["cells"][e]["outcome"] == o for row in gdoc["rows"]) for o in {row["cells"][e]["outcome"] for row in gdoc["rows"]}}
                                            for e in ("oxilean", "nanoda")} if gdoc else "NOT_RUN",
        "kernel_disagreements": sum(d["export_replay_classes"].get("kernel_disagreement", 0) for d in (gdoc, cc) if d) if gdoc else "NOT_RUN",
        "rlt_identity": r.state.get("rlt_identity", {}).get("status"),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    # Machine-specific evidence, kept apart from the deterministic files above.
    (out / "diagnostics.json").write_text(r.scrub(json.dumps(r.state.get("diagnostics", {}), indent=1, sort_keys=True)) + "\n")
    cmp = []
    mine = {x["id"]: x for x in rows}
    for o in ORIG_ROWS:
        m = mine.get(o["id"])
        cmp.append({"id": o["id"], "001a_verdict": o["verdict"], "r1_verdict": m["verdict"] if m else None,
                    "same_verdict": bool(m) and m["verdict"] == o["verdict"], "same_observation": bool(m) and m["observed"] == o["observed"]})
    (out / "comparison-001a.json").write_text(json.dumps({"rows": cmp, "same_verdict": sum(c["same_verdict"] for c in cmp),
                                                          "same_observation": sum(c["same_observation"] for c in cmp), "of": len(cmp)}, indent=1) + "\n")
    rec = work / r1lib.BUILD_RECORD
    if rec.is_file():
        (out / r1lib.BUILD_RECORD).write_text(r.scrub(rec.read_text()))
    if r.meas.is_file():
        r.meas.write_text(r.scrub(r.meas.read_text()))
    print(json.dumps(summary["verdicts"]), "exit", st["exit_code"], "| failed:", summary["failed"], "| inconclusive:", summary["inconclusive"],
          "| blocked:", summary["blocked"], "| not run:", summary["not_run"])
    return st["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
