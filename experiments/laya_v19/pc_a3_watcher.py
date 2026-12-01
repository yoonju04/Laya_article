"""v19 E4 A3 watcher/orchestrator (PC, .venv-bench; Task Scheduler sil_bench_laya_v19_A3; users t602u, 19:17 PST approval).

Launches A3 lane workers (experiments.laya_v19.pc_a3_worker) and never kills anything:
  mode "after R2": results/laya_v20/R2/R2_DONE exists -> up to 4 lanes;
  mode "parallel": R2_DONE absent at 2026-12-01 06:00 PST -> 1 lane alongside R2 (rule 5); raised to 4 once R2_DONE appears.
Gates per new lane: count(MATLAB.exe) + 1 <= 5; available RAM - 2400 MB >= 4096 MB; >= 150 s since the last start;
A3 PAUSE file absent. Heartbeat results/laya_v19/A3/watcher_heartbeat.json, log watcher.log. Exits when A3_DONE exists.

  python -u -m experiments.laya_v19.pc_a3_watcher --i-am-launching
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import json
import os
import subprocess
import time

from experiments.laya_v15.a_orchestrator import (AdoptedProc, BELOW_NORMAL, CREATE_NO_WINDOW, PY_BENCH, ROOT, list_processes,
                                                 matlab_count, mem_mb)

A3 = ROOT / "results" / "laya_v19" / "A3"
R2_DONE = ROOT / "results" / "laya_v20" / "R2" / "R2_DONE"
PARALLEL_AT = dt.datetime(2026, 12, 1, 6, 0, 0)   # PST (PC clock)
ENGINE_MB, RAM_FLOOR_MB, MAX_MATLAB, START_GAP_S = 2400, 4096, 5, 150
MUTEX = "Local\\laya_v19_A3_watch"
WORKER = "experiments.laya_v19.pc_a3_worker"


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def log(m):
    with (A3 / "watcher.log").open("a", encoding="utf-8") as f:
        f.write(f"{now()} {m}\n")


def n_done():
    return len(list((A3 / "states").glob("*.json"))) if (A3 / "states").exists() else 0


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--i-am-launching", action="store_true"); a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing")
    k = ctypes.windll.kernel32
    k.CreateMutexW.restype = ctypes.c_void_p
    _m = k.CreateMutexW(None, False, MUTEX)
    if k.GetLastError() == 183:
        print("another A3 watcher holds the mutex; exiting"); return
    for d in ("states", "claims", "lanes", "logs"):
        (A3 / d).mkdir(parents=True, exist_ok=True)
    n_total = json.loads((A3 / "a3_states.json").read_text(encoding="utf-8"))["n"]
    log(f"WATCHER START pid={os.getpid()} states={n_total}")
    running = {}
    for pid, cmd in list_processes():
        if WORKER in cmd and "--lane" in cmd:
            ln = int(cmd.split("--lane")[1].split()[0]); running[ln] = (AdoptedProc(pid), None); log(f"ADOPTED lane{ln} pid={pid}")
    last_start, last_wait, fails = 0.0, None, []
    while not (A3 / "A3_DONE").exists():
        for ln, (p, fh) in list(running.items()):
            if p.poll() is None:
                continue
            if fh:
                fh.close()
            log(f"END lane{ln} rc={p.returncode}")
            if p.returncode not in (0, 3):
                fails.append(time.time())
            del running[ln]
        done = n_done()
        if done >= n_total and not running:
            (A3 / "A3_DONE").write_text(now(), encoding="utf-8"); log("A3 DONE"); break
        r2 = R2_DONE.exists()
        mode = "after R2" if r2 else ("parallel" if dt.datetime.now() >= PARALLEL_AT else "waiting for R2")
        cap = 4 if r2 else (1 if mode == "parallel" else 0)
        fails = [t for t in fails if time.time() - t < 1800]
        gate = None
        if cap == 0:
            gate = "W0 waiting for R2_DONE (or 06:00 PST Dec 1)"
        elif (A3 / "PAUSE").exists():
            gate = "G0 PAUSE"
        elif len(fails) >= 3:
            gate = "G9 3 lane failures in 30 min: not restarting"
        elif len(running) >= cap:
            gate = f"G1 lanes={len(running)} cap={cap} ({mode})"
        elif done + len(running) >= n_total:
            gate = "G1 no states left to start"
        else:
            n = matlab_count(); av, _ = mem_mb()
            if n + 1 > MAX_MATLAB:
                gate = f"G2 MATLAB={n}"
            elif av - ENGINE_MB < RAM_FLOOR_MB:
                gate = f"G3 RAM avail={av:.0f}MB"
            elif time.time() - last_start < START_GAP_S:
                gate = "G5 warm-up gap"
        if gate is None:
            ln = next(i for i in range(1, 9) if i not in running)
            fh = open(A3 / "logs" / f"lane{ln}.out", "ab")
            p = subprocess.Popen([str(PY_BENCH), "-u", "-m", WORKER, "--lane", str(ln), "--i-am-launching"], cwd=str(ROOT),
                                 stdout=fh, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONUTF8="1"),
                                 creationflags=BELOW_NORMAL | CREATE_NO_WINDOW)
            running[ln] = (p, fh); last_start = time.time()
            log(f"START lane{ln} pid={p.pid} mode={mode} matlab_before={matlab_count()} avail_MB={mem_mb()[0]:.0f}")
            last_wait = None
        elif last_wait is None or gate.split()[0] != last_wait.split()[0]:
            log(f"waiting: {gate}"); last_wait = gate
        (A3 / "watcher_heartbeat.json").write_text(json.dumps(dict(
            t=now(), pid=os.getpid(), mode=mode, lanes=sorted(running), states_done=done, states_total=n_total,
            last_wait=last_wait, r2_done=r2)), encoding="utf-8")
        time.sleep(60)
    (A3 / "watcher_heartbeat.json").write_text(json.dumps(dict(t=now(), pid=os.getpid(), exiting=True,
                                                               states_done=n_done())), encoding="utf-8")


if __name__ == "__main__":
    main()
