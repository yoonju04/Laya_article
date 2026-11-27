"""v15 part B: AT5x gear-dwell SUT with opt-in trajectory return (B0), gear-trace features and the dwell objective J.
Protocol: research/laya_v15_B_protocol.md. New file; experiments/sf/arch.py and every v13/v14 file are untouched.

B0  ArchSUTTraj subclasses arch.ArchSUT. simulate(u) without return_traj is the parent method itself (same object
    code path, same robustness). simulate(u, return_traj=True) runs the same MATLAB call and the same
    arch.robustness_from_trace, then adds the raw trace (t, y), the input table and gear features.
Features (0.01 s grid, built exactly like arch.robustness_from_trace: speed linear, gear zero-order hold; throttle =
    zero-order hold of the 0.05 s input table, because the AT root inports have Interpolate off):
    target gear i (AT51: 1, AT54: 4); "in gear i" := i-0.5 <= gear <= i+0.5 (the STL predicate g_i >= 0).
    qualifying entry: grid index k in [1, 3010] (t = 0.01 .. 30.10 s) with in_i[k] and not in_i[k-1]; these are
        exactly the entries the antecedent (not g_i and F[0.001,0.1] g_i) at some t in [0, 30] can see.
    stay length of an entry = number of consecutive in_i samples from k (dwell = samples * 0.01 s); a stay that is still
        in gear i at the last grid sample (t = 50 s) is right-censored: dwell = observed length, flagged censored.
        Censored stays are >= 50 - 30.10 = 19.9 s, so they never matter for the 2.5 / 3.0 s thresholds.
    d_min = min dwell over qualifying entries (NaN if none).
    Exact link to the official robustness (tested): rho < 0  <=>  some qualifying stay has <= 250 samples
        (dwell <= 2.50 s), because G[0,2.5] spans 251 samples and every later start inside F[0.001,0.1] is shorter.
    shift margins (gray-box, Stateflow shift tables of sldemo_autotrans_data.mat, linear interp in throttle, clamped):
        upm[g]   = max over window t <= 30.10 with gear == g of speed - up_th_g(throttle)   (g = 1..3)
        downm[g] = max over window t <= 30.10 with gear == g of down_th_g(throttle) - speed (g = 2..4)
J (lower = closer to a counterexample; params D_CAP, M_SCALE, BRANCH, V_REF frozen in the J-freeze commit):
    entry branch    J = (min(d_min, D_CAP) - 2.5) / D_CAP          in [-2.5/D_CAP, 1 - 2.5/D_CAP]; J <= 0 <=> rho < 0
    no-entry branch J = 1 + delta, delta in [0, 1]                 (always > every entry-branch value)
        gray  (i=4): delta = ((3 - gmax) + clip(-upm[gmax] / M_SCALE, 0, 1)) / 3      gmax = max gear in window
              (i=1): never above gear 1 in window: delta = (1 + clip(-upm[1] / M_SCALE, 0, 1)) / 2
                     else                          delta = clip(-downm[2] / M_SCALE, 0, 1) / 2
        black (fallback, no shift tables): i=4: delta = ((3 - gmax) + clip(1 - vmax / V_REF, 0, 1)) / 3
              i=1: delta = (h + clip(vmin2 / V_REF, 0, 1)) / 2  (h = 1 if never above gear 1, vmin2 = min speed in gear>=2)
"""
from __future__ import annotations

import math
import time

import numpy as np

from ..sf import arch
from ..sf import stl_arch as S

B_SPECS = ("AT51", "AT54")
TARGET_GEAR = {"AT51": 1, "AT54": 4}
FORBIDDEN = ("AT6a", "AT6abc", "AT52", "AT53", "CC2", "CC3", "CCx")
N_GRID_WIN = 3010           # last qualifying entry index (t = 30.10 s)
VIOL_SAMPLES = 250          # stay <= 250 samples  <=>  rho < 0
THR_BAR = 3.0               # feasibility bar (s)
# sldemo_autotrans_data.mat (checked against the .mat in tests): breakpoints throttle %, columns = current gear 1..4
UPTH = np.array([0, 25, 35, 50, 90, 100], float)
UPTAB = np.array([[10, 30, 50, 1e6], [10, 30, 50, 1e6], [15, 30, 50, 1e6], [23, 41, 60, 1e6], [40, 70, 100, 1e6],
                  [40, 70, 100, 1e6]], float)
DOWNTH = np.array([0, 5, 40, 50, 90, 100], float)
DOWNTAB = np.array([[0, 5, 20, 35], [0, 5, 20, 35], [0, 5, 25, 40], [0, 5, 30, 50], [0, 30, 50, 80], [0, 30, 50, 80]],
                   float)


def assert_b_spec(spec: str) -> None:
    if spec in FORBIDDEN or spec not in B_SPECS:
        raise SystemExit(f"refusing spec {spec}: v15 part B simulates only {B_SPECS}")


def grid(t, y, U):
    """Same resampling as arch.robustness_from_trace (AT) + throttle on the grid."""
    T = arch.MODELS_I1["AT"]["T"]
    tg = np.round(np.arange(0.0, T + S.DT / 2, S.DT), 6)
    t = np.asarray(t, float).ravel()
    y = np.asarray(y, float)
    _, keep = np.unique(t[::-1], return_index=True)
    keep = len(t) - 1 - keep
    t, y = t[keep], y[keep]
    speed = np.interp(tg, t, y[:, 0])
    gear = y[np.clip(np.searchsorted(t, tg, side="right") - 1, 0, len(t) - 1), 2]
    U = np.asarray(U, float)
    thr = U[np.clip(np.searchsorted(U[:, 0], tg + 1e-9, side="right") - 1, 0, len(U) - 1), 1]
    return tg, speed, gear, thr


def gear_features(t, y, U, i: int) -> dict:
    tg, v, g, th = grid(t, y, U)
    n = len(tg)
    ins = (g >= i - 0.5) & (g <= i + 0.5)
    k = np.flatnonzero(ins[1:] & ~ins[:-1]) + 1
    kq = k[k <= N_GRID_WIN]
    stays = []
    for kk in kq:
        out = np.flatnonzero(~ins[kk:])
        if len(out):
            stays.append((int(kk), int(out[0]), False))
        else:
            stays.append((int(kk), int(n - kk), True))
    w = slice(0, N_GRID_WIN + 1)
    gw, vw, tw = np.rint(g[w]).astype(int), v[w], th[w]
    upm, downm = {}, {}
    for gg in (1, 2, 3):
        m = gw == gg
        upm[gg] = float(np.max(vw[m] - np.interp(tw[m], UPTH, UPTAB[:, gg - 1]))) if m.any() else None
    for gg in (2, 3, 4):
        m = gw == gg
        downm[gg] = float(np.max(np.interp(tw[m], DOWNTH, DOWNTAB[:, gg - 1]) - vw[m])) if m.any() else None
    m2 = gw >= 2
    dw = [L * S.DT for _, L, _ in stays]
    j_min = int(np.argmin(dw)) if dw else None
    return dict(
        target_gear=i,
        n_entries=len(stays),
        entries=[[round(kk * S.DT, 2), round(L * S.DT, 2), c] for kk, L, c in stays[:20]],
        d_min=(round(dw[j_min], 2) if dw else None),
        d_min_censored=(bool(stays[j_min][2]) if dw else None),
        d_min_entry_t=(round(stays[j_min][0] * S.DT, 2) if dw else None),
        stl_violation_pred=bool(any(L <= VIOL_SAMPLES for _, L, _ in stays)),
        first_entry_any_t=(round(float(k[0]) * S.DT, 2) if len(k) else None),
        gmax_win=int(gw.max()),
        vmax_win=float(vw.max()),
        vmin_gear2plus_win=(float(vw[m2].min()) if m2.any() else None),
        upm=upm, downm=downm,
        speed_at_entries=[round(float(v[kk]), 3) for kk, _, _ in stays[:20]],
    )


def J(feat: dict, P: dict) -> float:
    """Dwell objective; P = dict(D_CAP, M_SCALE, BRANCH in {'gray','black'}, V_REF)."""
    i = feat["target_gear"]
    if feat["d_min"] is not None:
        return (min(feat["d_min"], P["D_CAP"]) - 2.5) / P["D_CAP"]
    clip = lambda x: float(min(1.0, max(0.0, x)))
    gmax = feat["gmax_win"]
    if P["BRANCH"] == "gray":
        if i == 4:
            gm = min(gmax, 3)
            return 1.0 + ((3 - gm) + clip(-feat["upm"][gm] / P["M_SCALE"])) / 3.0
        if gmax <= 1:
            return 1.0 + (1.0 + clip(-feat["upm"][1] / P["M_SCALE"])) / 2.0
        dm2 = feat["downm"][2]
        return 1.0 + (clip(-dm2 / P["M_SCALE"]) if dm2 is not None else 1.0) / 2.0   # None: never in gear 2 (synthetic)
    if i == 4:
        gm = min(gmax, 3)
        return 1.0 + ((3 - gm) + clip(1.0 - feat["vmax_win"] / P["V_REF"])) / 3.0
    if gmax <= 1:
        return 1.0 + (1.0 + clip(1.0 - feat["vmax_win"] / P["V_REF"])) / 2.0
    return 1.0 + clip(feat["vmin_gear2plus_win"] / P["V_REF"]) / 2.0


class ArchSUTTraj(arch.ArchSUT):
    """B0: opt-in trajectory return; default path is arch.ArchSUT.simulate unchanged."""

    def __init__(self, spec: str, eng=None):
        assert_b_spec(spec)
        super().__init__(spec, eng=eng)
        self.gear_i = TARGET_GEAR[spec]

    def simulate(self, u, return_traj: bool = False) -> dict:
        if not return_traj:
            return super().simulate(u)
        import matlab
        U = arch.input_table(self.spec, u)
        t0 = time.time()
        try:
            t, y = self.eng.arch_sim_i1(self.m["mdl"], float(self.m["T"]), matlab.double(U.tolist()), nargout=2)
            sim_s = time.time() - t0
            rho = arch.robustness_from_trace(self.spec, t, y)
            if not math.isfinite(rho):
                raise ValueError(f"non-finite robustness {rho}")
            feat = gear_features(t, y, U, self.gear_i)
            if feat["stl_violation_pred"] != bool(rho < 0):
                feat["pred_mismatch"] = True          # logged, never hidden; checked in analysis
            return dict(robustness=rho, violation=bool(rho < 0), status="valid", sim_s=sim_s, error=None,
                        metadata={"n_samples": int(np.asarray(t).size)}, feat=feat,
                        traj=dict(t=np.asarray(t, float).ravel(), y=np.asarray(y, float), U=U))
        except Exception as e:  # noqa: BLE001
            return dict(robustness=None, violation=False, status="invalid", sim_s=time.time() - t0,
                        error=f"{type(e).__name__}: {e}"[:300], metadata={}, feat=None, traj=None)
