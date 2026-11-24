"""v4 §2.1 fixed 2-D feature map (spec-independent grid; no spec time values used).

Signals: every root input (AT: throttle, brake). Windows: multi-resolution split of [0, T]: whole (1), halves (2),
quarters (4), eighths (8) = 15. Filters: max, min, mean, slope = (X(b) - X(a)) / (b - a). Features are computed on the
PCHIP input signal sampled every 0.1 s (t = 0, 0.1, ..., T; window mask a <= t <= b). Map features = n_signals x 15 x 4
(AT: 120), plus the raw input control points (AT: 10) -> 130 columns. z-score statistics from Sobol samples only.
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.stats import qmc

from . import arch

FILTERS = ("max", "min", "mean", "slope")
STEP = 0.1
SOBOL_NORM_SEED, SOBOL_NORM_N = 11000, 1024     # normalisation set (input side only)


def windows(T: float) -> list[tuple[float, float]]:
    out = []
    for k in (1, 2, 4, 8):
        w = T / k
        out += [(round(i * w, 6), round((i + 1) * w, 6)) for i in range(k)]
    return out


def cells(spec: str):
    """Ordered list of map cells (signal, window, filter) for the spec's model."""
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    return [(n, W, f) for n, _lo, _hi, _k in m["signals"] for W in windows(m["T"]) for f in FILTERS]


def feature_names(spec: str) -> list[str]:
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    names = [f"{f}({n},[{W[0]:g},{W[1]:g}])" for n, W, f in cells(spec)]
    names += [f"cp_{n}_{i}" for n, _lo, _hi, k in m["signals"] for i in range(k)]
    return names


def map_features(signals, T: float, U: np.ndarray) -> np.ndarray:
    """Generic form of the feature map: signals = [(name, lo, hi, n_control_points), ...] in input order, U = unit
    control points (n, sum k). Returns (n, n_signals*15*4) in signal / window (whole, halves, quarters, eighths) /
    filter (max, min, mean, slope) order. features() = map_features() + raw control points (used by laya_ft labels)."""
    U = np.atleast_2d(np.clip(np.asarray(U, float), 0, 1))
    ts = np.round(np.arange(0.0, T + 1e-9, STEP), 6)
    W = windows(T)
    masks = [(ts >= a - 1e-9) & (ts <= b + 1e-9) for a, b in W]
    ends = [(int(np.argmin(np.abs(ts - a))), int(np.argmin(np.abs(ts - b)))) for a, b in W]
    cols = []
    k0 = 0
    for _n, lo, hi, k in signals:
        knots = np.linspace(0.0, T, k)
        vals = lo + U[:, k0:k0 + k] * (hi - lo)
        S = PchipInterpolator(knots, vals, axis=1)(ts)            # (n, len(ts))
        for (a, b), msk, (ia, ib) in zip(W, masks, ends):
            seg = S[:, msk]
            cols += [seg.max(1), seg.min(1), seg.mean(1), (S[:, ib] - S[:, ia]) / (b - a)]
        k0 += k
    return np.column_stack(cols)


def features(spec: str, U: np.ndarray) -> np.ndarray:
    U = np.atleast_2d(np.clip(np.asarray(U, float), 0, 1))
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    F = map_features(m["signals"], m["T"], U)
    return np.hstack([F, U])                                          # raw control points (unit) appended


def norm_stats(spec: str):
    d = arch.dims(spec)
    S = qmc.Sobol(d, scramble=True, seed=SOBOL_NORM_SEED).random(SOBOL_NORM_N)
    F = features(spec, S)
    mu, sd = F.mean(0), F.std(0)
    return mu, np.where(sd > 0, sd, 1.0)
