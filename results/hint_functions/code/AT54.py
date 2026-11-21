import numpy as np
import math

# Constants (small, self-contained approximations used by several features)
_TWAIT = 2.0                 # Stateflow wait time (s)
_HORIZ_REQ = 30.0            # requirement outer time window used for features (s)
_SHIFT_HOLD = 2.5            # requirement's required hold time for gear 4 (s)
_MAX_BRAKE = 325.0
# crude vehicle-response gains (mph/s per unit)
_K_THROTTLE = 4.0            # full-throttle produces ~4 mph/s (heuristic)
_K_BRAKE = 20.0              # full-brake produces ~20 mph/s deceleration (heuristic)

# Threshold lookup tables copied from the model workspace (rows correspond to throttle breakpoints)
_upth_x = np.array([0.0, 25.0, 35.0, 50.0, 90.0, 100.0], dtype=float)
_uptab = np.array([
    [10.0, 30.0, 50.0, 1e6],
    [10.0, 30.0, 50.0, 1e6],
    [15.0, 30.0, 50.0, 1e6],
    [23.0, 41.0, 60.0, 1e6],
    [40.0, 70.0, 100.0, 1e6],
    [40.0, 70.0, 100.0, 1e6],
], dtype=float)

_downth_x = np.array([0.0, 5.0, 40.0, 50.0, 90.0, 100.0], dtype=float)
_downtab = np.array([
    [0.0, 5.0, 20.0, 35.0],
    [0.0, 5.0, 20.0, 35.0],
    [0.0, 5.0, 25.0, 40.0],
    [0.0, 5.0, 30.0, 50.0],
    [0.0, 30.0, 50.0, 80.0],
    [0.0, 30.0, 50.0, 80.0],
], dtype=float)

# Helper: prepare time-windowed slices for t <= tmax (vectorized, fast)
def _slice_upto(sig, tmax=_HORIZ_REQ):
    t = np.asarray(sig["t"])
    # clamp to available horizon
    Tlim = min(float(sig.get("T", t[-1] if t.size else 0.0)), float(tmax))
    mask = t <= Tlim
    if mask.sum() == 0:
        # return minimal placeholders
        dt = 0.05
        return np.array([0.0]), np.array([0.0]), np.array([0.0]), dt
    times = t[mask]
    dt = float(np.median(np.diff(times))) if times.size > 1 else 0.05
    throttle = np.asarray(sig["throttle"])[mask].astype(float)
    brake = np.asarray(sig["brake"])[mask].astype(float)
    return times, throttle, brake, dt

# Helper: very cheap, vectorized prediction of vehicle speed (mph) from throttle/brake signals
def _predict_speed(sig, tmax=_HORIZ_REQ):
    times, throttle, brake, dt = _slice_upto(sig, tmax)
    # normalized inputs
    thr_frac = throttle / 100.0
    br_frac = brake / _MAX_BRAKE
    # crude acceleration model (mph/s)
    accel = _K_THROTTLE * thr_frac - _K_BRAKE * br_frac
    # integrate (forward Euler, vectorized)
    v = np.cumsum(accel) * dt
    v = np.maximum(v, 0.0)  # no negative speed
    return times, v, throttle, brake, dt

# Helper: contiguous-run extraction for boolean arrays; returns list of (start_idx, end_idx, duration_seconds)
def _segments_from_bool(bool_arr, dt):
    a = np.asarray(bool_arr, dtype=int)
    n = a.size
    if n == 0:
        return []
    padded = np.concatenate(([0], a, [0]))
    diff = np.diff(padded)
    starts = np.where(diff == 1)[0]
    ends = np.where(diff == -1)[0] - 1
    segs = []
    for s, e in zip(starts, ends):
        segs.append((int(s), int(e), float((e - s + 1) * dt)))
    return segs

# Feature 1: average throttle over first 30s
def mean_throttle_0_30(sig):
    _, throttle, _, _ = _slice_upto(sig, _HORIZ_REQ)
    if throttle.size == 0:
        return 0.0
    return float(np.mean(throttle))

# Feature 2: maximum throttle over first 30s
def max_throttle_0_30(sig):
    _, throttle, _, _ = _slice_upto(sig, _HORIZ_REQ)
    if throttle.size == 0:
        return 0.0
    return float(np.max(throttle))

# Feature 3: mean absolute throttle derivative (mph-equivalent input slew) over first 30s
def throttle_mean_abs_derivative(sig):
    times, throttle, _, _ = _slice_upto(sig, _HORIZ_REQ)
    if throttle.size <= 1:
        return 0.0
    # gradient is in throttle units per second
    grad = np.abs(np.gradient(throttle, times))
    return float(np.mean(grad))

# Feature 4: count of large brake pulses (rising edges above 20% of full brake) in first 30s
def brake_large_pulse_count_0_30(sig):
    _, _, brake, _ = _slice_upto(sig, _HORIZ_REQ)
    if brake.size <= 1:
        return 0.0
    thr = 0.20 * _MAX_BRAKE
    above = brake >= thr
    # rising edges count
    count = int(np.sum((~above[:-1]) & (above[1:])))
    return float(count)

# Feature 5: range (max-min) of the raw throttle control points (captures overall aggressiveness)
def throttle_cp_range(sig):
    cp = sig.get("cp", {})
    thr_cp = None
    if isinstance(cp, dict):
        tinfo = cp.get("throttle")
        if isinstance(tinfo, dict):
            thr_cp = tinfo.get("values", None)
    if thr_cp is None:
        # fallback to sample-based range
        throttle = np.asarray(sig.get("throttle", np.array([], dtype=float)))
        if throttle.size == 0:
            return 0.0
        return float(np.max(throttle) - np.min(throttle))
    arr = np.asarray(thr_cp, dtype=float)
    if arr.size == 0:
        return 0.0
    return float(np.max(arr) - np.min(arr))

# Feature 6: predicted maximum vehicle speed (mph) in the first 30s using a cheap integrator
def predicted_max_speed_0_30(sig):
    _, v, _, _, _ = _predict_speed(sig, _HORIZ_REQ)
    if v.size == 0:
        return 0.0
    return float(np.max(v))

# Feature 7: predicted count of upshift opportunities to gear 4 within first 30s
# (segments where predicted speed > up_th_for_gear3 for at least TWAIT seconds)
def predicted_shift_count_to_4_30(sig):
    times, v, throttle, _, dt = _predict_speed(sig, _HORIZ_REQ)
    if times.size == 0:
        return 0.0
    # up threshold for current gear=3 (zero-based column index 2)
    up_th_for_gear3 = np.interp(throttle, _upth_x, _uptab[:, 2])
    above = v > up_th_for_gear3
    segs = _segments_from_bool(above, dt)
    # count segments that last at least _TWAIT seconds -> will cause an upshift to gear 4
    count = 0
    for _, _, duration in segs:
        if duration >= _TWAIT:
            count += 1
    return float(count)

# Feature 8: for the first predicted shift to gear 4, return the longest contiguous time within the
# following 2.5s window during which predicted speed is below the down-threshold for gear 4
# (large values indicate high risk that gear 4 will not hold for the required 2.5s)
def predicted_postshift_max_contig_below_down_th(sig):
    times, v, throttle, _, dt = _predict_speed(sig, _HORIZ_REQ)
    if times.size == 0:
        return 0.0
    up_th_for_gear3 = np.interp(throttle, _upth_x, _uptab[:, 2])
    above = v > up_th_for_gear3
    segs = _segments_from_bool(above, dt)
    # find the first segment that would trigger an upshift (duration >= _TWAIT)
    first_shift_start_idx = None
    for s, e, duration in segs:
        if duration >= _TWAIT:
            first_shift_start_idx = s
            break
    if first_shift_start_idx is None:
        return 0.0
    # shift time (approx): the shift is effected after _TWAIT seconds of the segment start
    shift_time = times[first_shift_start_idx] + _TWAIT
    # window to examine for required hold after shift
    window_start = shift_time
    window_end = shift_time + _SHIFT_HOLD
    # indices inside the predicted arrays
    idxs = np.where((times >= window_start) & (times <= window_end))[0]
    if idxs.size == 0:
        return 0.0
    v_win = v[idxs]
    thr_win = throttle[idxs]
    # down threshold for gear 4 (column index 3)
    down_th_gear4 = np.interp(thr_win, _downth_x, _downtab[:, 3])
    below = v_win <= down_th_gear4
    segs_below = _segments_from_bool(below, dt)
    if not segs_below:
        return 0.0
    # return the longest contiguous below-threshold duration (seconds)
    max_dur = max(seg[2] for seg in segs_below)
    return float(max_dur)

FEATURES = [
    {"name": "mean_throttle_0_30", "fn": mean_throttle_0_30,
     "description": "Average throttle over the first 30s; higher sustained throttle tends to drive the vehicle into higher gears (including 4)."},
    {"name": "max_throttle_0_30", "fn": max_throttle_0_30,
     "description": "Maximum throttle in the first 30s; large peaks increase the chance of reaching gear 4 (and thus exercising the requirement)."},
    {"name": "throttle_mean_abs_derivative", "fn": throttle_mean_abs_derivative,
     "description": "Mean absolute throttle slew (units throttle/s) over the first 30s; rapid throttle changes can cause transient shifts that may violate the hold requirement."},
    {"name": "brake_large_pulse_count_0_30", "fn": brake_large_pulse_count_0_30,
     "description": "Count of large brake rising edges (>20% of full brake) in the first 30s; sudden braking after an upshift can cause a fast downshift and a short-lived gear 4 event."},
    {"name": "throttle_cp_range", "fn": throttle_cp_range,
     "description": "Range of the raw throttle control-point values (max-min); wide ranges indicate aggressive commands that help reach gear 4 or provoke transient behavior."},
    {"name": "predicted_max_speed_0_30", "fn": predicted_max_speed_0_30,
     "description": "Crude predicted maximum vehicle speed (mph) in the first 30s computed from inputs; higher speeds make shifting to gear 4 more likely."},
    {"name": "predicted_shift_count_to_4_30", "fn": predicted_shift_count_to_4_30,
     "description": "Number of predicted upshift opportunities to gear 4 (speed > up_th for gear 3 lasting >= TWAIT) within 30s; more upshifts give more chances to violate the requirement."},
    {"name": "predicted_postshift_max_contig_below_down_th", "fn": predicted_postshift_max_contig_below_down_th,
     "description": "For the first predicted shift to gear 4, the longest contiguous time (s) within the following 2.5s during which predicted speed is below the gear-4 down threshold; large values indicate high risk that gear 4 will not hold for the required 2.5s."},
]
