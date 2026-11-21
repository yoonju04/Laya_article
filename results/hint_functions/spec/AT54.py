import numpy as np
import math

def _time_mask(sig, end=30.0):
    """Helper: boolean mask for sig['t'] within [0, min(end, T)]."""
    t = np.asarray(sig.get("t", np.array([])))
    if t.size == 0:
        return t, np.array([], dtype=bool)
    T = float(sig.get("T", t[-1] if t.size else 0.0))
    cutoff = min(float(end), T)
    mask = t <= cutoff
    return t, mask

def mean_throttle_0_30(sig):
    """Average throttle over [0,30] s."""
    t, mask = _time_mask(sig, 30.0)
    thr = np.asarray(sig.get("throttle", np.array([])))
    if thr.size == 0 or not np.any(mask):
        return 0.0
    vals = thr[mask]
    out = float(np.mean(vals)) if vals.size > 0 else 0.0
    return out if math.isfinite(out) else 0.0

def max_throttle_slope_0_30(sig):
    """Maximum absolute throttle slope (deg/sec) over [0,30] s; sudden slopes can induce brief shifts to g4."""
    t, mask = _time_mask(sig, 30.0)
    thr = np.asarray(sig.get("throttle", np.array([])))
    if thr.size == 0 or not np.any(mask):
        return 0.0
    tsub = t[mask]
    x = thr[mask]
    if x.size < 2:
        return 0.0
    # Use numpy gradient for a robust estimate
    slopes = np.abs(np.gradient(x, tsub))
    out = float(np.max(slopes)) if slopes.size > 0 else 0.0
    return out if math.isfinite(out) else 0.0

def short_throttle_pulse_count(sig):
    """Count of throttle pulses above 60 (units) that last less than 2.5 s in [0,30] s; short pulses often create brief g4 excursions (risk)."""
    t, mask = _time_mask(sig, 30.0)
    thr = np.asarray(sig.get("throttle", np.array([])))
    if thr.size == 0 or not np.any(mask):
        return 0.0
    tsub = t[mask]
    x = thr[mask]
    thr_level = 60.0
    b = x > thr_level
    if b.size == 0:
        return 0.0
    diff = np.diff(b.astype(int))
    starts = list(np.where(diff == 1)[0] + 1)
    ends = list(np.where(diff == -1)[0] + 1)
    if b[0]:
        starts = [0] + starts
    if b[-1]:
        ends = ends + [b.size]
    starts = np.array(starts, dtype=int)
    ends = np.array(ends, dtype=int)
    if starts.size == 0:
        return 0.0
    # durations for each pulse
    starts_t = tsub[starts]
    # ends index points to the sample immediately after the pulse; use that time if available, else last sample time
    ends_idx = np.minimum(ends, b.size - 1)
    ends_t = tsub[ends_idx]
    durations = np.maximum(0.0, ends_t - starts_t)
    short_count = int(np.sum(durations < 2.5))
    return float(short_count)

def longest_throttle_high_block(sig):
    """Longest continuous duration (s) with throttle >= 60 in [0,30] s; long blocks make sustained g4 more likely (protective)."""
    t, mask = _time_mask(sig, 30.0)
    thr = np.asarray(sig.get("throttle", np.array([])))
    if thr.size == 0 or not np.any(mask):
        return 0.0
    tsub = t[mask]
    x = thr[mask]
    b = x >= 60.0
    if not np.any(b):
        return 0.0
    diff = np.diff(b.astype(int))
    starts = list(np.where(diff == 1)[0] + 1)
    ends = list(np.where(diff == -1)[0] + 1)
    if b[0]:
        starts = [0] + starts
    if b[-1]:
        ends = ends + [b.size]
    starts = np.array(starts, dtype=int)
    ends = np.array(ends, dtype=int)
    starts_t = tsub[starts]
    ends_idx = np.minimum(ends, b.size - 1)
    ends_t = tsub[ends_idx]
    durations = np.maximum(0.0, ends_t - starts_t)
    out = float(np.max(durations)) if durations.size > 0 else 0.0
    return out if math.isfinite(out) else 0.0

def throttle_brake_corr(sig):
    """Pearson correlation between throttle and negative brake over [0,30] s; patterns where throttle spikes precede braking can cause brief g4 blips."""
    t, mask = _time_mask(sig, 30.0)
    thr = np.asarray(sig.get("throttle", np.array([])))
    brk = np.asarray(sig.get("brake", np.array([])))
    if thr.size == 0 or brk.size == 0 or not np.any(mask):
        return 0.0
    x = thr[mask].astype(float)
    y = brk[mask].astype(float)
    # normalize to comparable range
    x_norm = x / 100.0
    y_norm = y / 325.0
    # compute correlation between x_norm and -y_norm
    if x_norm.size < 2:
        return 0.0
    cov = np.cov(x_norm, -y_norm)
    if cov.shape != (2, 2):
        return 0.0
    denom = np.sqrt(cov[0, 0] * cov[1, 1])
    if denom <= 0.0 or not math.isfinite(denom):
        return 0.0
    corr = float(cov[0, 1] / denom)
    if not math.isfinite(corr):
        return 0.0
    # clamp to [-1,1]
    return max(-1.0, min(1.0, corr))

def throttle_cp_std(sig):
    """Standard deviation of throttle control-point values; larger cp variability suggests aggressive shaping that can induce gear hunting."""
    cp = sig.get("cp", {}).get("throttle", {})
    vals = cp.get("values", None)
    if vals is None:
        # fallback to sampled throttle if cp not provided
        thr = np.asarray(sig.get("throttle", np.array([])))
        if thr.size == 0:
            return 0.0
        vals = thr
    vals = np.asarray(vals, dtype=float)
    if vals.size == 0:
        return 0.0
    out = float(np.std(vals))
    return out if math.isfinite(out) else 0.0

def throttle_highfreq_energy(sig):
    """Mean squared derivative of throttle in [0,30] s; high-frequency energy correlates with gear chatter and short g4 events."""
    t, mask = _time_mask(sig, 30.0)
    thr = np.asarray(sig.get("throttle", np.array([])))
    if thr.size == 0 or not np.any(mask):
        return 0.0
    tsub = t[mask]
    x = thr[mask].astype(float)
    if x.size < 2:
        return 0.0
    dt = np.diff(tsub)
    # avoid division by zero
    dt_safe = np.where(dt <= 0, 1e-6, dt)
    deriv = np.diff(x) / dt_safe
    if deriv.size == 0:
        return 0.0
    energy = float(np.mean(deriv * deriv))
    return energy if math.isfinite(energy) else 0.0

def est_brief_gear4_fraction(sig):
    """Crude estimate: fraction of predicted gear-4 time occurring in bursts shorter than 2.5 s using a simple integrate(accel) -> speed proxy and speed->gear mapping; high fraction indicates likely violation (g4 not sustained)."""
    t, mask = _time_mask(sig, 30.0)
    thr = np.asarray(sig.get("throttle", np.array([])))
    brk = np.asarray(sig.get("brake", np.array([])))
    if thr.size == 0 or brk.size == 0 or not np.any(mask):
        return 0.0
    tsub = t[mask]
    x = thr[mask].astype(float) / 100.0  # normalized throttle 0..1
    y = brk[mask].astype(float) / 325.0  # normalized brake 0..1
    if tsub.size < 2:
        return 0.0
    dt = np.diff(tsub)
    # use first dt for the initial sample to have same length as x
    dt_step = np.concatenate(([dt[0] if dt.size>0 else 0.05], dt))
    # simple acceleration proxy (mph/s per normalized input)
    k_th = 4.0   # throttle gain (tunable heuristic)
    k_br = 6.0   # brake gain (tunable heuristic)
    acc = k_th * x - k_br * y
    v = np.cumsum(acc * dt_step)  # crude speed proxy (mph)
    v = np.maximum(0.0, v)
    # map speed to integer gear estimate: gear = 1 + floor(v / 10), clipped to typical range 1..6
    gear_est = 1.0 + np.floor(v / 10.0)
    gear_est = np.clip(gear_est, 1.0, 6.0)
    g4 = gear_est == 4.0
    if not np.any(g4):
        return 0.0
    b = g4.astype(int)
    diff = np.diff(b)
    starts = list(np.where(diff == 1)[0] + 1)
    ends = list(np.where(diff == -1)[0] + 1)
    if b[0]:
        starts = [0] + starts
    if b[-1]:
        ends = ends + [b.size]
    starts = np.array(starts, dtype=int)
    ends = np.array(ends, dtype=int)
    if starts.size == 0:
        return 0.0
    starts_t = tsub[starts]
    ends_idx = np.minimum(ends, b.size - 1)
    ends_t = tsub[ends_idx]
    durations = np.maximum(0.0, ends_t - starts_t)
    total_g4_time = float(np.sum(durations))
    if total_g4_time <= 1e-12:
        return 0.0
    brief_time = float(np.sum(durations[durations < 2.5])) if durations.size > 0 else 0.0
    ratio = brief_time / total_g4_time
    # clamp to [0,1]
    if not math.isfinite(ratio):
        return 0.0
    return max(0.0, min(1.0, ratio))

FEATURES = [
    {"name": "mean_throttle_0_30", "fn": mean_throttle_0_30,
     "description": "Average throttle over [0,30] s; higher sustained throttle makes longer gear-4 intervals more likely (reduces chance of brief-g4 violations)."},
    {"name": "max_throttle_slope_0_30", "fn": max_throttle_slope_0_30,
     "description": "Maximum absolute throttle slope in [0,30] s; large sudden throttle changes can trigger short gear transients that risk violating the sustained-g4 requirement."},
    {"name": "short_throttle_pulse_count", "fn": short_throttle_pulse_count,
     "description": "Count of throttle pulses above 60 units that last less than 2.5 s in [0,30] s; short high-throttle bursts are likely to cause brief gear-4 excursions (high risk)."},
    {"name": "longest_throttle_high_block", "fn": longest_throttle_high_block,
     "description": "Duration of the longest continuous throttle >=60 block in [0,30] s; long high-throttle blocks are likely to produce stable gear-4 stretches and thus help satisfy the requirement."},
    {"name": "throttle_brake_corr", "fn": throttle_brake_corr,
     "description": "Pearson correlation between throttle and negative brake over [0,30] s; anti-correlated patterns (throttle spikes then braking) can produce short g4 blips and increase violation risk."},
    {"name": "throttle_cp_std", "fn": throttle_cp_std,
     "description": "Standard deviation of throttle control-point values; larger CP variability suggests aggressive shaping that can induce gear hunting and brief g4 events."},
    {"name": "throttle_highfreq_energy", "fn": throttle_highfreq_energy,
     "description": "Mean squared high-frequency content of throttle (squared derivative) over [0,30] s; high-frequency control changes correlate with gear chatter and short g4 events."},
    {"name": "est_brief_gear4_fraction", "fn": est_brief_gear4_fraction,
     "description": "Crude simulated fraction of predicted gear-4 time occurring in bursts shorter than 2.5 s using a simple integrate(accel) proxy; high values indicate likely violations because g4 is not sustained."},
]
