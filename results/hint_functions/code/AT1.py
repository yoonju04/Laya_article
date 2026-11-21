import numpy as np
import math

# Embedded engine torque map and workspace constants (from model workspace)
_THVEC = np.array([0, 20, 30, 40, 50, 60, 70, 80, 90, 100], dtype=float)
_NE_VEC = np.array([800, 1200, 1600, 2000, 2400, 2800, 3200, 3600, 4000, 4400, 4800], dtype=float)
_EMAP = np.array([
    [-40, -44, -49, -53, -57, -61, -65, -70, -74, -78, -82],
    [215, 117, 85, 66, 44, 29, 10, -2, -13, -22, -32],
    [245, 208, 178, 148, 122, 104, 85, 66, 48, 33, 18],
    [264, 260, 241, 219, 193, 167, 152, 133, 119, 96, 85],
    [264, 279, 282, 275, 260, 238, 223, 208, 189, 171, 152],
    [267, 290, 293, 297, 290, 275, 260, 256, 234, 212, 193],
    [267, 297, 305, 305, 305, 301, 293, 282, 267, 249, 226],
    [267, 301, 308, 312, 319, 323, 319, 316, 297, 279, 253],
    [267, 301, 312, 319, 327, 327, 327, 327, 312, 293, 267],
    [267, 301, 312, 319, 327, 334, 334, 334, 319, 305, 275]
], dtype=float)

# vehicle/workspace constants (from model workspace)
_RFD = 3.23         # final drive ratio
_RLOAD0 = 40.0      # road load constant term
_RLOAD2 = 0.02      # road load quadratic coefficient (in mph^2)
_GEAR_RATIOS = np.array([2.393, 1.450, 1.000, 0.677], dtype=float)
_TORQUE_CONVERTER_MAX = 2.232  # approx max torque ratio from converter_data first entry

# Helper utilities
def _clamp(v, lo, hi):
    return max(lo, min(hi, v))

def _time_mask(sig, tmax):
    t = np.asarray(sig.get("t", np.array([0.0])))
    return t <= tmax, t

# 1) Average throttle over 0-20s
def avg_throttle_0_20(sig):
    """Average throttle (0..100) on [0,20] s; higher sustained throttle raises acceleration and risk of >120 mph."""
    T = float(sig.get("T", float(np.asarray(sig.get("t", [0.0]))[-1]) if len(sig.get("t", [])) else 0.0))
    tmax = min(20.0, T)
    mask, t = _time_mask(sig, tmax)
    thr = np.asarray(sig.get("throttle", np.zeros_like(t)))
    if not np.any(mask):
        return 0.0
    # mean over available samples up to tmax
    val = float(np.mean(thr[mask]))
    return float(np.nan_to_num(val, nan=0.0, posinf=1e6, neginf=-1e6))

# 2) Max throttle on 0-20s
def max_throttle_0_20(sig):
    """Maximum throttle (0..100) on [0,20] s; short peaks of high throttle can quickly push speed toward 120 mph."""
    T = float(sig.get("T", float(np.asarray(sig.get("t", [0.0]))[-1]) if len(sig.get("t", [])) else 0.0))
    tmax = min(20.0, T)
    mask, t = _time_mask(sig, tmax)
    thr = np.asarray(sig.get("throttle", np.zeros_like(t)))
    if not np.any(mask):
        return 0.0
    val = float(np.max(thr[mask]))
    return float(np.nan_to_num(val, nan=0.0, posinf=1e6, neginf=-1e6))

# 3) Early throttle ramp (slope from 0 to 5 s)
def early_throttle_slope_0_5(sig):
    """Slope of throttle from t=0 to t=5s (throttle units per second); fast ramp-up increases chance of early overspeed."""
    t = np.asarray(sig.get("t", np.array([0.0])))
    thr = np.asarray(sig.get("throttle", np.zeros_like(t)))
    T = float(sig.get("T", float(t[-1]) if t.size else 0.0))
    t1 = min(5.0, T)
    # interpolate to get values at exactly 0 and t1
    try:
        v0 = float(np.interp(0.0, t, thr))
        v1 = float(np.interp(t1, t, thr))
    except Exception:
        # fallback to first two samples
        if t.size >= 2:
            v0, v1 = float(thr[0]), float(thr[1])
            t1 = float(t[1] - t[0])
        else:
            return 0.0
    denom = max(1e-8, t1 - 0.0)
    slope = (v1 - v0) / denom
    return float(np.nan_to_num(slope, nan=0.0, posinf=1e6, neginf=-1e6))

# 4) Net normalized propulsive "energy": avg throttle fraction minus weighted avg brake fraction on 0-20s
def net_throttle_minus_brake_energy_0_20(sig):
    """Average throttle fraction minus 0.8*average brake fraction on [0,20]s; high positive means sustained forward drive (promotes >120 mph)."""
    T = float(sig.get("T", float(np.asarray(sig.get("t", [0.0]))[-1]) if len(sig.get("t", [])) else 0.0))
    tmax = min(20.0, T)
    mask, t = _time_mask(sig, tmax)
    if not np.any(mask):
        return 0.0
    thr = np.asarray(sig.get("throttle", np.zeros_like(t)))[mask]
    brk = np.asarray(sig.get("brake", np.zeros_like(t)))[mask]
    tt = t[mask]
    # average (time-weighted) values via trapezoidal integration
    dur = max(1e-8, tt[-1] - tt[0]) if tt.size > 1 else tmax if tmax > 0 else 1.0
    area_thr = np.trapz(thr, tt) / dur  # units: throttle
    area_brk = np.trapz(brk, tt) / dur  # units: brake
    # normalize and combine (throttle 0..100, brake 0..325)
    thr_frac = area_thr / 100.0
    brk_frac = area_brk / 325.0
    net = thr_frac - 0.8 * brk_frac
    return float(np.nan_to_num(net, nan=0.0, posinf=1e6, neginf=-1e6))

# 5) Time with throttle >= 80 on 0-20s
def time_throttle_high_0_20(sig):
    """Total seconds with throttle >=80 in [0,20]s; long high-throttle intervals strongly increase the chance of violating speed<120."""
    T = float(sig.get("T", float(np.asarray(sig.get("t", [0.0]))[-1]) if len(sig.get("t", [])) else 0.0))
    tmax = min(20.0, T)
    mask, t = _time_mask(sig, tmax)
    thr = np.asarray(sig.get("throttle", np.zeros_like(t)))
    if not np.any(mask):
        return 0.0
    tt = t[mask]
    high_mask = thr[mask] >= 80.0
    if tt.size <= 1:
        # fallback: count samples as dt = tmax / 1
        dt = tmax if tmax > 0 else 0.0
        return float(np.sum(high_mask) * dt)
    # approximate time using trapezoidal rule on the boolean mask
    time_high = float(np.trapz(high_mask.astype(float), tt))
    return float(np.nan_to_num(time_high, nan=0.0, posinf=1e6, neginf=-1e6))

# 6) Time with brake >= 50 on 0-20s
def time_brake_high_0_20(sig):
    """Total seconds with brake >=50 in [0,20]s; braking early/long reduces speed growth and thus decreases violation risk."""
    T = float(sig.get("T", float(np.asarray(sig.get("t", [0.0]))[-1]) if len(sig.get("t", [])) else 0.0))
    tmax = min(20.0, T)
    mask, t = _time_mask(sig, tmax)
    brk = np.asarray(sig.get("brake", np.zeros_like(t)))
    if not np.any(mask):
        return 0.0
    tt = t[mask]
    high_mask = brk[mask] >= 50.0
    if tt.size <= 1:
        dt = tmax if tmax > 0 else 0.0
        return float(np.sum(high_mask) * dt)
    time_high = float(np.trapz(high_mask.astype(float), tt))
    return float(np.nan_to_num(time_high, nan=0.0, posinf=1e6, neginf=-1e6))

# 7) Predicted optimistic steady-state speed (mph) from average throttle using engine map + drivetrain gains
def predicted_ss_mph(sig):
    """Optimistic steady-state mph estimate solving [wheel_torque ≈ road_load(mph)] using average throttle and a best-case drivetrain gain; higher predicted mph near/above 120 suggests likely falsification."""
    # average throttle fraction on [0,20]
    T = float(sig.get("T", float(np.asarray(sig.get("t", [0.0]))[-1]) if len(sig.get("t", [])) else 0.0))
    tmax = min(20.0, T)
    mask, t = _time_mask(sig, tmax)
    thr = np.asarray(sig.get("throttle", np.zeros_like(t)))
    if not np.any(mask):
        avg_thr = 0.0
    else:
        avg_thr = float(np.trapz(thr[mask], t[mask]) / max(1e-8, (t[mask][-1] - t[mask][0]) if t[mask].size > 1 else tmax))
    # Interpolate engine torque for this average throttle across the NE columns and take the maximum feasible engine torque
    # (i.e., we assume engine will be at the rpm that gives most torque for that throttle)
    torque_by_ne = []
    for col in range(_EMAP.shape[1]):
        torque_by_ne.append(np.interp(avg_thr, _THVEC, _EMAP[:, col]))
    torque_by_ne = np.array(torque_by_ne, dtype=float)
    max_engine_torque = float(np.maximum(0.0, np.max(torque_by_ne)))  # clamp negative torques to zero
    # optimistic drivetrain multiplication: torque_converter_max * max_gear_ratio * final_drive
    max_gear = float(np.max(_GEAR_RATIOS))
    drivetrain_mul = _TORQUE_CONVERTER_MAX * max_gear * _RFD
    wheel_torque = max_engine_torque * drivetrain_mul
    # solve wheel_torque = rload0 + rload2 * mph^2  =>  mph = sqrt((wheel_torque - rload0)/rload2)
    available = (wheel_torque - _RLOAD0) / _RLOAD2
    if available <= 0.0:
        mph = 0.0
    else:
        mph = math.sqrt(available)
    # clamp to a reasonable ceiling to avoid extreme outliers
    mph = _clamp(mph, 0.0, 2000.0)
    return float(np.nan_to_num(mph, nan=0.0, posinf=1e6, neginf=-1e6))

# 8) Initial control-point throttle slope (first two CPs)
def throttle_cp_initial_slope(sig):
    """Slope between the first two throttle control points (throttle units per second); captures early design choices in CPs that influence early acceleration."""
    cp = sig.get("cp", {}).get("throttle", None)
    if cp is not None and "times" in cp and "values" in cp and len(cp["times"]) >= 2:
        times = np.asarray(cp["times"], dtype=float)
        vals = np.asarray(cp["values"], dtype=float)
        dt = float(times[1] - times[0]) if (times[1] - times[0]) != 0 else 1e-6
        slope = float((vals[1] - vals[0]) / dt)
        return float(np.nan_to_num(slope, nan=0.0, posinf=1e6, neginf=-1e6))
    # fallback: use first two samples of the time series
    t = np.asarray(sig.get("t", np.array([0.0])))
    thr = np.asarray(sig.get("throttle", np.zeros_like(t)))
    if t.size >= 2:
        dt = float(t[1] - t[0]) if (t[1] - t[0]) != 0 else 1e-6
        slope = float((thr[1] - thr[0]) / dt)
        return float(np.nan_to_num(slope, nan=0.0, posinf=1e6, neginf=-1e6))
    return 0.0

# Exported FEATURES list (exactly 8 entries)
FEATURES = [
    {"name": "avg_throttle_0_20", "fn": avg_throttle_0_20, "description": "Average throttle over 0-20s; higher sustained throttle increases acceleration and likelihood of exceeding 120 mph."},
    {"name": "max_throttle_0_20", "fn": max_throttle_0_20, "description": "Maximum throttle in 0-20s; short high-throttle peaks can quickly raise speed toward the 120 mph threshold."},
    {"name": "early_throttle_slope_0_5", "fn": early_throttle_slope_0_5, "description": "Throttle slope from 0 to 5s; fast early ramp-ups drive quick acceleration and increase falsification risk."},
    {"name": "net_throttle_minus_brake_energy_0_20", "fn": net_throttle_minus_brake_energy_0_20, "description": "Time-averaged throttle fraction minus 0.8*brake fraction on 0-20s; positive values indicate net forward drive that promotes overspeed."},
    {"name": "time_throttle_high_0_20", "fn": time_throttle_high_0_20, "description": "Total seconds with throttle >=80 in 0-20s; long intervals of high throttle strongly correlate with reaching high speeds."},
    {"name": "time_brake_high_0_20", "fn": time_brake_high_0_20, "description": "Total seconds with brake >=50 in 0-20s; extended braking reduces speed growth and thus reduces violation likelihood."},
    {"name": "predicted_ss_mph", "fn": predicted_ss_mph, "description": "Optimistic steady-state mph estimate (from engine map and best-case drivetrain gain) using average throttle; if near/above 120 it indicates likely falsification."},
    {"name": "throttle_cp_initial_slope", "fn": throttle_cp_initial_slope, "description": "Slope between the first two throttle control points; captures the initial commanded acceleration behavior which strongly affects early speed."},
]
