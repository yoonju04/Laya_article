import numpy as np
import math

# Helper: very cheap approximate simulation of the 5-car chain using the Stateflow dynamics
# described in the model. This is a crude Euler integration (dt from sig["t"]) and is meant
# only as a fast surrogate (much cheaper than the real Simulink sim) to extract simple
# indicators such as final gap and max gap between car5 and car4.
def _approx_chain_gap_metrics(sig):
    t = np.asarray(sig.get("t", np.array([0.0])), dtype=float)
    throttle = np.asarray(sig.get("throttle", np.array([0.0])), dtype=float)
    brake = np.asarray(sig.get("brake", np.array([0.0])), dtype=float)
    T = float(sig.get("T", t[-1] if t.size else 0.0))

    if t.size < 2:
        dt = 0.01
        N = max(1, int(math.ceil(T / dt)))
        t = np.linspace(0.0, T, N)
        throttle = np.full(t.shape, float(np.mean(throttle) if throttle.size else 0.0))
        brake = np.full(t.shape, float(np.mean(brake) if brake.size else 0.0))
    else:
        # use mean step to be robust
        dt = float(np.mean(np.diff(t)))
        if not (dt > 0):
            dt = 0.01

    N = t.size

    # Car1 state (lead car)
    v1 = 0.0
    y1 = 0.0

    # Cars 2..5 initial conditions from the Stateflow chart
    y = [10.0, 20.0, 30.0, 40.0]  # y2, y3, y4, y5
    v = [0.0, 0.0, 0.0, 0.0]
    state = ["Keeping", "Keeping", "Keeping", "Keeping"]

    max_gap = y[3] - y[2]  # y5 - y4
    final_gap = max_gap

    # Iterate through time steps (simple explicit Euler update)
    for n in range(N):
        th = float(throttle[n]) if n < throttle.size else float(throttle[-1])
        br = float(brake[n]) if n < brake.size else float(brake[-1])

        # Lead car dynamics: v_dot = -Throttle - Brake * v; y_dot = v
        v1 = v1 + dt * (-th - br * v1)
        y1 = y1 + dt * v1

        # propagate through cars 2..5
        y_in = y1
        for i in range(4):
            gap = y[i] - y_in  # y - y_in used in transitions
            st = state[i]
            # Transitions (hysteretic thresholds as in Stateflow)
            if st == "Chasing":
                if gap <= 10.0:
                    st = "Keeping"
            elif st == "Keeping":
                if gap <= 5.0:
                    st = "Braking"
                elif gap >= 15.0:
                    st = "Chasing"
            else:  # Braking
                if gap >= 20.0:
                    st = "Chasing"
            state[i] = st

            # Continuous dynamics updates for each mode
            if st == "Chasing":
                v[i] = v[i] + dt * 1.0          # v_dot = 1
                y[i] = y[i] + dt * (-v[i])      # y_dot = -v
            elif st == "Keeping":
                # v_dot unspecified -> v remains the same
                y[i] = y[i] + dt * v[i]         # y_dot = v
            else:  # Braking
                v[i] = v[i] + dt * (-v[i])      # v_dot = -v
                y[i] = y[i] + dt * (-v[i])      # y_dot = -v

            y_in = y[i]

        gap_now = y[3] - y[2]
        if gap_now > max_gap:
            max_gap = gap_now
        final_gap = gap_now

        # cheap safety bounding to avoid numeric blow-up in pathological inputs
        if not np.isfinite(v1):
            v1 = 0.0
        for i in range(4):
            if not np.isfinite(v[i]):
                v[i] = 0.0
            if not np.isfinite(y[i]):
                y[i] = 0.0

    return float(final_gap), float(max_gap)


# Feature 1
def mean_throttle(sig):
    """Average throttle over the horizon: proxies how strongly the lead car is commanded (affects downstream spacing)."""
    th = np.asarray(sig.get("throttle", np.array([0.0])), dtype=float)
    if th.size == 0:
        return 0.0
    val = float(np.mean(th))
    return val if np.isfinite(val) else 0.0


# Feature 2
def mean_brake(sig):
    """Average brake over the horizon: sustained braking tends to reduce lead-car speed and can change inter-vehicle gaps."""
    br = np.asarray(sig.get("brake", np.array([0.0])), dtype=float)
    if br.size == 0:
        return 0.0
    val = float(np.mean(br))
    return val if np.isfinite(val) else 0.0


# Feature 3
def throttle_max_slope(sig):
    """Maximum absolute slope (derivative) of throttle (units per second); sharp throttle changes can shock the platoon and induce large gaps."""
    th = np.asarray(sig.get("throttle", np.array([0.0])), dtype=float)
    t = np.asarray(sig.get("t", np.array([0.0])), dtype=float)
    if th.size < 2 or t.size < 2:
        return 0.0
    dt = float(np.mean(np.diff(t))) if t.size >= 2 else 0.01
    if dt <= 0:
        dt = 0.01
    deriv = np.abs(np.diff(th)) / dt
    val = float(np.max(deriv)) if deriv.size > 0 else 0.0
    return val if np.isfinite(val) else 0.0


# Feature 4
def brake_pulse_count(sig):
    """Count of significant brake 'pulses' (rising crossings of 0.5): sudden braking events in the lead car can propagate spacing changes."""
    br = np.asarray(sig.get("brake", np.array([0.0])), dtype=float)
    if br.size < 2:
        return 0.0
    thr = 0.5
    rises = np.sum((br[:-1] < thr) & (br[1:] >= thr))
    return float(int(rises))


# Feature 5
def throttle_trend(sig):
    """Linear trend (slope) of throttle vs time (units per second): long-term increase/decrease patterns bias the lead car behavior and downstream gaps."""
    th = np.asarray(sig.get("throttle", np.array([0.0])), dtype=float)
    t = np.asarray(sig.get("t", np.array([0.0])), dtype=float)
    if th.size < 2 or t.size < 2:
        return 0.0
    t_mean = float(np.mean(t))
    th_mean = float(np.mean(th))
    denom = float(np.mean(t * t) - t_mean * t_mean)
    if abs(denom) < 1e-12:
        return 0.0
    numer = float(np.mean(t * th) - t_mean * th_mean)
    slope = numer / denom
    return float(slope) if np.isfinite(slope) else 0.0


# Feature 6
def early_vs_late_throttle_drop(sig):
    """Mean(throttle in first 10% of time) - Mean(throttle in last 10%): an early drop can slow the lead car and trigger gap changes."""
    th = np.asarray(sig.get("throttle", np.array([0.0])), dtype=float)
    t = np.asarray(sig.get("t", np.array([0.0])), dtype=float)
    T = float(sig.get("T", t[-1] if t.size else 0.0))
    if th.size == 0 or t.size == 0:
        return 0.0
    start_cut = 0.10 * T
    end_cut = 0.90 * T
    first_idx = (t <= start_cut)
    last_idx = (t >= end_cut)
    # if windows empty fall back to first/last 10% by index
    if not np.any(first_idx):
        k = max(1, int(0.1 * th.size))
        first_mean = float(np.mean(th[:k]))
    else:
        first_mean = float(np.mean(th[first_idx]))
    if not np.any(last_idx):
        k = max(1, int(0.1 * th.size))
        last_mean = float(np.mean(th[-k:]))
    else:
        last_mean = float(np.mean(th[last_idx]))
    diff = first_mean - last_mean
    return float(diff) if np.isfinite(diff) else 0.0


# Feature 7
def approx_final_gap(sig):
    """Crude approximate simulation: predicted final (y5 - y4) using a fast Euler-based surrogate of the Stateflow dynamics (helps predict requirement violation)."""
    final_gap, _ = _approx_chain_gap_metrics(sig)
    return float(final_gap)


# Feature 8
def approx_max_gap_excess(sig):
    """Crude approximate simulation: predicted max(y5 - y4) minus 40 (positive values indicate likely violation severity)."""
    _, max_gap = _approx_chain_gap_metrics(sig)
    excess = float(max_gap) - 40.0
    return excess if np.isfinite(excess) else 0.0


FEATURES = [
    {"name": "mean_throttle", "fn": mean_throttle, "description": "Average throttle over the horizon: proxies how strongly the lead car is commanded (affects downstream spacing)."},
    {"name": "mean_brake", "fn": mean_brake, "description": "Average brake over the horizon: sustained braking tends to reduce lead-car speed and can change inter-vehicle gaps."},
    {"name": "throttle_max_slope", "fn": throttle_max_slope, "description": "Maximum absolute slope of throttle (units/s); sharp throttle changes can shock the platoon and induce large gaps."},
    {"name": "brake_pulse_count", "fn": brake_pulse_count, "description": "Number of significant brake pulses (rising crossings of 0.5): sudden braking events in the lead car can propagate spacing changes."},
    {"name": "throttle_trend", "fn": throttle_trend, "description": "Linear trend (slope) of throttle vs time: long-term increase/decrease patterns bias the lead car behavior and downstream gaps."},
    {"name": "early_vs_late_throttle_drop", "fn": early_vs_late_throttle_drop, "description": "Mean(throttle early) - Mean(throttle late): an early sustained drop can slow the lead car and trigger gap increases."},
    {"name": "approx_final_gap", "fn": approx_final_gap, "description": "Predicted final y5 - y4 from a very cheap surrogate simulation of the Stateflow dynamics: directly indicates proximity to the safety bound."},
    {"name": "approx_max_gap_excess", "fn": approx_max_gap_excess, "description": "Predicted maximum (y5 - y4) over time minus 40 from the cheap surrogate; positive values correlate with requirement violation severity."},
]
