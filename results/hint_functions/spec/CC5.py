import numpy as np
import math

# Feature functions: each receives sig dict and returns one finite Python float.

def max_brake(sig):
    """Peak brake command (0..1)."""
    b = np.asarray(sig.get("brake", []), dtype=float)
    if b.size == 0:
        return 0.0
    return float(np.nan_to_num(b).max())

def max_brake_rise_rate(sig):
    """Maximum positive time-derivative of the brake signal (per second)."""
    b = np.asarray(sig.get("brake", []), dtype=float)
    t = np.asarray(sig.get("t", []), dtype=float)
    if b.size < 2 or t.size < 2:
        return 0.0
    dt = float(t[1] - t[0])
    if dt <= 0 or not np.isfinite(dt):
        dt = 0.05
    db = np.diff(b) / dt
    # only consider rises (positive derivative)
    rises = np.maximum(db, 0.0)
    return float(np.nan_to_num(rises).max() if rises.size > 0 else 0.0)

def max_throttle_rise_rate(sig):
    """Maximum positive time-derivative of the throttle signal (per second)."""
    u = np.asarray(sig.get("throttle", []), dtype=float)
    t = np.asarray(sig.get("t", []), dtype=float)
    if u.size < 2 or t.size < 2:
        return 0.0
    dt = float(t[1] - t[0])
    if dt <= 0 or not np.isfinite(dt):
        dt = 0.05
    du = np.diff(u) / dt
    rises = np.maximum(du, 0.0)
    return float(np.nan_to_num(rises).max() if rises.size > 0 else 0.0)

def max_mean_brake_5s(sig):
    """Maximum sliding average of brake over any 5-second window (measures sustained braking)."""
    b = np.asarray(sig.get("brake", []), dtype=float)
    t = np.asarray(sig.get("t", []), dtype=float)
    if b.size == 0:
        return 0.0
    dt = float(t[1] - t[0]) if t.size >= 2 else 0.05
    if not np.isfinite(dt) or dt <= 0:
        dt = 0.05
    n = max(1, int(round(5.0 / dt)))
    if b.size <= n:
        return float(np.nanmean(b))
    kernel = np.ones(n, dtype=float) / float(n)
    conv = np.convolve(b, kernel, mode='valid')
    return float(np.nan_to_num(conv).max() if conv.size > 0 else np.nanmean(b))

def late_brake_minus_early_brake(sig):
    """Mean brake after 30s minus mean brake before 30s; positive means more braking later (can cause later gap failures)."""
    b = np.asarray(sig.get("brake", []), dtype=float)
    t = np.asarray(sig.get("t", []), dtype=float)
    if b.size == 0 or t.size == 0:
        return 0.0
    # early: t < 30, late: t >= 30
    early_mask = t < 30.0
    late_mask = t >= 30.0
    if early_mask.sum() == 0 and late_mask.sum() == 0:
        return 0.0
    if early_mask.sum() == 0:
        early_mean = float(np.nanmean(b))
    else:
        early_mean = float(np.nanmean(b[early_mask]))
    if late_mask.sum() == 0:
        late_mean = float(np.nanmean(b))
    else:
        late_mean = float(np.nanmean(b[late_mask]))
    return float(late_mean - early_mean)

def mean_throttle_minus_mean_brake(sig):
    """Overall mean(throttle) minus mean(brake); net negative indicates net braking traffic which can compress gaps."""
    b = np.asarray(sig.get("brake", []), dtype=float)
    u = np.asarray(sig.get("throttle", []), dtype=float)
    if b.size == 0 and u.size == 0:
        return 0.0
    mb = float(np.nanmean(b)) if b.size > 0 else 0.0
    mu = float(np.nanmean(u)) if u.size > 0 else 0.0
    return float(mu - mb)

def brake_pulse_count(sig):
    """Count of distinct brake pulses (threshold 0.2, pulses separated by >=2s); oscillatory braking can create spacing disturbances."""
    b = np.asarray(sig.get("brake", []), dtype=float)
    t = np.asarray(sig.get("t", []), dtype=float)
    if b.size == 0 or t.size < 2:
        return 0.0
    dt = float(t[1] - t[0])
    if not np.isfinite(dt) or dt <= 0:
        dt = 0.05
    threshold = 0.2
    min_sep_sec = 2.0
    min_sep = max(1, int(round(min_sep_sec / dt)))
    above = b > threshold
    prev = np.concatenate(([False], above[:-1]))
    rising = np.logical_and(above, np.logical_not(prev))
    rising_idx = np.nonzero(rising)[0]
    if rising_idx.size == 0:
        return 0.0
    count = 1
    last = int(rising_idx[0])
    for idx in rising_idx[1:]:
        idx = int(idx)
        if idx - last >= min_sep:
            count += 1
            last = idx
    return float(count)

def max_brake_energy_15s(sig):
    """Maximum brake integral over any 15-second window with start >= 5s (approximate braking energy in the consequent window)."""
    b = np.asarray(sig.get("brake", []), dtype=float)
    t = np.asarray(sig.get("t", []), dtype=float)
    if b.size == 0 or t.size == 0:
        return 0.0
    dt = float(t[1] - t[0]) if t.size >= 2 else 0.05
    if not np.isfinite(dt) or dt <= 0:
        dt = 0.05
    window = 15.0
    n = max(1, int(round(window / dt)))
    if b.size < n:
        # fallback: integral over available region after 5s
        mask = t >= 5.0
        if mask.sum() == 0:
            return float(np.trapz(b, t)) if b.size > 1 else float(np.nanmean(b))
        return float(np.trapz(b[mask], t[mask]))
    # sliding sum over windows (approx integral = sum * dt)
    conv_sums = np.convolve(b, np.ones(n, dtype=float), mode='valid') * float(dt)
    start_times = t[: conv_sums.size]
    mask = start_times >= 5.0
    if mask.sum() > 0:
        val = float(np.nanmax(conv_sums[mask]))
    else:
        val = float(np.nanmax(conv_sums)) if conv_sums.size > 0 else 0.0
    return float(val)

FEATURES = [
    {"name": "max_brake", "fn": max_brake, "description": "Peak brake command; strong braking can compress gaps and increase the chance that y5-y4 < 9 (violation)."},
    {"name": "max_brake_rise_rate", "fn": max_brake_rise_rate, "description": "Largest positive time-derivative of brake (per second); sudden braking often propagates and creates trailing-car spacing violations."},
    {"name": "max_throttle_rise_rate", "fn": max_throttle_rise_rate, "description": "Largest positive time-derivative of throttle (per second); abrupt throttle changes can destabilize platoon spacing and affect robustness."},
    {"name": "max_mean_brake_5s", "fn": max_mean_brake_5s, "description": "Maximum mean brake over any 5s window; sustained braking for ~5s is relevant to the antecedent interval and can trigger the implication."},
    {"name": "late_brake_minus_early_brake", "fn": late_brake_minus_early_brake, "description": "Mean brake after 30s minus mean brake before 30s; more braking later can cause violations in the consequent window while the antecedent was earlier satisfied."},
    {"name": "mean_throttle_minus_mean_brake", "fn": mean_throttle_minus_mean_brake, "description": "Overall mean(throttle)-mean(brake); net braking (negative) indicates slower traffic that may compress headways and hurt robustness."},
    {"name": "brake_pulse_count", "fn": brake_pulse_count, "description": "Number of distinct brake pulses (thresholded, separated by >=2s); oscillatory braking can create disturbances that propagate and reduce headway."},
    {"name": "max_brake_energy_15s", "fn": max_brake_energy_15s, "description": "Maximum integral of brake over any 15s window starting at >=5s (approx. braking energy in the consequent interval); high energy there correlates with failures of y5-y4 >= 9."},
]
