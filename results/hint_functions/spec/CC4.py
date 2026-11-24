import numpy as np
import math

def _safe_float(x, default=0.0):
    try:
        f = float(x)
    except Exception:
        return float(default)
    if not math.isfinite(f):
        return float(default)
    return f

def mean_net_input(sig):
    """
    Average net command (throttle - brake) over the horizon; sustained negative average suggests prolonged deceleration
    that tends to reduce inter-vehicle spacing and thus increases the chance that y5-y4 < 8.
    """
    throttle = np.asarray(sig.get("throttle", []), dtype=float)
    brake = np.asarray(sig.get("brake", []), dtype=float)
    if throttle.size == 0 or brake.size == 0:
        return 0.0
    net = throttle - brake
    return _safe_float(np.mean(net))

def min_5s_rolling_mean_net(sig):
    """
    Minimum 5-second moving average of (throttle - brake); a very low value indicates sustained braking windows
    that are likely to compress the platoon and cause the y5-y4 gap to drop below 8 for several seconds.
    """
    t = np.asarray(sig.get("t", []), dtype=float)
    throttle = np.asarray(sig.get("throttle", []), dtype=float)
    brake = np.asarray(sig.get("brake", []), dtype=float)
    if throttle.size == 0 or brake.size == 0 or t.size == 0:
        return 0.0
    net = throttle - brake
    # estimate dt from timestamps (fall back to horizon if necessary)
    if t.size >= 2:
        dt = float(t[1] - t[0])
        if dt <= 0 or not math.isfinite(dt):
            dt = max(0.05, float(sig.get("T", 100.0)) / max(1, t.size))
    else:
        dt = max(0.05, float(sig.get("T", 100.0)) / max(1, t.size))
    win_n = max(1, int(round(5.0 / dt)))
    if net.size < win_n:
        # no full 5s window: use overall mean
        return _safe_float(np.mean(net))
    kernel = np.ones(win_n, dtype=float) / float(win_n)
    rolling = np.convolve(net, kernel, mode="valid")
    return _safe_float(np.min(rolling))

def max_brake_level(sig):
    """
    Maximum brake command observed; large peak braking events are likely to close gaps in the platoon and increase
    the risk that y5-y4 cannot reach 8 for a continuous 5-second interval.
    """
    brake = np.asarray(sig.get("brake", []), dtype=float)
    if brake.size == 0:
        return 0.0
    return _safe_float(np.max(brake))

def brake_spike_count(sig):
    """
    Number of braking events (rising edges where brake crosses a moderate threshold); frequent or repeated braking
    makes it harder to maintain a continuous 5s interval with gap >= 8.
    """
    brake = np.asarray(sig.get("brake", []), dtype=float)
    if brake.size < 2:
        return 0.0
    # threshold: moderate braking
    threshold = 0.5
    above = brake > threshold
    # count rising edges
    edges = np.logical_and(above[1:], np.logical_not(above[:-1]))
    return _safe_float(int(np.sum(edges)))

def throttle_derivative_std(sig):
    """
    Standard deviation of the time derivative of throttle (roughness/jerk proxy); large throttle jerk indicates aggressive
    speed changes that can destabilize spacing and reduce the chance of a sustained >=8 gap for 5s.
    """
    t = np.asarray(sig.get("t", []), dtype=float)
    throttle = np.asarray(sig.get("throttle", []), dtype=float)
    if throttle.size == 0 or t.size == 0:
        return 0.0
    if t.size >= 2:
        dt = float(t[1] - t[0])
        if dt <= 0 or not math.isfinite(dt):
            dt = max(1e-3, float(sig.get("T", 100.0)) / max(1, t.size))
    else:
        dt = max(1e-3, float(sig.get("T", 100.0)) / max(1, t.size))
    dth = np.gradient(throttle, dt)
    return _safe_float(np.std(dth))

def late_throttle_mean_65_95(sig):
    """
    Mean throttle in the time window [65,95] s (clipped to available horizon); the requirement forces a 5s gap
    within 30s after times up to 65s, so throttle behaviour in this window helps determine if the gap can open.
    """
    t = np.asarray(sig.get("t", []), dtype=float)
    throttle = np.asarray(sig.get("throttle", []), dtype=float)
    if throttle.size == 0 or t.size == 0:
        return 0.0
    t0 = 65.0
    t1 = min(95.0, float(sig.get("T", np.max(t) if t.size else 95.0)))
    mask = np.logical_and(t >= t0, t <= t1)
    if np.any(mask):
        return _safe_float(np.mean(throttle[mask]))
    # fallback to mean over whole horizon
    return _safe_float(np.mean(throttle))

def cp_max_jump(sig):
    """
    Maximum absolute jump between consecutive control points (for throttle or brake); very abrupt CP jumps
    create sudden accelerations/decelerations that can either close or open gaps quickly and thus strongly affect
    whether a continuous 5s gap >=8 exists.
    """
    cp = sig.get("cp", {})
    max_jump = 0.0
    for name in ("throttle", "brake"):
        entry = cp.get(name, {})
        vals = np.asarray(entry.get("values", []), dtype=float)
        if vals.size >= 2:
            diffs = np.abs(np.diff(vals))
            max_jump = max(max_jump, float(np.max(diffs)))
    return _safe_float(max_jump)

def net_negative_fraction(sig):
    """
    Fraction of time where (throttle - brake) < 0; a large fraction means the system spends long periods decelerating,
    which tends to reduce inter-vehicle gaps and increases the chance of violating the y5-y4 >= 8 requirement.
    """
    throttle = np.asarray(sig.get("throttle", []), dtype=float)
    brake = np.asarray(sig.get("brake", []), dtype=float)
    if throttle.size == 0 or brake.size == 0:
        return 0.0
    net = throttle - brake
    frac = float(np.mean(net < 0.0))
    return _safe_float(frac)

FEATURES = [
    {"name": "mean_net_input", "fn": mean_net_input,
     "description": "Average net command (throttle-brake) over the horizon; sustained negative mean suggests deceleration that can reduce spacing and risk violating y5-y4>=8."},

    {"name": "min_5s_rolling_mean_net", "fn": min_5s_rolling_mean_net,
     "description": "Minimum 5-second moving average of (throttle-brake); deep sustained braking windows are likely to compress the platoon and cause y5-y4 < 8."},

    {"name": "max_brake_level", "fn": max_brake_level,
     "description": "Maximum brake level commanded; large brake peaks can cause platoon compression and increase the chance that the required gap is not achieved."},

    {"name": "brake_spike_count", "fn": brake_spike_count,
     "description": "Number of braking events (rising edges above a moderate threshold); frequent braking increases the likelihood of losing a continuous 5s interval with gap >= 8."},

    {"name": "throttle_derivative_std", "fn": throttle_derivative_std,
     "description": "Standard deviation of the throttle derivative (jerk proxy); aggressive/jerky throttle changes can destabilize spacing and reduce the chance of a sustained gap >= 8."},

    {"name": "late_throttle_mean_65_95", "fn": late_throttle_mean_65_95,
     "description": "Mean throttle between 65 and 95 s (critical because the requirement requires a 5s gap within 30s after times up to 65s); higher throttle here helps open gaps."},

    {"name": "cp_max_jump", "fn": cp_max_jump,
     "description": "Largest jump between consecutive control points for throttle/brake; abrupt CP changes produce sudden accelerations/decelerations that strongly affect gap formation."},

    {"name": "net_negative_fraction", "fn": net_negative_fraction,
     "description": "Fraction of time where throttle < brake (net deceleration); long deceleration periods tend to shrink inter-vehicle gaps and increase falsification risk."},
]
