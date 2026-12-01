"""v20 R2 orchestrator (PC, .venv-bench python, no MATLAB itself; Task Scheduler job sil_bench_laya_v20_R2, single instance).

Starts / adopts R2 lane workers; never kills anything:
  G0 PAUSE file or control.json {"pause": true};   G1 lanes running < min(control.json max_lanes, 4)
  G2 count(MATLAB.exe) + 1 <= 5;   G3 available RAM - 2400 MB >= 4096 MB;   G5 >= 150 s since the last lane start
Heartbeat results/laya_v20/R2/heartbeat.json (jobs done by family, rate over the last hour, last gate). R2_DONE at the end.

  python -u -m experiments.laya_v20.pc_r2_orchestrator --i-am-launching
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import time

from experiments.laya_v15.a_orchestrator import (AdoptedProc, BELOW_NORMAL, CREATE_NO_WINDOW, PY_BENCH, ROOT, list_processes,
                                                 matlab_count, mem_mb)
from experiments.laya_v20.pc_r2_worker import R2, RUN

ENGINE_MB, RAM_FLOOR_MB, MAX_MATLAB, START_GAP_S, LANE_CAP = 2400, 4096, 5, 150, 4
MUTEX = "Local\\laya_v20_R2_orch"
WORKER = "experiments.laya_v20.pc_r2_worker"


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def log(msg):
    with (R2 / "orchestrator.log").open("a", encoding="utf-8") as f:
        f.write(f"{now()} {msg}\n")
    print(f"{now()} {msg}", flush=True)


def control():
    try:
        c = json.loads((R2 / "control.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        c = {}
    return dict(max_lanes=min(LANE_CAP, int(c.get("max_lanes", LANE_CAP))), pause=bool(c.get("pause", False)))


def progress(plan):
    t_now = time.time()
    done = {"decision": 0, "exploratory": 0}
    last_h, falsified = 0, {}
    for j in plan:
        p = RUN / f"{j['spec']}_{j['arm']}_s{j['seed']}.done"
        if p.exists():
            fam = "decision" if j["arm"] in ("U", "C", "C-flat", "E") else "exploratory"
            done[fam] += 1
            if t_now - p.stat().st_mtime <= 3600:
                last_h += 1
            if p.read_text(encoding="utf-8").strip() == "falsified":
                k = f"{j['spec']}|{j['arm']}"
                falsified[k] = falsified.get(k, 0) + 1
    return done, last_h, falsified


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--i-am-launching", action="store_true")
    ap.add_argument("--poll", type=int, default=60)
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    k = ctypes.windll.kernel32
    k.CreateMutexW.restype = ctypes.c_void_p
    _m = k.CreateMutexW(None, False, MUTEX)
    if k.GetLastError() == 183:
        print("another R2 orchestrator holds the mutex; exiting"); return
    for d in ("campaigns", "claims", "lanes", "logs"):
        (R2 / d).mkdir(parents=True, exist_ok=True)
    plan = json.loads((R2 / "r2_plan.json").read_text(encoding="utf-8"))["jobs"]
    n_total = len(plan)
    log(f"ORCH START pid={os.getpid()} jobs={n_total}")
    running = {}
    for pid, cmd in list_processes():
        if WORKER in cmd and "--lane" in cmd:
            ln = int(cmd.split("--lane")[1].split()[0])
            running[ln] = (AdoptedProc(pid), None)
            log(f"ADOPTED lane{ln} pid={pid}")
    last_start, last_wait, fails = 0.0, None, []
    while True:
        for ln, (p, fh) in list(running.items()):
            if p.poll() is None:
                continue
            if fh:
                fh.close()
            rc = p.returncode
            del running[ln]
            log(f"END lane{ln} rc={rc}")
            if rc not in (0, 3):
                fails.append(time.time())
        done, last_h, fals = progress(plan)
        n_done = done["decision"] + done["exploratory"]
        if n_done >= n_total and not running:
            (R2 / "R2_DONE").write_text(now(), encoding="utf-8"); log(f"ORCH DONE jobs={n_done}"); break
        c = control()
        fails = [t for t in fails if time.time() - t < 1800]
        gate = None
        if (R2 / "PAUSE").exists() or c["pause"]:
            gate = "G0 PAUSE"
        elif len(fails) >= 3:
            gate = "G9 3 worker failures in 30 min: not restarting"
        elif len(running) >= c["max_lanes"]:
            gate = f"G1 lanes running={len(running)} max={c['max_lanes']}"
        elif n_done + len(running) >= n_total:
            gate = "G1 no jobs left to start"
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
            fh = open(R2 / "logs" / f"lane{ln}.out", "ab")
            p = subprocess.Popen([str(PY_BENCH), "-u", "-m", WORKER, "--lane", str(ln), "--i-am-launching"], cwd=str(ROOT),
                                 stdout=fh, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONUTF8="1"),
                                 creationflags=BELOW_NORMAL | CREATE_NO_WINDOW)
            running[ln] = (p, fh); last_start = time.time()
            log(f"START lane{ln} pid={p.pid} matlab_before={matlab_count()} avail_MB={mem_mb()[0]:.0f}")
            last_wait = None
        elif last_wait is None or gate.split()[0] != last_wait.split()[0]:
            log(f"waiting: {gate}"); last_wait = gate
        (R2 / "heartbeat.json").write_text(json.dumps(dict(
            t=now(), pid=os.getpid(), lanes=sorted(running), done=done, total=n_total, done_last_hour=last_h,
            falsified=fals, last_wait=last_wait, control=c)), encoding="utf-8")
        time.sleep(a.poll)


if __name__ == "__main__":
    main()
