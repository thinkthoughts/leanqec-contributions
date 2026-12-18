"""RLT-LEANQEC-CONTRIB-001A-R1: identity, environment and gating rules shared by accept_r1.py and controls_r1.py.

Nothing here registers a digest. Registered values come from registry.json (which cites the 001A manifest for
every executable digest) and are only compared against.

Evidence levels (R5), never merged; a row carries exactly one:
  1 source identity          2 dependency identity     3 toolchain identity       4 build provenance
  5 executable byte identity 6 exported proof-object identity
  7 independent kernel acceptance                       8 mathematical statement correspondence
Rows outside this chain (Lean's own gate, the RLT kernel, computation) carry the layer name instead.

Gating rule (R5, R7 control NC-R08): a row whose evidence depends on an independent kernel is PASS only if that
kernel's executable identity is established (levels 3, 4 and 5 all hold for it). Otherwise:
  kernel unavailable or refused        -> BLOCKED  (the check could not run)
  kernel ran, identity not established -> INCONCLUSIVE if the observation matched, FAIL if it did not
A semantic result therefore never stands in for a failed executable identity check.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
R1 = HERE.parent
REG = json.loads((R1 / "registry.json").read_text())
VERDICTS = ("PASS", "FAIL", "BLOCKED", "INCONCLUSIVE", "NOT_RUN")
KERNELS = ("oxilean", "nanoda")
BUILD_RECORD = "r1-build-record.json"
BUILD_RECORD_FORMAT = "rlt-leanqec-contrib/r1-build-record/1"
VOLATILE_SECTIONS = (".comment", ".note.gnu.build-id")


def sha256(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------ ELF diagnostics (never an identity verdict)
def elf_sections(path) -> dict[str, list]:
    """{section: [sha256 of its bytes, size]} for every section with file contents (NOBITS excluded)."""
    data = Path(path).read_bytes()
    out = subprocess.run(["readelf", "-SW", str(path)], capture_output=True, text=True).stdout
    secs = {}
    for line in out.splitlines():
        m = re.match(r"\s*\[\s*\d+\]\s+(\S+)\s+(\S+)\s+[0-9a-f]+\s+([0-9a-f]+)\s+([0-9a-f]+)", line)
        if m and m[2] != "NOBITS" and m[1] != "NULL":
            off, size = int(m[3], 16), int(m[4], 16)
            secs[m[1]] = [hashlib.sha256(data[off:off + size]).hexdigest(), size]
    return secs


def elf_comment(path) -> list[str]:
    out = subprocess.run(["readelf", "-p", ".comment", str(path)], capture_output=True, text=True).stdout
    return [l.split("]", 1)[1].strip() for l in out.splitlines() if re.match(r"\s*\[\s*[0-9a-f]+\]", l)]


def elf_diagnosis(kernel: str, path) -> dict:
    """Which sections differ from the registered build. Diagnostic only: it explains a byte-identity failure and
    never replaces it. The reference section digests were taken from the executable whose SHA-256 is registered."""
    ref = REG["executables"][kernel]
    try:
        secs = elf_sections(path)
    except (OSError, ValueError) as exc:
        return {"readable": False, "error": str(exc)}
    want = ref["sections"]
    differing = sorted(k for k in set(want) | set(secs) if want.get(k) != secs.get(k))
    return {"readable": True, "sections_differing": differing,
            "differences_confined_to_volatile_metadata": bool(differing) and set(differing) <= set(VOLATILE_SECTIONS),
            "comment": elf_comment(path), "registered_comment": ref["comment"]}


# ------------------------------------------------------------------ environment
def _first(cmd) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return (r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr).strip() else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _dpkg_owner(path: str) -> str | None:
    """'package version' of the Debian package that installed path, or None."""
    if not path or not os.path.isabs(path):
        return None
    if not shutil.which("dpkg"):
        return None
    for p in dict.fromkeys((os.path.normpath(path), os.path.realpath(path))):
        r = subprocess.run(["dpkg", "-S", p], capture_output=True, text=True)
        if r.returncode == 0:
            pkg = r.stdout.split(":")[0].strip()
            arch_pkg = r.stdout.split(": ")[0].strip()
            v = subprocess.run(["dpkg-query", "-W", "-f=${Version}", arch_pkg], capture_output=True, text=True).stdout.strip()
            return f"{pkg} {v}"
    return None


def build_environment() -> dict:
    """The parts of the machine that can enter a Rust executable, observed here."""
    osr = {}
    try:
        for l in Path("/etc/os-release").read_text().splitlines():
            if "=" in l:
                k, v = l.split("=", 1)
                osr[k] = v.strip('"')
    except OSError:
        pass
    crt = {}
    for obj in ("crtbeginS.o", "crtendS.o", "Scrt1.o", "crti.o", "crtn.o"):
        p = _first(["gcc", f"-print-file-name={obj}"])
        crt[obj] = {"path": p, "package": _dpkg_owner(p)}
    img = Path("/opt/build-environment.txt")
    return {
        "os": osr.get("PRETTY_NAME"), "os_id": osr.get("ID"), "os_version_id": osr.get("VERSION_ID"),
        "machine": os.uname().machine, "kernel": os.uname().release,
        "rustc": _first(["rustc", "-V"]), "cargo": _first(["cargo", "-V"]), "rustup_toolchain_env": os.environ.get("RUSTUP_TOOLCHAIN"),
        "gcc": _first(["gcc", "--version"]), "ld": _first(["ld", "--version"]), "glibc": _first(["ldd", "--version"]),
        "crt_objects": crt,
        "container_image": {"build_environment": img.read_text().splitlines() if img.is_file() else None,
                            "image": os.environ.get("RLT_R1_IMAGE"), "image_id": os.environ.get("RLT_R1_IMAGE_ID"),
                            "base": os.environ.get("RLT_R1_BASE")},
    }


def environment_findings(env: dict) -> list[str]:
    """Differences between an observed build environment and the registered reference. Empty when they agree."""
    ref = REG["reference_build_environment"]
    found = []
    if env.get("machine") != ref["machine"]:
        found.append(f"machine {env.get('machine')} (registered {ref['machine']})")
    if env.get("rustc") != ref["rustc"]:
        found.append(f"rustc '{env.get('rustc')}' (registered '{ref['rustc']}')")
    for obj, want in ref["crt_object_packages"].items():
        got = (env.get("crt_objects") or {}).get(obj, {}).get("package")
        if got != want:
            found.append(f"{obj} from '{got}' (registered '{want}')")
    return found


# ------------------------------------------------------------------ build record written by bootstrap-r1.sh
def build_record_findings(work: Path, exes: dict[str, Path]) -> list[str]:
    """Is every executable the one bootstrap-r1.sh built in this work directory, with the registered toolchain?"""
    p = work / BUILD_RECORD
    if not p.is_file():
        return [f"no {BUILD_RECORD}: the executables were not built by bootstrap-r1.sh in this work directory (stale or foreign build)"]
    try:
        rec = json.loads(p.read_text())
    except (OSError, ValueError) as exc:
        return [f"{BUILD_RECORD} unreadable: {exc}"]
    found = []
    if rec.get("format") != BUILD_RECORD_FORMAT:
        found.append(f"{BUILD_RECORD} has format {rec.get('format')!r}")
    if rec.get("workdir_was_empty") is not True:
        found.append("bootstrap did not start from an empty work directory")
    tc = rec.get("toolchain", {})
    if tc.get("rustc") != REG["reference_build_environment"]["rustc"] or not str(tc.get("cargo", "")).startswith("cargo 1.97.0 "):
        found.append(f"recorded toolchain {tc.get('rustc')!r} / {tc.get('cargo')!r} is not the registered 1.97.0")
    for k, exe in exes.items():
        want = rec.get("executables", {}).get(k)
        if not exe.is_file():
            found.append(f"{k}: executable missing")
        elif want != sha256(exe):
            found.append(f"{k}: executable differs from the one recorded at build time (replaced after bootstrap)")
    return found


# ------------------------------------------------------------------ kernel identity and gating
def kernel_states(work: Path) -> dict:
    """Availability (as the SDK decides it) and identity (levels 3-5, as R1 decides it) of both kernels.
    Never raises; every reason is kept."""
    from rlt_sdk.lean_backends import nanoda_status, oxilean_status
    from rlt_rv.backends.nanoda import NanodaIdentityError, identify

    exes = {"oxilean": work / "oxi/oxilean-verify", "nanoda": work / "nanoda/rlt-oxi-nanoda-perdecl"}
    record = build_record_findings(work, exes)
    st = {}
    for k, exe in exes.items():
        reg = REG["executables"][k]["sha256"]
        s = {"executable": str(exe), "present": exe.is_file(), "registered_sha256": reg, "build_record_findings": record}
        s["sha256"] = sha256(exe) if s["present"] else None
        s["byte_identity"] = s["sha256"] == reg
        if k == "oxilean":
            o = oxilean_status(str(exe)) if s["present"] else None
            s["available"] = bool(o and o.available)
            s["provenance_ok"] = s["available"]
            s["detail"] = o.detail if o else "executable missing"
            prov = exe.parent / "build-provenance.json"
            try:
                s["provenance_rust_toolchain"] = json.loads(prov.read_text()).get("rust_toolchain")
            except (OSError, ValueError):
                s["provenance_rust_toolchain"] = None
        else:
            n = nanoda_status(str(exe)) if s["present"] else None
            s["available"] = bool(n and n.available)
            s["detail"] = n.detail if n else "executable missing"
            try:
                ident = identify(exe) if s["present"] else None
                s["variant"] = ident.variant if ident else None
                s["provenance_ok"] = bool(ident and ident.variant == "pinned")
                if ident and ident.variant == "unidentified":
                    s["detail"] += " [R1: a build without a build record never establishes identity]"
            except NanodaIdentityError as exc:
                s["variant"], s["provenance_ok"], s["detail"] = None, False, str(exc)
            prov = exe.parent / "nanoda-provenance.json"
            try:
                s["provenance_rust_toolchain"] = json.loads(prov.read_text()).get("toolchain")
            except (OSError, ValueError):
                s["provenance_rust_toolchain"] = None
        s["toolchain_ok"] = s["provenance_rust_toolchain"] == REG["reference_build_environment"]["rust_toolchain"]
        s["identity_established"] = bool(s["available"] and s["provenance_ok"] and s["toolchain_ok"] and s["byte_identity"] and not record)
        st[k] = s
    return st


def gated_verdict(matched: bool, states: dict, needs=KERNELS) -> tuple[str, dict]:
    """Verdict for a row resting on independent kernels that did run. See the module docstring."""
    unestablished = [k for k in needs if not states[k]["identity_established"]]
    if not unestablished:
        return ("PASS" if matched else "FAIL"), {"executable_identity": "ESTABLISHED"}
    return ("INCONCLUSIVE" if matched else "FAIL"), {
        "executable_identity": "NOT_ESTABLISHED", "identity_not_established_for": unestablished,
        "note": "semantic result from an executable whose identity is not established; it does not substitute for executable identity"}


def blocked_reason(states: dict, needs=KERNELS) -> str | None:
    """Why a kernel-dependent row cannot run, or None."""
    why = [f"{k}: {states[k]['detail']}" for k in needs if not states[k]["available"]]
    return "; ".join(why) or None


def final_status(rows: list[dict], expected_ids: list[str], expected_unrun: dict[str, str]) -> dict:
    """Totals and the exit code. 0: every check ran and passed, apart from the registered BLOCKED/NOT_RUN rows.
    1: some check FAILED or was INCONCLUSIVE. 3: nothing failed, but checks that should have run did not."""
    count = {v: sum(x["verdict"] == v for x in rows) for v in VERDICTS}
    unexpected_unrun = sorted(x["id"] for x in rows if x["verdict"] in ("BLOCKED", "NOT_RUN") and expected_unrun.get(x["id"]) != x["verdict"])
    missing = sorted(set(expected_ids) - {x["id"] for x in rows})
    if count["FAIL"] or count["INCONCLUSIVE"]:
        code = 1
    elif unexpected_unrun or missing:
        code = 3
    else:
        code = 0
    return {"verdicts": count, "unexpected_blocked_or_not_run": unexpected_unrun, "missing_rows": missing,
            "accepted": code == 0, "exit_code": code}


def evidence_levels(rows: list[dict]) -> dict:
    """Per evidence level: rows and the weakest verdict among them (FAIL > INCONCLUSIVE > BLOCKED > NOT_RUN > PASS)."""
    order = ["FAIL", "INCONCLUSIVE", "BLOCKED", "NOT_RUN", "PASS"]
    names = {1: "source identity", 2: "dependency identity", 3: "toolchain identity", 4: "build provenance",
             5: "executable byte identity", 6: "exported proof-object identity", 7: "independent kernel acceptance",
             8: "mathematical statement correspondence"}
    out = {}
    for lvl, name in names.items():
        rs = [x for x in rows if x.get("evidence_level") == lvl]
        vs = [x["verdict"] for x in rs]
        out[f"{lvl} {name}"] = {"status": next((v for v in order if v in vs), "NO_ROWS"), "rows": {v: sorted(x["id"] for x in rs if x["verdict"] == v) for v in order if v in vs}}
    return out
