#!/usr/bin/env python3
"""RLT-LEANQEC-CONTRIB-001A-R1 negative controls for build identity (R7). Offline; about one minute.

    python3 controls_r1.py WORKDIR OUTDIR

WORKDIR is a work directory produced by bootstrap-r1.sh. Each control copies the identity-relevant files of
WORKDIR (executables, build records, lockfiles) into a scratch directory, applies one defect, and runs the same
code accept_r1.py runs: accept_r1.identity_section, accept_r1.lockfile_check, Run.kcheck, r1lib.final_status and
bootstrap-r1.sh's preflight. A control is PASS only if the defect is detected by the registered row, with the
registered verdict, for the registered reason (a regular expression over the row's observation and detail).
PC-R00 is the positive control: the unaltered copy must establish identity, or the negatives would prove nothing.

Writes OUTDIR/controls-r1.jsonl and OUTDIR/controls-r1-summary.json. Exit 0: every control PASS. Exit 1: some control
not detected. Exit 3: PC-R00 failed (the build does not establish identity), so the negatives are BLOCKED, not run.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # never leave caches in the repository, which may be mounted read-only
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    work, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    sys.path[:0] = [str(work / "rlt-rv/src"), str(work / "rlt-rv/sdk/src")]
    import accept_r1 as A
    import r1lib
    out.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="r1-controls-"))
    results = []

    def copy_work(name) -> Path:
        w = scratch / name
        for rel in ("oxi/oxilean-verify", "oxi/build-provenance.json", "nanoda/rlt-oxi-nanoda-perdecl", "nanoda/nanoda-provenance.json",
                    r1lib.BUILD_RECORD, *r1lib.REG["lockfiles"]):
            (w / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(work / rel, w / rel)
        return w

    def identity(w: Path) -> dict:
        r = A.Run(w, w / "_out")
        with contextlib.redirect_stdout(io.StringIO()):  # the rows are judged below, not printed
            A.identity_section(r, w)
            A.lockfile_check(r, w)
        return {"rows": {x["id"]: x for x in r.rows}, "states": r.state["kstates"], "run": r}

    def text(row) -> str:
        return json.dumps([row.get("observed"), row.get("detail")], ensure_ascii=False)

    def record(cid, intent, expect, detected: dict, ok: bool):
        detected = json.loads(json.dumps(detected).replace(str(scratch), "$SCRATCH"))  # no host paths in the evidence
        results.append({"id": cid, "intent": intent, "expected_detection": expect, "observed": detected,
                        "verdict": "PASS" if ok else "FAIL"})
        print(f"{'PASS' if ok else 'FAIL':<5} {cid:<34} {json.dumps(detected, ensure_ascii=False)[:150]}", flush=True)

    def rows_detect(cid, intent, w, want: dict[str, str], identity_lost=("oxilean", "nanoda"), ignore=()):
        """want: {row id: reason regex}; every named row must be FAIL with that reason, every other identity row PASS
        (rows in `ignore` excepted: they depend on the machine the control runs on)."""
        got = identity(w)
        det, ok = {}, True
        for rid, x in got["rows"].items():
            if rid in ignore:
                continue
            if rid in want:
                hit = x["verdict"] == "FAIL" and re.search(want[rid], text(x)) is not None
                det[rid] = {"verdict": x["verdict"], "reason_matched": hit}
                ok &= hit
            elif x["verdict"] != "PASS":
                det[rid] = {"verdict": x["verdict"], "unexpected": True}
                ok = False
        est = {k: s["identity_established"] for k, s in got["states"].items()}
        det["identity_established"] = est
        ok &= all(not est[k] for k in identity_lost) and all(est[k] for k in r1lib.KERNELS if k not in identity_lost)
        record(cid, intent, {"FAIL rows": want, "identity lost for": list(identity_lost)}, det, ok)
        return got

    def edit_json(p: Path, **kv):
        d = json.loads(p.read_text())
        d.update(kv)
        p.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")

    def rewrite_exe(w: Path, kernel: str, old: bytes, new: bytes):
        """Change bytes of an executable and keep its own build records consistent, so that only the comparison
        with the registered digest can notice."""
        rel = {"oxilean": "oxi/oxilean-verify", "nanoda": "nanoda/rlt-oxi-nanoda-perdecl"}[kernel]
        b = (w / rel).read_bytes()
        assert b.count(old) == 1 and len(old) == len(new)
        (w / rel).write_bytes(b.replace(old, new))
        sha = r1lib.sha256(w / rel)
        edit_json(w / ("oxi/build-provenance.json" if kernel == "oxilean" else "nanoda/nanoda-provenance.json"), executable_sha256=sha)
        rec = json.loads((w / r1lib.BUILD_RECORD).read_text())
        rec["executables"][kernel] = sha
        (w / r1lib.BUILD_RECORD).write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")

    # ---- PC-R00: the unaltered copy
    got = identity(copy_work("pc"))
    bad = {k: x["verdict"] for k, x in got["rows"].items() if x["verdict"] != "PASS"}
    est = {k: s["identity_established"] for k, s in got["states"].items()}
    record("PC-R00-unaltered", "positive control: the copied build establishes identity", "every identity row PASS; identity established for both",
           {"non_pass_rows": bad, "identity_established": est}, not bad and all(est.values()))
    if results[-1]["verdict"] != "PASS":
        # Every negative control alters a build that establishes identity; without one, a detection proves nothing.
        return finish(out, scratch, results, blocked="the build under test does not establish identity (PC-R00), so the negative controls cannot be interpreted")

    # ---- NC-R01 incorrect Rust version
    w = copy_work("r01")
    edit_json(w / "oxi/build-provenance.json", rust_toolchain="1.100.0")
    rows_detect("NC-R01a-rust-version-provenance", "OxiLean built with Rust 1.100.0 (the VPS failure)", w,
                {"ID-rust-toolchain": r"1\.100\.0", "ID-oxilean-provenance": r"differs from the SDK pins on \['rust_toolchain'\]"}, ("oxilean",))
    sh = scratch / "shim"
    sh.mkdir()
    for t, v in (("rustc", "rustc 1.100.0 (0ef1bc386 2026-11-09)"), ("cargo", "cargo 1.100.0 (0f8d2e9b1 2026-11-02)"), ("elan", "elan 4.5.0")):
        (sh / t).write_text(f"#!/bin/sh\necho '{v}'\n")
        (sh / t).chmod(0o755)
    env = {**os.environ, "HOME": str(scratch / "home"), "PATH": f"{sh}:{os.environ['PATH']}", "RUSTUP_TOOLCHAIN": "1.100.0"}
    p = subprocess.run(["bash", str(HERE / "bootstrap-r1.sh"), str(scratch / "r01-work")], capture_output=True, text=True, env=env)
    hit = p.returncode == 65 and "rustc reports 'rustc 1.100.0" in p.stderr and not (scratch / "r01-work/upstream").exists()
    record("NC-R01b-rust-version-preflight", "bootstrap-r1.sh with only Rust 1.100.0 reachable", "exit 65 before anything is built, naming rustc 1.100.0",
           {"exit": p.returncode, "stderr": p.stderr.strip()[-200:]}, hit)

    # ---- NC-R02 incorrect executable digest (records consistent; only the registered digest disagrees)
    w = copy_work("r02")
    rewrite_exe(w, "oxilean", b"rustc version 1.97.0", b"rustc version 1.97.1")
    rows_detect("NC-R02-executable-digest", "OxiLean executable altered, its provenance and build record updated to match", w,
                {"ID-oxilean-build": r"^\[\"(?!f6b543187edb)"}, ("oxilean",))

    # ---- NC-R03 modified provenance
    w = copy_work("r03a")
    edit_json(w / "oxi/build-provenance.json", source_commit="0" * 40)
    rows_detect("NC-R03a-oxilean-provenance", "OxiLean provenance names another source commit", w,
                {"ID-oxilean-provenance": r"differs from the SDK pins on \['source_commit'\]"}, ("oxilean",))
    w = copy_work("r03b")
    edit_json(w / "nanoda/nanoda-provenance.json", harness_sha256="0" * 64)
    rows_detect("NC-R03b-nanoda-provenance", "Nanoda build record names another harness", w,
                {"ID-nanoda-provenance": r"differs from the pins of pinned on \['harness_sha256'\]", "ID-nanoda-build": r"null"}, ("nanoda",))
    w = copy_work("r03c")
    (w / "nanoda/nanoda-provenance.json").unlink()
    rows_detect("NC-R03c-nanoda-provenance-removed", "Nanoda build record deleted (the SDK still offers such a build as 'unidentified')", w,
                {"ID-nanoda-provenance": r"unidentified", "ID-nanoda-build": r"unidentified", "ID-rust-toolchain": r"\"nanoda\": null"}, ("nanoda",))

    # ---- NC-R04 modified dependency lockfile
    w = copy_work("r04")
    with open(w / "oxilean/Cargo.lock", "a") as f:
        f.write("\n[[package]]\nname = \"injected\"\nversion = \"0.0.1\"\n")
    got = identity(w)
    x = got["rows"]["ID-lockfiles"]
    hit = x["verdict"] == "FAIL" and x["observed"]["oxilean/Cargo.lock"] != x["expected"]["oxilean/Cargo.lock"] and \
        all(x["observed"][k] == x["expected"][k] for k in x["expected"] if k != "oxilean/Cargo.lock")
    record("NC-R04a-lockfile", "OxiLean's Cargo.lock altered in the source checkout", "ID-lockfiles FAIL on oxilean/Cargo.lock alone",
           {"verdict": x["verdict"], "differs": sorted(k for k in x["expected"] if x["observed"][k] != x["expected"][k])}, hit)
    w = copy_work("r04b")
    edit_json(w / "oxi/build-provenance.json", cargo_lock_sha256="1" * 64)
    rows_detect("NC-R04b-lockfile-in-provenance", "OxiLean built from another lockfile (provenance records it)", w,
                {"ID-oxilean-provenance": r"\['cargo_lock_sha256'\]"}, ("oxilean",))

    # ---- NC-R05 stale cached executable
    w = copy_work("r05a")
    (w / r1lib.BUILD_RECORD).unlink()
    rows_detect("NC-R05a-stale-no-record", "registered executables left by an earlier (001A) bootstrap, no R1 build record", w,
                {"ID-build-record": r"not built by bootstrap-r1\.sh", "ID-rust-toolchain": r"\"r1-build-record\": null"},
                ignore=("ID-build-environment",))  # without a record, the environment row reads this machine
    w = copy_work("r05b")
    rec = json.loads((w / r1lib.BUILD_RECORD).read_text())
    rec["executables"]["nanoda"] = "2" * 64
    (w / r1lib.BUILD_RECORD).write_text(json.dumps(rec))
    rows_detect("NC-R05b-stale-replaced", "an executable swapped in after bootstrap-r1.sh recorded the build", w,
                {"ID-build-record": r"nanoda: executable differs from the one recorded at build time"})
    nonempty = scratch / "r05c-work"
    (nonempty / "oxi").mkdir(parents=True)
    shutil.copy2(work / "oxi/oxilean-verify", nonempty / "oxi/oxilean-verify")
    p = subprocess.run(["bash", str(HERE / "bootstrap-r1.sh"), str(nonempty)], capture_output=True, text=True)
    record("NC-R05c-stale-workdir", "bootstrap-r1.sh pointed at a work directory that already holds a build",
           "exit 65, 'is not empty', nothing built", {"exit": p.returncode, "stderr": p.stderr.strip()[-160:]},
           p.returncode == 65 and "is not empty" in p.stderr and not (nonempty / "upstream").exists())

    # ---- NC-R06 missing independent kernel
    w = copy_work("r06")
    (w / "nanoda/rlt-oxi-nanoda-perdecl").unlink()
    got = identity(w)
    r = got["run"]
    calls = []
    with contextlib.redirect_stdout(io.StringIO()):
        r.kcheck("IND-goal-closures", "compatibility", "control", "both kernels accept", "agree", lambda: (calls.append(1) or "agree", {}))
    row = next(x for x in r.rows if x["id"] == "IND-goal-closures")
    fs = r1lib.final_status([row], ["IND-goal-closures"], {})
    record("NC-R06-missing-kernel", "Nanoda executable absent", "kernel row BLOCKED, never run, exit code 3 (could not run), not accepted",
           {"verdict": row["verdict"], "observe_called": bool(calls), "observed": row["observed"][:100], "exit_code": fs["exit_code"]},
           row["verdict"] == "BLOCKED" and not calls and "nanoda" in row["observed"] and fs["exit_code"] == 3 and not fs["accepted"])

    # ---- NC-R07 build-environment mismatch (the VPS: Ubuntu 22.04, GCC 11.4.0 runtime objects)
    w = copy_work("r07")
    rec = json.loads((w / r1lib.BUILD_RECORD).read_text())
    for o in ("crtbeginS.o", "crtendS.o"):
        rec["build_environment"]["crt_objects"][o]["package"] = "libgcc-11-dev 11.4.0-1ubuntu1~22.04.5"
    rec["build_environment"]["os"] = "Ubuntu 22.04.5 LTS"
    (w / r1lib.BUILD_RECORD).write_text(json.dumps(rec))
    rows_detect("NC-R07a-build-environment", "build record of a GCC 11.4.0 (Ubuntu 22.04) C runtime", w,
                {"ID-build-environment": r"crtbeginS\.o from 'libgcc-11-dev 11\.4\.0"}, ())
    w = copy_work("r07b")
    rewrite_exe(w, "nanoda", b"(Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0", b"(Ubuntu 11.4.0-1ubuntu1~22.04.5) 11.4.0")
    got = rows_detect("NC-R07b-runtime-objects-in-executable", "Nanoda carrying the GCC 11.4.0 runtime string, records consistent", w,
                      {"ID-nanoda-build": r"pinned"}, ("nanoda",))
    dg = r1lib.elf_diagnosis("nanoda", w / "nanoda/rlt-oxi-nanoda-perdecl")
    record("NC-R07c-diagnosis", "the ELF diagnosis names the cause without changing the verdict", "only .comment differs; it names GCC 11.4.0",
           {"sections_differing": dg["sections_differing"], "comment": dg["comment"]},
           dg["sections_differing"] == [".comment"] and any("11.4.0" in c for c in dg["comment"]) and got["rows"]["ID-nanoda-build"]["verdict"] == "FAIL")

    # ---- NC-R08 semantic acceptance offered in place of executable identity
    w = copy_work("r08")
    rewrite_exe(w, "nanoda", b"rustc version 1.97.0", b"rustc version 1.97.9")
    got = identity(w)
    r = got["run"]
    with contextlib.redirect_stdout(io.StringIO()):
        r.kcheck("IND-goal-closures", "compatibility", "control", "both kernels accept every record", [{"agree_pass": 3072}, [0, 0]],
                 lambda: ([{"agree_pass": 3072}, [0, 0]], {}))
    row = next(x for x in r.rows if x["id"] == "IND-goal-closures")
    fs = r1lib.final_status(r.rows, [x["id"] for x in r.rows], {})
    record("NC-R08-semantic-substitution", "every kernel result as expected, but Nanoda's executable is not the registered one",
           "kernel row INCONCLUSIVE (not PASS), ID-nanoda-build FAIL, not accepted, exit 1",
           {"kernel_row": row["verdict"], "executable_identity": row.get("executable_identity"), "ID-nanoda-build": got["rows"]["ID-nanoda-build"]["verdict"],
            "accepted": fs["accepted"], "exit_code": fs["exit_code"]},
           row["verdict"] == "INCONCLUSIVE" and row.get("executable_identity") == "NOT_ESTABLISHED" and not fs["accepted"] and fs["exit_code"] == 1)

    return finish(out, scratch, results)


CONTROL_IDS = ["PC-R00-unaltered", "NC-R01a-rust-version-provenance", "NC-R01b-rust-version-preflight", "NC-R02-executable-digest",
               "NC-R03a-oxilean-provenance", "NC-R03b-nanoda-provenance", "NC-R03c-nanoda-provenance-removed", "NC-R04a-lockfile",
               "NC-R04b-lockfile-in-provenance", "NC-R05a-stale-no-record", "NC-R05b-stale-replaced", "NC-R05c-stale-workdir",
               "NC-R06-missing-kernel", "NC-R07a-build-environment", "NC-R07b-runtime-objects-in-executable", "NC-R07c-diagnosis",
               "NC-R08-semantic-substitution"]


def finish(out: Path, scratch: Path, results: list, blocked: str | None = None) -> int:
    """Write the evidence. Exit 0: all detected; 1: some control not detected; 3: controls BLOCKED."""
    shutil.rmtree(scratch, ignore_errors=True)
    done = {x["id"] for x in results}
    for cid in CONTROL_IDS:
        if cid not in done:
            results.append({"id": cid, "verdict": "BLOCKED", "observed": blocked or "not reached"})
    (out / "controls-r1.jsonl").write_text("".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in results))
    n = {v: sum(x["verdict"] == v for x in results) for v in ("PASS", "FAIL", "BLOCKED")}
    (out / "controls-r1-summary.json").write_text(json.dumps({"format": "rlt-leanqec-contrib/r1-controls/1", "controls": len(results), "verdicts": n,
                                                             "all_detected": n["FAIL"] == n["BLOCKED"] == 0, "blocked_reason": blocked},
                                                            indent=1, sort_keys=True) + "\n")
    print(json.dumps(n) + (f" BLOCKED: {blocked}" if blocked else ""))
    return 1 if n["FAIL"] else 3 if n["BLOCKED"] else 0


if __name__ == "__main__":
    sys.exit(main())
