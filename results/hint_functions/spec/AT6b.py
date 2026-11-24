import numpy as np
import math

# Small helper: simple 1D vehicle integrator (m/s). Uses only sig["t"], sig["throttle"], sig["brake"].
def _predict_speed_mps(sig, horizon):
    t = np.asarray(sig["t"])
    throttle = np.asarray(sig["throttle"])
    brake = np.asarray(sig["brake"])
    # ensure horizon not beyond available time grid
    idx_end = int(np.searchsorted(t, horizon, side="right"))
    idx_end = min(max(idx_end, 1), len(t))  # at least one sample
    throttle_seg = throttle[:idx_end]
    brake_seg = brake[:idx_end]
    # time step (uniform grid per problem statement)
    if idx_end > 1:
        dt = float(t[1] - t[0])
    else:
        # fallback
        dt = float(sig.get("T", 50.0) / max(1, len(t) - 1))
    # simple vehicle parameters (crude approximations only)
    m = 1500.0         # vehicle mass (kg)
    k_throttle = 80.0  # N per throttle unit
    k_brake = 40.0     # N per brake unit
    c_drag = 0.3       # drag coefficient for v^2 term (N / (m/s)^2)
    c_rr = 150.0       # rolling resistance (N)
    n = idx_end
    v = np.zeros(n, dtype=float)  # speed in m/s
    # forward Euler integration
    for i in range(1, n):
        F_th = k_throttle * float(throttle_seg[i])
        F_br = k_brake * float(brake_seg[i])
        F_drag = c_drag * (v[i - 1] ** 2)
        a = (F_th - F_br - F_drag - c_rr) / m
        v_new = v[i - 1] + a * dt
        if v_new < 0.0:
            v_new = 0.0
        v[i] = v_new
    return v

# helper to convert m/s to mph
_MS_TO_MPH = 2.2369362920544

def mean_throttle_0_8(sig):
    """Average throttle over t in [0,8] seconds; early sustained throttle raises speed quickly and thus risk."""
    t = np.asarray(sig["t"])
    throttle = np.asarray(sig["throttle"])
    mask = t <= 8.0
    if not np.any(mask):
        return 0.0
    val = float(np.mean(throttle[mask]))
    return float(np.nan_to_num(val, nan=0.0, posinf=1e6, neginf=-1e6))

def max_throttle_0_2(sig):
    """Maximum throttle in the first 2 seconds; strong early spikes can push speed above 50 mph quickly."""
    t = np.asarray(sig["t"])
    throttle = np.asarray(sig["throttle"])
    mask = t <= 2.0
    if not np.any(mask):
        return 0.0
    val = float(np.max(throttle[mask]))
    return float(np.nan_to_num(val, nan=0.0, posinf=1e6, neginf=-1e6))

def frac_throttle_ge_80_0_8(sig):
    """Fraction of time in [0,8] where throttle >= 80; sustained high throttle increases likelihood of overspeed."""
    t = np.asarray(sig["t"])
    throttle = np.asarray(sig["throttle"])
    mask = t <= 8.0
    if not np.any(mask):
        return 0.0
    frac = float(np.mean((throttle[mask] >= 80.0).astype(float)))
    return float(np.nan_to_num(frac, nan=0.0, posinf=1.0, neginf=0.0))

def frac_brake_gt_10_0_8(sig):
    """Fraction of time in [0,8] where brake > 10; early braking reduces speed rise and lowers falsification chance."""
    t = np.asarray(sig["t"])
    brake = np.asarray(sig["brake"])
    mask = t <= 8.0
    if not np.any(mask):
        return 0.0
    frac = float(np.mean((brake[mask] > 10.0).astype(float)))
    return float(np.nan_to_num(frac, nan=0.0, posinf=1.0, neginf=0.0))

def predicted_peak_speed_mph_0_8_est(sig):
    """Predicted peak speed (mph) in the first 8s using a crude vehicle integrator from throttle/brake; directly relates to violating the speed bound."""
    v_mps = _predict_speed_mps(sig, horizon=8.0)
    peak_mph = float(np.max(v_mps) * _MS_TO_MPH)
    return float(np.nan_to_num(peak_mph, nan=0.0, posinf=1e6, neginf=-1e6))

def predicted_max_rpm_lowgear_0_30_est(sig):
    """Predicted max engine RPM in [0,30] assuming a low (first) gear ratio; if even this exceeds 3000, antecedent (rpm<3000) is unlikely."""
    v_mps = _predict_speed_mps(sig, horizon=30.0)
    # engine rpm approximation: wheel_rpm = v / (2*pi*r) * 60; engine = wheel_rpm * gear_ratio * final_drive
    r_wheel = 0.34
    final_drive = 3.9
    gear_ratio_low = 3.8
    wheel_rpm = (v_mps / (2.0 * math.pi * r_wheel)) * 60.0
    engine_rpm = wheel_rpm * gear_ratio_low * final_drive
    peak = float(np.max(engine_rpm))
    return float(np.nan_to_num(peak, nan=0.0, posinf=1e7, neginf=0.0))

def predicted_max_rpm_highgear_0_30_est(sig):
    """Predicted max engine RPM in [0,30] assuming a high (fifth) gear ratio; if this stays below 3000 the antecedent is plausible."""
    v_mps = _predict_speed_mps(sig, horizon=30.0)
    r_wheel = 0.34
    final_drive = 3.9
    gear_ratio_high = 0.77
    wheel_rpm = (v_mps / (2.0 * math.pi * r_wheel)) * 60.0
    engine_rpm = wheel_rpm * gear_ratio_high * final_drive
    peak = float(np.max(engine_rpm))
    return float(np.nan_to_num(peak, nan=0.0, posinf=1e7, neginf=0.0))

def max_throttle_slope_0_8(sig):
    """Maximum throttle slope (units per second) in [0,8]; abrupt increases can boost speed quickly while rpm may lag."""
    t = np.asarray(sig["t"])
    throttle = np.asarray(sig["throttle"])
    mask = t <= 8.0
    idx = np.nonzero(mask)[0]
    if idx.size <= 1:
        return 0.0
    dt = float(t[1] - t[0]) if len(t) > 1 else 0.05
    seg = throttle[idx]
    slopes = np.abs(np.diff(seg) / dt)
    val = float(np.max(slopes)) if slopes.size > 0 else 0.0
    return float(np.nan_to_num(val, nan=0.0, posinf=1e6, neginf=0.0))

FEATURES = [
    {"name": "mean_throttle_0_8", "fn": mean_throttle_0_8, "description": "Average throttle over the first 8s; early sustained throttle raises speed quickly and thus risk."},
    {"name": "max_throttle_0_2", "fn": max_throttle_0_2, "description": "Maximum throttle in the first 2 seconds; strong early spikes can push speed above 50 mph quickly."},
    {"name": "frac_throttle_ge_80_0_8", "fn": frac_throttle_ge_80_0_8, "description": "Fraction of time in [0,8] where throttle >= 80, indicating sustained hard acceleration increasing overspeed risk."},
    {"name": "frac_brake_gt_10_0_8", "fn": frac_brake_gt_10_0_8, "description": "Fraction of time in [0,8] where brake > 10, representing early braking that prevents reaching 50 mph."},
    {"name": "predicted_peak_speed_mph_0_8_est", "fn": predicted_peak_speed_mph_0_8_est, "description": "Predicted peak vehicle speed (mph) in first 8s from a simple physics integrator using throttle/brake; directly relates to violating the speed bound."},
    {"name": "predicted_max_rpm_lowgear_0_30_est", "fn": predicted_max_rpm_lowgear_0_30_est, "description": "Predicted maximum engine RPM in first 30s assuming a low (aggressive) gear, estimating whether rpm would exceed 3000 (falsification antecedent)."},
    {"name": "predicted_max_rpm_highgear_0_30_est", "fn": predicted_max_rpm_highgear_0_30_est, "description": "Predicted maximum engine RPM in first 30s assuming a high (fuel-efficient) gear, estimating whether rpm stays below 3000 (needed for violation)."},
    {"name": "max_throttle_slope_0_8", "fn": max_throttle_slope_0_8, "description": "Maximum throttle time derivative in first 8s; abrupt throttle may cause fast speed increase while rpm lags, helping violation."},
]
