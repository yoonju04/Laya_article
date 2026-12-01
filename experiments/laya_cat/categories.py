"""Category definitions for the category-based first-input experiment (EXPLORATORY analysis, user t605u, step 1).

Defined from the AT model INPUT FORMAT ONLY (experiments/sf/arch.py MODELS_I1["AT"]):
  throttle: 7 control points in [0,100] at np.linspace(0, 50, 7) = 0, 8.33, 16.67, 25, 33.33, 41.67, 50 s
  brake   : 3 control points in [0,325] at np.linspace(0, 50, 3) = 0, 25, 50 s
  PCHIP interpolation (arch.input_table, 0.05 s grid), horizon T = 50 s, unit vector u = 7 throttle + 3 brake in [0,1].
No counterexample, campaign result, robustness value or spec was consulted. The definitions are spec-independent.

32 categories = 8 throttle shapes x 4 brake shapes (labels exactly as the user listed them, t605u):
  throttle: 일정 낮음 / 일정 중간 / 일정 높음 / 점점 증가 / 점점 감소 / 초반만 높음 / 후반만 높음 / 가운데만 높음
  brake   : 꺼짐 / 초반만 / 후반만 / 계속 약하게
Category index c = 4 * throttle_index + brake_index (0..31).

Generation rule (one sample = one unit vector u of length 10), with a fixed seed per (stream, category, sample):
  rng = np.random.default_rng(np.random.SeedSequence([stream, c, i]))
  throttle values are drawn first (rule below), then brake values, from that one rng, in the order written in the code.
Streams (new; none collides with any seed or stream in the repo, see research/laya_category_init_protocol.md §6):
  20700 pre-simulation shape check (20 per category), 20710 step-2 simulation set (30 per category).

  python -m experiments.laya_cat.categories table      # prints the boundary table and the 32 descriptions

CHANGES v1 -> v2 (pre-simulation shape check only; results/laya_cat/check_v1.json, check_overlay_v1.png):
  1. Brake "weak throughout" band 20-80 -> 40-100. v1 failed the pre-committed near-identical rule for 3 combined pairs
     (const_mid|off~const_mid|weak, const_high|off~const_high|weak, ramp_down|off~ramp_down|weak: centroid RMS
     0.100-0.108 or LOO confusion 0.15 > 0.10) and the brake factor had LOO accuracy 0.93 (weak samples near 20 were
     closer to the off centroid). Raising the band moves "weak" away from "off" while staying at most 31% of the
     325 range. No merge: every flagged pair differs only in this one boundary.
  2. Ramp wording only (generator unchanged): the endpoint knot may leave its 0-30 / 70-100 draw band by the +-3 jitter
     before sorting, so 7/20-sample checks failed "0-30 at 0s" / "70-100 at 50s". Descriptions now say 0-33 and 67-100,
     which is what the rule guarantees.
"""
from __future__ import annotations

import numpy as np

VERSION = "v2 (after pre-sim shape check, 2026-11-30)"

T_KNOTS = np.linspace(0.0, 50.0, 7)          # arch.control_points for AT throttle
B_KNOTS = np.linspace(0.0, 50.0, 3)          # arch.control_points for AT brake
T_MAX, B_MAX = 100.0, 325.0

STREAM_CHECK = 20700
STREAM_SIM = 20710

# ---------------------------------------------------------------- numeric boundaries (physical units)
T_BAND = {"low": (0.0, 30.0), "mid": (35.0, 65.0), "high": (70.0, 100.0)}   # throttle level bands
T_JITTER = 3.0                     # per-knot uniform jitter +-3 around the drawn level, then clipped to the band
B_ON = (120.0, 325.0)              # brake "on" level (early only / late only)
B_WEAK = (40.0, 100.0)             # brake "weak throughout" level band (v1: 20-80; changed in v2, see CHANGES)
B_JITTER = 5.0                     # per-knot jitter for "weak throughout", clipped to B_WEAK
# throttle knot phases for the "high only ..." shapes (7 knots): early = knots 0-1 (0-8.3 s), middle = knots 2-4
# (16.7-33.3 s), late = knots 5-6 (41.7-50 s). With PCHIP the high plateau then covers about quarter 1, quarters 2-3
# and quarter 4 of the menu scale-4 windows (0-12.5 / 12.5-37.5 / 37.5-50 s); transitions take one knot gap (8.3 s).
PHASE = {"early": (0, 1), "middle": (2, 3, 4), "late": (5, 6)}

THROTTLE = [  # (key, Korean label as given, English label)
    ("const_low", "일정 낮음", "constant low"),
    ("const_mid", "일정 중간", "constant mid"),
    ("const_high", "일정 높음", "constant high"),
    ("ramp_up", "점점 증가", "ramp up"),
    ("ramp_down", "점점 감소", "ramp down"),
    ("high_early", "초반만 높음", "high only early"),
    ("high_late", "후반만 높음", "high only late"),
    ("high_middle", "가운데만 높음", "high only middle"),
]
BRAKE = [
    ("off", "꺼짐", "off"),
    ("early", "초반만", "early only"),
    ("late", "후반만", "late only"),
    ("weak", "계속 약하게", "weak throughout"),
]

RULES_T = {
    "const_low": "L~U[0,30]; every knot L+U[-3,3], clipped to [0,30]",
    "const_mid": "L~U[35,65]; every knot L+U[-3,3], clipped to [35,65]",
    "const_high": "L~U[70,100]; every knot L+U[-3,3], clipped to [70,100]",
    "ramp_up": "s~U[0,30], e~U[70,100]; knot k = s+(e-s)k/6 + U[-3,3], clipped to [0,100], sorted ascending",
    "ramp_down": "s~U[70,100], e~U[0,30]; knot k = s+(e-s)k/6 + U[-3,3], clipped to [0,100], sorted descending",
    "high_early": "H~U[70,100], L~U[0,30]; knots 0-1 H+U[-3,3] clipped to [70,100]; knots 2-6 L+U[-3,3] clipped to [0,30]",
    "high_late": "H~U[70,100], L~U[0,30]; knots 5-6 H+U[-3,3] clipped to [70,100]; knots 0-4 L+U[-3,3] clipped to [0,30]",
    "high_middle": "H~U[70,100], L~U[0,30]; knots 2-4 H+U[-3,3] clipped to [70,100]; knots 0-1,5-6 L+U[-3,3] clipped to [0,30]",
}
RULES_B = {
    "off": "all 3 knots 0",
    "early": "b~U[120,325]; knots (0, 25, 50 s) = (b, 0, 0)",
    "late": "b~U[120,325]; knots (0, 25, 50 s) = (0, 0, b)",
    "weak": "W~U[40,100]; every knot W+U[-5,5], clipped to [40,100]",
}

# ---------------------------------------------------------------- one-line descriptions (edit-menu vocabulary)
# Vocabulary of the Laya input notation (experiments/laya_fs/firstshot.py, router_arch): signal name with range,
# windows on menu scale 4 (0-12.5s, 12.5-25s, 25-37.5s, 37.5-50s) or the whole 0-50s, statistics mean / max / min /
# slope (per s, signed), values in physical units.
DESC_T = {
    "const_low": "throttle [0,100]: mean 0-30 (low) in every quarter, max-min under 7, slope near 0/s",
    "const_mid": "throttle [0,100]: mean 35-65 (mid) in every quarter, max-min under 7, slope near 0/s",
    "const_high": "throttle [0,100]: mean 70-100 (high) in every quarter, max-min under 7, slope near 0/s",
    "ramp_up": "throttle [0,100]: rising (slope positive) in every quarter, from low 0-33 at 0s to high 67-100 at 50s",
    "ramp_down": "throttle [0,100]: falling (slope negative) in every quarter, from high 67-100 at 0s to low 0-33 at 50s",
    "high_early": "throttle [0,100]: high (70-100) from 0s to 8s, falling to low (0-30) by 17s, low to 50s",
    "high_late": "throttle [0,100]: low (0-30) from 0s to 33s, rising to high (70-100) by 42s, high to 50s",
    "high_middle": "throttle [0,100]: low (0-30) to 8s, rising to high (70-100) by 17s, high to 33s, falling to low by 42s",
}
DESC_B = {
    "off": "brake [0,325]: 0 in every quarter (max 0)",
    "early": "brake [0,325]: max 120-325 at 0s, falling (slope negative) to 0 by 25s, 0 from 25s to 50s",
    "late": "brake [0,325]: 0 from 0s to 25s, rising (slope positive) to max 120-325 at 50s",
    "weak": "brake [0,325]: mean 40-100 (weak) in every quarter, max-min under 11, never 0",
}


def categories():
    out = []
    for ti, (tk, tko, ten) in enumerate(THROTTLE):
        for bi, (bk, bko, ben) in enumerate(BRAKE):
            out.append(dict(idx=4 * ti + bi, key=f"{tk}|{bk}", t=tk, b=bk, t_idx=ti, b_idx=bi,
                            label_ko=f"throttle {tko} / brake {bko}", label_en=f"throttle {ten} / brake {ben}",
                            rule=f"throttle: {RULES_T[tk]}; brake: {RULES_B[bk]}",
                            description=f"{DESC_T[tk]}; {DESC_B[bk]}"))
    return out


def _throttle(rng, kind):
    U = rng.uniform
    j = lambda n: U(-T_JITTER, T_JITTER, n)
    lo, mi, hi = T_BAND["low"], T_BAND["mid"], T_BAND["high"]
    if kind.startswith("const_"):
        band = {"const_low": lo, "const_mid": mi, "const_high": hi}[kind]
        L = U(*band)
        return np.clip(L + j(7), *band)
    if kind in ("ramp_up", "ramp_down"):
        s, e = (U(*lo), U(*hi)) if kind == "ramp_up" else (U(*hi), U(*lo))
        v = np.clip(s + (e - s) * np.arange(7) / 6.0 + j(7), 0.0, T_MAX)
        return np.sort(v) if kind == "ramp_up" else np.sort(v)[::-1]
    if kind in ("high_early", "high_late", "high_middle"):
        H, L = U(*hi), U(*lo)
        jit = j(7)
        ph = PHASE[kind.split("_")[1]]
        v = np.empty(7)
        for k in range(7):
            v[k] = np.clip(H + jit[k], *hi) if k in ph else np.clip(L + jit[k], *lo)
        return v
    raise ValueError(kind)


def _brake(rng, kind):
    if kind == "off":
        return np.zeros(3)
    if kind in ("early", "late"):
        b = rng.uniform(*B_ON)
        return np.array([b, 0.0, 0.0]) if kind == "early" else np.array([0.0, 0.0, b])
    if kind == "weak":
        W = rng.uniform(*B_WEAK)
        return np.clip(W + rng.uniform(-B_JITTER, B_JITTER, 3), *B_WEAK)
    raise ValueError(kind)


def sample(c: int, i: int, stream: int) -> np.ndarray:
    """Unit vector u (len 10: 7 throttle, 3 brake) for sample i of category c on the given stream."""
    cat = categories()[c]
    rng = np.random.default_rng(np.random.SeedSequence([int(stream), int(c), int(i)]))
    t = _throttle(rng, cat["t"])
    b = _brake(rng, cat["b"])
    return np.concatenate([t / T_MAX, b / B_MAX])


def samples(c: int, n: int, stream: int) -> np.ndarray:
    return np.stack([sample(c, i, stream) for i in range(n)])


def boundary_table() -> str:
    rows = ["| factor | shape (label) | generation rule (physical units) |", "|---|---|---|"]
    for tk, tko, ten in THROTTLE:
        rows.append(f"| throttle | {tko} ({ten}) | {RULES_T[tk]} |")
    for bk, bko, ben in BRAKE:
        rows.append(f"| brake | {bko} ({ben}) | {RULES_B[bk]} |")
    return "\n".join(rows)


if __name__ == "__main__":
    import sys
    if (sys.argv[1:] or ["table"])[0] == "table":
        print(boundary_table())
        for c in categories():
            print(c["idx"], c["key"], "|", c["description"])
