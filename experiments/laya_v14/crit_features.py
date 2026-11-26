"""Laya v14: parent crisis-time features, actual change intervals, relations, and R6 / R2-short text.

Deterministic. Uses parent trajectories (re-simulated, 0.01 s grid) and parent/candidate INPUTS only; candidate
outcomes (rho, p0, p1) are never read here except by the caller for labels/metrics.
"""
from __future__ import annotations

import numpy as np

from experiments.laya_v5.router_arch import apply_edit
from experiments.laya_v7 import exp2_candidates as E2
from experiments.sf import arch

COND = {  # condition -> (window end, threshold); margin m(t) = thr - signal(t)
    "AT6b": {"p0": (30.0, 3000.0), "p1": (8.0, 50.0)},
    "AT6c": {"p0": (30.0, 3000.0), "p1": (20.0, 65.0)},
}
SIG_RANGE = {"throttle": 100.0, "brake": 325.0}
CHANGE_FRAC = 0.01
TABLE_DT = arch.SAMPLING_STEP  # 0.05 s
RELS = ("before", "spans", "after", "outside")


def margin_signal(spec: str, cond: str, tg: np.ndarray, speed: np.ndarray, rpm: np.ndarray):
    tend, thr = COND[spec][cond]
    x = rpm if cond == "p0" else speed
    sel = tg <= tend + 1e-9
    return tg[sel], thr - np.asarray(x, float)[sel]


def parent_crisis(spec: str, tg, speed, rpm, gear) -> dict:
    """Per condition: min margin, t* (first argmin), gear at t*, slope over t*±0.5 s (clipped to window)."""
    out = {}
    tg = np.asarray(tg, float)
    gear = np.asarray(gear, float)
    for cond in ("p0", "p1"):
        tw, m = margin_signal(spec, cond, tg, speed, rpm)
        i = int(np.argmin(m))
        ts = float(tw[i])
        lo, hi = max(0.0, ts - 0.5), min(float(tw[-1]), ts + 0.5)
        slope = float((np.interp(hi, tw, m) - np.interp(lo, tw, m)) / (hi - lo)) if hi > lo else 0.0
        out[cond] = dict(min_margin=float(m[i]), t_star=round(ts, 6), gear=int(round(float(gear[i]))),
                         slope=slope, window_end=COND[spec][cond][0])
    out["deciding"] = "p0" if out["p0"]["min_margin"] < 0 else "p1"
    return out


def candidate_input(spec: str, parent_u, cand_idx: int, delta: float) -> np.ndarray:
    tpl = E2.candidates(spec)[int(cand_idx)]
    return np.clip(apply_edit(spec, np.asarray(parent_u, float), tpl, float(delta)), 0.0, 1.0)


def change_interval(spec: str, parent_u, cand_u, signal: str):
    """[first, last] grid time where |Δ input| > 1% of the signal's range (PCHIP table, 0.05 s); None if none."""
    T0 = arch.input_table(spec, parent_u)
    T1 = arch.input_table(spec, cand_u)
    col = 1 if signal == "throttle" else 2
    d = T1[:, col] - T0[:, col]
    idx = np.nonzero(np.abs(d) > CHANGE_FRAC * SIG_RANGE[signal])[0]
    ts = T0[:, 0]
    iv = None if len(idx) == 0 else (round(float(ts[idx[0]]), 6), round(float(ts[idx[-1]]), 6))
    return iv, ts, T1[:, 1] - T0[:, 1], T1[:, 2] - T0[:, 2]


def relation(interval, t_star: float, window_end: float) -> str:
    if interval is None:
        return "none"
    s, e = interval
    if s > window_end + 1e-9:
        return "outside"
    if e < t_star - 1e-9:
        return "before"
    if s <= t_star + 1e-9 and t_star <= e + 1e-9:
        return "spans"
    return "after"


def candidate_crisis(spec: str, parent_u, delta: float, cand: dict, crisis: dict) -> dict:
    cu = candidate_input(spec, parent_u, cand["cand"], delta)
    iv, ts, d_thr, d_brk = change_interval(spec, parent_u, cu, cand["signal"])
    out = dict(interval=list(iv) if iv else None)
    for cond in ("p0", "p1"):
        c = crisis[cond]
        pre = ts <= c["t_star"] + 1e-9
        out[cond] = dict(
            relation=relation(iv, c["t_star"], c["window_end"]),
            pre_thr=float(np.sum(d_thr[pre]) * TABLE_DT),
            pre_brk=float(np.sum(d_brk[pre]) * TABLE_DT),
        )
    return out


def fmt_t(x: float) -> str:
    s = f"{float(x):.1f}"
    return s[:-2] if s.endswith(".0") else s


def crisis_sentence(crisis: dict) -> str:
    a, b = crisis["p1"], crisis["p0"]
    dec = "RPM" if crisis["deciding"] == "p0" else "speed"
    return (
        f"\nThe speed check is closest to failing at {a['t_star']:.1f} s (margin {a['min_margin']:+.0f}, gear {a['gear']}). "
        f"The RPM check is closest at {b['t_star']:.1f} s (margin {b['min_margin']:+.0f}, gear {b['gear']}). "
        f"The {dec} check currently decides rho."
    )


def _rel_phrase(rel: str, name: str) -> str:
    return f"outside {name} window" if rel == "outside" else f"{rel} {name} crisis"


def relation_sentence(cc: dict) -> str:
    if cc["interval"] is None:
        return "Change under 1% of range."
    s, e = cc["interval"]
    return f"Change {fmt_t(s)}-{fmt_t(e)} s: {_rel_phrase(cc['p1']['relation'], 'speed')}, {_rel_phrase(cc['p0']['relation'], 'RPM')}."
