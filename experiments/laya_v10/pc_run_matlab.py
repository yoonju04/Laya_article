"""Run unique v10 menu trajectories on PC MATLAB (dev specs AT6b, AT6c only).

Never runs AT6a, AT6abc, or reserved final-confirmation models.
Reuses raw Simulink (t, y) traces if any trajectory hash repeats across menus/specs.

Usage (PC .venv-bench):
  python -u -m experiments.laya_v10.pc_run_matlab --menus <menus.json> --out <matlab_results.json>
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from experiments.sf import arch
from experiments.laya_v10.menu import DEV_SPECS, check_spec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--menus", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    menus_data = json.loads(Path(args.menus).read_text(encoding="utf-8"))
    for spec in menus_data["dev_specs"]:
        check_spec(spec)

    # Start MATLAB once (read-only over existing arch models)
    import matlab
    import matlab.engine

    t_start = time.time()
    eng = matlab.engine.start_matlab("-nodesktop -nosplash")
    eng.cd(str(arch.MODELS), nargout=0)
    eng.addpath(str(arch.MATLAB_DIR), nargout=0)
    eng.warning("off", "all", nargout=0)

    # Warm-up dummy? Not needed; first call compiles/loads model. Record actual sim_s per call.
    trace_cache = {}
    unique_sim_count = 0
    reused_count = 0
    total_sim_s = 0.0
    menu_results = []

    try:
        for menu in menus_data["menus"]:
            spec = menu["spec"]
            check_spec(spec)
            m_cfg = arch.MODELS_I1[arch.SPECS[spec]["model"]]
            cands_out = []
            for c in menu["candidates"]:
                h = c["traj_sha256"]
                if h in trace_cache:
                    t_arr, y_arr = trace_cache[h]
                    reused = True
                    reused_count += 1
                    sim_s = 0.0
                    status = "valid"
                    err = None
                    try:
                        rho = arch.robustness_from_trace(spec, t_arr, y_arr)
                        if not math.isfinite(rho):
                            raise ValueError(f"non-finite robustness {rho}")
                    except Exception as e:
                        rho = None
                        status = "invalid"
                        err = str(e)
                else:
                    reused = False
                    U = arch.input_table(spec, c["u"])
                    t0 = time.time()
                    status = "valid"
                    err = None
                    rho = None
                    try:
                        t_mat, y_mat = eng.arch_sim_i1(
                            m_cfg["mdl"], float(m_cfg["T"]), matlab.double(U.tolist()), nargout=2
                        )
                        t_arr = np.asarray(t_mat, float).ravel()
                        y_arr = np.asarray(y_mat, float)
                        sim_s = time.time() - t0
                        unique_sim_count += 1
                        total_sim_s += sim_s
                        trace_cache[h] = (t_arr, y_arr)
                        rho = arch.robustness_from_trace(spec, t_arr, y_arr)
                        if not math.isfinite(rho):
                            raise ValueError(f"non-finite robustness {rho}")
                    except Exception as e:
                        sim_s = time.time() - t0
                        unique_sim_count += 1
                        total_sim_s += sim_s
                        status = "invalid"
                        err = str(e)

                cands_out.append(
                    dict(
                        cid=c["cid"],
                        idx=c["idx"],
                        traj_sha256=h,
                        reused_trace=reused,
                        status=status,
                        robustness=float(rho) if rho is not None else None,
                        violation=bool(status == "valid" and rho < 0),
                        sim_s=round(sim_s, 4),
                        error=err,
                    )
                )
            n_ce = sum(1 for x in cands_out if x["violation"])
            valid_rhos = [x["robustness"] for x in cands_out if x["status"] == "valid"]
            min_rho = min(valid_rhos) if valid_rhos else None
            print(
                f"{menu['menu_id']}: valid={len(valid_rhos)}/16 ce={n_ce} min_rho={min_rho:.4f} "
                f"(cum_sims={unique_sim_count}, reused={reused_count}, sim_s={total_sim_s:.1f}s)",
                flush=True,
            )
            menu_results.append(dict(menu_id=menu["menu_id"], spec=spec, candidates=cands_out))
    finally:
        try:
            eng.quit()
        except Exception:
            pass

    wall_s = time.time() - t_start
    out_data = dict(
        protocol="laya_v10",
        dev_specs=list(DEV_SPECS),
        total_menu_slots=sum(len(m["candidates"]) for m in menu_results),
        unique_matlab_sims=unique_sim_count,
        reused_trace_hits=reused_count,
        total_sim_s=round(total_sim_s, 2),
        wall_s=round(wall_s, 2),
        menus=menu_results,
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_data, indent=2), encoding="utf-8")
    print(f"DONE matlab_sims={unique_sim_count} wall_s={wall_s:.1f}s -> {out}", flush=True)


if __name__ == "__main__":
    main()
