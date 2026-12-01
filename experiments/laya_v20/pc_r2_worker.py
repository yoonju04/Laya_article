"""v20 R2 lane worker (PC, .venv-bench python + one MATLAB engine shared by both specs).

Claims jobs of results/laya_v20/R2/r2_plan.json in plan order (claim files with pid; a dead claimer's job is re-run from
scratch), runs experiments.laya_v20.r2_run.run_one into results/laya_v20/R2/campaigns/. Exit codes: 0 no job left,
3 PAUSE (results/laya_v20/R2/PAUSE or control.json pause), 4 hash mismatch. Never kills anything.

  python -u -m experiments.laya_v20.pc_r2_worker --lane 1 --i-am-launching
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import time
from pathlib import Path

ROOT = Path(r"C:\Users\omen\sil_bench\surrogate_falsif")
R2 = ROOT / "results" / "laya_v20" / "R2"
RUN = R2 / "campaigns"


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def pid_alive(pid: int) -> bool:
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, int(pid))
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return code.value == 259


def paused() -> bool:
    if (R2 / "PAUSE").exists():
        return True
    try:
        return bool(json.loads((R2 / "control.json").read_text(encoding="utf-8")).get("pause", False))
    except Exception:  # noqa: BLE001
        return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", type=int, required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    from experiments.laya_v20 import r2_run as R
    raw = (R2 / "r2_plan.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != (R2 / "r2_plan.sha256").read_text(encoding="utf-8").split()[0]:
        print("plan hash mismatch"); raise SystemExit(4)
    plan = json.loads(raw.decode("utf-8"))["jobs"]
    for j in plan:
        if j["spec"] not in R.ALLOWED or j["arm"] not in R.ARMS or j["seed"] not in R.SEEDS:
            raise SystemExit(f"refusing job {j}")
    inp = R.load_inputs()
    isha = (R2 / "r2_inputs.sha256").read_text(encoding="utf-8").split()[0]
    for d in ("campaigns", "claims", "lanes"):
        (R2 / d).mkdir(parents=True, exist_ok=True)
    hb = R2 / "lanes" / f"lane{a.lane}.json"
    import matlab.engine
    from experiments.sf import arch
    t0 = time.time()
    eng = matlab.engine.start_matlab("-nodesktop -nosplash")
    eng.cd(str(arch.MODELS), nargout=0)
    eng.addpath(str(arch.MATLAB_DIR), nargout=0)
    eng.warning("off", "all", nargout=0)
    eng_s = time.time() - t0
    suts = {sp: R.make_crit_sut(sp, eng=eng) for sp in R.ALLOWED}
    n_done, t_lane = 0, time.time()

    def beat(cur=None, note=None):
        hb.write_text(json.dumps(dict(t=now(), pid=os.getpid(), lane=a.lane, current=cur, done_by_lane=n_done,
                                      engine_s=round(eng_s, 1), up_s=round(time.time() - t_lane, 1), note=note)),
                      encoding="utf-8")

    beat(note="engine up")
    for j in plan:
        stem = f"{j['spec']}_{j['arm']}_s{j['seed']}"
        if (RUN / f"{stem}.done").exists():
            continue
        if paused():
            beat(note="PAUSE"); raise SystemExit(3)
        cl = R2 / "claims" / f"{j['idx']:04d}.claim"
        try:
            fd = os.open(str(cl), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                c = json.loads(cl.read_text(encoding="utf-8"))
                if pid_alive(int(c["pid"])):
                    continue
                cl.unlink()
                fd = os.open(str(cl), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except Exception:  # noqa: BLE001
                continue
        os.write(fd, json.dumps(dict(lane=a.lane, pid=os.getpid(), t=now())).encode("utf-8")); os.close(fd)
        beat(cur=stem)
        camp = R.run_one(j["spec"], j["seed"], j["arm"], suts[j["spec"]], RUN, inp, isha,
                         camp_log=R2 / "lanes" / f"campaigns_lane{a.lane}.jsonl")
        n_done += 1
        print(f"{now()} lane{a.lane} {stem} {camp.get('outcome')} n={camp.get('attempted')} wall={camp.get('wall_s')}s",
              flush=True)
        beat()
    beat(note="no unclaimed jobs")


if __name__ == "__main__":
    main()
