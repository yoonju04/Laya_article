"""v17 B0.3: one spec-independent rule that assembles J from a (Q1, Q2) menu choice.

Used by GP-LJ / GP-RJ in part B2. Constants default to the v15 freeze (D_CAP=20 s,
M_SCALE=18 mph, BRANCH=gray, V_REF=51 mph, commit 01c80fe51acd). Human arm GP-J uses
the frozen v15 function in experiments.laya_v15b, not a reimplementation here.

Lower J is closer to a counterexample.
"""
from __future__ import annotations

D_CAP = 20.0
M_SCALE = 18.0
BRANCH = "gray"
V_REF = 51.0

# Protocol §B0.3 signal ranges. A tighter bound already recorded in stl_arch / MODELS_I1 wins
# at call time (the runner passes the resolved range).
RANGES = {
    "throttle": (0.0, 100.0),
    "brake": (0.0, 325.0),
    "speed": (0.0, 150.0),
    "RPM": (0.0, 5000.0),
    "rpm": (0.0, 5000.0),
    "gear": (1.0, 4.0),
    "In1": (0.0, 1.0),
    "In2": (0.0, 1.0),
    **{f"Out{i}": (0.0, 50.0) for i in range(1, 6)},
    **{f"y{i}": (0.0, 50.0) for i in range(1, 6)},
    "sig01": (0.0, 100.0),  # filled properly per model by resolve_range()
}


def resolve_range(name: str, model: str) -> tuple[float, float]:
    if model == "CC" and name in {"sig01", "sig02", "In1", "In2", "throttle", "brake"}:
        return (0.0, 1.0)
    if model == "CC" and (name.startswith("sig") or name.startswith("Out") or name.startswith("y")):
        return (0.0, 50.0)
    if model == "AT" and name == "sig01":
        return (0.0, 100.0)
    if model == "AT" and name == "sig02":
        return (0.0, 325.0)
    if model == "AT" and name == "sig03":
        return (0.0, 150.0)
    if model == "AT" and name == "sig04":
        return (0.0, 5000.0)
    if model == "AT" and name == "sig05":
        return (1.0, 4.0)
    if name in RANGES:
        return RANGES[name]
    raise KeyError(f"no range for signal {name} on model {model}")


def assemble_j(*, q1: str, q2: str | None, rho: float | None, min_atom_margin: float | None,
               d_min: float | None, entered: bool, g_min: float | None, n_changes: int,
               t_first: float | None, t_req: float, horizon: float,
               entry_delta: float, o5_slack: float | None, o5_range: float | None) -> float:
    """Pure assembly from already-computed measurements. entry_delta is in [0, 1] (1 = farthest)."""
    if q1 in ("o3", "o4"):
        has_entry = bool(entered) if q1 == "o3" else (n_changes >= 2)
        if not has_entry:
            return 1.0 + float(max(0.0, min(1.0, entry_delta)))
        if q1 == "o3":
            d = float("inf") if d_min is None else float(d_min)
            return (min(d, D_CAP) - float(t_req)) / D_CAP
        g = float("inf") if g_min is None else float(g_min)
        return min(g, D_CAP) / D_CAP
    if q1 == "o1":
        if rho is None:
            raise ValueError("o1 requires official rho")
        return float(rho)
    if q1 == "o2":
        if min_atom_margin is None:
            raise ValueError("o2 requires min atom margin")
        return float(min_atom_margin)
    if q1 == "o5":
        if o5_slack is None or o5_range is None or o5_range <= 0:
            raise ValueError("o5 requires slack and range")
        return float(o5_slack) / float(o5_range)
    if q1 == "o6":
        if t_first is None:
            return 1.0
        return float(t_first) / float(horizon)
    raise ValueError(q1)
