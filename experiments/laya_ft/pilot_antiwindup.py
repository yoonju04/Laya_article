"""Anti-windup pilot (user decision 2026-11-22 22:57 PST): the same PI models built with the masked (v1) integrator
and with back-calculation anti-windup, simulated on identical inputs. Records driver throttle, cruise command and
final engine input (= max(driver, command)).

  python -m experiments.laya_ft.pilot_antiwindup OUT_DIR SEED [SEED ...]

Inputs: the frozen v2 design (generator.design: 300 Sobol runs, brake identically 0 on runs 0..149), identical for both
variants. Python simulator only. Writes summary.json and traces.npz (3 example runs per model for figures).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from .generator import brake_zero_runs, design, generate
from .graph import make_inputs

PASS_EPS = 1e-9


def run(seed):
    res = {}
    traces = {}
    _, cps = design(seed)
    for var, aw in (("masked", False), ("antiwindup", True)):
        G = generate(seed, pi_aw=aw); g = G.graph
        pn = G.meta["probe_nodes"]
        Y, PR = g.simulate(make_inputs(cps, g.stop, g.h), probe=[pn["driver"], pn["cmd"], pn["engine_in"]])
        drv, cmd, eng = PR[pn["driver"]], PR[pn["cmd"]], PR[pn["engine_in"]]
        passes = drv > cmd + PASS_EPS                      # driver input is what reaches the engine
        bz = brake_zero_runs(Y.shape[0])
        spd_mean = Y[:, 0].mean(1)
        res[var] = dict(
            pass_fraction_all=float(passes.mean()), pass_fraction_brake_off=float(passes[bz].mean()),
            pass_fraction_brake_on=float(passes[~bz].mean()),
            runs_with_any_pass=int(passes.any(1).sum()),
            cmd_at_100_fraction=float((cmd >= 100 - 1e-9).mean()),
            speed_range_of_mean_brake_off=float(np.ptp(spd_mean[bz])),
            speed_range_of_mean_all=float(np.ptp(spd_mean)),
            speed_mean=float(spd_mean.mean()),
            corr_driver_mean_vs_speed_mean_brake_off=float(np.corrcoef(drv[bz].mean(1), spd_mean[bz])[0, 1])
            if np.ptp(spd_mean[bz]) > 0 else 0.0)
        ex = [1, 3, 200]                                   # two brake-off runs, one brake-on run
        traces[var] = dict(driver=drv[ex], cmd=cmd[ex], eng=eng[ex], speed=Y[ex, 0])
        res["slots"] = {k: v for k, v in G.slots.items() if k != "modifiers"}
        res["assigned_variant"] = generate(seed).meta["pi_variant"]
    return res, traces


def main(out: Path, seeds):
    out.mkdir(parents=True, exist_ok=True)
    summ, arrs = {}, {}
    for s in seeds:
        r, t = run(s)
        summ[f"syn_{s:05d}"] = r
        for var, d in t.items():
            for k, v in d.items():
                arrs[f"syn_{s:05d}|{var}|{k}"] = v
        print(s, {v: (round(r[v]["pass_fraction_brake_off"], 3), round(r[v]["speed_range_of_mean_brake_off"], 1)) for v in ("masked", "antiwindup")}, flush=True)
    (out / "summary.json").write_text(json.dumps(summ, indent=1))
    np.savez_compressed(out / "traces.npz", **arrs)


if __name__ == "__main__":
    main(Path(sys.argv[1]), [int(x) for x in sys.argv[2:]])
