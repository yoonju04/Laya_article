"""v20 R2 watcher (PC, .venv-bench; Task Scheduler job sil_bench_laya_v20_R2_watcher; user t596u). Never kills anything.

Phase A: wait until the 4 v18 L campaigns that were running when L was paused (t595u) have ended: all their worker pids
         gone, and L's heartbeat lists no running campaign (or the L orchestrator is gone). L stays paused.
Phase B: start the R2 orchestrator task (schtasks /run sil_bench_laya_v20_R2); if its heartbeat goes stale > 20 min
         without R2_DONE and the task is not running, re-run the task (at most 3 times).
Phase C: when results/laya_v20/R2/R2_DONE exists: write R2_DONE note to the log and exit. **L is never touched**
         (user t599u: remaining L seeds 16-30 on hold until her explicit instruction; supersedes t596u's after-R2 resume).
After phase A it writes results/laya_v20/R2/L_campaigns_check.json (the 4 campaigns' end events, eval counts, files).
Heartbeat results/laya_v20/R2/watcher_heartbeat.json; log results/laya_v20/R2/watcher.log.

  python -u -m experiments.laya_v20.pc_r2_watcher --i-am-launching
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(r"C:\Users\omen\sil_bench\surrogate_falsif")
R2 = ROOT / "results" / "laya_v20" / "R2"
LDIR = ROOT / "results" / "laya_v18" / "L"
L_PIDS = (39004, 44280, 72064, 57404)        # LLM-F s14, LLM-F-GB s14, LLM-F s15, LLM-F-GB s15
L_ORCH_PID = 32892
R2_TASK = "sil_bench_laya_v20_R2"
CREATE_NO_WINDOW = 0x08000000


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def log(m):
    with (R2 / "watcher.log").open("a", encoding="utf-8") as f:
        f.write(f"{now()} {m}\n")


def pid_alive(pid):
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, int(pid))
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return code.value == 259


def rjson(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def beat(phase, **kw):
    (R2 / "watcher_heartbeat.json").write_text(json.dumps(dict(t=now(), pid=os.getpid(), phase=phase, **kw)),
                                               encoding="utf-8")


def task_running(name):
    r = subprocess.run(["schtasks", "/query", "/tn", name, "/fo", "csv", "/nh"], capture_output=True, text=True,
                       creationflags=CREATE_NO_WINDOW, errors="replace")
    return "Running" in r.stdout


def run_task(name):
    r = subprocess.run(["schtasks", "/run", "/tn", name], capture_output=True, text=True,
                       creationflags=CREATE_NO_WINDOW, errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()[:300]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--i-am-launching", action="store_true"); a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing")
    R2.mkdir(parents=True, exist_ok=True)
    log(f"WATCHER START pid={os.getpid()}")
    # Phase A
    while not (R2 / "R2_STARTED").exists():
        alive = [p for p in L_PIDS if pid_alive(p)]
        hb = rjson(LDIR / "heartbeat.json") or {}
        orch = pid_alive(L_ORCH_PID)
        running = hb.get("running", []) if orch else []
        beat("A wait L campaigns", l_pids_alive=alive, l_running=running, l_orch_alive=orch,
             l_control=rjson(LDIR / "control.json"))
        if not alive and not running:
            rc, out = run_task(R2_TASK)
            log(f"L campaigns ended (pids gone, L running={running}); start {R2_TASK}: rc={rc} {out}")
            if rc == 0:
                (R2 / "L_campaigns_check.json").write_text(json.dumps(dict(t=now(), **l_check()), indent=1),
                                                           encoding="utf-8")
                (R2 / "R2_STARTED").write_text(now(), encoding="utf-8")
                break
        time.sleep(60)
    # Phase B
    restarts = 0
    while not (R2 / "R2_DONE").exists():
        hbp = R2 / "heartbeat.json"
        age = time.time() - hbp.stat().st_mtime if hbp.exists() else None
        if (age is None or age > 1200) and not task_running(R2_TASK) and restarts < 3 \
                and time.time() - (R2 / "R2_STARTED").stat().st_mtime > 1200:
            rc, out = run_task(R2_TASK); restarts += 1
            log(f"R2 orchestrator heartbeat stale ({age}); re-run task #{restarts}: rc={rc} {out}")
        beat("B R2 running", r2_heartbeat_age_s=None if age is None else round(age), restarts=restarts,
             r2=rjson(hbp))
        time.sleep(120)
    # Phase C: L stays paused (t599u); nothing is written to results/laya_v18/L.
    log("R2_DONE seen; L untouched (seeds 16-30 on hold by user t599u)")
    beat("C done", r2_done=(R2 / "R2_DONE").read_text(encoding="utf-8"), l_control=rjson(LDIR / "control.json"))


def l_check():
    """Read-only check that the 4 paused-at campaigns ended and their files are complete."""
    ev = []
    try:
        ev = [json.loads(x) for x in (LDIR / "events.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    except Exception:  # noqa: BLE001
        pass
    out = {}
    for arm, sub in (("LLM-F", "llmf"), ("LLM-F-GB", "llmf_gb")):
        for seed in (14, 15):
            ends = [e for e in ev if e.get("kind") == "end" and e.get("arm") == arm and e.get("seed") == seed]
            f = LDIR / sub / "raw" / f"AT51_B4_llmfals_s{seed}.evals.jsonl"
            n = None
            try:
                n = sum(1 for x in f.read_text(encoding="utf-8").splitlines() if x.strip())
            except Exception:  # noqa: BLE001
                pass
            files = sorted(p.name for p in (LDIR / sub).rglob(f"*s{seed}*")) if (LDIR / sub).exists() else []
            out[f"{arm} s{seed}"] = dict(end_event=ends[-1] if ends else None, evals_lines=n, files=files)
    return out


if __name__ == "__main__":
    main()
