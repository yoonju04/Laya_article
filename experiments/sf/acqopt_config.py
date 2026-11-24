"""v3-acqopt pre-registered configuration (brief /workspace/briefs_v3_acqopt.md + parent decisions 2026-11-21 15:30 PST).
Everything in this file is fixed BEFORE any v3 run (tag acqopt-pre) and derived from code / Laya fill files only - no
simulation output, robustness value or v2/v3 result was used to choose any entry.

Feature = (signal X, window [a, b] s, aggregation) -> m(x) = agg_{t in [a,b]} X(t) on the PCHIP input table
(same grid as v2: linspace(0, T, int(T // 0.05) + 2), mask a <= t <= b).
"""
from __future__ import annotations

DEV_SPECS = ("AT6b", "AT6c")            # AT6a / AT6abc are confirmation specs: never run (brief §4)

# Decision 2: aggregation by TEMPLATE TYPE only (no data). Lower-bound / min-oriented templates -> min, all others -> max.
TEMPLATE_AGG = {
    "first_cross_time": "max", "integral": "max", "time_above": "max", "max_value": "max", "min_value": "min",
    "n_crossings": "max", "max_rate": "max", "longest_above": "max", "time_at_max": "max", "time_at_min": "min",
}

# Decision 1 (option b): every USED Laya pick (X an input signal), converted with TEMPLATE_AGG, deduplicated on
# (X, W, agg) in fill order. Derived mechanically from results/laya_v2/<spec>.fill.json (checked by derive_o3()).
# NOTE: decisions 1+2 combined give 6 (AT6b) / 2 (AT6c) features, not 5 / 1, because time_at_min (and min_value on
# AT6c) maps to 'min' on a window that also carries a 'max' pick.
O3_FEATURES = {
    "AT6b": [("brake", (0.0, 30.0), "max"),      # first_cross_time
             ("brake", (25.0, 50.0), "max"),     # integral
             ("throttle", (0.0, 25.0), "max"),   # time_above
             ("throttle", (0.0, 30.0), "max"),   # max_value
             ("throttle", (25.0, 50.0), "max"),  # n_crossings
             ("throttle", (0.0, 25.0), "min")],  # time_at_min
    "AT6c": [("throttle", (0.0, 30.0), "max"),   # first_cross_time, time_above, max_value, max_rate, longest_above, time_at_max
             ("throttle", (0.0, 30.0), "min")],  # min_value, time_at_min
}

# Decision 4: O3-shuffle = within-spec replacement of X by the OTHER input signal (throttle <-> brake; AT has exactly
# these two inputs, and brake is among Laya's X options for every template on both specs), same window, same agg.
# A replaced feature that coincides with one of Laya's own O3 features is not a "wrong" hint and is dropped (AT6b: 4 of 6
# swapped features coincide with Laya picks). Result: AT6b 2 dims (vs 6 for O3), AT6c 2 dims (vs 2). Fixed here.
O3SHUF_FEATURES = {
    "AT6b": [("brake", (0.0, 25.0), "max"),
             ("brake", (0.0, 25.0), "min")],
    "AT6c": [("brake", (0.0, 30.0), "max"),
             ("brake", (0.0, 30.0), "min")],
}

# Decision 3: O1 = the (X, W) each validated gpt-5-mini code-reading function reads, extracted STATICALLY from
# results/hint_functions/code/<spec>.py (source only), aggregation by the same rule (min-oriented -> min), dedup on
# (X, W, agg). Functions reading two signals contribute one feature per signal. "all control points" = [0, 50].
O1_EXTRACTION = {
    "AT6b": [
        ("max_throttle_0_8", "throttle", (0, 8), "max", "max over [0,8]"),
        ("mean_brake_0_8", "brake", (0, 8), "max", "mean over [0,8] (integral-type)"),
        ("throttle_slope_0_3", "throttle", (0, 3), "max", "slope over [0,3] (rate-type)"),
        ("throttle_area_0_8", "throttle", (0, 8), "max", "trapz over [0,8] (integral-type)"),
        ("frac_thr_below_20_0_4", "throttle", (0, 4), "min", "fraction of time BELOW 20 on [0,4] (lower-bound-type)"),
        ("thr_cp_early_late_ratio", "throttle", (0, 50), "max", "ratio of throttle control-point means, all cps"),
        ("min_brake_cp", "brake", (0, 50), "min", "min over brake control points (min-type)"),
        ("estimated_speed_8s", "throttle", (0, 8), "max", "toy speed model on [0,8], reads throttle"),
        ("estimated_speed_8s", "brake", (0, 8), "max", "toy speed model on [0,8], reads brake"),
    ],
    "AT6c": [
        ("mean_throttle_0_20", "throttle", (0, 20), "max", "mean over [0,20]"),
        ("max_throttle_0_20", "throttle", (0, 20), "max", "max over [0,20]"),
        ("mean_brake_0_20", "brake", (0, 20), "max", "mean over [0,20]"),
        ("throttle_area_0_5", "throttle", (0, 5), "max", "trapz over [0,5]"),
        ("early_throttle_slope_0_5", "throttle", (0, 5), "max", "LS slope over [0,5]"),
        ("predicted_max_speed_0_20", "throttle", (0, 20), "max", "toy model t_end=20, reads throttle"),
        ("predicted_max_speed_0_20", "brake", (0, 20), "max", "toy model t_end=20, reads brake"),
        ("predicted_max_rpm_0_30", "throttle", (0, 30), "max", "toy model t_end=30, reads throttle"),
        ("predicted_max_rpm_0_30", "brake", (0, 30), "max", "toy model t_end=30, reads brake"),
        ("falsify_score_est", "throttle", (0, 20), "max", "toy model t_end=20 and 30"),
        ("falsify_score_est", "brake", (0, 20), "max", ""),
        ("falsify_score_est", "throttle", (0, 30), "max", ""),
        ("falsify_score_est", "brake", (0, 30), "max", ""),
    ],
}


def _dedup(rows):
    out = []
    for r in rows:
        if r not in out:
            out.append(r)
    return out


O1_FEATURES = {s: _dedup([(X, (float(W[0]), float(W[1])), agg) for _n, X, W, agg, _c in rows])
               for s, rows in O1_EXTRACTION.items()}

# P1: the exact 4 v2 H-human features (code_features.features: mean over throttle control points of the shift-schedule
# tables, np.interp = piecewise linear) re-implemented in torch -> already continuous and differentiable a.e.; same
# processing as the other arms (z-score on the 1024-row Sobol reference set, appended to x).

# Arms (all GP, LCB beta=2, v2 kernel/refit; only the acquisition maximiser changes)
ARMS = {"B1_cont": None, "O1_cont": "o1", "P1_cont": "p1", "O3_cont": "o3", "O3shuf_cont": "o3shuf"}

# Optimiser (identical for every arm)
N_SOBOL_START = 1024        # + all v2-generator candidates of that round (192 Sobol + 64 extremes + 256 trust region)
SOBOL_START_SEED = 9700     # scramble seed 9700 + 1000*seed + round (new stream, disjoint from v2 seeds 9100-9400)
N_REFINE = 20               # top-20 starts by acquisition value refined jointly by L-BFGS-B (box [0,1]^d)
LBFGS_MAXITER = 200
DEDUP_DIST = 1e-3           # Euclidean distance in the unit cube to any evaluated / already-picked point
BOUND_EPS = 1e-6            # coordinate counted "on the boundary" if <= eps or >= 1 - eps
GRADIENTS = "torch autograd for all arms (PCHIP max/min, piecewise-linear interp) -> L-BFGS-B everywhere; CMA-ES fallback not needed"

# §5 pre-registered comparison pairs (two-sided Mann-Whitney U on sims-to-violation, censored at budget+1 as v2, + A12;
# Holm over ALL 10 tests = 5 pairs x 2 dev specs; alpha 0.05). Implemented in acqopt_analyze.py.
PAIRS = [("B1_cont", "B1_gp"), ("O3_cont", "B1_cont"), ("O3_cont", "O3shuf_cont"), ("O3_cont", "B0g_gen_random"),
         ("O3_cont", "P1_cont")]
SEEDS = list(range(1, 31))
BUDGET = 100


def derive_o3(spec, kind="o3"):
    """Mechanical re-derivation from the fill file (used by a test to check the literal tables above)."""
    import json
    from pathlib import Path
    from . import hint_lib as H
    d = json.loads((Path(H.LAYA_DIR) / f"{spec}.fill.json").read_text())
    ins = H.input_names(spec)
    rows = [(i["X"], (float(i["W"][0]), float(i["W"][1])), TEMPLATE_AGG[i["template"]])
            for i in d["instances"] if i["X"] in ins]
    o3 = _dedup(rows)
    if kind == "o3":
        return o3
    other = {ins[0]: ins[1], ins[1]: ins[0]}
    sw = _dedup([(other[X], W, a) for X, W, a in rows])
    return [f for f in sw if f not in o3]
