import numpy as np
import math

# Helper: extract samples up to 20s (or up to sig["T"] if smaller)
def _subset_0_20(sig):
    t = np.asarray(sig.get("t", np.array([])))
    if t.size == 0:
        return np.array([0.0]), np.array([0.0]), np.array([0.0])
    T = float(sig.get("T", float(t[-1]) if t.size else 0.0))
    tmax = min(20.0, T)
    mask = t <= (tmax + 1e-12)
    if not np.any(mask):  # defensive: ensure at least one point
        mask = np.array([True] + [False] * (t.size - 1))
    t_sub = t[mask]
    thr = np.asarray(sig.get("throttle", np.zeros_like(t)))[mask]
    brk = np.asarray(sig.get("brake", np.zeros_like(t)))[mask]
    return t_sub, thr, brk

def max_throttle_0_20(sig):
    """Maximum throttle in [0,20] s."""
    _, thr, _ = _subset_0_20(sig)
    if thr.size == 0:
        return 0.0
    return float(np.nan_to_num(np.max(thr), nan=0.0, posinf=1e6, neginf=0.0))

def mean_throttle_0_20(sig):
    """Mean throttle over [0,20] s (sustained high throttle increases overspeed risk)."""
    _, thr, _ = _subset_0_20(sig)
    if thr.size == 0:
        return 0.0
    return float(np.nan_to_num(np.mean(thr), nan=0.0, posinf=1e6, neginf=0.0))

def throttle_area_0_20(sig):
    """Time-integral (area) of throttle over [0,20] s — cumulative 'drive effort' proxy."""
    t_sub, thr, _ = _subset_0_20(sig)
    if t_sub.size < 2:
        # single-sample fallback: treat as value*dt ~ value*0.05
        dt = 0.05
        val = (float(thr[0]) if thr.size else 0.0) * dt
        return float(val)
    area = np.trapz(thr, x=t_sub)
    return float(np.nan_to_num(area, nan=0.0, posinf=1e12, neginf=-1e12))

def frac_time_throttle_above_80(sig):
    """Fraction of time in [0,20] with throttle >= 80% (sustained high throttle often drives speed up)."""
    _, thr, _ = _subset_0_20(sig)
    if thr.size == 0:
        return 0.0
    frac = float(np.mean(thr >= 80.0))
    return float(np.nan_to_num(frac, nan=0.0, posinf=1.0, neginf=0.0))

def mean_brake_0_20(sig):
    """Mean brake over [0,20] s (low braking makes overspeed more likely)."""
    _, _, brk = _subset_0_20(sig)
    if brk.size == 0:
        return 0.0
    return float(np.nan_to_num(np.mean(brk), nan=0.0, posinf=1e6, neginf=0.0))

def predicted_peak_speed_0_20(sig):
    """Crude physics-based prediction: integrate dv/dt = A*(throttle/100) - B*(brake/325) - C*v and return peak v (mph) in [0,20]."""
    t_sub, thr, brk = _subset_0_20(sig)
    n = t_sub.size
    if n == 0:
        return 0.0
    if n == 1:
        dt = 0.05
    else:
        diffs = np.diff(t_sub)
        dt = float(np.median(diffs)) if np.all(diffs > 0) else 0.05
    # Tuned constants to produce a monotonic proxy: A gives throttle-driven accel, B gives brake decel, C models aerodynamic drag.
    A = 12.0   # mph/s for 100% throttle
    B = 25.0   # mph/s for full brake (325)
    C = 0.07   # 1/s drag coefficient
    v = 0.0
    max_v = 0.0
    # simple forward Euler integration, clamp v >= 0
    for i in range(n):
        a = A * (float(thr[i]) / 100.0) - B * (float(brk[i]) / 325.0) - C * v
        v = v + a * dt
        if v < 0.0:
            v = 0.0
        # safety clamps
        if not math.isfinite(v):
            v = 0.0
        if v > max_v:
            max_v = v
    return float(np.nan_to_num(max_v, nan=0.0, posinf=1e9, neginf=0.0))

def max_throttle_rise_0_20(sig):
    """Maximum positive throttle slope (derivative) in [0,20] s — aggressive ramps can cause spikes in speed."""
    t_sub, thr, _ = _subset_0_20(sig)
    if t_sub.size < 2:
        return 0.0
    dt = np.diff(t_sub)
    # avoid division by zero
    dt_safe = np.where(dt <= 0, 1e-6, dt)
    slopes = np.diff(thr) / dt_safe
    pos_max = float(np.max(np.maximum(slopes, 0.0))) if slopes.size > 0 else 0.0
    return float(np.nan_to_num(pos_max, nan=0.0, posinf=1e6, neginf=0.0))

def longest_high_throttle_duration_0_20(sig):
    """Longest continuous duration (s) in [0,20] with throttle >= 80% (sustained high throttle increases chance of overspeed)."""
    t_sub, thr, _ = _subset_0_20(sig)
    n = t_sub.size
    if n == 0:
        return 0.0
    mask = thr >= 80.0
    if not np.any(mask):
        return 0.0
    # nominal dt
    if n == 1:
        dt = 0.05
    else:
        diffs = np.diff(t_sub)
        dt = float(np.median(diffs)) if np.all(diffs > 0) else 0.05
    max_dur = 0.0
    i = 0
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            # duration from t_sub[i] to t_sub[j], include last sample as dt
            dur = float(t_sub[j] - t_sub[i] + dt)
            if dur > max_dur:
                max_dur = dur
            i = j + 1
        else:
            i += 1
    return float(np.nan_to_num(max_dur, nan=0.0, posinf=1e6, neginf=0.0))


FEATURES = [
    {"name": "max_throttle_0_20", "fn": max_throttle_0_20, "description": "Maximum throttle in [0,20] s — high peaks indicate strong acceleration effort that may push speed above 120."},
    {"name": "mean_throttle_0_20", "fn": mean_throttle_0_20, "description": "Mean throttle over [0,20] s, representing sustained engine effort that correlates with higher speed."},
    {"name": "throttle_area_0_20", "fn": throttle_area_0_20, "description": "Time-integral of throttle over [0,20] s (cumulative throttle effort), a proxy for total energy input."},
    {"name": "frac_time_throttle_above_80", "fn": frac_time_throttle_above_80, "description": "Fraction of time in [0,20] with throttle >= 80% indicating how long high-power demand is sustained."},
    {"name": "mean_brake_0_20", "fn": mean_brake_0_20, "description": "Mean brake in [0,20] s — higher braking reduces the chance of overspeed."},
    {"name": "predicted_peak_speed_0_20", "fn": predicted_peak_speed_0_20, "description": "A simple dynamic approximation of peak speed in [0,20] obtained by integrating a low-fidelity dv/dt model driven by throttle/brake."},
    {"name": "max_throttle_rise_0_20", "fn": max_throttle_rise_0_20, "description": "Maximum positive throttle slope in [0,20] s; aggressive up-ramps can produce rapid speed increases."},
    {"name": "longest_high_throttle_duration_0_20", "fn": longest_high_throttle_duration_0_20, "description": "Longest continuous duration with throttle >= 80% in [0,20] s, measuring sustained high-power intervals that promote overspeed."},
]
