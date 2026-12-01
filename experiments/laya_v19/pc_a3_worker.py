"""v19 E4 part A3 simulation worker (PC, .venv-bench + one MATLAB engine; or --mock on any machine, no MATLAB).

Per state of results/laya_v19/A3/a3_states.json (sha256-checked), in list order, claim files shared by lanes:
  1 parent re-simulation (0.01 s trajectory -> e1_text.atom_summaries for the situation block; logged-rho check, rel 1e-6)
  rho1 of every logged candidate (all simulated; where the identical input is in the log, the logged rho is compared).
No grandchildren. One result file per state (atomic). Exit codes 0 done, 3 PAUSE file, 4 hash mismatch.
Resource rules are enforced by whoever launches lanes (<= 5 MATLAB engines, free RAM >= 4 GB after a new engine).

  python -u -m experiments.laya_v19.pc_a3_worker --lane 1 --i-am-launching
  python -m experiments.laya_v19.pc_a3_worker --mock --n 3      (smoke: mock simulator, writes results/laya_v19/A3_smoke)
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

ROOT = Path(__file__).resolve().parents[2]
A3 = ROOT / "results" / "laya_v19" / "A3"


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def pid_alive(pid):
    if os.name != "nt":
        try:
            os.kill(int(pid), 0); return True
        except OSError:
            return False
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, int(pid))
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return code.value == 259


class Sim:
    def __init__(self, sim_fn=None):
        from experiments.sf import arch
        self.arch, self.sim_fn, self.eng = arch, sim_fn, None
        if sim_fn is None:
            import matlab.engine
            self.eng = matlab.engine.start_matlab("-nodesktop -nosplash")
            self.eng.cd(str(arch.MODELS), nargout=0)
            self.eng.addpath(str(arch.MATLAB_DIR), nargout=0)
            self.eng.warning("off", "all", nargout=0)
        self.n, self.sim_s = 0, 0.0

    def run(self, spec, u):
        """Same path as direct_edit.TraceSUT / v14 re-sim: input_table -> arch_sim_i1 -> robustness, at_margins."""
        from experiments.laya_v6 import direct_edit as DE
        U = self.arch.input_table(spec, np.clip(np.asarray(u, float), 0, 1))
        t0 = time.time()
        try:
            if self.sim_fn is not None:
                t, y = self.sim_fn(U)
            else:
                import matlab
                m = self.arch.MODELS_I1["AT"]
                t, y = self.eng.arch_sim_i1(m["mdl"], float(m["T"]), matlab.double(U.tolist()), nargout=2)
            ss = time.time() - t0
            rho = self.arch.robustness_from_trace(spec, t, y)
            if not math.isfinite(rho):
                raise ValueError(f"non-finite robustness {rho}")
            mg, tg, lin, zoh = DE.at_margins(spec, t, y)
            traj = np.column_stack([tg, lin[:, 0], lin[:, 1], zoh[:, 2]]).astype(np.float64)
            out = dict(rho=float(rho), status="valid", margins=mg, sim_s=round(ss, 4), error=None), traj
        except Exception as e:  # noqa: BLE001
            out = dict(rho=None, status="invalid", margins=None, sim_s=round(time.time() - t0, 4),
                       error=f"{type(e).__name__}: {e}"[:300]), None
        self.n += 1; self.sim_s += out[0]["sim_s"]
        return out


def do_state(sim, st, traj_dir):
    from experiments.laya_v19 import e1_text as T
    spec = st["spec"]
    assert spec in ("AT6b", "AT6c"), spec
    t0, n0 = time.time(), sim.n
    pr, traj = sim.run(spec, st["parent_u"])
    tol = 1e-6 * max(1.0, abs(st["parent_rho"]))
    res = dict(idx=st["idx"], sid=st["sid"], spec=spec, t_start=now(),
               parent_check=dict(rho=pr["rho"], rec_rho=st["parent_rho"], status=pr["status"],
                                 match=bool(pr["rho"] is not None and abs(pr["rho"] - st["parent_rho"]) <= tol)))
    if traj is not None:
        res["atom_summary"] = T.atom_summaries(spec, traj)
        traj_dir.mkdir(parents=True, exist_ok=True)
        np.save(traj_dir / f"{st['idx']:04d}.npy", traj)
    cands = []
    for c in st["cands"]:
        r, _ = sim.run(spec, c["x"])
        lg = c["rho1_logged"]
        cands.append(dict(cand=c["cand"], rho1=r["rho"], status=r["status"], margins=r["margins"], error=r["error"],
                          logged=lg, logged_match=(None if lg is None else (
                              (lg == "invalid" and r["status"] != "valid") or
                              (isinstance(lg, float) and r["rho"] is not None and abs(r["rho"] - lg) <= 1e-6 * max(1.0, abs(lg)))))))
    res.update(cands=cands, sims=sim.n - n0, wall_s=round(time.time() - t0, 2), t_end=now())
    return res


def load_states():
    raw = (A3 / "a3_states.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != (A3 / "a3_states.sha256").read_text(encoding="utf-8").split()[0]:
        print("a3_states hash mismatch"); raise SystemExit(4)
    return json.loads(raw.decode("utf-8"))["states"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", type=int, default=1)
    ap.add_argument("--i-am-launching", action="store_true")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--n", type=int, default=3)
    a = ap.parse_args(argv)
    states = load_states()
    if a.mock:
        import sys, types
        if "threadpoolctl" not in sys.modules:
            try:
                import threadpoolctl  # noqa: F401
            except ImportError:
                m = types.ModuleType("threadpoolctl"); m.threadpool_limits = lambda *x, **k: None
                sys.modules["threadpoolctl"] = m
        from experiments.laya_v20.r2_run import mock_sim_fn
        out = ROOT / "results" / "laya_v19" / "A3_smoke"
        out.mkdir(parents=True, exist_ok=True)
        sim = Sim(sim_fn=mock_sim_fn)
        rs = [do_state(sim, st, out / "traj") for st in states[:a.n]]
        (out / "smoke.json").write_text(json.dumps(rs, indent=1, default=float), encoding="utf-8")
        print(json.dumps(dict(n=len(rs), sims=[r["sims"] for r in rs], n_cands=[len(r["cands"]) for r in rs],
                              atom_summary=[r.get("atom_summary") is not None for r in rs],
                              all_valid=all(c["status"] == "valid" for r in rs for c in r["cands"]))))
        return
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    for d in ("states", "claims", "lanes"):
        (A3 / d).mkdir(parents=True, exist_ok=True)
    sim = Sim()
    hb = A3 / "lanes" / f"lane{a.lane}.json"
    n_done = 0
    for st in states:
        resf = A3 / "states" / f"{st['idx']:04d}.json"
        if resf.exists():
            continue
        if (A3 / "PAUSE").exists():
            raise SystemExit(3)
        cl = A3 / "claims" / f"{st['idx']:04d}.claim"
        try:
            fd = os.open(str(cl), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                if pid_alive(int(json.loads(cl.read_text(encoding="utf-8"))["pid"])):
                    continue
                cl.unlink(); fd = os.open(str(cl), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except Exception:  # noqa: BLE001
                continue
        os.write(fd, json.dumps(dict(lane=a.lane, pid=os.getpid(), t=now())).encode("utf-8")); os.close(fd)
        hb.write_text(json.dumps(dict(t=now(), pid=os.getpid(), current=st["idx"], done_by_lane=n_done, sims=sim.n)), encoding="utf-8")
        res = do_state(sim, st, A3 / "traj")
        tmp = resf.with_suffix(".tmp"); tmp.write_text(json.dumps(res, default=float), encoding="utf-8"); os.replace(tmp, resf)
        n_done += 1
        print(f"{now()} lane{a.lane} A3 state {st['idx']} sims={res['sims']} wall={res['wall_s']}s", flush=True)
    hb.write_text(json.dumps(dict(t=now(), pid=os.getpid(), done_by_lane=n_done, sims=sim.n, note="no unclaimed states")), encoding="utf-8")
    if all((A3 / "states" / f"{s['idx']:04d}.json").exists() for s in states):
        (A3 / "A3_DONE").write_text(now(), encoding="utf-8")


if __name__ == "__main__":
    main()
