import numpy as np

# Helper: safe extraction of control-point values
def _cp_values(sig, key):
    cp = sig.get("cp", {}) or {}
    if key in cp and isinstance(cp[key], dict) and "values" in cp[key]:
        vals = np.asarray(cp[key]["values"], dtype=float)
        if vals.size > 0:
            return vals
    # fallback to the full time series if cp not present
    arr = sig.get(key, None)
    if arr is None:
        return np.array([], dtype=float)
    return np.asarray(arr, dtype=float)

# Helper: crude forward-Euler speed predictor (m/s). Fast and stateless.
def _predict_speed(sig, A=3.0, B=6.0, C=0.12):
    # v_dot = A*(throttle/100) - B*(brake/325) - C*v
    t = np.asarray(sig["t"], dtype=float)
    throttle = np.asarray(sig["throttle"], dtype=float)
    brake = np.asarray(sig["brake"], dtype=float)
    n = t.size
    if n == 0:
        return np.array([], dtype=float)
    v = np.zeros(n, dtype=float)
    # dt[0] will be zero (t[0]-t[0]); skip i=0 in loop
    dt = np.diff(t, prepend=t[0])
    # simple explicit Euler integration
    for i in range(1, n):
        v_prev = v[i-1]
        acc = A * (throttle[i] / 100.0) - B * (brake[i] / 325.0) - C * v_prev
        v_i = v_prev + dt[i] * acc
        # speed cannot be negative in this crude model
        v[i] = v_i if v_i > 0.0 else 0.0
    return v

# Feature 1
def max_throttle_slope(sig):
    """
    Maximum absolute throttle slope (units per second) in [0,30] s; large sudden throttle changes often trigger quick gear shifts.
    """
    t = np.asarray(sig["t"], dtype=float)
    end = min(float(sig.get("T", t[-1] if t.size else 0.0)), 30.0)
    mask = t <= end
    tt = t[mask]
    th = np.asarray(sig["throttle"], dtype=float)[mask]
    if tt.size < 2:
        return 0.0
    dt = np.diff(tt)
    # avoid division by zero
    dt[dt == 0.0] = 1e-8
    slopes = np.abs(np.diff(th) / dt)
    return float(np.max(slopes)) if slopes.size > 0 else 0.0

# Feature 2
def mean_abs_throttle_change_0p1s(sig):
    """
    Mean absolute throttle change across 0.1s windows in [0,30] s; measures short-term throttle swings that can induce rapid gear events.
    """
    t = np.asarray(sig["t"], dtype=float)
    end = min(float(sig.get("T", t[-1] if t.size else 0.0)), 30.0)
    mask = t <= end
    tt = t[mask]
    th = np.asarray(sig["throttle"], dtype=float)[mask]
    if tt.size < 2:
        return 0.0
    dt_med = float(np.median(np.diff(tt))) if tt.size > 1 else 1.0
    lag = max(1, int(round(0.1 / dt_med)))
    if th.size <= lag:
        return float(np.mean(np.abs(np.diff(th)))) if th.size > 1 else 0.0
    diffs = np.abs(th[lag:] - th[:-lag])
    return float(np.mean(diffs)) if diffs.size > 0 else 0.0

# Feature 3
def mean_abs_brake_change_0p1s(sig):
    """
    Mean absolute brake change across 0.1s windows in [0,30] s; short brake pulses are likely to cause brief downshifts into low gears.
    """
    t = np.asarray(sig["t"], dtype=float)
    end = min(float(sig.get("T", t[-1] if t.size else 0.0)), 30.0)
    mask = t <= end
    tt = t[mask]
    br = np.asarray(sig["brake"], dtype=float)[mask]
    if tt.size < 2:
        return 0.0
    dt_med = float(np.median(np.diff(tt))) if tt.size > 1 else 1.0
    lag = max(1, int(round(0.1 / dt_med)))
    if br.size <= lag:
        return float(np.mean(np.abs(np.diff(br)))) if br.size > 1 else 0.0
    diffs = np.abs(br[lag:] - br[:-lag])
    return float(np.mean(diffs)) if diffs.size > 0 else 0.0

# Feature 4
def throttle_derivative_energy(sig):
    """
    Time-averaged squared derivative (energy) of throttle in [0,30] s; high energy indicates high-frequency actuation that can produce gear hunting.
    """
    t = np.asarray(sig["t"], dtype=float)
    end = min(float(sig.get("T", t[-1] if t.size else 0.0)), 30.0)
    mask = t <= end
    tt = t[mask]
    th = np.asarray(sig["throttle"], dtype=float)[mask]
    if tt.size < 2:
        return 0.0
    dt = np.diff(tt)
    dt[dt == 0.0] = 1e-8
    dth = np.diff(th) / dt
    energy = np.sum(dth * dth) / (dth.size + 1e-12)
    return float(energy)

# Feature 5
def throttle_cp_range(sig):
    """
    Range (peak-to-peak) of throttle control-point values; large overall amplitude in throttle commands affects long-term gear selection and the chance of transient low-gear events.
    """
    vals = _cp_values(sig, "throttle")
    if vals.size == 0:
        arr = np.asarray(sig.get("throttle", []), dtype=float)
        vals = arr
    if vals.size == 0:
        return 0.0
    return float(np.ptp(vals))

# Feature 6
def brake_cp_range(sig):
    """
    Range (peak-to-peak) of brake control-point values; aggressive brake magnitudes increase the chance of brief downshifts into gear 1.
    """
    vals = _cp_values(sig, "brake")
    if vals.size == 0:
        arr = np.asarray(sig.get("brake", []), dtype=float)
        vals = arr
    if vals.size == 0:
        return 0.0
    return float(np.ptp(vals))

# Feature 7
def predicted_speed_std(sig):
    """
    Standard deviation of a crude predicted speed (m/s) over [0,30] s using a simple throttle/brake model; large variability correlates with likely gear changes.
    """
    t = np.asarray(sig["t"], dtype=float)
    end = min(float(sig.get("T", t[-1] if t.size else 0.0)), 30.0)
    mask = t <= end
    if np.sum(mask) == 0:
        return 0.0
    v = _predict_speed(sig)
    v_seg = v[mask]
    if v_seg.size == 0:
        return 0.0
    return float(np.std(v_seg))

# Feature 8
def short_low_speed_transient_count(sig):
    """
    Count of predicted low-speed dips (v < 6 m/s) in [0,30] s that start rapidly (within 0.1 s) and last less than 2.5 s; approximates occurrences where gear may briefly enter gear 1 and then leave.
    """
    t = np.asarray(sig["t"], dtype=float)
    if t.size == 0:
        return 0.0
    end = min(float(sig.get("T", t[-1])), 30.0)
    mask = t <= end
    if np.sum(mask) == 0:
        return 0.0
    v = _predict_speed(sig)[mask]
    tt = t[mask]
    if v.size == 0:
        return 0.0
    # threshold for "low speed" (approximate for gear 1)
    v_th = 6.0  # m/s (~13.4 mph); heuristic
    below = v < v_th
    # find starts of below segments (False -> True transitions)
    # pad prev as False to require a transition from not-below
    padded = np.concatenate(([False], below.astype(bool)))
    starts = np.where((~padded[:-1]) & (padded[1:]))[0]
    count_short = 0
    # typical dt (uniform)
    dt_med = float(np.median(np.diff(tt))) if tt.size > 1 else 1.0
    max_onset = 0.1
    max_duration = 2.5
    for s in starts:
        # find end index where below becomes False again
        # search from s onward
        rem = below[s:]
        if rem.size == 0:
            continue
        idx_non = np.where(~rem)[0]
        if idx_non.size == 0:
            e = len(below)  # runs to end
        else:
            e = s + idx_non[0]
        # onset time: time from previous sample that was not-below
        t_prev = tt[s-1] if s > 0 else (tt[s] - dt_med)
        onset = tt[s] - t_prev
        duration = (tt[e-1] - tt[s]) + (dt_med if e - 1 >= s else 0.0)
        if onset <= max_onset + 1e-12 and duration < max_duration - 1e-12:
            count_short += 1
    return float(count_short)

# Module-level FEATURES list with exactly 8 entries
FEATURES = [
    {
        "name": "max_throttle_slope",
        "fn": max_throttle_slope,
        "description": "Maximum absolute throttle slope (units/s) in [0,30] s; large sudden throttle changes often trigger quick gear shifts."
    },
    {
        "name": "mean_abs_throttle_change_0p1s",
        "fn": mean_abs_throttle_change_0p1s,
        "description": "Mean absolute throttle change across 0.1s windows in [0,30] s; measures short-term throttle swings that can induce rapid gear events."
    },
    {
        "name": "mean_abs_brake_change_0p1s",
        "fn": mean_abs_brake_change_0p1s,
        "description": "Mean absolute brake change across 0.1s windows in [0,30] s; short brake pulses are likely to cause brief downshifts into low gears."
    },
    {
        "name": "throttle_derivative_energy",
        "fn": throttle_derivative_energy,
        "description": "Time-averaged squared derivative (energy) of throttle in [0,30] s; high energy indicates high-frequency actuation that can produce gear hunting."
    },
    {
        "name": "throttle_cp_range",
        "fn": throttle_cp_range,
        "description": "Range (peak-to-peak) of throttle control-point values; large overall amplitude in throttle commands affects gear selection and transient behavior."
    },
    {
        "name": "brake_cp_range",
        "fn": brake_cp_range,
        "description": "Range (peak-to-peak) of brake control-point values; aggressive brake magnitudes increase the chance of brief downshifts into gear 1."
    },
    {
        "name": "predicted_speed_std",
        "fn": predicted_speed_std,
        "description": "Standard deviation of a crude predicted speed (m/s) over [0,30] s using a simple throttle/brake model; large variability correlates with likely gear changes."
    },
    {
        "name": "short_low_speed_transient_count",
        "fn": short_low_speed_transient_count,
        "description": "Count of predicted low-speed dips (v < 6 m/s) in [0,30] s that start rapidly (<=0.1 s) and last less than 2.5 s; approximates brief gear-1 occurrences that would violate the requirement."
    }
]
