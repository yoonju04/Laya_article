import numpy as np
import math

# Constants taken from the model workspace (kept here for inexpensive lookups)
_UPTH = np.array([0.0, 25.0, 35.0, 50.0, 90.0, 100.0], dtype=float)
_UPTAB = np.array([
    [10.0,  30.0,  50.0, 1e6],
    [10.0,  30.0,  50.0, 1e6],
    [15.0,  30.0,  50.0, 1e6],
    [23.0,  41.0,  60.0, 1e6],
    [40.0,  70.0, 100.0, 1e6],
    [40.0,  70.0, 100.0, 1e6],
], dtype=float)
_DOWNTH = np.array([0.0, 5.0, 40.0, 50.0, 90.0, 100.0], dtype=float)
_DOWNTAB = np.array([
    [0.0,  5.0, 20.0, 35.0],
    [0.0,  5.0, 20.0, 35.0],
    [0.0,  5.0, 25.0, 40.0],
    [0.0,  5.0, 30.0, 50.0],
    [0.0, 30.0, 50.0, 80.0],
    [0.0, 30.0, 50.0, 80.0],
], dtype=float)
_TWAIT = 2.0  # Shift logic waiting time (from model workspace)


# --- Helper functions (internal, fast) ---
def _slice_window(sig, tmax=30.0):
    """Return (t, throttle, brake) clipped to [0, min(sig['T'], tmax)]."""
    t_all = np.asarray(sig.get("t", np.array([]), dtype=float))
    T = float(sig.get("T", float(np.nan)))
    if t_all.size == 0:
        return t_all, np.asarray(sig.get("throttle", np.array([]), dtype=float)), np.asarray(sig.get("brake", np.array([]), dtype=float))
    t_limit = min(tmax, T)
    mask = t_all <= t_limit
    if not np.any(mask):
        # If nothing in 0..t_limit, fall back to full arrays
        mask = slice(None)
        t = t_all
    else:
        t = t_all[mask]
    throttle = np.asarray(sig.get("throttle", np.zeros_like(t_all), dtype=float))[mask]
    brake = np.asarray(sig.get("brake", np.zeros_like(t_all), dtype=float))[mask]
    return t, throttle, brake


def _predict_speed(throttle, brake, t):
    """
    Very cheap, approximate speed predictor (mph) using a simple integrator:
      acc = a_throttle*(throttle/100) - a_brake*(brake/325)
    returns speed array same length as throttle.
    """
    if t.size < 1:
        return np.zeros_like(throttle, dtype=float)
    dt = float(np.mean(np.diff(t))) if t.size > 1 else 0.05
    # Tuned, simple constants for plausible mph dynamics (not a physical simulation)
    a_throttle = 2.0  # mph per second at full throttle
    a_brake = 5.0     # mph per second at full brake
    acc = a_throttle * (throttle / 100.0) - a_brake * (brake / 325.0)
    speed = np.cumsum(acc * dt)
    speed = np.maximum(speed, 0.0)        # no negative speed
    speed = np.minimum(speed, 300.0)      # cap to avoid runaway numbers
    return speed.astype(float)


def _simulate_gears(speed, throttle, t):
    """
    Cheap, discrete-time approximate gear logic (1..4) that uses
    the model's up/down threshold tables and a TWAIT timer. Returns gear array.
    """
    n = len(t)
    gears = np.ones(n, dtype=int)
    if n == 0:
        return gears
    dt = float(np.mean(np.diff(t))) if n > 1 else 0.05
    g = 1
    up_timer = 0.0
    down_timer = 0.0
    for i in range(n):
        gears[i] = g
        s = float(speed[i])
        th = float(throttle[i])
        # safe interp of thresholds (columns indexed by gear-1, clipped to [1,4])
        col_idx = max(0, min(3, g - 1))
        up_th = float(np.interp(th, _UPTH, _UPTAB[:, col_idx]))
        down_th = float(np.interp(th, _DOWNTH, _DOWNTAB[:, col_idx]))
        # upshift candidate (only if not top gear)
        if g < 4 and s > up_th:
            up_timer += dt
        else:
            up_timer = 0.0
        # downshift candidate (only if not first gear)
        if g > 1 and s < down_th:
            down_timer += dt
        else:
            down_timer = 0.0
        # commit shifts when timer reaches TWAIT (increment/decrement one gear)
        if up_timer >= _TWAIT:
            g = min(4, g + 1)
            up_timer = 0.0
            down_timer = 0.0
        elif down_timer >= _TWAIT:
            g = max(1, g - 1)
            up_timer = 0.0
            down_timer = 0.0
    return gears


def _gear4_episode_stats(gears, t):
    """
    From gears array and times t compute:
      count of gear-4 entry events,
      min duration of a gear-4 episode (seconds), and
      fraction of gear-4 episodes shorter than 2.5s.
    """
    if len(gears) == 0:
        return 0.0, 1e6, 0.0
    dt = float(np.mean(np.diff(t))) if len(t) > 1 else 0.05
    b = (gears == 4)
    if not np.any(b):
        return 0.0, 1e6, 0.0
    starts = []
    ends = []
    prev = False
    for i, val in enumerate(b):
        if val and not prev:
            starts.append(i)
        if not val and prev:
            ends.append(i - 1)
        prev = bool(val)
    if prev:
        ends.append(len(b) - 1)
    starts = np.array(starts, dtype=int)
    ends = np.array(ends, dtype=int)
    lengths = (ends - starts + 1) * dt
    if lengths.size == 0:
        return 0.0, 1e6, 0.0
    count = float(len(lengths))
    min_dur = float(np.min(lengths))
    frac_short = float(np.sum(lengths < 2.5) / len(lengths))
    return count, min_dur, frac_short


# --- Feature functions (each returns a finite Python float) ---

def throttle_mean(sig):
    """Mean throttle over [0,30] s; higher mean throttle often drives upshifts toward gear 4."""
    t, throttle, _ = _slice_window(sig, tmax=30.0)
    if throttle.size == 0:
        return float(0.0)
    return float(np.mean(throttle))


def throttle_stddev(sig):
    """Throttle standard deviation over [0,30] s; large variability can trigger rapid shift attempts/blips."""
    t, throttle, _ = _slice_window(sig, tmax=30.0)
    if throttle.size == 0:
        return float(0.0)
    return float(np.std(throttle))


def throttle_spike_rate(sig):
    """Rate (spikes per second) of large throttle changes (>50 units/s) in [0,30] s; abrupt changes encourage transient shifts."""
    t, throttle, _ = _slice_window(sig, tmax=30.0)
    if throttle.size < 2:
        return float(0.0)
    dt = float(np.mean(np.diff(t))) if t.size > 1 else 0.05
    deriv = np.abs(np.diff(throttle) / dt)
    spikes = np.sum(deriv > 50.0)
    duration = float(t[-1] - t[0]) if t.size > 1 else dt
    return float(spikes / max(duration, 1e-6))


def brake_average(sig):
    """Average brake command over [0,30] s; heavy or pulsed braking can cause downshifts and oscillatory gears."""
    t, _, brake = _slice_window(sig, tmax=30.0)
    if brake.size == 0:
        return float(0.0)
    # use time-weighted average (trapz/T) to be robust to uneven samples
    T = float(t[-1] - t[0]) if t.size > 1 else 1.0
    area = float(np.trapz(brake, t)) if t.size > 1 else float(brake[0]) * T
    return float(area / max(T, 1e-6))


def predicted_speed_mean(sig):
    """Mean of a cheap approximate speed prediction (mph) over [0,30] s derived from throttle/brake; speed crossings drive shifts into/out of gear 4."""
    t, throttle, brake = _slice_window(sig, tmax=30.0)
    if t.size == 0:
        return float(0.0)
    speed = _predict_speed(throttle, brake, t)
    return float(np.mean(speed))


def predicted_num_gear4_entries(sig):
    """Number of predicted entries into gear 4 in [0,30] s according to a cheap gear/hysteresis emulation; frequent entries increase chance of short blips (violations)."""
    t, throttle, brake = _slice_window(sig, tmax=30.0)
    if t.size == 0:
        return float(0.0)
    speed = _predict_speed(throttle, brake, t)
    gears = _simulate_gears(speed, throttle, t)
    count, _, _ = _gear4_episode_stats(gears, t)
    return float(count)


def predicted_min_gear4_duration(sig):
    """Minimum duration (seconds) of any predicted gear-4 episode in [0,30] s; values below 2.5 s are direct indicators of potential requirement violations (large negative robustness)."""
    t, throttle, brake = _slice_window(sig, tmax=30.0)
    if t.size == 0:
        return float(1e6)
    speed = _predict_speed(throttle, brake, t)
    gears = _simulate_gears(speed, throttle, t)
    _, min_dur, _ = _gear4_episode_stats(gears, t)
    return float(min_dur)


def predicted_fraction_short_gear4(sig):
    """Fraction of predicted gear-4 episodes in [0,30] s that are shorter than 2.5 s; a higher fraction suggests more likely falsification via short gear4 blips."""
    t, throttle, brake = _slice_window(sig, tmax=30.0)
    if t.size == 0:
        return float(0.0)
    speed = _predict_speed(throttle, brake, t)
    gears = _simulate_gears(speed, throttle, t)
    _, _, frac_short = _gear4_episode_stats(gears, t)
    return float(frac_short)


# Module-level FEATURES list (exactly 8 entries)
FEATURES = [
    {"name": "throttle_mean", "fn": throttle_mean, "description": "Mean throttle over the first 30s; higher sustained throttle tends to push the vehicle into higher gears (relevant for entering gear 4)."},
    {"name": "throttle_stddev", "fn": throttle_stddev, "description": "Standard deviation of throttle over the first 30s; large variability can provoke rapid shift attempts and short gear blips."},
    {"name": "throttle_spike_rate", "fn": throttle_spike_rate, "description": "Rate of large instantaneous throttle changes (>50 units/s) in the first 30s; abrupt changes promote transient shift behavior that can cause short gear4 occurrences."},
    {"name": "brake_average", "fn": brake_average, "description": "Time-averaged brake command over the first 30s; heavy or pulsed braking encourages downshifts and oscillatory gear behavior."},
    {"name": "predicted_speed_mean", "fn": predicted_speed_mean, "description": "Mean of a cheap, fast approximate speed prediction (mph) from throttle/brake over the first 30s; speed relative to thresholds drives up/down shifts into gear 4."},
    {"name": "predicted_num_gear4_entries", "fn": predicted_num_gear4_entries, "description": "Number of predicted entries into gear 4 in the first 30s using a fast hysteresis-emulating logic; many entries indicate more opportunities for short blips (possible violations)."},
    {"name": "predicted_min_gear4_duration", "fn": predicted_min_gear4_duration, "description": "Minimum predicted duration (s) of any gear-4 episode in the first 30s; durations below 2.5s are direct signals of likely requirement violation."},
    {"name": "predicted_fraction_short_gear4", "fn": predicted_fraction_short_gear4, "description": "Fraction of predicted gear-4 episodes shorter than 2.5s in the first 30s; a high fraction suggests frequent brief gear4 stays and higher falsification risk."},
]
