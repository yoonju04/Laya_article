"""v19 E3 chain (PC; launcher python = .venv-bench; training in .venv-laya-gpu). Detached via Task Scheduler.
Steps (skipped when their DONE marker exists): build JSONLs -> train R7a -> train R7b, each with
experiments/laya_v13/pc_stage2_train.py --micro-batch 2 (the R3 trainer, unchanged). Heartbeat results/laya_v19/E3/heartbeat.json
(step, child pid, last log line, log age). Never kills anything.

  python -u -m experiments.laya_v19.pc_e3_chain --i-am-launching
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(r"C:\Users\omen\sil_bench\surrogate_falsif")
OUT = ROOT / "results" / "laya_v19" / "E3"
PYG = ROOT / ".venv-laya-gpu" / "Scripts" / "python.exe"
CREATE_NO_WINDOW = 0x08000000


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def log(m):
    with (OUT / "chain.log").open("a", encoding="utf-8") as f:
        f.write(f"{now()} {m}\n")


def last_line(p: Path):
    try:
        with p.open("rb") as f:
            f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 4000))
            lines = [l for l in f.read().decode("utf-8", "replace").splitlines() if l.strip()]
        return lines[-1] if lines else None
    except OSError:
        return None


def run(step, args):
    done = OUT / f"{step}.DONE"
    if done.exists():
        return 0
    lg = OUT / f"{step}.out"
    env = dict(os.environ, HF_HUB_OFFLINE="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    fh = open(lg, "ab")
    p = subprocess.Popen(args, cwd=str(ROOT), stdout=fh, stderr=subprocess.STDOUT, env=env, creationflags=CREATE_NO_WINDOW)
    log(f"START {step} pid={p.pid}")
    t0 = time.time()
    while p.poll() is None:
        (OUT / "heartbeat.json").write_text(json.dumps(dict(t=now(), chain_pid=os.getpid(), step=step, pid=p.pid,
            up_s=round(time.time() - t0), last=last_line(lg), log_age_s=round(time.time() - lg.stat().st_mtime))), encoding="utf-8")
        time.sleep(60)
    fh.close()
    log(f"END {step} rc={p.returncode} wall_s={time.time() - t0:.0f}")
    if p.returncode == 0:
        done.write_text(now(), encoding="utf-8")
    return p.returncode


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--i-am-launching", action="store_true"); a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing")
    OUT.mkdir(parents=True, exist_ok=True)
    log(f"CHAIN START pid={os.getpid()}")
    steps = [
        ("build", [str(PYG), "-u", "-m", "experiments.laya_v19.pc_e3_build", "results/laya_v19/E2/labels.json",
                   "results/laya_v19/E1/states_5C.json", "results/laya_v19/E3"]),
        ("train_r7a", [str(PYG), "-u", "experiments\\laya_v13\\pc_stage2_train.py", "results\\laya_v19\\E3\\r7a_train.jsonl",
                       "results\\laya_v19\\E3\\ckpt_r7a", "--micro-batch", "2"]),
        ("train_r7b", [str(PYG), "-u", "experiments\\laya_v13\\pc_stage2_train.py", "results\\laya_v19\\E3\\r7b_train.jsonl",
                       "results\\laya_v19\\E3\\ckpt_r7b", "--micro-batch", "2"]),
    ]
    for step, args in steps:
        rc = run(step, args)
        if rc != 0:
            log(f"STOP chain: {step} rc={rc}")
            (OUT / "heartbeat.json").write_text(json.dumps(dict(t=now(), chain_pid=os.getpid(), step=step, stopped=True, rc=rc)), encoding="utf-8")
            return
    (OUT / "E3_DONE").write_text(now(), encoding="utf-8"); log("CHAIN DONE")


if __name__ == "__main__":
    main()
