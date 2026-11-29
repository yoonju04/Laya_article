"""ARCH-COMP falsification SUTs, Instance 1, parameterised exactly like Psi-TaLiRo's ARCH-COMP Instance-1 harness and
LLM-Falsifier (github.com/aliabigdeli/llm-falsifier archcomp/*_all_specs.py, commit 8a8ba19):
  AT: throttle 7 control points in [0,100], brake 3 control points in [0,325], times np.linspace(0, 50, n) (end points
      included), pchip interpolation (scipy PchipInterpolator, = staliro.signals.pchip), input table sampled on
      np.linspace(0, 50, int(50 // 0.05) + 2) and passed to Simulink; model Inport settings untouched.
  CC: throttle 10 and brake 10 control points in [0,1] over [0,100], same rules.
Requirement formulas: ARCH-COMP 2025/2026 report Table 2. Robustness: our discrete-time STL robust semantics on the
0.01 s grid (stl_arch.py, verified identical to rtamt discrete-time on bench-feasibility); falsified iff rho < 0.

simulate(u) -> dict(robustness, violation, status, sim_s, error, metadata). A failed / non-finite simulation is
status 'invalid', robustness None, violation False (never counted as a falsification)."""
from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

from . import stl_arch as S

HERE = Path(__file__).resolve().parents[1]
MODELS = HERE / "models"
MATLAB_DIR = HERE / "matlab"

SPECS = {
    "AT1": dict(model="AT", stl="G[0,20] (speed < 120)"),
    "AT51": dict(model="AT", stl="G[0,30] ((not g1 and F[0.001,0.1] g1) -> F[0.001,0.1] G[0,2.5] g1), gi := (i-0.5 <= gear <= i+0.5)"),
    "AT54": dict(model="AT", stl="G[0,30] ((not g4 and F[0.001,0.1] g4) -> F[0.001,0.1] G[0,2.5] g4), gi := (i-0.5 <= gear <= i+0.5)"),
    "CC1": dict(model="CC", stl="G[0,100] (y5 - y4 <= 40)"),
    "CC4": dict(model="CC", stl="G[0,65] F[0,30] G[0,5] (y5 - y4 >= 8)"),
    # v2-final main specs (ARCH-COMP 2025 Table 2; identical to llm-falsifier archcomp/*_all_specs.py)
    "AT6b": dict(model="AT", stl="(G[0,30] (rpm < 3000)) -> (G[0,8] (speed < 50))"),
    "AT6c": dict(model="AT", stl="(G[0,30] (rpm < 3000)) -> (G[0,20] (speed < 65))"),
    "CC5": dict(model="CC", stl="G[0,72] F[0,8] ((G[0,5] (y2 - y1 >= 9)) -> (G[5,20] (y5 - y4 >= 9)))"),
    # contamination controls (protocol v2-final §15, defined before any variant run)
    "AT6b_ren": dict(model="AT", rename=True, base="AT6b", stl="(G[0,30] (sig04 < 3000)) -> (G[0,8] (sig03 < 50))"),
    "AT6c_ren": dict(model="AT", rename=True, base="AT6c", stl="(G[0,30] (sig04 < 3000)) -> (G[0,20] (sig03 < 65))"),
    "AT6b_thr": dict(model="AT", base="AT6b", stl="(G[0,30] (rpm < 2900)) -> (G[0,8] (speed < 48))"),
    "AT6c_thr": dict(model="AT", base="AT6c", stl="(G[0,30] (rpm < 2900)) -> (G[0,20] (speed < 62))"),
    # v16-A _thr2 (research/laya_v16A_protocol.md §2 selection)
    "AT6b_thr2": dict(model="AT", base="AT6b", stl="(G[0,30] (rpm < 2825)) -> (G[0,8] (speed < 47))"),
    "AT6c_thr2": dict(model="AT", base="AT6c", stl="(G[0,30] (rpm < 2825)) -> (G[0,20] (speed < 61))"),
}
MODELS_I1 = {
    "AT": dict(mdl="Autotrans_shift", T=50.0, signals=[("throttle", 0.0, 100.0, 7), ("brake", 0.0, 325.0, 3)],
               outputs="speed (mph), rpm, gear", src=("Autotrans_shift.mdl", "sldemo_autotrans_data.mat")),
    "CC": dict(mdl="cars", T=100.0, signals=[("throttle", 0.0, 1.0, 10), ("brake", 0.0, 1.0, 10)],
               outputs="positions y1..y5 of five cars", src=("cars.mdl", None)),
}
SAMPLING_STEP = 0.05


def dims(spec: str) -> int:
    return sum(s[3] for s in MODELS_I1[SPECS[spec]["model"]]["signals"])


def control_points(spec: str, u) -> list[dict]:
    """unit vector -> per signal {name, times, values} (physical units)."""
    m = MODELS_I1[SPECS[spec]["model"]]
    u = np.clip(np.asarray(u, float), 0.0, 1.0)
    out, k = [], 0
    for name, lo, hi, n in m["signals"]:
        out.append(dict(name=name, times=np.linspace(0.0, m["T"], n), values=lo + u[k:k + n] * (hi - lo), lo=lo, hi=hi))
        k += n
    return out


def input_table(spec: str, u) -> np.ndarray:
    m = MODELS_I1[SPECS[spec]["model"]]
    n_times = int(m["T"] // SAMPLING_STEP) + 2
    ts = np.linspace(0.0, m["T"], n_times)
    cols = [ts]
    for cp in control_points(spec, u):
        cols.append(PchipInterpolator(cp["times"], cp["values"])(ts))
    return np.column_stack(cols)


def robustness_from_trace(spec: str, t, y) -> float:
    model = SPECS[spec]["model"]
    T = MODELS_I1[model]["T"]
    tg = np.round(np.arange(0.0, T + S.DT / 2, S.DT), 6)
    t = np.asarray(t, float).ravel()
    y = np.asarray(y, float)
    _, keep = np.unique(t[::-1], return_index=True)
    keep = len(t) - 1 - keep
    t, y = t[keep], y[keep]
    lin = np.column_stack([np.interp(tg, t, y[:, k]) for k in range(y.shape[1])])
    zoh = y[np.clip(np.searchsorted(t, tg, side="right") - 1, 0, len(t) - 1)]
    if model == "AT":
        return float(S.AT_REQS[spec](lin[:, 0], lin[:, 1], zoh[:, 2]))
    Y = {21: lin[:, 1] - lin[:, 0], 32: lin[:, 2] - lin[:, 1], 43: lin[:, 3] - lin[:, 2], 54: lin[:, 4] - lin[:, 3]}
    return float(S.CC_REQS[spec](Y))


class ArchSUT:
    def __init__(self, spec: str, eng=None):
        self.spec = spec
        self.model = SPECS[spec]["model"]
        self.m = MODELS_I1[self.model]
        self.d = dims(spec)
        self.eng = eng
        if self.eng is None:
            import matlab.engine
            self.eng = matlab.engine.start_matlab("-nodesktop -nosplash")
            self.eng.cd(str(MODELS), nargout=0)
            self.eng.addpath(str(MATLAB_DIR), nargout=0)
            self.eng.warning("off", "all", nargout=0)

    def simulate(self, u) -> dict:
        import matlab
        U = input_table(self.spec, u)
        t0 = time.time()
        try:
            t, y = self.eng.arch_sim_i1(self.m["mdl"], float(self.m["T"]), matlab.double(U.tolist()), nargout=2)
            rho = robustness_from_trace(self.spec, t, y)
            if not math.isfinite(rho):
                raise ValueError(f"non-finite robustness {rho}")
            return dict(robustness=rho, violation=bool(rho < 0), status="valid", sim_s=time.time() - t0, error=None,
                        metadata={"n_samples": int(np.asarray(t).size)})
        except Exception as e:  # noqa: BLE001  (a failed simulation is recorded, never a falsification)
            return dict(robustness=None, violation=False, status="invalid", sim_s=time.time() - t0,
                        error=f"{type(e).__name__}: {e}"[:300], metadata={})
