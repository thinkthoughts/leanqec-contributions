#!/usr/bin/env python3
"""Run one command, keep its log, and append one JSON line with exit status, wall time, CPU time and peak memory.

    python3 -I measure.py --id STEP --log FILE.log --out measurements.jsonl [--cwd DIR] -- COMMAND ARG...

Peak memory is two figures:
  peak_rss_process_kib  ru_maxrss over waited-for descendants: the largest single process (what GNU time reports);
  peak_rss_tree_kib     the largest sampled sum of VmRSS over the process tree (0.25 s sampling; shared
                        pages are counted once per process, so memory-mapped .olean files inflate it).
The exit status is the command's own.
"""
import argparse, json, os, resource, subprocess, sys, threading, time


def tree_rss(root):
    parent, rss = {}, {}
    for p in filter(str.isdigit, os.listdir("/proc")):
        try:
            st = dict(l.split(":", 1) for l in open(f"/proc/{p}/status", errors="replace") if ":" in l)
            parent[int(p)], rss[int(p)] = int(st["PPid"]), int(st.get("VmRSS", "0 kB").split()[0])
        except (OSError, KeyError, ValueError):
            continue
    total = 0
    for p in rss:
        q = p
        while q and q != root:
            q = parent.get(q, 0)
        total += rss[p] if q == root else 0
    return total


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--id", required=True); a.add_argument("--log", required=True)
    a.add_argument("--out", required=True); a.add_argument("--cwd", default=None)
    a.add_argument("cmd", nargs=argparse.REMAINDER)
    o = a.parse_args()
    cmd = o.cmd[1:] if o.cmd[:1] == ["--"] else o.cmd
    peak, done = [0], threading.Event()
    with open(o.log, "wb") as log:
        t = time.monotonic()
        p = subprocess.Popen(cmd, cwd=o.cwd, stdout=log, stderr=subprocess.STDOUT)

        def sample():
            while not done.wait(0.25):
                peak[0] = max(peak[0], tree_rss(p.pid))
        s = threading.Thread(target=sample, daemon=True); s.start()
        rc = p.wait(); wall = time.monotonic() - t; done.set(); s.join()
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    rec = {"id": o.id, "command": cmd, "exit": rc, "wall_s": round(wall, 2), "cpu_s": round(u.ru_utime + u.ru_stime, 2),
           "peak_rss_process_kib": u.ru_maxrss, "peak_rss_tree_kib": max(peak[0], u.ru_maxrss), "log": os.path.basename(o.log)}
    with open(o.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    print(json.dumps(rec, sort_keys=True))
    return rc if 0 <= rc < 256 else 128 - rc


if __name__ == "__main__":
    sys.exit(main())
