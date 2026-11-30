"""Laya v19 E2 label worker (PC, .venv-bench python + one MATLAB engine). Protocol research/laya_v19_protocol.md §E2.

Processes plan states in plan order (claim files make lanes share the queue). Per state: (direct states) parent
re-simulation with the 0.01 s trajectory -> atom summary + logged-rho check; children not reused; the verify child;
grandchildren of valid children. One result file per state (atomic rename). Resumable; never reruns a finished state.
Exit codes: 0 all done, 3 yielded to v18 L (or PAUSE), 4 plan hash mismatch.

  python -u -m experiments.laya_v19.pc_e2_worker --lane 1 --i-am-launching
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import math
import os
import time
from pathlib import Path

import numpy as np

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v19 import e1_text as T
from experiments.sf import arch

ROOT = Path(r"C:\Users\omen\sil_bench\surrogate_falsif")
OUT = ROOT / "results" / "laya_v19" / "E2"
L_HB = ROOT / "results" / "laya_v18" / "L" / "heartbeat.json"
L_DONE = ROOT / "results" / "laya_v18" / "L" / "L_DONE"
ALLOWED = ("AT6b", "AT6c")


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
    return code.value == 259  # STILL_ACTIVE


def l_needs_room() -> bool:
    """True when v18 L has jobs left, fewer running campaigns than its lane cap, and waits on the MATLAB/RAM gate."""
    try:
        if L_DONE.exists() or not L_HB.exists():
            return False
        hb = json.loads(L_HB.read_text(encoding="utf-8"))
        lw = str(hb.get("last_wait") or "")
        return (int(hb.get("jobs_left", 0)) > 0 and len(hb.get("running", [])) < int(hb.get("lane_cap", 0))
                and (lw.startswith("G2") or lw.startswith("G3")))
    except Exception:  # noqa: BLE001
        return False


def key(spec, u) -> str:
    return spec + ":" + np.round(np.clip(np.asarray(u, float), 0.0, 1.0), 12).tobytes().hex()


class Lane:
    def __init__(self, lane: int):
        self.lane = lane
        import matlab.engine
        t0 = time.time()
        self.eng = matlab.engine.start_matlab("-nodesktop -nosplash")
        self.eng.cd(str(arch.MODELS), nargout=0)
        self.eng.addpath(str(arch.MATLAB_DIR), nargout=0)
        self.eng.warning("off", "all", nargout=0)
        self.engine_s = time.time() - t0
        self.sut = {sp: DE.TraceSUT(sp, eng=self.eng) for sp in ALLOWED}
        self.cache = {}
        self.n_sims = 0
        self.sim_s = 0.0

    def sim(self, spec, u) -> dict:
        k = key(spec, u)
        if k in self.cache:
            return dict(self.cache[k], cached=True)
        r = self.sut[spec](np.clip(np.asarray(u, float), 0.0, 1.0))
        self.sut[spec].traces = []
        out = dict(rho=r["robustness"], status=r["status"], margins=r["margins"], sim_s=round(float(r["sim_s"]), 4),
                   error=r["error"])
        self.cache[k] = out
        self.n_sims += 1
        self.sim_s += float(r["sim_s"])
        return dict(out, cached=False)

    def parent_traj(self, spec, u):
        import matlab
        m = arch.MODELS_I1["AT"]
        U = arch.input_table(spec, np.clip(np.asarray(u, float), 0, 1))
        t0 = time.time()
        t, y = self.eng.arch_sim_i1(m["mdl"], float(m["T"]), matlab.double(U.tolist()), nargout=2)
        sim_s = time.time() - t0
        rho = arch.robustness_from_trace(spec, t, y)
        mg, tg, lin, zoh = DE.at_margins(spec, t, y)
        traj = np.column_stack([tg, lin[:, 0], lin[:, 1], zoh[:, 2]]).astype(np.float64)
        self.n_sims += 1
        self.sim_s += sim_s
        return rho, mg, traj, sim_s

    def do_state(self, st: dict) -> dict:
        spec = st["spec"]
        assert spec in ALLOWED, spec
        t0 = time.time(); n0 = self.n_sims
        res = dict(idx=st["idx"], sid=st["sid"], spec=spec, source=st["source"], split=st["split"], lane=self.lane,
                   t_start=now())
        if st["src"] != 0:
            rho, mg, traj, ss = self.parent_traj(spec, st["parent_u"])
            tol = 1e-6 * max(1.0, abs(st["parent_rho"]))
            asum = T.atom_summaries(spec, traj)
            res["parent_check"] = dict(rho=rho, rec_rho=st["parent_rho"], match=bool(math.isfinite(rho) and abs(rho - st["parent_rho"]) <= tol),
                                       p0=mg["p0"], p1=mg["p1"], sim_s=round(ss, 4))
            res["atom_summary"] = asum
            (OUT / "traj").mkdir(exist_ok=True)
            np.save(OUT / "traj" / f"{st['idx']:04d}.npy", traj)
        cands = []
        for c in st["cands"]:
            cr = dict(cand=c["cand"])
            reuse = c["rho1_reuse"]
            if reuse is None:
                r = self.sim(spec, c["x"])
                cr.update(rho1=r["rho"], status=r["status"], reused=False, cached=r["cached"], margins=r["margins"], error=r["error"])
            elif reuse == "invalid":
                cr.update(rho1=None, status="invalid", reused=True, reuse_src=c["reuse_src"])
            else:
                cr.update(rho1=float(reuse), status="valid", reused=True, reuse_src=c["reuse_src"])
            cands.append(cr)
        if st.get("verify_child"):
            c0 = min(st["cands"], key=lambda c: c["cand"])
            r = self.sim(spec, c0["x"])
            ref = c0["rho1_reuse"]
            ok = (r["status"] == "valid" and isinstance(ref, float) and abs(r["rho"] - ref) <= 1e-6 * max(1.0, abs(ref)))
            res["verify"] = dict(cand=c0["cand"], rho=r["rho"], ref=ref, match=bool(ok))
        for c, cr in zip(st["cands"], cands):
            gl = []
            if cr["status"] == "valid":
                for g in c["gc"]:
                    if g["x"] is None:
                        gl.append(dict(j=g["j"], rho=None, status="unavailable"))
                        continue
                    r = self.sim(spec, g["x"])
                    gl.append(dict(j=g["j"], tpl=g["tpl"], rho=r["rho"], status=r["status"], cached=r["cached"]))
            cr["gc"] = gl
            vals = [cr["rho1"]] + [g["rho"] for g in gl if g["status"] == "valid"] if cr["status"] == "valid" else []
            cr["V2"] = float(min(vals)) if vals else None
        res.update(cands=cands, sims=self.n_sims - n0, wall_s=round(time.time() - t0, 2), t_end=now())
        return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", type=int, required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    raw = (OUT / "plan.json").read_bytes()
    want = (OUT / "plan.sha256").read_text(encoding="utf-8").split()[0]
    if hashlib.sha256(raw).hexdigest() != want:
        print("plan hash mismatch"); raise SystemExit(4)
    plan = json.loads(raw.decode("utf-8"))
    for st in plan["states"]:
        if st["spec"] not in ALLOWED:
            raise SystemExit(f"refusing spec {st['spec']}")
    for d in ("states", "claims", "lanes"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    hb = OUT / "lanes" / f"lane{a.lane}.json"
    lane = Lane(a.lane)
    n_done = 0
    t_lane = time.time()

    def beat(cur=None, note=None):
        hb.write_text(json.dumps(dict(t=now(), pid=os.getpid(), lane=a.lane, current=cur, states_done_by_lane=n_done,
                                      sims=lane.n_sims, sim_s=round(lane.sim_s, 1), engine_s=round(lane.engine_s, 1),
                                      up_s=round(time.time() - t_lane, 1), note=note)), encoding="utf-8")

    beat(note="engine up")
    for st in plan["states"]:
        i = st["idx"]
        resf = OUT / "states" / f"{i:04d}.json"
        if resf.exists():
            continue
        if (OUT / "PAUSE").exists():
            beat(note="PAUSE"); raise SystemExit(3)
        if l_needs_room():
            beat(note="yield to v18 L"); print(f"{now()} yield to v18 L", flush=True); raise SystemExit(3)
        cl = OUT / "claims" / f"{i:04d}.claim"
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
        beat(cur=i)
        res = lane.do_state(st)
        tmp = resf.with_suffix(".tmp")
        tmp.write_text(json.dumps(res), encoding="utf-8")
        os.replace(tmp, resf)
        n_done += 1
        print(f"{now()} lane{a.lane} state {i} {st['sid']} sims={res['sims']} wall={res['wall_s']}s", flush=True)
        beat()
    beat(note="no unclaimed states")


if __name__ == "__main__":
    main()
