import numpy as np
import math

def distance(sig):
    """
    Compute robustness-style distance for SPEC:
      G[0,30] ( (not g4 and F[0.001,0.1] g4) -> F[0.001,0.1] G[0,2.5] g4 )
    where g4 := (3.5 <= gear <= 4.5)

    Returns a finite float: <= 0 means violation, positive means satisfied (larger -> more robust).
    """
    # Extract signals
    t = np.asarray(sig["t"])
    gear = np.asarray(sig["gear"]).astype(float)

    if t.size == 0:
        return 1e6  # no data -> treat as far-from-violation

    N = t.size
    # guard for very small arrays
    if N == 1:
        dt = 1.0
    else:
        dt = float(np.mean(np.diff(t)))

    # Numeric infinities replaced by large finite numbers for safety
    NEG_INF = -1e6
    POS_INF = 1e6

    # Atomic predicate robustness for g4: r_g4(t) = min(gear - 3.5, 4.5 - gear)
    r_g4 = np.minimum(gear - 3.5, 4.5 - gear)

    # Indices/time window for the outer globally operator: times in [0,30]
    time_mask = (t >= 0.0) & (t <= 30.0 + 1e-12)
    idx_times = np.nonzero(time_mask)[0]
    if idx_times.size == 0:
        return POS_INF  # no times in the G window -> trivially satisfied

    # Precompute index windows for [t+0.001, t+0.1]
    # Use searchsorted vectorized
    lefts = np.searchsorted(t, t + 0.001, side='left')
    rights = np.searchsorted(t, t + 0.1, side='right') - 1
    # Clip to valid index range
    lefts = np.minimum(np.maximum(lefts, 0), N - 1)
    rights = np.minimum(np.maximum(rights, -1), N - 1)  # rights can be -1 if t+0.1 < t[0]

    # Precompute Gmin: for each index i, min of r_g4 over [i, i + L - 1] where L ~ floor(2.5/dt)+1
    if dt > 0:
        L = max(1, int(math.floor(2.5 / dt)) + 1)
    else:
        L = N
    # Compute forward-window minima (G[0,2.5] g4 -> min over length L)
    Gmin = np.empty(N, dtype=float)
    # For indices where full window fits: i from 0 .. N-L
    full_end = max(0, N - L)
    for i in range(0, full_end + 1):
        # min over r_g4[i : i+L]
        Gmin[i] = float(np.min(r_g4[i:i+L]))
    # For the trailing indices where the window would be shorter, use suffix min
    if full_end + 1 < N:
        # compute suffix minima for remainder
        suffix_min = np.minimum.accumulate(r_g4[::-1])[::-1]
        for i in range(full_end + 1, N):
            Gmin[i] = float(suffix_min[i])

    # Allocate arrays for F[0.001,0.1] g4 (call F1) and for B = F[0.001,0.1] G[0,2.5] g4
    F1 = np.full(N, NEG_INF, dtype=float)  # sup of r_g4 in short window
    B = np.full(N, NEG_INF, dtype=float)   # sup of Gmin in short window
    # Fill for only necessary indices (but computing for all is fine)
    for i in idx_times:
        li = lefts[i]
        ri = rights[i]
        if ri >= li:
            # sup over r_g4[li:ri+1]
            F1[i] = float(np.max(r_g4[li:ri+1]))
            # sup over Gmin[li:ri+1]
            B[i] = float(np.max(Gmin[li:ri+1]))
        else:
            # empty window -> treat as "eventually" false (use NEG_INF)
            F1[i] = NEG_INF
            B[i] = NEG_INF

    # Antecedent A = (not g4) and (F1)
    # not g4 robustness = -r_g4
    r_not_g4 = -r_g4
    r_A = np.minimum(r_not_g4, F1)  # min of two robustness values

    # Consequent B already assigned (robustness of F[0.001,0.1] G[0,2.5] g4)
    # Implication A -> B has robustness max(-r_A, B)
    r_imp = np.maximum(-r_A, B)

    # Global operator: min over times in [0,30]
    R = float(np.min(r_imp[idx_times]))

    # Ensure finite return
    if not np.isfinite(R):
        # clamp to large finite number
        if np.isnan(R):
            R = NEG_INF
        elif R < 0:
            R = -1e6
        else:
            R = 1e6

    return float(R)
