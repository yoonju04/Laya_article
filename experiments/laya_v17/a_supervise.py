"""Launch part A MATLAB lanes on the PC under the v17 resource rules.

At most 5 engines; do not start a new lane if free RAM after ~2.5 GB would drop below 4 GB.
Never kills processes it did not start.

  python -u -m experiments.laya_v17.a_supervise --out results/laya_v17/A --i-am-launching
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ENGINE_MB = 2500
RAM_FLOOR_MB = 4096
MAX_ENGINES = 5
PY = sys.executable  # expected: .venv-bench


def free_ram_mb() -> int:
    try:
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        m = M()
        m.dwLength = ctypes.sizeof(M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return int(m.ullAvailPhys // (1024 * 1024))
    except Exception:
        return -1


def _decode_w(b: bytes) -> str:
    if not b:
        return ""
    for enc in ("utf-8", "mbcs", "cp949", "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("latin-1", errors="replace")


def matlab_count() -> int:
    """Unique MATLAB process count (Windows tasklist is case-insensitive; query once)."""
    if os.name != "nt":
        return 0
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq MATLAB.exe", "/FO", "CSV", "/NH"],
                           capture_output=True, timeout=30)
        text = _decode_w(r.stdout or b"")
    except Exception:
        return 0
    import csv, io
    pids = set()
    for row in csv.reader(io.StringIO(text)):
        if len(row) >= 2 and "matlab" in row[0].lower() and "INFO:" not in row[0]:
            pids.add(row[1])
    return len(pids)


def running_a_run_lanes() -> set[tuple[str, str, str]]:
    """(spec, arm, seeds) already being served by a live a_run process (avoid duplicate engines)."""
    found: set[tuple[str, str, str]] = set()
    if os.name != "nt":
        return found
    try:
        r = subprocess.run(["wmic", "process", "where", "name='python.exe'", "get", "CommandLine"],
                           capture_output=True, timeout=30)
        text = _decode_w(r.stdout or b"")
    except Exception:
        text = ""
    # fallback: already parsed from command line tokens
    import re
    for line in text.splitlines():
        if "experiments.laya_v17.a_run" not in line:
            continue
        ms = re.search(r"--spec\s+(\S+)", line)
        ma = re.search(r"--arm\s+(\S+)", line)
        md = re.search(r"--seeds\s+(\S+)", line)
        if ms and ma and md:
            found.add((ms.group(1), ma.group(1), md.group(1)))
    return found


def parse_seed_range(seeds: str) -> list[int]:
    if "-" in seeds and "," not in seeds:
        a, b = seeds.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in seeds.split(",") if x]


def lane_in_progress(out: Path, spec: str, arm: str, seeds: str, stale_s: float = 900.0) -> bool:
    """True if this lane still has a jsonl being written (no .done) with a recent mtime.
    Used when WMIC is unavailable so process-list occupancy can miss venv-wrapper pids."""
    now = time.time()
    for s in parse_seed_range(seeds):
        jsonl = out / f"{spec}_{arm}_s{s}.jsonl"
        done = out / f"{spec}_{arm}_s{s}.done"
        if done.exists():
            continue
        if jsonl.exists():
            age = now - jsonl.stat().st_mtime
            if age <= stale_s:
                return True
    return False


def lane_all_done(out: Path, spec: str, arm: str, seeds: str) -> bool:
    seeds_l = parse_seed_range(seeds)
    return bool(seeds_l) and all((out / f"{spec}_{arm}_s{s}.done").exists() for s in seeds_l)


def can_start_new() -> tuple[bool, str]:
    n = matlab_count()
    if n >= MAX_ENGINES:
        return False, f"matlab={n} cap={MAX_ENGINES}"
    free = free_ram_mb()
    if free < 0:
        return False, "ram_unknown"
    if free - ENGINE_MB < RAM_FLOOR_MB:
        return False, f"free_mb={free} would drop below {RAM_FLOOR_MB}"
    return True, f"free_mb={free} matlab={n}"


# Lane schedule: U then U-D, AT6b then AT6c, seeds 21-40 split into chunks so one engine
# stays on one (spec, arm, seed-range) without opening extra engines.
LANES_DEFAULT = [
    ("AT6b", "U", "21-30"),
    ("AT6c", "U", "21-30"),
    ("AT6b", "U", "31-40"),
    ("AT6c", "U", "31-40"),
    ("AT6b", "U-D", "21-30"),
    ("AT6c", "U-D", "21-30"),
    ("AT6b", "U-D", "31-40"),
    ("AT6c", "U-D", "31-40"),
]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/laya_v17/A")
    ap.add_argument("--i-am-launching", action="store_true")
    ap.add_argument("--max-engines", type=int, default=None)
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logd = out / "logs"
    logd.mkdir(exist_ok=True)
    pending = list(LANES_DEFAULT)
    procs: list[tuple[subprocess.Popen, tuple, Path]] = []
    started_at = time.time()
    (out / "supervise_start.json").write_text(
        json.dumps(dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), free_mb=free_ram_mb(),
                        matlab=matlab_count(), lanes=LANES_DEFAULT)),
        encoding="utf-8",
    )

    def reap():
        alive = []
        for p, lane, lp in procs:
            rc = p.poll()
            if rc is None:
                alive.append((p, lane, lp))
            else:
                print(json.dumps(dict(event="lane_exit", lane=lane, rc=rc, wall=round(time.time()-started_at, 1))),
                      flush=True)
        return alive

    while pending or procs:
        procs = reap()
        while pending:
            spec, arm, seeds = pending[0]
            running = running_a_run_lanes()
            if lane_all_done(out, spec, arm, seeds):
                pending.pop(0)
                print(json.dumps(dict(event="skip_done", lane=(spec, arm, seeds))), flush=True)
                continue
            busy = (spec, arm, seeds) in running or lane_in_progress(out, spec, arm, seeds)
            if busy:
                pending.pop(0)
                print(json.dumps(dict(event="skip_running", lane=(spec, arm, seeds),
                                      running=sorted(running), file_busy=lane_in_progress(out, spec, arm, seeds))),
                      flush=True)
                continue
            ok, why = can_start_new()
            if a.max_engines is not None and len(procs) >= a.max_engines:
                ok, why = False, f"supervise max_engines={a.max_engines}"
            if not ok:
                print(json.dumps(dict(event="wait", reason=why, pending=len(pending), running=len(procs),
                                      next_lane=(spec, arm, seeds))), flush=True)
                break
            pending.pop(0)
            tag = f"{spec}_{arm}_{seeds}"
            lp = logd / f"{tag}.out"
            cmd = [PY, "-u", "-m", "experiments.laya_v17.a_run",
                   "--spec", spec, "--seeds", seeds, "--arm", arm,
                   "--out", str(out), "--i-am-launching"]
            print(json.dumps(dict(event="start", lane=(spec, arm, seeds), why=why, cmd=cmd)), flush=True)
            fh = open(lp, "a", encoding="utf-8")
            p = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=str(Path.cwd()))
            procs.append((p, (spec, arm, seeds), lp))
            time.sleep(8)  # let the engine attach and RAM settle
        if pending or procs:
            time.sleep(20)
    print(json.dumps(dict(event="all_done", wall_s=round(time.time()-started_at, 1))), flush=True)


if __name__ == "__main__":
    main()
