import numpy as np
import math

def mean_net_throttle_minus_brake(sig):
    """
    Mean over time of (throttle - brake).
    """
    thr = np.asarray(sig.get("throttle", []), dtype=float)
    brk = np.asarray(sig.get("brake", []), dtype=float)
    if thr.size == 0 or brk.size == 0:
        return 0.0
    val = float(np.mean(thr - brk))
    return val if math.isfinite(val) else 0.0

def max_net_throttle_minus_brake(sig):
    """
    Maximum over time of (throttle - brake) (peak net propulsive input).
    """
    thr = np.asarray(sig.get("throttle", []), dtype=float)
    brk = np.asarray(sig.get("brake", []), dtype=float)
    if thr.size == 0 or brk.size == 0:
        return 0.0
    val = float(np.max(thr - brk))
    return val if math.isfinite(val) else 0.0

def integral_net_input(sig):
    """
    Time integral (trapezoidal) of (throttle - brake) normalized by the horizon:
    measures sustained net propulsion that tends to increase gaps.
    """
    t = np.asarray(sig.get("t", []), dtype=float)
    thr = np.asarray(sig.get("throttle", []), dtype=float)
    brk = np.asarray(sig.get("brake", []), dtype=float)
    if t.size == 0 or thr.size == 0 or brk.size == 0:
        return 0.0
    area = float(np.trapz(thr - brk, t))
    T = float(sig.get("T", t[-1] if t.size else 1.0))
    denom = max(1e-9, T)
    val = area / denom
    return val if math.isfinite(val) else 0.0

def late_minus_early_net(sig):
    """
    Mean(net input) in second half minus first half of the horizon; late positive surges
    are more likely to produce large end-of-horizon separations.
    """
    t = np.asarray(sig.get("t", []), dtype=float)
    thr = np.asarray(sig.get("throttle", []), dtype=float)
    brk = np.asarray(sig.get("brake", []), dtype=float)
    if t.size == 0 or thr.size == 0 or brk.size == 0:
        return 0.0
    T = float(sig.get("T", t[-1]))
    mid = 0.5 * T
    net = thr - brk
    early_mask = t <= mid
    late_mask = t > mid
    early_mean = float(np.mean(net[early_mask])) if np.any(early_mask) else 0.0
    late_mean = float(np.mean(net[late_mask])) if np.any(late_mask) else 0.0
    val = late_mean - early_mean
    return val if math.isfinite(val) else 0.0

def longest_high_throttle_span(sig):
    """
    Longest continuous fraction of the horizon where throttle>0.6 and brake<0.2,
    normalized to [0,1]; long continuous high-throttle windows let a car pull away.
    """
    t = np.asarray(sig.get("t", []), dtype=float)
    thr = np.asarray(sig.get("throttle", []), dtype=float)
    brk = np.asarray(sig.get("brake", []), dtype=float)
    if t.size == 0 or thr.size == 0 or brk.size == 0:
        return 0.0
    T = float(sig.get("T", t[-1]))
    dt = float(t[1] - t[0]) if t.size > 1 else max(1e-9, T)
    mask = (thr > 0.6) & (brk < 0.2)
    if not np.any(mask):
        return 0.0
    mask_int = mask.astype(np.int8)
    padded = np.concatenate(([0], mask_int, [0]))
    dif = np.diff(padded)
    starts = np.where(dif == 1)[0]
    ends = np.where(dif == -1)[0]
    if starts.size == 0 or ends.size == 0:
        return 0.0
    lengths = (ends - starts).astype(float) * dt
    max_len = float(np.max(lengths))
    frac = max_len / max(1e-9, T)
    return frac if math.isfinite(frac) else 0.0

def control_derivative_std(sig):
    """
    Standard deviation of the time-derivative (absolute) of throttle and brake;
    measures abruptness/chatter which can affect transient gaps.
    """
    t = np.asarray(sig.get("t", []), dtype=float)
    thr = np.asarray(sig.get("throttle", []), dtype=float)
    brk = np.asarray(sig.get("brake", []), dtype=float)
    if t.size == 0 or thr.size == 0 or brk.size == 0:
        return 0.0
    # Use np.gradient with respect to time for a robust derivative estimate
    try:
        dthr = np.gradient(thr, t)
        dbrk = np.gradient(brk, t)
    except Exception:
        # fallback if gradient fails
        dt = float(t[1] - t[0]) if t.size > 1 else 1.0
        dthr = np.concatenate(([0.0], np.diff(thr) / max(1e-9, dt)))
        dbrk = np.concatenate(([0.0], np.diff(brk) / max(1e-9, dt)))
    combined = np.abs(np.concatenate((dthr, dbrk)))
    val = float(np.std(combined))
    return val if math.isfinite(val) else 0.0

def cp_max_slope(sig):
    """
    Maximum absolute slope between consecutive control points (throttle or brake);
    captures abrupt CP changes which often lead to large transient responses.
    """
    cp = sig.get("cp", {}) or {}
    def _max_slope_for(entry):
        if not entry or "times" not in entry or "values" not in entry:
            return 0.0
        times = np.asarray(entry.get("times", []), dtype=float)
        vals = np.asarray(entry.get("values", []), dtype=float)
        if times.size < 2 or vals.size < 2:
            return 0.0
        dt = np.diff(times)
        # avoid divide by zero
        dt[dt == 0] = 1e-9
        slopes = np.diff(vals) / dt
        if slopes.size == 0:
            return 0.0
        return float(np.max(np.abs(slopes)))
    thr_slope = _max_slope_for(cp.get("throttle"))
    brk_slope = _max_slope_for(cp.get("brake"))
    val = max(thr_slope, brk_slope)
    return val if math.isfinite(val) else 0.0

def est_final_gap_kine(sig):
    """
    Crude kinematic estimate of final y5 - y4 assuming car4 is static and car5
    accelerates with a = k_t*throttle - k_b*brake; returns estimated final gap (m).
    Larger values indicate potential violation of (y5 - y4 <= 40).
    """
    t = np.asarray(sig.get("t", []), dtype=float)
    thr = np.asarray(sig.get("throttle", []), dtype=float)
    brk = np.asarray(sig.get("brake", []), dtype=float)
    # If inputs missing, return a conservative default (initial spacing)
    if t.size == 0 or thr.size == 0 or brk.size == 0:
        return 10.0
    # model constants (crude)
    k_t = 3.0   # m/s^2 per throttle unit
    k_b = 6.0   # m/s^2 per brake unit
    v0 = 15.0   # initial speed of car5 (m/s)
    pos4_0 = 0.0
    pos5_0 = 10.0  # assume initial gap of 10 m
    N = t.size
    dt = float(t[1] - t[0]) if N > 1 else float(sig.get("T", 1.0))
    a = k_t * thr - k_b * brk
    # forward-Euler style vectorized integration (cheap and fast)
    v = np.empty(N, dtype=float)
    v[0] = v0
    if N > 1:
        # v[i] = v0 + sum_{j=0..i-1} a[j]*dt
        v[1:] = v0 + np.cumsum(a[:-1]) * dt
    pos = np.empty(N, dtype=float)
    pos[0] = pos5_0
    if N > 1:
        # pos[i] = pos5_0 + sum_{j=0..i-1} v[j]*dt
        pos[1:] = pos5_0 + np.cumsum(v[:-1]) * dt
    final_gap = float(pos[-1] - pos4_0)
    if not math.isfinite(final_gap):
        return float(pos5_0)
    return final_gap

FEATURES = [
    {"name": "mean_net_throttle_minus_brake", "fn": mean_net_throttle_minus_brake,
     "description": "Mean of throttle minus brake over the horizon; measures net propulsive effort that tends to increase car separation."},
    {"name": "max_net_throttle_minus_brake", "fn": max_net_throttle_minus_brake,
     "description": "Peak value of throttle minus brake; captures strong short bursts of propulsion likely to increase gaps."},
    {"name": "integral_net_input", "fn": integral_net_input,
     "description": "Time-integral of (throttle - brake) normalized by horizon; measures sustained net propulsion."},
    {"name": "late_minus_early_net", "fn": late_minus_early_net,
     "description": "Difference between mean net input in the second half and first half of the horizon; late surges tend to produce large end gaps."},
    {"name": "longest_high_throttle_span", "fn": longest_high_throttle_span,
     "description": "Longest continuous fraction of the horizon with high throttle and low brake; long spans let a vehicle pull away."},
    {"name": "control_derivative_std", "fn": control_derivative_std,
     "description": "Standard deviation of absolute time-derivatives of throttle and brake; measures abruptness/chatter in controls."},
    {"name": "cp_max_slope", "fn": cp_max_slope,
     "description": "Maximum absolute slope between consecutive control points (throttle or brake); captures abrupt CP changes."},
    {"name": "est_final_gap_kine", "fn": est_final_gap_kine,
     "description": "Crude kinematic estimate of final (y5 - y4) assuming car5 accelerates with a = k_t*throttle - k_b*brake and car4 is static."},
]
