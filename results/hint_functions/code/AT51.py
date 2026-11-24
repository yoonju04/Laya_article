import numpy as np

# Constants taken / approximated from the model workspace
_RFD = 3.23
_RLOAD0 = 40.0
_RLOAD2 = 0.02
_GEAR_RATIOS = np.array([2.393, 1.450, 1.000, 0.677], dtype=float)
_UPTH_X = np.array([0.0, 25.0, 35.0, 50.0, 90.0, 100.0], dtype=float)
_UPTAB = np.array([
    [10.0, 30.0, 50.0, 1e6],
    [10.0, 30.0, 50.0, 1e6],
    [15.0, 30.0, 50.0, 1e6],
    [23.0, 41.0, 60.0, 1e6],
    [40.0, 70.0, 100.0, 1e6],
    [40.0, 70.0, 100.0, 1e6],
], dtype=float)
_DOWNTH_X = np.array([0.0, 5.0, 40.0, 50.0, 90.0, 100.0], dtype=float)
_DOWNTAB = np.array([
    [0.0, 5.0, 20.0, 35.0],
    [0.0, 5.0, 20.0, 35.0],
    [0.0, 5.0, 25.0, 40.0],
    [0.0, 5.0, 30.0, 50.0],
    [0.0, 30.0, 50.0, 80.0],
    [0.0, 30.0, 50.0, 80.0],
], dtype=float)
_TWAIT = 2.0            # stateflow wait parameter (seconds)
_TMAX_ENG = 330.0       # crude proxy for max engine torque (Nm-ish) used in cheap steady-state estimate


# --- Helper utilities (kept small and vectorized) --------------------------------

def _first30_mask(sig):
    t = np.asarray(sig.get("t", np.array([])))
    if t.size == 0:
        return np.zeros(0, dtype=bool)
    T = float(sig.get("T", t[-1]))
    end = min(T, 30.0)
    return t <= end

def _interp_table_1d(x, xp, col):
    """
    Linear interpolation of 1D table 'col' defined at xp for x (vectorized).
    x : array-like
    xp: increasing grid (length M)
    col: values at xp (length M)
    returns array same shape as x
    """
    x = np.asarray(x)
    if x.size == 0:
        return np.zeros_like(x, dtype=float)
    xp = np.asarray(xp)
    col = np.asarray(col)
    x_cl = np.clip(x, xp[0], xp[-1])
    idx = np.searchsorted(xp, x_cl, side="right")
    idx0 = np.clip(idx - 1, 0, len(xp) - 2)
    idx1 = idx0 + 1
    denom = xp[idx1] - xp[idx0]
    denom = np.where(denom == 0.0, 1.0, denom)
    t = (x_cl - xp[idx0]) / denom
    return col[idx0] * (1.0 - t) + col[idx1] * t

def _predicted_speed_matrix(sig):
    """
    Cheap, very approximate steady-state speed proxy per gear:
      speed_mph(g) = sqrt( max( (T_engine*gear*Rfd - rload0 - brake), 0 ) / rload2 )
    This is a dimensional approximation only used as a fast feature (no real dynamics).
    Returns: (t_masked, thr_masked, br_masked, spd_matrix Nx4, up_th Nx4, down_th Nx4)
    """
    t = np.asarray(sig["t"])
    mask = _first30_mask(sig)
    t_m = t[mask]
    if t_m.size == 0:
        return t_m, np.zeros(0), np.zeros(0), np.zeros((0, 4)), np.zeros((0, 4)), np.zeros((0, 4))
    thr = np.asarray(sig["throttle"])[mask].astype(float)
    br = np.asarray(sig["brake"])[mask].astype(float)
    # crude engine torque proxy (linear with throttle)
    T_eng = thr * (_TMAX_ENG / 100.0)
    # approximate wheel torque (engine torque * gear_ratio * final drive)
    wheel_tq = T_eng[:, None] * _GEAR_RATIOS[None, :] * _RFD
    net = wheel_tq - _RLOAD0 - br[:, None]
    net_pos = np.maximum(net, 0.0)
    # cheap mph proxy (units coerced by choosing the constants above)
    spd = np.sqrt(net_pos / _RLOAD2)
    # thresholds interpolated from lookup tables (vectorized)
    up_cols = np.column_stack([_interp_table_1d(thr, _UPTH_X, _UPTAB[:, k]) for k in range(4)])
    down_cols = np.column_stack([_interp_table_1d(thr, _DOWNTH_X, _DOWNTAB[:, k]) for k in range(4)])
    return t_m, thr, br, spd, up_cols, down_cols

def _max_true_run_duration(bool_arr, t_arr, dt):
    """
    Given a boolean array and corresponding time vector, return the maximum contiguous true-run duration.
    dt: representative timestep to add for discrete-sample duration approximation.
    """
    if bool_arr.size == 0 or not bool_arr.any():
        return 0.0
    a = bool_arr.astype(int)
    pad = np.concatenate(([0], a, [0]))
    d = np.diff(pad)
    starts = np.where(d == 1)[0]
    ends = np.where(d == -1)[0]
    # durations: end_index-1 to start_index inclusive -> t[end-1] - t[start] + dt
    dur = (t_arr[ends - 1] - t_arr[starts]) + dt
    return float(np.max(dur)) if dur.size > 0 else 0.0


# --- Feature functions ------------------------------------------------------------

def avg_throttle_0_30(sig):
    """Average throttle over [0,30] s; low average throttle tends to promote downshifts to gear 1."""
    mask = _first30_mask(sig)
    if mask.sum() == 0:
        return 0.0
    vals = np.asarray(sig["throttle"])[mask].astype(float)
    return float(np.mean(vals))


def avg_brake_0_30(sig):
    """Average brake over [0,30] s; sustained braking increases chance of downshifts into gear 1."""
    mask = _first30_mask(sig)
    if mask.sum() == 0:
        return 0.0
    vals = np.asarray(sig["brake"])[mask].astype(float)
    return float(np.mean(vals))


def throttle_total_variation_per_s(sig):
    """Total absolute change in throttle per second on [0,30]; rapid changes can cause transient gear toggles."""
    t_m, thr_m, _, _, _, _ = _predicted_speed_matrix(sig)
    if t_m.size < 2:
        return 0.0
    diffs = np.abs(np.diff(thr_m))
    duration = float(t_m[-1] - t_m[0]) if (t_m[-1] - t_m[0]) > 0.0 else 1.0
    return float(np.sum(diffs) / duration)


def brake_total_variation_per_s(sig):
    """Total absolute change in brake per second on [0,30]; aggressive brake toggling can produce short gear-1 episodes."""
    t_m, _, br_m, _, _, _ = _predicted_speed_matrix(sig)
    if t_m.size < 2:
        return 0.0
    diffs = np.abs(np.diff(br_m))
    duration = float(t_m[-1] - t_m[0]) if (t_m[-1] - t_m[0]) > 0.0 else 1.0
    return float(np.sum(diffs) / duration)


def max_throttle_slope(sig):
    """Maximum absolute throttle rate (units per second) over [0,30]; sharp throttle-ups can trigger quick upshifts out of g1."""
    t_m, thr_m, _, _, _, _ = _predicted_speed_matrix(sig)
    if t_m.size < 2:
        return 0.0
    dt = np.diff(t_m)
    dt_mean = float(np.mean(dt)) if dt.size > 0 else 1.0
    slopes = np.abs(np.diff(thr_m) / dt)
    return float(np.max(slopes)) if slopes.size > 0 else 0.0


def max_brake_slope(sig):
    """Maximum absolute brake rate (units per second) over [0,30]; sharp braking changes can provoke brief gear changes."""
    t_m, _, br_m, _, _, _ = _predicted_speed_matrix(sig)
    if t_m.size < 2:
        return 0.0
    dt = np.diff(t_m)
    dt_mean = float(np.mean(dt)) if dt.size > 0 else 1.0
    slopes = np.abs(np.diff(br_m) / dt)
    return float(np.max(slopes)) if slopes.size > 0 else 0.0


def pred_g1_violation_fraction(sig):
    """
    Cheap predictor: find times where a downshift to gear 1 is likely (predicted gear2 steady speed < gear2 down threshold),
    then check within the next 2.5s whether the cheap gear-1 steady speed proxy would be >= gear-1 up threshold
    for at least TWAIT (2s). If so, that predicted g1 entry would be short-lived (a likely requirement violation).
    Returns fraction of predicted g1-entry events that are predicted to be interrupted (0..1).
    """
    t_m, thr_m, br_m, spd, up_th, down_th = _predicted_speed_matrix(sig)
    if t_m.size == 0:
        return 0.0
    # condition: gear2 wants to downshift into gear1
    want_down_g2 = spd[:, 1] < down_th[:, 1]
    if not np.any(want_down_g2):
        return 0.0
    # detect rising-edge event indices
    prev = np.concatenate(([False], want_down_g2[:-1]))
    starts = np.where(np.logical_and(want_down_g2, ~prev))[0]
    if starts.size == 0:
        return 0.0
    dt = float(np.mean(np.diff(t_m))) if t_m.size > 1 else 0.01
    violations = 0
    for s in starts:
        window_end_time = t_m[s] + 2.5
        j = np.searchsorted(t_m, window_end_time, side="right")
        if j <= s:
            continue
        # within window, check whether predicted gear-1 steady speed >= gear1 up threshold
        could_upshift = spd[s:j, 0] >= up_th[s:j, 0]
        # if there's a contiguous true segment lasting >= TWAIT then an upshift (after TWAIT) is predicted
        max_run = _max_true_run_duration(could_upshift, t_m[s:j], dt)
        if max_run >= _TWAIT:
            violations += 1
    return float(violations / starts.size) if starts.size > 0 else 0.0


def pred_g1_stability_fraction(sig):
    """
    Fraction of time in [0,30] where the cheap steady-state speed proxy in gear 1 remains below the gear-1 upshift threshold;
    higher = gear 1 would be stable (less likely to have short-lived g1 episodes).
    """
    t_m, thr_m, br_m, spd, up_th, down_th = _predicted_speed_matrix(sig)
    if t_m.size == 0:
        return 0.0
    stable = spd[:, 0] < up_th[:, 0]
    return float(np.mean(stable))


# --- FEATURES list required by the falsification surrogate ------------------------

FEATURES = [
    {"name": "avg_throttle_0_30", "fn": avg_throttle_0_30,
     "description": "Average throttle over [0,30] s; low average throttle tends to promote downshifts to gear 1 (increasing g1 events)."},
    {"name": "avg_brake_0_30", "fn": avg_brake_0_30,
     "description": "Average brake over [0,30] s; sustained braking increases chance of downshifts into gear 1 and short g1 episodes."},
    {"name": "throttle_total_variation_per_s", "fn": throttle_total_variation_per_s,
     "description": "Total absolute throttle change per second on [0,30]; rapid throttle variations can cause transient speed oscillations and brief gear-1 entries."},
    {"name": "brake_total_variation_per_s", "fn": brake_total_variation_per_s,
     "description": "Total absolute brake change per second on [0,30]; rapid braking/unbraking can induce short-lived gear transitions."},
    {"name": "max_throttle_slope", "fn": max_throttle_slope,
     "description": "Maximum absolute throttle rate (units/sec) on [0,30]; sharp throttle steps can trigger quick upshifts out of gear 1."},
    {"name": "max_brake_slope", "fn": max_brake_slope,
     "description": "Maximum absolute brake rate (units/sec) on [0,30]; abrupt brake changes can provoke brief gear toggles into/out of gear 1."},
    {"name": "pred_g1_violation_fraction", "fn": pred_g1_violation_fraction,
     "description": "Fraction of predicted gear-1 entry events that our cheap steady-state proxy says would be interrupted within 2.5s (captures likely falsifications)."},
    {"name": "pred_g1_stability_fraction", "fn": pred_g1_stability_fraction,
     "description": "Fraction of time the proxy steady speed in gear 1 stays below the gear-1 upshift threshold on [0,30]; higher means gear 1 would be stable and less likely to produce short-lived entries."},
]
