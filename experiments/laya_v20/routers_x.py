"""v20 exploratory additions (user t586u, 'R1 결과를 본 뒤 추가한 탐색적 분석'): stochastic fixed-score router (LOGIT)."""
from __future__ import annotations

import numpy as np

from . import routers as RT


class StochScore(RT.Router):
    """Fixed per-template score; choose ~ 0.9*softmax(score over the pool) + 0.1/K; no update."""

    def __init__(self, score_by_template, name="LOGIT"):
        self.sc, self.name = np.asarray(score_by_template, float), name

    def route(self, s):
        sc = self.sc[np.asarray(s["cands"])]
        K = len(sc)
        p = 0.9 * RT.softmax(sc) + 0.1 / K
        i = int(self.rng.choice(K, p=p / p.sum()))
        self.pending = (i, s["parent_rho"], float(p[i]))
        return i
