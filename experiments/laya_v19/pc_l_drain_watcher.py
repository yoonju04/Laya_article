"""v19/v18 drain watcher (user t585u). PC, .venv-bench python, detached via Task Scheduler. Never kills anything.

While v18 L is drained (results/laya_v18/L/control.json pause=true: L starts no new campaign, running ones finish),
the v19 E2 orchestrator fills freed MATLAB slots itself (its control.json max_lanes, gates: <=5 MATLAB, RAM-2.4GB>=4GB).
This watcher only: writes a heartbeat; when E2_DONE exists (or the safety deadline passes) it resumes L by writing
L control.json {"max_lanes": 4, "pause": false} (original job order is unchanged: L's jobs() list is deterministic),
records the time in results/laya_v19/E2/L_resume.json, and exits.

  python -u -m experiments.laya_v19.pc_l_drain_watcher --i-am-launching
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime

from experiments.laya_v15.a_orchestrator import ROOT, matlab_count, mem_mb

E2 = ROOT / "results" / "laya_v19" / "E2"
LDIR = ROOT / "results" / "laya_v18" / "L"
DEADLINE = datetime(2026, 12, 1, 12, 0, 0)   # PST: resume L at the latest then, whatever E2's state (L must end by Dec 8 CST)


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def log(msg):
    with (E2 / "drain_watcher.log").open("a", encoding="utf-8") as f:
        f.write(f"{now()} {msg}\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing")
    log(f"WATCHER START pid={os.getpid()}")
    while True:
        try:
            lhb = json.loads((LDIR / "heartbeat.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            lhb = {}
        try:
            ehb = json.loads((E2 / "heartbeat.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            ehb = {}
        done = (E2 / "E2_DONE").exists()
        late = datetime.now() >= DEADLINE
        (E2 / "drain_watcher.json").write_text(json.dumps(dict(
            t=now(), pid=os.getpid(), L_running=lhb.get("running"), L_last_wait=lhb.get("last_wait"),
            E2_lanes=ehb.get("lanes"), E2_states=f"{ehb.get('states_done')}/{ehb.get('states_total')}",
            matlab=matlab_count(), avail_MB=round(mem_mb()[0]), e2_done=done, deadline=str(DEADLINE))), encoding="utf-8")
        if done or late:
            why = "E2_DONE" if done else "safety deadline 2026-12-01 12:00 PST reached before E2 finished"
            (LDIR / "control.json").write_text(json.dumps({"max_lanes": 4, "pause": False}), encoding="utf-8")
            (E2 / "L_resume.json").write_text(json.dumps(dict(t_pst=now(), reason=why)), encoding="utf-8")
            log(f"L RESUMED ({why}): L control.json -> max_lanes 4, pause false")
            break
        time.sleep(60)


if __name__ == "__main__":
    main()
