"""Evaluate m6..m10 menu candidates on PC MATLAB (dev specs AT6b, AT6c only).

Also logs atom margins (p0, p1) and caches by (spec, traj_sha256) so deterministic
trajectories are never re-simulated.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v10.menu import DEV_SPECS, check_spec
from experiments.sf import arch


def eval_menus(menus_path: str | Path, out_path: str | Path, min_menu_idx: int = 6, sim_fn=None) -> dict:
    menus_data = json.loads(Path(menus_path).read_text(encoding="utf-8"))
    for s in menus_data["dev_specs"]:
        check_spec(s)
    target_menus = [m for m in menus_data["menus"] if int(m["menu_idx"]) >= min_menu_idx]

    eng = None
    t_start = time.time()
    if sim_fn is None:
        import matlab
        import matlab.engine

        eng = matlab.engine.start_matlab("-nodesktop -nosplash")
        eng.cd(str(arch.MODELS), nargout=0)
        eng.addpath(str(arch.MATLAB_DIR), nargout=0)
        eng.warning("off", "all", nargout=0)

    trace_cache: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    unique_sims = 0
    reused = 0
    total_sim_s = 0.0
    menu_results = []

    try:
        for menu in target_menus:
            spec = menu["spec"]
            check_spec(spec)
            m_cfg = arch.MODELS_I1[arch.SPECS[spec]["model"]]
            cands_out = []
            for c in menu["candidates"]:
                h = c["traj_sha256"]
                if h in trace_cache:
                    t_arr, y_arr = trace_cache[h]
                    reused_flag = True
                    reused += 1
                    sim_s = 0.0
                else:
                    reused_flag = False
                    U = arch.input_table(spec, c["u"])
                    t0 = time.time()
                    if sim_fn is not None:
                        t_arr, y_arr = sim_fn(U)
                    else:
                        import matlab

                        t_mat, y_mat = eng.arch_sim_i1(
                            m_cfg["mdl"], float(m_cfg["T"]), matlab.double(U.tolist()), nargout=2
                        )
                        t_arr = np.asarray(t_mat, float).ravel()
                        y_arr = np.asarray(y_mat, float)
                    sim_s = time.time() - t0
                    unique_sims += 1
                    total_sim_s += sim_s
                    trace_cache[h] = (t_arr, y_arr)

                status = "valid"
                err = None
                rho = None
                margins = None
                try:
                    rho = arch.robustness_from_trace(spec, t_arr, y_arr)
                    if not math.isfinite(rho):
                        raise ValueError(f"non-finite robustness {rho}")
                    margins, _tg, _lin, _zoh = DE.at_margins(spec, t_arr, y_arr)
                except Exception as e:
                    status = "invalid"
                    err = str(e)
                    rho = None
                    margins = None

                cands_out.append(
                    dict(
                        cid=c["cid"],
                        idx=c["idx"],
                        traj_sha256=h,
                        reused_trace=reused_flag,
                        status=status,
                        robustness=float(rho) if rho is not None else None,
                        violation=bool(status == "valid" and rho < 0),
                        margins=margins,
                        sim_s=round(sim_s, 4),
                        error=err,
                    )
                )
            valid_rhos = [x["robustness"] for x in cands_out if x["status"] == "valid"]
            n_ce = sum(1 for x in cands_out if x["violation"])
            min_rho = min(valid_rhos) if valid_rhos else None
            print(
                f"{menu['menu_id']}: valid={len(valid_rhos)}/16 ce={n_ce} min_rho={min_rho:.4f} "
                f"(cum_sims={unique_sims}, reused={reused}, sim_s={total_sim_s:.1f}s)",
                flush=True,
            )
            menu_results.append(dict(menu_id=menu["menu_id"], spec=spec, menu_idx=menu["menu_idx"], candidates=cands_out))
    finally:
        if eng is not None:
            try:
                eng.quit()
            except Exception:
                pass

    out_obj = dict(
        protocol="laya_v11_m6_m10_eval",
        dev_specs=list(DEV_SPECS),
        unique_matlab_sims=unique_sims,
        reused_trace_hits=reused,
        total_sim_s=round(total_sim_s, 2),
        wall_s=round(time.time() - t_start, 2),
        menus=menu_results,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_obj, indent=2), encoding="utf-8")
    return out_obj


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--menus", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-menu-idx", type=int, default=6)
    ap.add_argument("--i-am-launching", action="store_true")
    args = ap.parse_args()
    if not args.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    eval_menus(args.menus, args.out, min_menu_idx=args.min_menu_idx)


if __name__ == "__main__":
    main()
