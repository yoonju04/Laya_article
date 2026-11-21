import numpy as np
import math

# Helper: very cheap Euler integration of a simple longitudinal model (m/s)
def _simulate_speed_mps(sig, end_time=None, amax=3.0, bmax=8.0, drag=0.03, wheel_r=0.30):
    """
    Crude forward Euler integration of: a = (throttle/100)*amax - (brake/325)*bmax - drag*v
    Returns (t_sim, speed_mps) where t_sim is the subset of sig["t"] used (includes one sample after end_time
    when end_time is provided so interpolation/bracketing is possible).
    """
    t = np.asarray(sig.get("t", np.array([], dtype=float)), dtype=float)
    throttle = np.asarray(sig.get("throttle", np.array([], dtype=float)), dtype=float)
    brake = np.asarray(sig.get("brake", np.array([], dtype=float)), dtype=float)
    n = t.size
    if n == 0:
        return t, np.array([], dtype=float)
    # choose simulation window to include one sample after end_time (for interpolation), if requested
    if end_time is None:
        t_sim = t
        thr_sim = throttle
        brk_sim = brake
    else:
        idx = int(np.searchsorted(t, end_time, side='right'))  # first index > end_time
        # include that index if possible to bracket end_time for interpolation
        end_idx = min(n, idx + 1)
        # ensure at least 2 points for integration
        end_idx = max(end_idx, min(2, n))
        t_sim = t[:end_idx]
        thr_sim = throttle[:end_idx]
        brk_sim = brake[:end_idx]

    m = t_sim.size
    speed = np.zeros(m, dtype=float)  # m/s
    if m <= 1:
        return t_sim, speed
    for i in range(1, m):
        dt = float(t_sim[i] - t_sim[i - 1])
        if dt <= 0.0:
            dt = 1e-6
        acc = (float(thr_sim[i]) / 100.0) * amax - (float(brk_sim[i]) / 325.0) * bmax - drag * speed[i - 1]
        speed[i] = max(0.0, speed[i - 1] + acc * dt)
    return t_sim, speed


# Feature 1: average throttle in first 20 seconds
def avg_throttle_0_20(sig):
    t = np.asarray(sig.get("t", np.array([], dtype=float)), dtype=float)
    thr = np.asarray(sig.get("throttle", np.array([], dtype=float)), dtype=float)
    if t.size == 0 or thr.size == 0:
        return 0.0
    mask = t <= 20.0
    if not np.any(mask):
        vals = thr
    else:
        vals = thr[mask]
    return float(np.mean(vals)) if vals.size else 0.0


# Feature 2: maximum throttle in first 20 seconds
def max_throttle_0_20(sig):
    t = np.asarray(sig.get("t", np.array([], dtype=float)), dtype=float)
    thr = np.asarray(sig.get("throttle", np.array([], dtype=float)), dtype=float)
    if t.size == 0 or thr.size == 0:
        return 0.0
    mask = t <= 20.0
    vals = thr[mask] if np.any(mask) else thr
    return float(np.max(vals)) if vals.size else 0.0


# Feature 3: net normalized input integral (throttle/100 - brake/325) over first 20s
def net_input_integral_0_20(sig):
    t = np.asarray(sig.get("t", np.array([], dtype=float)), dtype=float)
    thr = np.asarray(sig.get("throttle", np.array([], dtype=float)), dtype=float) / 100.0
    brk = np.asarray(sig.get("brake", np.array([], dtype=float)), dtype=float) / 325.0
    if t.size == 0:
        return 0.0
    mask = t <= 20.0
    if not np.any(mask):
        t_sel = t
        val = thr - brk
    else:
        t_sel = t[mask]
        val = (thr - brk)[mask]
    if t_sel.size < 2:
        return float(np.sum(val) * (t_sel[0] if t_sel.size == 1 else 0.0))
    integral = float(np.trapz(val, t_sel))
    return integral


# Feature 4: predicted maximum speed (mph) in [0,20] using the crude dynamics
def predicted_max_speed_0_20_mph(sig):
    t_sim, speed_mps = _simulate_speed_mps(sig, end_time=20.0)
    if speed_mps.size == 0:
        return 0.0
    speed_mph = speed_mps * 2.2369362920544  # m/s -> mph
    return float(np.max(speed_mph))


# Feature 5: predicted speed at t=20 (mph) minus 65 (positive suggests exceeding the threshold)
def predicted_speed20_minus_65(sig):
    t_sim, speed_mps = _simulate_speed_mps(sig, end_time=20.0)
    if t_sim.size == 0:
        return -65.0
    speed_mph = speed_mps * 2.2369362920544
    # interpolation ensures a reasonable value at exactly 20s
    sp20 = float(np.interp(20.0, t_sim, speed_mph))
    return float(sp20 - 65.0)


# Feature 6: predicted RPM margin for a "high-gear" assumption over [0,30]: 3000 - max(predicted_rpm)
def rpm_margin_highgear_0_30(sig):
    # assumptions: wheel radius and a low overall gear multiplier (high gear)
    wheel_r = 0.30  # meters
    gear_mult = 1.0  # low ratio -> low engine rpm for a given wheel speed
    idle_rpm = 700.0
    t_sim, speed_mps = _simulate_speed_mps(sig, end_time=30.0)
    if speed_mps.size == 0:
        return 3000.0 - idle_rpm
    # wheel revolutions per minute
    wheel_rpm = (speed_mps / (2.0 * math.pi * wheel_r)) * 60.0
    engine_rpm = wheel_rpm * gear_mult + idle_rpm
    max_rpm = float(np.max(engine_rpm))
    margin = 3000.0 - max_rpm
    return float(margin)


# Feature 7: RMS of throttle derivative (units per second) in first 20s -- measures aggressiveness/jerkiness
def throttle_derivative_rms_0_20(sig):
    t = np.asarray(sig.get("t", np.array([], dtype=float)), dtype=float)
    thr = np.asarray(sig.get("throttle", np.array([], dtype=float)), dtype=float)
    if t.size < 2 or thr.size < 2:
        return 0.0
    idx_end = int(np.searchsorted(t, 20.0, side='right'))
    idx_end = max(2, min(t.size, idx_end))  # at least two points
    t_seg = t[:idx_end]
    thr_seg = thr[:idx_end]
    dt = np.diff(t_seg)
    # guard against zero dt
    dt[dt <= 0.0] = 1e-6
    deriv = np.diff(thr_seg) / dt
    if deriv.size == 0:
        return 0.0
    rms = float(math.sqrt(np.mean(np.square(deriv))))
    return rms


# Feature 8: initial slope from the throttle control points (first segment) [units per second]
def throttle_cp_initial_slope(sig):
    cp = sig.get("cp", {}) or {}
    throttle_cp = cp.get("throttle", {}) or {}
    times = np.asarray(throttle_cp.get("times", []), dtype=float)
    values = np.asarray(throttle_cp.get("values", []), dtype=float)
    if times.size >= 2 and values.size >= 2:
        dt = float(times[1] - times[0])
        if dt == 0.0:
            return 0.0
        slope = float((values[1] - values[0]) / dt)
        return slope
    # fallback to sample-based initial slope
    t = np.asarray(sig.get("t", np.array([], dtype=float)), dtype=float)
    thr = np.asarray(sig.get("throttle", np.array([], dtype=float)), dtype=float)
    if t.size >= 2 and thr.size >= 2:
        dt = float(t[1] - t[0])
        if dt == 0.0:
            return 0.0
        return float((thr[1] - thr[0]) / dt)
    return 0.0


FEATURES = [
    {
        "name": "avg_throttle_0_20",
        "fn": avg_throttle_0_20,
        "description": "Average throttle over the first 20s; higher sustained throttle makes exceeding the 65 mph speed bound more likely."
    },
    {
        "name": "max_throttle_0_20",
        "fn": max_throttle_0_20,
        "description": "Maximum throttle during the first 20s; strong peaks early can rapidly increase speed and help falsify the speed requirement."
    },
    {
        "name": "net_input_integral_0_20",
        "fn": net_input_integral_0_20,
        "description": "Time integral of (throttle/100 - brake/325) over 0–20s as a crude net-acceleration budget; large positive values indicate sustained net propulsion."
    },
    {
        "name": "predicted_max_speed_0_20_mph",
        "fn": predicted_max_speed_0_20_mph,
        "description": "Predicted maximum vehicle speed (mph) in the first 20s from a cheap longitudinal model; directly indicates potential violation of the speed clause."
    },
    {
        "name": "predicted_speed20_minus_65",
        "fn": predicted_speed20_minus_65,
        "description": "Predicted speed at t=20s minus 65 mph (positive means predicted exceedance); a direct proxy for violating the speed subformula."
    },
    {
        "name": "rpm_margin_highgear_0_30",
        "fn": rpm_margin_highgear_0_30,
        "description": "Margin (3000 - predicted max engine RPM) over 0–30s assuming a high gear (low gear ratio); positive values suggest the rpm antecedent (rpm<3000) could hold while speed rises."
    },
    {
        "name": "throttle_derivative_rms_0_20",
        "fn": throttle_derivative_rms_0_20,
        "description": "RMS of throttle derivative in the first 20s; high values mean aggressive/jerky throttle which can cause transient behavior (helpful or harmful to falsification) and indicates bursty inputs."
    },
    {
        "name": "throttle_cp_initial_slope",
        "fn": throttle_cp_initial_slope,
        "description": "Initial slope of the throttle control points (first segment); steep initial throttle increases accelerate the vehicle early and are relevant for reaching 65 mph before 20s."
    }
]
