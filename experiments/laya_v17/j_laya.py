"""Assemble the v17 B0.3 J from a (Q1, Q2) choice and an AT51/AT54 trajectory.

Human GP-J uses experiments.laya_v15b.b_sut.J with the frozen params, not this module.
"""
from __future__ import annotations

import numpy as np

from experiments.laya_v15b import b_sut as B
from experiments.laya_v17.j_assembly import D_CAP, assemble_j, resolve_range
from experiments.sf import arch
from experiments.sf import stl_arch as S

TARGET = {"AT51": 1, "AT54": 4}
T_REQ = {"AT51": 2.5, "AT54": 2.5}
HORIZON = 50.0


def _atom_margin_gear(gear: np.ndarray, s: int) -> float:
    # Atomic predicate g_s := (s-0.5 <= gear <= s+0.5); robustness 0.5 - |gear-s|.
    return float(np.min(0.5 - np.abs(gear - s)))


def _change_gaps(tg: np.ndarray, gear: np.ndarray) -> list[float]:
    g = np.rint(gear).astype(int)
    ch = np.flatnonzero(g[1:] != g[:-1]) + 1
    if len(ch) < 2:
        return []
    return [float(tg[ch[i]] - tg[ch[i - 1]]) for i in range(1, len(ch))]


def _entry_delta_q2(q2: str | None, feat: dict, speed: np.ndarray, gear: np.ndarray, s: int) -> float:
    """No-entry delta in [0, 1] from the Q2 signal (protocol §B0.3)."""
    if q2 in {"speed", "sig03"} and feat is not None:
        # shift table exists for speed -> gray-box v15 entry branch, minus the leading 1+
        P = dict(D_CAP=D_CAP, M_SCALE=18.0, BRANCH="gray", V_REF=51.0)
        j = B.J(feat, P)
        if feat.get("d_min") is None:
            return float(min(1.0, max(0.0, j - 1.0)))
        return 0.0
    # range-based shortfall of Q2=gear (or other signals without a shift table)
    if q2 in {"gear", "sig05", None}:
        lo, hi = resolve_range("gear", "AT")
        band_lo, band_hi = s - 0.5, s + 0.5
        n = min(len(gear), B.N_GRID_WIN + 1)
        g = np.asarray(gear[:n], float)
        dist = np.where(g < band_lo, band_lo - g, np.where(g > band_hi, g - band_hi, 0.0))
        closest = float(np.min(dist))
        return float(min(1.0, max(0.0, closest / (hi - lo))))
    if q2 in {"throttle", "sig01", "brake", "sig02", "RPM", "rpm", "sig04"}:
        return 1.0  # no entry-threshold for this Q2 signal
    return 1.0


def laya_j(spec: str, q1: str, q2: str | None, rho: float | None, feat: dict | None,
           t, y, U) -> dict:
    """Return dict(J, d_min, entered, t_first, g_min, n_changes)."""
    s = TARGET[spec]
    t_req = T_REQ[spec]
    if feat is None or y is None:
        return dict(J=None, d_min=None, entered=False, t_first=None, g_min=None, n_changes=0)
    tg, speed, gear, _ = B.grid(t, y, U)
    d_min = feat.get("d_min")
    entered = d_min is not None
    t_first = feat.get("first_entry_any_t")
    gaps = _change_gaps(tg, gear)
    n_changes = int(np.sum(np.rint(gear[1:]) != np.rint(gear[:-1])))
    g_min = min(gaps) if gaps else None
    delta = _entry_delta_q2(q2, feat, speed, gear, s)
    min_atom = _atom_margin_gear(gear[: B.N_GRID_WIN + 1], s)
    # o5 not used on AT51/AT54 (no continuous atom)
    o5_slack = o5_range = None
    J = assemble_j(
        q1=q1, q2=q2, rho=rho, min_atom_margin=min_atom,
        d_min=d_min, entered=entered, g_min=g_min, n_changes=n_changes,
        t_first=t_first, t_req=t_req, horizon=HORIZON,
        entry_delta=delta, o5_slack=o5_slack, o5_range=o5_range,
    )
    return dict(J=float(J), d_min=d_min, entered=entered, t_first=t_first, g_min=g_min, n_changes=n_changes,
                min_atom=min_atom, entry_delta=delta)
