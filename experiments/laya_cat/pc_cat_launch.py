"""Step-2 launcher (PC, .venv-bench), category-based first-input experiment (EXPLORATORY, t605u). NOT run yet.

  python -u -m experiments.laya_cat.pc_cat_launch --i-am-launching [--lanes 4]

1. Refuses unless results/laya_v20/R2/R2_DONE and results/laya_v19/A3/A3_DONE exist (step 2 runs after R2 and A3).
2. Starts up to --lanes worker lanes (default 4), one at a time, each only if MATLAB engines in total stay <= 5 and free
   RAM >= 4 GB + 2.4 GB for the new engine; waits 60 s between lane starts. Never kills any process.
3. Waits for SIM_DONE, then runs the harness check (1 engine, 120 sims), then offline_score score + agree.
Log results/laya_cat/launch.log (times are box/PC local; PC logs are CST = PST + 2 h on this machine).
"""
from __future__ import annotations

import argparse
import ctypes
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAT = ROOT / "results" / "laya_cat"
PY = sys.executable
GATES = (ROOT / "results" / "laya_v20" / "R2" / "R2_DONE", ROOT / "results" / "laya_v19" / "A3" / "A3_DONE")


def log(msg):
    CAT.mkdir(parents=True, exist_ok=True)
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(CAT / "launch.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def free_gb():
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MS(); m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / 2 ** 30


def n_matlab():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq MATLAB.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
    return sum(1 for ln in out.splitlines() if ln.startswith('"MATLAB.exe"'))


def start(args, name):
    f = open(CAT / f"{name}.out", "a", encoding="utf-8")
    return subprocess.Popen([PY, "-u", "-m", "experiments.laya_cat.pc_cat_worker", *args, "--i-am-launching"],
                            cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUTF8": "1"})


def can_add_engine():
    n, fr = n_matlab(), free_gb()
    return n + 1 <= 5 and fr >= 4.0 + 2.4, n, fr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--i-am-launching", action="store_true")
    ap.add_argument("--lanes", type=int, default=4)
    a = ap.parse_args()
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    missing = [str(g) for g in GATES if not g.exists()]
    if missing:
        log(f"refused: gates missing {missing}"); raise SystemExit(2)
    procs = []
    for lane in range(1, a.lanes + 1):
        while True:
            ok, n, fr = can_add_engine()
            if ok:
                break
            log(f"lane{lane} waiting: MATLAB={n} free={fr:.1f} GB"); time.sleep(120)
        procs.append(start(["--lane", str(lane)], f"lane{lane}")); log(f"lane{lane} started pid={procs[-1].pid} (MATLAB before={n}, free={fr:.1f} GB)")
        time.sleep(60)
    for p in procs:
        p.wait()
    if not (CAT / "SIM_DONE").exists():
        log("lanes exited without SIM_DONE (PAUSE or error); stopping before the harness check"); raise SystemExit(1)
    log("SIM_DONE; harness check")
    while not can_add_engine()[0]:
        time.sleep(60)
    h = start(["--harness"], "harness"); h.wait(); log(f"harness exit {h.returncode}")
    for c in ("score", "agree"):
        r = subprocess.run([PY, "-m", "experiments.laya_cat.offline_score", c], cwd=str(ROOT), capture_output=True, text=True)
        log(f"offline_score {c}: {r.stdout.strip()} {r.stderr.strip()[-300:]}")
    (CAT / "STEP2_DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    log("STEP2_DONE (if agree=false: run pc_cat_worker --harness-all per protocol §2.4)")


if __name__ == "__main__":
    main()
