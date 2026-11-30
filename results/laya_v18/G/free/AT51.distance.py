def distance(sig):
    """
    Robustness-based distance for SPEC:
      G[0,30] ((not g1 and F[0.001,0.1] g1) -> F[0.001,0.1] G[0,2.5] g1)
    where g1 := (0.5 <= gear <= 1.5)

    sig: dict with numpy arrays "t", "gear", "speed", "RPM", "throttle", "brake"
    Returns a finite float: <=0 means violation, positive means distance to violation.
    """
    import numpy as np
    import math

    t = np.asarray(sig["t"], dtype=float)
    gear = np.asarray(sig["gear"], dtype=float)

    # safety checks
    if t.size == 0 or gear.size == 0 or t.size != gear.size:
        # no data: return a large positive finite number (vacuously true / undefined)
        return 1e6

    n = t.size

    # atomic predicate g1 robustness: min(gear-0.5, 1.5-gear)
    r_g1 = np.minimum(gear - 0.5, 1.5 - gear).astype(float)

    # sentinel finite approximations for -inf / +inf (avoid returning actual inf)
    NEG_INF = -1e6
    POS_INF = 1e6

    # Precompute the end index for G[0,2.5] starting at each time j:
    # j_endG[j] = last index k with t[k] <= t[j] + 2.5
    j_endG = np.searchsorted(t, t + 2.5, side="right") - 1
    j_endG = np.clip(j_endG, 0, n - 1)

    # Compute r_G[j] = min_{tau in [t[j], t[j]+2.5]} r_g1(tau)
    r_G = np.empty(n, dtype=float)
    for j in range(n):
        end = int(j_endG[j])
        if end >= j:
            r_G[j] = float(np.min(r_g1[j : end + 1]))
        else:
            r_G[j] = NEG_INF

    # Precompute indices for the short future window [0.001, 0.1] used by F:
    j_startF = np.searchsorted(t, t + 0.001, side="left")   # first idx with t[idx] >= t[i]+0.001
    j_endF = np.searchsorted(t, t + 0.1, side="right") - 1   # last idx with t[idx] <= t[i]+0.1
    j_startF = np.clip(j_startF, 0, n)       # j_startF==n means empty window
    j_endF = np.clip(j_endF, -1, n - 1)      # j_endF==-1 means empty window

    # Evaluate over all times t_i in [0,30] (inclusive)
    idx_30_end = np.searchsorted(t, 30.0, side="right") - 1
    if idx_30_end < 0:
        return float(POS_INF)
    idx_30_end = int(min(idx_30_end, n - 1))

    # For each time i compute:
    # p = (not g1 and F[0.001,0.1] g1)  => r_p = min(-r_g1[i], sup_{j in F-window} r_g1[j])
    # q = F[0.001,0.1] G[0,2.5] g1      => r_q = sup_{j in F-window} r_G[j]
    # phi = (p -> q)                    => r_phi = max(-r_p, r_q)
    # Overall robustness = min_{i in [0,30]} r_phi

    r_phi_min = POS_INF
    for i in range(idx_30_end + 1):
        s = int(j_startF[i])
        e = int(j_endF[i])
        if (s <= e) and (s < n):
            r_F_g1 = float(np.max(r_g1[s : e + 1]))
            r_q = float(np.max(r_G[s : e + 1]))
        else:
            # empty future window -> eventuality is impossible -> extremely negative robustness
            r_F_g1 = NEG_INF
            r_q = NEG_INF

        r_not_g1 = -float(r_g1[i])
        r_p = min(r_not_g1, r_F_g1)
        r_phi = max(-r_p, r_q)

        if r_phi < r_phi_min:
            r_phi_min = r_phi

    # make sure the returned value is finite and reasonably bounded
    if not math.isfinite(r_phi_min):
        r_phi_min = NEG_INF if r_phi_min < 0 else POS_INF
    # clamp into finite bounds
    r_phi_min = float(max(min(r_phi_min, POS_INF), -POS_INF))
    return r_phi_min
