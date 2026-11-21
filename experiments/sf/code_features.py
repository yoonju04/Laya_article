"""Deterministic code features (ablation A1), the ARCH analogue of the repo's 05a deterministic features (DF-01..):
hand-written formulas whose constants are READ from the model files (never typed in), computed from the candidate
input only (no simulation, no re-simulation of the model's dynamics).

  AT: the shift schedule tables of Autotrans_shift (interp_up: uptab over upth; interp_down: downtab over downth,
      values from sldemo_autotrans_data.mat) evaluated at the throttle control points; features = mean over control
      points of the 1->2, 3->4 up-shift speed thresholds and the 2->1, 4->3 down-shift speed thresholds (4 features).
  CC: the only code thresholds are guards on inter-car distances (y - y_in), not on inputs; a formula from inputs to
      those distances would require re-simulating the dynamics. No deterministic code feature is defined for CC, so
      A1 == A0 on CC (declared before any result).
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from . import arch

NAMES = {"AT": ["df_up12", "df_up34", "df_down21", "df_down43"], "CC": []}


@lru_cache(maxsize=None)
def _at_tables():
    import scipy.io
    d = scipy.io.loadmat(str(arch.MODELS / "sldemo_autotrans_data.mat"))
    return (d["upth"].ravel(), d["uptab"], d["downth"].ravel(), d["downtab"])


def features(spec: str, u) -> np.ndarray:
    model = arch.SPECS[spec]["model"]
    if model == "CC":
        return np.zeros(0)
    upth, uptab, downth, downtab = _at_tables()
    thr = arch.control_points(spec, u)[0]["values"]          # throttle control points
    up = np.column_stack([np.interp(thr, upth, uptab[:, g]) for g in range(3)])       # gear g -> g+1
    dn = np.column_stack([np.interp(thr, downth, downtab[:, g]) for g in range(1, 4)])  # gear g+1 -> g
    return np.array([up[:, 0].mean(), up[:, 2].mean(), dn[:, 0].mean(), dn[:, 2].mean()])


def pool_features(spec: str, pool: np.ndarray) -> np.ndarray:
    return np.array([features(spec, u) for u in pool]).reshape(len(pool), -1)
