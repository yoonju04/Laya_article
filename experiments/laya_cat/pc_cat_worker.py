"""Step-2 simulation worker, category-based first-input experiment (EXPLORATORY, t605u). PC only, after R2 and A3.

Per item of results/laya_cat/sim_plan.json (sha256-checked), claim files shared by lanes (same pattern as the v19 A3
worker): ONE simulation (arch.input_table -> arch_sim_i1, the harness path of arch.ArchSUT.simulate), raw solver output
(t, y = speed, rpm, gear) saved float64 to results/laya_cat/traces/<id>.npz. No robustness is computed here; the
offline scorer (offline_score.py) scores every trace for AT1, AT51, AT54, AT6b, AT6c.

Modes
  --lane N --i-am-launching    simulate items (refuses unless R2_DONE and A3_DONE exist; PAUSE file -> exit 3)
  --harness --i-am-launching   harness-agreement re-simulation: the 24 plan harness ids x 5 specs through
                               arch.ArchSUT(spec, eng).simulate (120 sims) -> results/laya_cat/harness_check.json
  --harness-all --i-am-launching  only if the agreement check fails (protocol §2.4): every item x 5 specs through
                               ArchSUT.simulate -> results/laya_cat/harness_all/<id>.json (lane-shared claims)
  --mock --out DIR             box smoke test (fake simulator, no MATLAB), first --n items, all modes
Exit codes 0 done, 2 gate missing, 3 PAUSE, 4 plan hash mismatch. Resource rules (<= 5 MATLAB engines in total, free
RAM >= 4 GB after each new engine) are enforced by pc_cat_launch.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CAT = ROOT / "results" / "laya_cat"
GATES = (ROOT / "results" / "laya_v20" / "R2" / "R2_DONE", ROOT / "results" / "laya_v19" / "A3" / "A3_DONE")
SPECS = ("AT1", "AT51", "AT54", "AT6b", "AT6c")


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def pid_alive(pid):
    if os.name != "nt":
        try:
            os.kill(int(pid), 0); return True
        except OSError:
            return False
    import ctypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, int(pid))
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return code.value == 259


def load_plan():
    raw = (CAT / "sim_plan.json").read_bytes()
    want = (CAT / "sim_plan.sha256").read_text(encoding="utf-8").split()[0]
    if hashlib.sha256(raw).hexdigest() != want:
        print("sim_plan hash mismatch"); raise SystemExit(4)
    return json.loads(raw.decode("utf-8"))


def mock_sim_fn(U):
    """Deterministic fake AT trace (same as experiments.laya_v20.r2_run.mock_sim_fn; copied to avoid its imports)."""
    U = np.asarray(U, float)
    t = np.linspace(0.0, 50.0, 501)
    thr = np.interp(t, U[:, 0], U[:, 1]); brk = np.interp(t, U[:, 0], U[:, 2])
    speed = np.maximum(np.cumsum(0.0045 * thr - 0.0012 * brk) * 0.1 * 10, 0.0)
    rpm = 900 + 28.0 * thr + 6.0 * speed
    gear = 1 + np.minimum(3, (speed // 30))
    return t, np.column_stack([speed, rpm, gear])


class Engine:
    def __init__(self, mock=False):
        from experiments.sf import arch
        self.arch, self.mock, self.eng = arch, mock, None
        if not mock:
            import matlab.engine
            self.eng = matlab.engine.start_matlab("-nodesktop -nosplash")
            self.eng.cd(str(arch.MODELS), nargout=0)
            self.eng.addpath(str(arch.MATLAB_DIR), nargout=0)
            self.eng.warning("off", "all", nargout=0)
        self.n = 0

    def trace(self, u):
        """Harness path (arch.ArchSUT.simulate without the robustness step): input_table -> arch_sim_i1."""
        U = self.arch.input_table("AT6b", u)       # spec only selects the AT model (same input format for all AT specs)
        t0 = time.time()
        try:
            if self.mock:
                t, y = mock_sim_fn(U)
            else:
                import matlab
                m = self.arch.MODELS_I1["AT"]
                t, y = self.eng.arch_sim_i1(m["mdl"], float(m["T"]), matlab.double(U.tolist()), nargout=2)
            t = np.asarray(t, dtype=np.float64).ravel(); y = np.asarray(y, dtype=np.float64)
            if y.ndim != 2 or y.shape[1] != 3 or not np.all(np.isfinite(y)):
                raise ValueError(f"bad output shape/values {y.shape}")
            out = dict(status="valid", sim_s=round(time.time() - t0, 4), n_samples=int(t.size), error=None), (t, y)
        except Exception as e:  # noqa: BLE001  (a failed simulation is recorded, never a falsification)
            out = dict(status="invalid", sim_s=round(time.time() - t0, 4), n_samples=0, error=f"{type(e).__name__}: {e}"[:300]), None
        self.n += 1
        return out

    def harness_rho(self, spec, u):
        """Exactly arch.ArchSUT(spec, eng).simulate(u) (mock: same steps on the fake simulator)."""
        if not self.mock:
            r = self.arch.ArchSUT(spec, eng=self.eng).simulate(u)
            self.n += 1
            return dict(rho=r["robustness"], status=r["status"], error=r["error"])
        U = self.arch.input_table(spec, u)
        t, y = mock_sim_fn(U)
        rho = self.arch.robustness_from_trace(spec, t, y)
        self.n += 1
        return dict(rho=float(rho) if math.isfinite(rho) else None, status="valid" if math.isfinite(rho) else "invalid", error=None)


def claim(path):
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            if pid_alive(int(json.loads(path.read_text(encoding="utf-8"))["pid"])):
                return False
            path.unlink(); fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except Exception:  # noqa: BLE001
            return False
    os.write(fd, json.dumps(dict(pid=os.getpid(), t=now())).encode("utf-8")); os.close(fd)
    return True


def atomic_json(path, obj):
    tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(obj, default=float), encoding="utf-8"); os.replace(tmp, path)


def run_items(eng, plan, out, lane, ids=None):
    for d in ("items", "traces", "claims", "lanes"):
        (out / d).mkdir(parents=True, exist_ok=True)
    hb = out / "lanes" / f"lane{lane}.json"
    n_done = 0
    for it in plan["items"]:
        if ids is not None and it["id"] not in ids:
            continue
        resf = out / "items" / f"{it['id']:04d}.json"
        if resf.exists():
            continue
        if (out / "PAUSE").exists():
            raise SystemExit(3)
        if not claim(out / "claims" / f"{it['id']:04d}.claim"):
            continue
        hb.write_text(json.dumps(dict(t=now(), pid=os.getpid(), current=it["id"], done_by_lane=n_done, sims=eng.n)), encoding="utf-8")
        meta, tr = eng.trace(it["u"])
        if tr is not None:
            p = out / "traces" / f"{it['id']:04d}.npz"
            np.savez_compressed(p.with_suffix(".tmp.npz"), t=tr[0], y=tr[1]); os.replace(p.with_suffix(".tmp.npz"), p)
            meta["trace_sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
        atomic_json(resf, dict(id=it["id"], kind=it["kind"], lane=lane, t_end=now(), **meta))
        n_done += 1
        if n_done % 25 == 0:
            print(f"{now()} lane{lane} items done by lane={n_done}", flush=True)   # progress only; no rho is computed here
    hb.write_text(json.dumps(dict(t=now(), pid=os.getpid(), done_by_lane=n_done, sims=eng.n, note="no unclaimed items")), encoding="utf-8")
    want = [it["id"] for it in plan["items"] if ids is None or it["id"] in ids]
    if all((out / "items" / f"{i:04d}.json").exists() for i in want):
        (out / "SIM_DONE").write_text(now(), encoding="utf-8")


def run_harness(eng, plan, out, ids, tag):
    """ArchSUT.simulate per (id, spec). tag 'check' -> one file harness_check.json; 'all' -> one file per id."""
    by_id = {it["id"]: it for it in plan["items"]}
    rows = []
    d = out / "harness_all"; d.mkdir(parents=True, exist_ok=True); (d / "claims").mkdir(exist_ok=True)
    for i in ids:
        if tag == "all":
            f = d / f"{i:04d}.json"
            if f.exists() or not claim(d / "claims" / f"{i:04d}.claim"):
                continue
        r = dict(id=i, harness={s: eng.harness_rho(s, by_id[i]["u"]) for s in SPECS})
        if tag == "all":
            atomic_json(d / f"{i:04d}.json", r)
        rows.append(r)
    if tag == "check":
        atomic_json(out / "harness_check.json", dict(t=now(), ids=list(ids), specs=list(SPECS), rows=rows,
                                                     path="arch.ArchSUT(spec, eng).simulate(u)"))
    return rows


def main(argv=None):
    import sys
    sys.path.insert(0, str(ROOT))
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", type=int, default=1)
    ap.add_argument("--i-am-launching", action="store_true")
    ap.add_argument("--harness", action="store_true")
    ap.add_argument("--harness-all", action="store_true")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--n", type=int, default=6)
    a = ap.parse_args(argv)
    plan = load_plan()
    if a.mock:
        out = Path(a.out or (ROOT / "results" / "laya_cat_smoke")); out.mkdir(parents=True, exist_ok=True)
        eng = Engine(mock=True)
        ids = set([it["id"] for it in plan["items"][:a.n]] + plan["harness_ids"][:3])
        run_items(eng, plan, out, lane=1, ids=ids)
        run_harness(eng, plan, out, sorted(set(plan["harness_ids"][:3])), "check")
        print(json.dumps(dict(out=str(out), sims=eng.n, items=len(list((out / "items").glob("*.json"))))))
        return
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    missing = [str(g) for g in GATES if not g.exists()]
    if missing:
        print(f"refusing: gate files missing {missing} (step 2 runs only after R2 and A3)"); raise SystemExit(2)
    eng = Engine()
    if a.harness:
        run_harness(eng, plan, CAT, plan["harness_ids"], "check")
    elif a.harness_all:
        run_harness(eng, plan, CAT, [it["id"] for it in plan["items"]], "all")
    else:
        run_items(eng, plan, CAT, a.lane)


if __name__ == "__main__":
    main()
