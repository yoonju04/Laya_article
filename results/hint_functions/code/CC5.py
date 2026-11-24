import numpy as np
import math

def _time_window_mask(sig, start, end):
    t = sig["t"]
    T = float(sig.get("T", t[-1] if len(t) else 0.0))
    end = min(end, T)
    if end <= start or len(t) == 0:
        return np.zeros_like(t, dtype=bool)
    return (t >= start - 1e-12) & (t <= end + 1e-12)

def mean_throttle_0_5(sig):
    """Mean throttle on [0,5] s."""
    t = sig["t"]
    mask = _time_window_mask(sig, 0.0, 5.0)
    if not np.any(mask):
        return float(np.mean(sig["throttle"])) if len(sig["throttle"]) else 0.0
    th = sig["throttle"][mask]
    tt = t[mask]
    # use trapz to respect non-uniform grids
    area = np.trapz(th, tt)
    dur = tt[-1] - tt[0] if tt[-1] > tt[0] else 1.0
    return float(area / dur)

def mean_throttle_5_25(sig):
    """Mean throttle on [5,25] s."""
    t = sig["t"]
    mask = _time_window_mask(sig, 5.0, 25.0)
    if not np.any(mask):
        return float(0.0)
    th = sig["throttle"][mask]
    tt = t[mask]
    area = np.trapz(th, tt)
    dur = tt[-1] - tt[0] if tt[-1] > tt[0] else 1.0
    return float(area / dur)

def delta_mean_throttle_5_25_minus_0_5(sig):
    """Mean(throttle on [5,25]) minus Mean(throttle on [0,5]) (captures increase after antecedent window)."""
    m0 = mean_throttle_0_5(sig)
    m1 = mean_throttle_5_25(sig)
    # normalize by (1 + early mean) to keep magnitude bounded and informative
    return float((m1 - m0) / (1.0 + abs(m0)))

def max_abs_throttle_slope(sig):
    """Maximum absolute time-derivative of throttle (jerkiness); sudden changes can trigger mode switches)."""
    t = sig["t"]
    th = sig["throttle"]
    if len(t) < 2:
        return 0.0
    # gradient handles non-uniform spacing
    dth = np.gradient(th, t)
    return float(np.max(np.abs(dth)))

def early_brake_energy_0_5(sig):
    """L2 energy (integral of brake^2) on [0,5], strong early braking can change antecedent dynamics."""
    t = sig["t"]
    mask = _time_window_mask(sig, 0.0, 5.0)
    if not np.any(mask):
        return 0.0
    br = sig["brake"][mask]
    tt = t[mask]
    energy = np.trapz(br * br, tt)
    dur = tt[-1] - tt[0] if tt[-1] > tt[0] else 1.0
    return float(energy / dur)

def late_brake_energy_5_25(sig):
    """L2 energy (integral of brake^2) on [5,25], late braking can collapse downstream gaps and break the consequent."""
    t = sig["t"]
    mask = _time_window_mask(sig, 5.0, 25.0)
    if not np.any(mask):
        return 0.0
    br = sig["brake"][mask]
    tt = t[mask]
    energy = np.trapz(br * br, tt)
    dur = tt[-1] - tt[0] if tt[-1] > tt[0] else 1.0
    return float(energy / dur)

def pred_min_gap_y2_y1_0_5(sig):
    """Crude forward integration of Car1 dynamics (v_dot = -Throttle - Brake * v, y_dot = v, y1(0)=0) to estimate min(y2-y1) on [0,5]; Car2 assumed fixed at 10."""
    t = sig["t"]
    thr = sig["throttle"]
    br = sig["brake"]
    mask = _time_window_mask(sig, 0.0, 5.0)
    if not np.any(mask):
        # no samples in window, return initial gap
        return float(10.0)
    tt = t[mask]
    th = thr[mask]
    brk = br[mask]
    # initial conditions from model description
    y = 0.0
    v = 0.0
    y2 = 10.0  # initial y2 given in STATEFLOW CHART Car 2
    min_gap = float("inf")
    # integrate using midpoint-ish steps for stability (use values at i and i-1)
    # iterate over contiguous samples
    for i in range(1, len(tt)):
        dt = float(tt[i] - tt[i - 1])
        if dt <= 0.0:
            continue
        thr_mid = 0.5 * (float(th[i]) + float(th[i - 1]))
        br_mid = 0.5 * (float(brk[i]) + float(brk[i - 1]))
        # v_dot = -Throttle - Brake * v  (as given in chart)
        v = v + dt * (-thr_mid - br_mid * v)
        y = y + dt * v
        gap = y2 - y
        if gap < min_gap:
            min_gap = gap
    if min_gap == float("inf"):
        return float(10.0)
    return float(min_gap)

def count_brake_onsets_5_25(sig):
    """Number of brake-on events (crossing above 0.6) in [5,25]; sudden braking onsets can cascade and reduce y5-y4."""
    t = sig["t"]
    br = sig["brake"]
    mask = _time_window_mask(sig, 5.0, 25.0)
    if not np.any(mask):
        return 0.0
    tt = t[mask]
    brw = br[mask]
    if len(brw) < 2:
        return 0.0
    above = brw > 0.6
    # count rising edges
    onsets = int(np.sum(np.logical_and(above[1:], ~above[:-1])))
    return float(onsets)

FEATURES = [
    {
        "name": "mean_throttle_0_5",
        "fn": mean_throttle_0_5,
        "description": "Mean throttle on [0,5] s; low early throttle keeps Car 1 slow during the antecedent window, making G[0,5](y2-y1>=9) more likely."
    },
    {
        "name": "mean_throttle_5_25",
        "fn": mean_throttle_5_25,
        "description": "Mean throttle on [5,25] s; high throttle later can drive dynamics that propagate through the platoon and potentially close the y5-y4 gap required by the consequent."
    },
    {
        "name": "delta_mean_throttle_5_25_minus_0_5",
        "fn": delta_mean_throttle_5_25_minus_0_5,
        "description": "Difference between mean throttle on [5,25] and [0,5]; a large positive jump after the antecedent window is a risky pattern (antecedent true then consequent may fail)."
    },
    {
        "name": "max_abs_throttle_slope",
        "fn": max_abs_throttle_slope,
        "description": "Maximum absolute time-derivative of throttle; sudden throttle changes can trigger mode switches in follower cars and precipitate gap violations."
    },
    {
        "name": "early_brake_energy_0_5",
        "fn": early_brake_energy_0_5,
        "description": "L2 energy of brake on [0,5] s; strong early braking modifies Car 1 behaviour in the antecedent window and influences downstream reactions."
    },
    {
        "name": "late_brake_energy_5_25",
        "fn": late_brake_energy_5_25,
        "description": "L2 energy of brake on [5,25] s; heavy braking in this period can quickly reduce downstream gaps and cause violation of y5-y4 >= 9."
    },
    {
        "name": "pred_min_gap_y2_y1_0_5",
        "fn": pred_min_gap_y2_y1_0_5,
        "description": "Crude prediction of min(y2-y1) on [0,5] by forward-integrating Car1 dynamics (v_dot = -Throttle - Brake*v); small predicted gap suggests the antecedent might fail, while a large predicted gap indicates antecedent holds and falsification depends on the consequent."
    },
    {
        "name": "count_brake_onsets_5_25",
        "fn": count_brake_onsets_5_25,
        "description": "Number of brake-on events (brake crossing above 0.6) in [5,25]; sudden braking onsets can cascade through the platoon and reduce y5-y4 causing the consequent to fail."
    },
]
