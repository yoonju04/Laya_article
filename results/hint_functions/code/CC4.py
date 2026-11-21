import numpy as np
import math

def mean_throttle_first_30s(sig):
    """Average throttle over the first 30 seconds (or up to sig['T'] if smaller)."""
    t = np.asarray(sig.get("t", np.array([])))
    thr = np.asarray(sig.get("throttle", np.array([])))
    if t.size == 0 or thr.size == 0:
        return 0.0
    cutoff = min(30.0, float(sig.get("T", t[-1])))
    mask = t <= cutoff
    if np.any(mask):
        return float(np.mean(thr[mask]))
    return float(np.mean(thr))

def mean_brake_first_30s(sig):
    """Average brake over the first 30 seconds (or up to sig['T'] if smaller)."""
    t = np.asarray(sig.get("t", np.array([])))
    brk = np.asarray(sig.get("brake", np.array([])))
    if t.size == 0 or brk.size == 0:
        return 0.0
    cutoff = min(30.0, float(sig.get("T", t[-1])))
    mask = t <= cutoff
    if np.any(mask):
        return float(np.mean(brk[mask]))
    return float(np.mean(brk))

def max_brake(sig):
    """Maximum brake value over the entire horizon; large peaks can cause followers to close gaps."""
    brk = np.asarray(sig.get("brake", np.array([0.0])))
    if brk.size == 0:
        return 0.0
    return float(np.max(brk))

def max_throttle_slope(sig):
    """Maximum absolute slope (time-derivative) of throttle; large slopes cause abrupt leader motion that can shrink gaps."""
    t = np.asarray(sig.get("t", np.array([])))
    thr = np.asarray(sig.get("throttle", np.array([])))
    if t.size < 2 or thr.size < 2:
        return 0.0
    dt = np.diff(t)
    # protect against zero dt values
    dt_safe = np.where(dt == 0, 1e-8, dt)
    slopes = np.abs(np.diff(thr) / dt_safe)
    return float(np.max(slopes)) if slopes.size > 0 else 0.0

def throttle_second_diff_energy(sig):
    """Energy of second differences of throttle (mean squared second-difference) as a cheap proxy for high-frequency oscillations."""
    thr = np.asarray(sig.get("throttle", np.array([])))
    if thr.size < 3:
        return 0.0
    d2 = np.diff(thr, n=2)
    return float(np.mean(d2 * d2))

def brake_pulse_count(sig):
    """Number of rising-edge braking pulses above 0.5 (counts times brake goes from <=0.5 to >0.5); repeated braking events tend to compress platoon spacing."""
    brk = np.asarray(sig.get("brake", np.array([])))
    if brk.size < 2:
        return 0.0
    thr = 0.5
    rising = (brk[:-1] <= thr) & (brk[1:] > thr)
    return float(np.sum(rising))

def throttle_cp_range(sig):
    """Range (max-min) of the throttle control-point values (coarse measure of commanded amplitude changes)."""
    cp = sig.get("cp", {})
    th_cp = None
    if isinstance(cp, dict):
        tc = cp.get("throttle")
        if isinstance(tc, dict):
            th_cp = np.asarray(tc.get("values", np.array([])))
    if th_cp is None or th_cp.size == 0:
        th = np.asarray(sig.get("throttle", np.array([])))
        if th.size == 0:
            return 0.0
        return float(np.max(th) - np.min(th))
    return float(np.max(th_cp) - np.min(th_cp))

def approx_min_gap_45(sig):
    """Cheap, coarse forward simulation of a simple follower chain to estimate the minimum (y5 - y4) over the horizon; a low/min gap indicates likely violation."""
    # Read signals
    t = np.asarray(sig.get("t", np.array([])))
    thr = np.asarray(sig.get("throttle", np.array([])))
    brk = np.asarray(sig.get("brake", np.array([])))
    if t.size == 0 or thr.size == 0 or brk.size == 0:
        # fallback to initial gap (given by model init): y5 - y4 = 40 - 30 = 10
        return 10.0

    # Base dt and coarse downsampling to keep this cheap
    if t.size >= 2:
        dt0 = float(t[1] - t[0]) if (t[1] - t[0]) != 0 else 0.05
    else:
        dt0 = float(sig.get("T", 1.0)) / max(1, t.size)
    target_dt = 0.1  # coarse timestep for the cheap simulator
    step = max(1, int(max(1, round(target_dt / dt0))))
    thr_s = thr[::step]
    brk_s = brk[::step]
    n = min(thr_s.size, brk_s.size)
    if n == 0:
        return 10.0
    dt = dt0 * step

    # initial conditions from model description
    y = np.array([0.0, 10.0, 20.0, 30.0, 40.0], dtype=float)
    v = np.zeros(5, dtype=float)

    # simple follower-controller gains (heuristic)
    k_pos = 0.3   # reaction to spacing error
    k_vel = 0.6   # reaction to leader velocity difference
    desired_gap = 10.0  # nominal gaps between successive cars (from initial conditions)

    min_gap = float(y[4] - y[3])
    # simulate forward with simple Euler updates
    for k in range(n):
        a1 = -float(thr_s[k]) - float(brk_s[k]) * float(v[0])   # car 1 v_dot = -Throttle - Brake * v
        v[0] += a1 * dt
        y[0] += v[0] * dt
        # followers
        for i in range(1, 5):
            spacing_error = (y[i-1] - y[i]) - desired_gap
            a_i = k_pos * spacing_error + k_vel * (v[i-1] - v[i])
            v[i] += a_i * dt
            y[i] += v[i] * dt
        gap45 = float(y[4] - y[3])
        if gap45 < min_gap:
            min_gap = gap45

    # return the minimal estimated gap (could be negative if followers overlap in the crude sim)
    return float(min_gap)

FEATURES = [
    {"name": "mean_throttle_first_30s", "fn": mean_throttle_first_30s,
     "description": "Average throttle over the first 30s; influences leader motion which propagates to followers and affects y5-y4 spacing."},
    {"name": "mean_brake_first_30s", "fn": mean_brake_first_30s,
     "description": "Average brake over the first 30s; sustained braking tends to shrink inter-vehicle gaps and can lead to y5-y4 < 8."},
    {"name": "max_brake", "fn": max_brake,
     "description": "Peak brake command; sharp/brutal braking events are likely to make followers close gaps quickly."},
    {"name": "max_throttle_slope", "fn": max_throttle_slope,
     "description": "Maximum absolute throttle slope; abrupt leader changes (high slope) can induce follower reactions that reduce y5-y4 stability."},
    {"name": "throttle_second_diff_energy", "fn": throttle_second_diff_energy,
     "description": "Energy of second differences of throttle as a proxy for high-frequency command oscillations that can destabilize spacing."},
    {"name": "brake_pulse_count", "fn": brake_pulse_count,
     "description": "Count of rising brake pulses above 0.5; multiple braking events increase the chance that inter-car gaps temporarily shrink below the threshold."},
    {"name": "throttle_cp_range", "fn": throttle_cp_range,
     "description": "Range of throttle control-point values; large commanded amplitude changes imply stronger long-term leader speed shifts that affect follower gaps."},
    {"name": "approx_min_gap_45", "fn": approx_min_gap_45,
     "description": "Crude fast forward simulation estimating the minimum (y5 - y4) seen; directly predictive of potential violation when it falls below 8."}
]
