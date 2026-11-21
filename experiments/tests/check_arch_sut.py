"""Simulator correctness checks (run on the MATLAB PC):
  C1 determinism: same input twice -> identical robustness
  C2 constant input: pchip of a constant is that constant, so Instance-1 (arch_sim_i1) must equal the verified
     bench-feasibility Instance-2 harness (arch_sim, zero-order hold) on the same constant input (all 5 specs).
     I2 runs in a second engine because arch_sim switches Inport interpolation off on the loaded model.
  C3 physics sanity on AT: throttle 0 -> speed stays ~0; throttle 100 -> top gear 4 reached, speed > 120 mph in 50 s.
Writes JSON to stdout."""
import json
import sys
import time

import numpy as np

from experiments.sf import arch


def const_u(spec, thr, brk):
    out = []
    for name, lo, hi, n in arch.MODELS_I1[arch.SPECS[spec]["model"]]["signals"]:
        out += [thr if name == "throttle" else brk] * n
    return np.array(out, float)


def main():
    import matlab
    import matlab.engine
    rep = {}
    e1 = matlab.engine.start_matlab("-nodesktop -nosplash")
    e1.cd(str(arch.MODELS), nargout=0); e1.addpath(str(arch.MATLAB_DIR), nargout=0); e1.warning("off", "all", nargout=0)
    cases = {"AT": [(0.6, 0.0), (0.3, 0.1), (1.0, 0.0)], "CC": [(0.5, 0.2), (0.9, 0.0), (0.1, 0.6)]}
    i1 = {}
    for spec in arch.SPECS:
        sut = arch.ArchSUT(spec, eng=e1)
        for c in cases[arch.SPECS[spec]["model"]]:
            r = sut.simulate(const_u(spec, *c)); i1[(spec, c)] = r["robustness"]
        r1 = sut.simulate(np.random.default_rng(5).random(sut.d)); r2 = sut.simulate(np.random.default_rng(5).random(sut.d))
        rep.setdefault("C1_determinism", {})[spec] = dict(rho1=r1["robustness"], rho2=r2["robustness"], equal=r1["robustness"] == r2["robustness"], sim_s=round(r1["sim_s"], 2))
    # C3
    U0 = arch.input_table("AT1", const_u("AT1", 0.0, 0.0)); U1 = arch.input_table("AT1", const_u("AT1", 1.0, 0.0))
    t0, y0 = e1.arch_sim_i1("Autotrans_shift", 50.0, matlab.double(U0.tolist()), nargout=2)
    t1, y1 = e1.arch_sim_i1("Autotrans_shift", 50.0, matlab.double(U1.tolist()), nargout=2)
    y0, y1, t1 = np.asarray(y0), np.asarray(y1), np.asarray(t1).ravel()
    rep["C3_physics_AT"] = dict(thr0_max_speed=float(y0[:, 0].max()), thr100_max_speed=float(y1[:, 0].max()),
                               thr100_gears=sorted(set(np.round(y1[:, 2]).astype(int).tolist())),
                               thr100_t_speed120=(float(t1[np.argmax(y1[:, 0] >= 120)]) if (y1[:, 0] >= 120).any() else None),
                               thr100_max_rpm=float(y1[:, 1].max()))
    e1.quit()
    # C2 with a separate engine and the Instance-2 harness
    sys.path.insert(0, sys.argv[1])   # sil_bench root holding tools/bench/arch_sl.py
    e2 = matlab.engine.start_matlab("-nodesktop -nosplash")
    e2.cd(str(arch.MODELS), nargout=0); e2.addpath(str(arch.MATLAB_DIR), nargout=0); e2.warning("off", "all", nargout=0)
    c2 = []
    for (spec, c), rho1 in i1.items():
        model = arch.SPECS[spec]["model"]
        T = arch.MODELS_I1[model]["T"]
        vals = [lo + (c[0] if nm == "throttle" else c[1]) * (hi - lo) for nm, lo, hi, n in arch.MODELS_I1[model]["signals"]]
        U = np.array([[0.0] + vals, [float(T)] + vals])   # two rows: a single-row table is ignored by Simulink (found in the first run)
        t, y = e2.arch_sim(arch.MODELS_I1[model]["mdl"], float(T), matlab.double(U.tolist()), nargout=2)
        rho2 = arch.robustness_from_trace(spec, t, y)
        c2.append(dict(spec=spec, const=c, rho_I1=rho1, rho_I2=rho2, abs_diff=abs(rho1 - rho2)))
    e2.quit()
    rep["C2_const_I1_vs_I2"] = c2
    rep["C2_max_abs_diff"] = max(x["abs_diff"] for x in c2)
    print(json.dumps(rep, indent=1, default=float))


if __name__ == "__main__":
    main()
