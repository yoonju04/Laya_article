import numpy as np
import math

# --- Embedded small vehicle/shift model data from the Simulink workspace ---
_vehicledata = np.array([3.23, 40.0, 0.02, 1.0, 12.0941, 0.0], dtype=float)
_Rfd = float(_vehicledata[0])
_Rw = float(_vehicledata[3])

_gear_ratios = np.array([2.393, 1.450, 1.000, 0.677], dtype=float)

_upth_x = np.array([0, 25, 35, 50, 90, 100], dtype=float)
_uptab = np.array([
    [10,   30,  50, 1e6],
    [10,   30,  50, 1e6],
    [15,   30,  50, 1e6],
    [23,   41,  60, 1e6],
    [40,   70, 100, 1e6],
    [40,   70, 100, 1e6]
], dtype=float)

_downth_x = np.array([0, 5, 40, 50, 90, 100], dtype=float)
_downtab = np.array([
    [0,  5, 20, 35],
    [0,  5, 20, 35],
    [0,  5, 25, 40],
    [0,  5, 30, 50],
    [0, 30, 50, 80],
    [0, 30, 50, 80]
], dtype=float)

_TWAIT = 2.0  # shift/state machine wait time (seconds)

# small helper: safe window mask
def _window_mask(t, t0, t1):
    t0 = float(max(0.0, t0))
    t1 = float(min(t1, float(t[-1]) if len(t) else t0))
    return (t >= t0) & (t <= t1)

# cheap longitudinal + shift approximation used by several features
def _predict_speed_gear_rpm(sig, t_end=30.0):
    """
    Very small, fast approximate simulation (not the Simulink model).
    Integrates a toy longitudinal model (dv/dt = A*throttle_norm - B*brake_norm - C*v^2)
    and a simple shift logic based on the up/down threshold lookup tables.
    Returns (t_sub, v_array, gear_array, rpm_array) with t_sub <= t_end.
    """
    t = np.asarray(sig["t"], dtype=float)
    T_horizon = float(sig.get("T", t[-1] if len(t) else 0.0))
    t_end = float(min(t_end, T_horizon))
    if len(t) == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])

    mask = _window_mask(t, 0.0, t_end)
    t_sub = t[mask]
    if len(t_sub) == 0:
        return np.array([]), np.array([]), np.array([]), np.array([])

    throttle = np.asarray(sig["throttle"], dtype=float)[mask]
    brake = np.asarray(sig["brake"], dtype=float)[mask]
    # dynamics tuning parameters (coarse, chosen to give plausible mph ranges)
    A = 5.0    # mph/s per unit throttle (throttle normalized 0..1)
    B = 5.0    # mph/s per unit brake (brake normalized 0..1)
    C = 0.0008 # drag coefficient (reduces acceleration ~ v^2)
    dt = float(t_sub[1] - t_sub[0]) if len(t_sub) > 1 else 0.05

    # precompute conversion: wheel_rpm = v_mph / denom
    denom = (60.0 / 5280.0) * (2.0 * math.pi * _Rw)  # mph -> wheel_rpm denominator
    wheel_rpm_factor = 1.0 / denom

    n = len(t_sub)
    v = 0.0
    gear = 1
    up_timer = 0.0
    down_timer = 0.0

    v_arr = np.empty(n, dtype=float)
    gear_arr = np.empty(n, dtype=int)
    rpm_arr = np.empty(n, dtype=float)

    for i in range(n):
        thr = float(throttle[i])
        brk = float(brake[i])
        thr_norm = thr / 100.0
        br_norm = brk / 325.0

        dvdt = A * thr_norm - B * br_norm - C * (v * v)
        v = max(0.0, v + dvdt * dt)  # mph, no reverse handling

        # wheel/shaft/engine rpm approximation
        wheel_rpm = v * wheel_rpm_factor  # rev/min (approx)
        trans_rpm = wheel_rpm * _Rfd
        gear_ratio = float(_gear_ratios[gear - 1])
        engine_rpm = trans_rpm * gear_ratio  # crude mapping: engine rpm ~= transmission input rpm

        # thresholds (interpolated in throttle dimension, per current gear)
        # clamp throttle into [0,100] for interp stability
        thr_clamped = max(0.0, min(100.0, thr))
        up_th = float(np.interp(thr_clamped, _upth_x, _uptab[:, gear - 1]))
        down_th = float(np.interp(thr_clamped, _downth_x, _downtab[:, gear - 1]))

        # shift logic with TWAIT
        if v > up_th:
            up_timer += dt
        else:
            up_timer = 0.0
        if v < down_th:
            down_timer += dt
        else:
            down_timer = 0.0

        if up_timer >= _TWAIT and gear < 4:
            gear += 1
            up_timer = 0.0
            down_timer = 0.0
        elif down_timer >= _TWAIT and gear > 1:
            gear -= 1
            up_timer = 0.0
            down_timer = 0.0

        v_arr[i] = v
        gear_arr[i] = gear
        rpm_arr[i] = engine_rpm

    return t_sub, v_arr, gear_arr, rpm_arr


# --- Feature functions (each returns one finite Python float) ---

def mean_throttle_0_20(sig):
    "Average throttle over the first 20 s."
    t = np.asarray(sig["t"], dtype=float)
    mask = _window_mask(t, 0.0, min(20.0, float(sig.get("T", t[-1] if len(t) else 0.0))))
    if not np.any(mask):
        return 0.0
    val = float(np.mean(np.asarray(sig["throttle"], dtype=float)[mask]))
    return val

def max_throttle_0_20(sig):
    "Maximum throttle in the first 20 s (captures short high-throttle bursts that quickly accelerate)."
    t = np.asarray(sig["t"], dtype=float)
    mask = _window_mask(t, 0.0, min(20.0, float(sig.get("T", t[-1] if len(t) else 0.0))))
    if not np.any(mask):
        return 0.0
    val = float(np.max(np.asarray(sig["throttle"], dtype=float)[mask]))
    return val

def mean_brake_0_20(sig):
    "Average brake in the first 20 s; low braking makes it easier to reach 65 mph early."
    t = np.asarray(sig["t"], dtype=float)
    mask = _window_mask(t, 0.0, min(20.0, float(sig.get("T", t[-1] if len(t) else 0.0))))
    if not np.any(mask):
        return 0.0
    val = float(np.mean(np.asarray(sig["brake"], dtype=float)[mask]))
    return val

def throttle_area_0_5(sig):
    "Integrated throttle (area under throttle curve) over the first 5 s; measures initial impulse to accelerate."
    t = np.asarray(sig["t"], dtype=float)
    t1 = min(5.0, float(sig.get("T", t[-1] if len(t) else 0.0)))
    mask = _window_mask(t, 0.0, t1)
    if not np.any(mask):
        return 0.0
    th = np.asarray(sig["throttle"], dtype=float)[mask]
    tt = t[mask]
    # trapezoidal integral (throttle-seconds)
    area = float(np.trapz(th, tt))
    return area

def early_throttle_slope_0_5(sig):
    "Least-squares slope of throttle vs time over the first 5 s; rising throttle ramps tend to boost early acceleration."
    t = np.asarray(sig["t"], dtype=float)
    t1 = min(5.0, float(sig.get("T", t[-1] if len(t) else 0.0)))
    mask = _window_mask(t, 0.0, t1)
    tt = t[mask]
    if len(tt) < 2:
        return 0.0
    th = np.asarray(sig["throttle"], dtype=float)[mask]
    # slope = cov(t,th) / var(t)
    t_mean = float(np.mean(tt))
    th_mean = float(np.mean(th))
    denom = float(np.sum((tt - t_mean) ** 2))
    if denom == 0.0:
        return 0.0
    slope = float(np.sum((tt - t_mean) * (th - th_mean)) / denom)
    return slope

def predicted_max_speed_0_20(sig):
    "Predicted maximum vehicle speed in the first 20 s using a cheap longitudinal model; high values indicate potential to hit 65 mph."
    t_sub, v_arr, gear_arr, rpm_arr = _predict_speed_gear_rpm(sig, t_end=20.0)
    if v_arr.size == 0:
        return 0.0
    return float(np.max(v_arr))

def predicted_max_rpm_0_30(sig):
    "Predicted maximum engine RPM in the first 30 s using a crude gear/speed mapping; low max RPM (<3000) is required for the antecedent to hold."
    t_sub, v_arr, gear_arr, rpm_arr = _predict_speed_gear_rpm(sig, t_end=30.0)
    if rpm_arr.size == 0:
        return 0.0
    return float(np.max(rpm_arr))

def falsify_score_est(sig):
    ("Composite estimated falsification score: positive when the cheap model predict "
     "speed > 65 within 20 s while predicted max RPM over 0..30 s stays below 3000; "
     "negative otherwise.")
    # predicted max speed (0..20) and max rpm (0..30)
    t_sub20, v20, g20, r20 = _predict_speed_gear_rpm(sig, t_end=20.0)
    t_sub30, v30, g30, r30 = _predict_speed_gear_rpm(sig, t_end=30.0)
    max_speed_20 = float(np.max(v20)) if v20.size else 0.0
    max_rpm_30 = float(np.max(r30)) if r30.size else 0.0
    speed_margin = max_speed_20 - 65.0  # >0 means speed target exceeded
    rpm_margin = 3000.0 - max_rpm_30    # >0 means rpm stays below 3000

    # give a positive score only if rpm_margin positive; otherwise penalize by rpm excess
    if rpm_margin > 0:
        # normalized score roughly in mph units
        score = speed_margin
    else:
        # penalize: how far rpm is above 3000 scaled down
        penalty = (max_rpm_30 - 3000.0) / 1000.0
        score = speed_margin - penalty

    return float(score)


FEATURES = [
    {"name": "mean_throttle_0_20", "fn": mean_throttle_0_20,
     "description": "Average throttle over the first 20s; higher early throttle tends to increase speed and helps reach 65 mph."},
    {"name": "max_throttle_0_20", "fn": max_throttle_0_20,
     "description": "Peak throttle in the first 20s; short high-throttle bursts can cause rapid acceleration to 65 mph."},
    {"name": "mean_brake_0_20", "fn": mean_brake_0_20,
     "description": "Average brake over the first 20s; low braking leaves the vehicle free to accelerate toward 65 mph."},
    {"name": "throttle_area_0_5", "fn": throttle_area_0_5,
     "description": "Integrated throttle over the first 5s (throttle-seconds); measures initial impulse that drives rapid early speed gain."},
    {"name": "early_throttle_slope_0_5", "fn": early_throttle_slope_0_5,
     "description": "Slope of throttle vs time over the first 5s; a positive ramp indicates increasing throttle and earlier acceleration."},
    {"name": "predicted_max_speed_0_20", "fn": predicted_max_speed_0_20,
     "description": "Predicted maximum speed (mph) in 0..20s from a cheap longitudinal model; high predicted speeds indicate potential to violate the speed clause."},
    {"name": "predicted_max_rpm_0_30", "fn": predicted_max_rpm_0_30,
     "description": "Predicted maximum engine RPM in 0..30s from a crude gear-to-speed mapping; keeping this under 3000 is required for the antecedent to hold."},
    {"name": "falsify_score_est", "fn": falsify_score_est,
     "description": "Composite score positive when the cheap model predicts speed>65 within 20s while max RPM<3000 (indicating likely falsification), negative otherwise."}
]
