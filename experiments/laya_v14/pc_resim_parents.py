"""v14: re-simulate ONLY the distinct v9 OR-BEST parent inputs (dev specs AT6b/AT6c) to get 0.01 s trajectories.

Usage (PC, MATLAB python):  python -u -m experiments.laya_v14.pc_resim_parents results\\laya_v14\\parents_in.json results\\laya_v14\\parent_traj --i-am-launching
Same path as v6 TraceSUT: arch.input_table -> arch_sim_i1 -> direct_edit._grid / at_margins (0.01 s lin/zoh).
Writes <out>.npz (key -> (5001, 4) [t, speed, rpm, gear]) and <out>.json (rho/p0/p1 per parent, record check, sim_s).
Resumable: parents already in <out>.partial.json are skipped.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from experiments.laya_v6 import direct_edit as DE
from experiments.sf import arch


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("parents")
    ap.add_argument("out")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    parents = json.loads(Path(a.parents).read_text(encoding="utf-8"))["parents"]
    assert len(parents) <= 299, len(parents)
    for p in parents:
        if p["spec"] not in DE.ALLOWED_SPECS:
            raise SystemExit(f"refusing spec {p['spec']}")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".partial.json")
    done = json.loads(part.read_text(encoding="utf-8")) if part.exists() else {}
    trajs = dict(np.load(str(out) + ".partial.npz")) if Path(str(out) + ".partial.npz").exists() else {}

    import matlab
    import matlab.engine
    t_e = time.time()
    eng = matlab.engine.start_matlab("-nodesktop -nosplash")
    eng.cd(str(arch.MODELS), nargout=0)
    eng.addpath(str(arch.MATLAB_DIR), nargout=0)
    eng.warning("off", "all", nargout=0)
    eng_s = time.time() - t_e
    m = arch.MODELS_I1["AT"]
    t_all = time.time()
    for k, p in enumerate(parents, 1):
        key = p["key"]
        if key in done and key in trajs:
            continue
        U = arch.input_table(p["spec"], p["x"])
        t0 = time.time()
        t, y = eng.arch_sim_i1(m["mdl"], float(m["T"]), matlab.double(U.tolist()), nargout=2)
        sim_s = time.time() - t0
        rho = arch.robustness_from_trace(p["spec"], t, y)
        mg, tg, lin, zoh = DE.at_margins(p["spec"], t, y)
        trajs[key] = np.column_stack([tg, lin[:, 0], lin[:, 1], zoh[:, 2]]).astype(np.float64)
        tol = lambda v: 1e-6 * max(1.0, abs(v))
        ok = (math.isfinite(rho) and abs(rho - p["robustness"]) <= tol(p["robustness"])
              and abs(mg["p0"] - p["p0"]) <= tol(p["p0"]) and abs(mg["p1"] - p["p1"]) <= tol(p["p1"]))
        done[key] = dict(spec=p["spec"], seed=p["seed"], eval_idx=p["eval_idx"], rho=rho, p0=mg["p0"], p1=mg["p1"],
                         rec_rho=p["robustness"], rec_p0=p["p0"], rec_p1=p["p1"], match=bool(ok), sim_s=round(sim_s, 3))
        if k % 20 == 0 or k == len(parents):
            part.write_text(json.dumps(done), encoding="utf-8")
            np.savez_compressed(str(out) + ".partial.npz", **trajs)
            print(f"{k}/{len(parents)} mismatches={sum(not v['match'] for v in done.values())} elapsed={time.time()-t_all:.1f}s", flush=True)
    np.savez_compressed(str(out) + ".npz", **trajs)
    summ = dict(n_parents=len(parents), n_simulated=len(done), n_mismatch=sum(not v["match"] for v in done.values()),
                engine_start_s=round(eng_s, 2), wall_s=round(time.time() - t_all, 2),
                sim_s_total=round(sum(v["sim_s"] for v in done.values()), 2), parents=done)
    Path(str(out) + ".json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print("DONE", json.dumps({k: v for k, v in summ.items() if k != "parents"}), flush=True)


if __name__ == "__main__":
    main()
