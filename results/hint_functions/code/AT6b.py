import numpy as np
import math

# Feature functions operating only on the input signal dictionary `sig`.
# Each function must be fast and use only numpy/math and the data in `sig`.

def max_throttle_0_8(sig):
    """
    Max throttle in the first 8 seconds; large early throttle makes fast early acceleration (helps reach high speed by 8s).
    """
    t = np.asarray(sig["t"])
    thr = np.asarray(sig["throttle"])
    T = float(sig.get("T", t[-1] if t.size else 0.0))
    end = min(8.0, T)
    mask = t <= end
    if mask.any():
        return float(np.max(thr[mask]))
    # fallback
    return float(np.max(thr)) if thr.size else 0.0

def mean_brake_0_8(sig):
    """
    Mean brake in the first 8 seconds; low braking early makes it easier to reach high speed quickly.
    """
    t = np.asarray(sig["t"])
    br = np.asarray(sig["brake"])
    T = float(sig.get("T", t[-1] if t.size else 0.0))
    end = min(8.0, T)
    mask = t <= end
    if mask.any():
        return float(np.mean(br[mask]))
    return float(np.mean(br)) if br.size else 0.0

def throttle_slope_0_3(sig):
    """
    Early throttle ramp (slope from 0 to 3s): a large positive ramp indicates aggressive throttle application that speeds the vehicle.
    """
    t = np.asarray(sig["t"])
    thr = np.asarray(sig["throttle"])
    T = float(sig.get("T", t[-1] if t.size else 0.0))
    end = min(3.0, T)
    if t.size == 0 or thr.size == 0:
        return 0.0
    thr0 = float(np.interp(0.0, t, thr))
    thr_end = float(np.interp(end, t, thr))
    dt = max(1e-6, end - 0.0)
    return float((thr_end - thr0) / dt)

def throttle_area_0_8(sig):
    """
    Time-integral (area) of throttle over [0,8] (approximate early throttle effort); larger area -> more early energy to accelerate.
    """
    t = np.asarray(sig["t"])
    thr = np.asarray(sig["throttle"])
    T = float(sig.get("T", t[-1] if t.size else 0.0))
    end = min(8.0, T)
    mask = t <= end
    if t.size < 2 or not mask.any():
        return 0.0
    tsel = t[mask]
    thrsel = thr[mask]
    if tsel.size < 2:
        # degenerate: approximate as throttle*duration
        return float(thrsel[0] * (end - 0.0))
    area = float(np.trapz(thrsel, tsel))
    return area

def frac_thr_below_20_0_4(sig):
    """
    Fraction of time in [0,4] where throttle < 20; high fraction suggests an early low-throttle window (favors upshifts to higher gear and lower rpm).
    """
    t = np.asarray(sig["t"])
    thr = np.asarray(sig["throttle"])
    T = float(sig.get("T", t[-1] if t.size else 0.0))
    end = min(4.0, T)
    mask = t <= end
    if not mask.any():
        return 0.0
    sel = thr[mask]
    return float(np.mean(sel < 20.0))

def thr_cp_early_late_ratio(sig):
    """
    Ratio of early-to-late throttle control-point means (early cp mean / late cp mean); small values indicate low early throttle followed by higher late throttle (pattern that can produce upshift then rapid acceleration).
    """
    cp = sig.get("cp", {}) or {}
    thr_cp = cp.get("throttle", {}) or {}
    vals = thr_cp.get("values", None)
    # fallback to sample-based partition if cp not available
    if vals is None:
        thr = np.asarray(sig["throttle"])
        t = np.asarray(sig["t"])
        if t.size == 0:
            return 0.0
        mid = 2.0  # use 0-2s vs 2-8s style partition for samples
        first_mask = t <= min(2.0, float(sig.get("T", t[-1])))
        second_mask = (t > min(2.0, float(sig.get("T", t[-1]))) ) & (t <= min(8.0, float(sig.get("T", t[-1]))))
        early_mean = float(np.mean(thr[first_mask])) if first_mask.any() else 0.0
        late_mean = float(np.mean(thr[second_mask])) if second_mask.any() else (early_mean + 1e-6)
        return float(early_mean / (late_mean + 1e-6))
    vals = np.asarray(vals, dtype=float)
    n = vals.size
    if n == 0:
        return 0.0
    k = max(1, n // 3)
    early = float(np.mean(vals[:k]))
    late = float(np.mean(vals[-k:])) if n >= k else float(np.mean(vals))
    return float(early / (late + 1e-6))

def min_brake_cp(sig):
    """
    Minimum brake control-point value (coarse indicator of whether braking is ever applied); very low/minimal brake makes high early speed more likely.
    """
    cp = sig.get("cp", {}) or {}
    br_cp = cp.get("brake", {}) or {}
    vals = br_cp.get("values", None)
    if vals is not None:
        vals = np.asarray(vals, dtype=float)
        if vals.size:
            return float(np.min(vals))
    # fallback to sampled brake
    br = np.asarray(sig["brake"])
    if br.size:
        return float(np.min(br))
    return 0.0

def estimated_speed_8s(sig):
    """
    Crude forward kinematic estimate of speed at 8s using a simple acceleration model (a = A*throttle - B*brake - C*v^2) integrated over [0,8];
    higher estimated speed by 8s increases chance of violating the speed clause while rpm stays low.
    """
    t = np.asarray(sig["t"])
    thr = np.asarray(sig["throttle"])
    br = np.asarray(sig["brake"])
    if t.size == 0 or thr.size == 0 or br.size == 0:
        return 0.0
    T = float(sig.get("T", t[-1]))
    end = min(8.0, T)
    mask = t <= end
    tsel = t[mask]
    thrsel = thr[mask]
    brsel = br[mask]
    if tsel.size < 2:
        return 0.0
    # simple tuned constants (units: mph/s per input-unit and mph-squared drag)
    A = 0.075   # mph per second per throttle unit
    B = 0.06    # mph per second per brake unit
    C = 0.002   # drag coefficient (mph/s per (mph^2))
    v = 0.0
    dt = np.diff(tsel)
    # integrate with Euler using values at the start of each subinterval
    for dti, ti in enumerate(dt):
        thr_i = float(thrsel[dti])
        br_i = float(brsel[dti])
        acc = A * thr_i - B * br_i - C * (v * v)
        v = v + acc * float(ti)
        # enforce non-negative speed
        if v < 0.0:
            v = 0.0
    return float(v)

FEATURES = [
    {"name": "max_throttle_0_8", "fn": max_throttle_0_8, "description": "Max throttle in the first 8 seconds; large early throttle makes fast early acceleration (helps reach high speed by 8s)."},
    {"name": "mean_brake_0_8", "fn": mean_brake_0_8, "description": "Mean brake in the first 8 seconds; low braking early makes it easier to reach high speed quickly."},
    {"name": "throttle_slope_0_3", "fn": throttle_slope_0_3, "description": "Early throttle ramp (slope from 0 to 3s): a large positive ramp indicates aggressive throttle application that speeds the vehicle."},
    {"name": "throttle_area_0_8", "fn": throttle_area_0_8, "description": "Time-integral (area) of throttle over [0,8] (approximate early throttle effort); larger area -> more early energy to accelerate."},
    {"name": "frac_thr_below_20_0_4", "fn": frac_thr_below_20_0_4, "description": "Fraction of time in [0,4] where throttle < 20; high fraction suggests an early low-throttle window (favors upshifts to higher gear and lower rpm)."},
    {"name": "thr_cp_early_late_ratio", "fn": thr_cp_early_late_ratio, "description": "Ratio of early-to-late throttle control-point means (early cp mean / late cp mean); small values indicate low early throttle followed by higher late throttle (pattern that can produce upshift then rapid acceleration)."},
    {"name": "min_brake_cp", "fn": min_brake_cp, "description": "Minimum brake control-point value (coarse indicator of whether braking is ever applied); very low/minimal brake makes high early speed more likely."},
    {"name": "estimated_speed_8s", "fn": estimated_speed_8s, "description": "Crude forward kinematic estimate of speed at 8s using a simple acceleration model; higher estimated speed by 8s increases chance of violating the speed clause while rpm stays low."},
]
