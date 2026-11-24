"""H-human (positive control P1): hand-written features from code values, written by the experimenter from the model
source only (no simulation, no pilot data). Fixed in protocol v2-final §6.3.

AT (all AT specs): the 4 v1 A1 features (code_features.py): signed distance of throttle control points to the
  shift-schedule thresholds (interp_up / interp_down tables) of gear pairs 1-2, 3-4 (up) and 2-1, 4-3 (down).
CC (all CC specs): leader-car (Car 1 chart: v_dot = -Throttle - Brake*v, y_dot = v, y(0)=v(0)=0) integrated by
  forward Euler on the input table; the followers react to gaps with guards 5/10/15/20 (Car 2..5 charts). Features:
  h1 = mean leader speed over [0,50] s, h2 = mean leader speed over [50,100] s, h3 = most negative leader acceleration,
  h4 = leader displacement at 100 s.
"""
from __future__ import annotations

import numpy as np

from . import arch, code_features


def _cc(spec, U):
    out = np.empty((len(U), 4))
    for i, u in enumerate(U):
        tab = arch.input_table(spec, u)
        t, thr, brk = tab[:, 0], tab[:, 1], tab[:, 2]
        dt = np.diff(t, prepend=t[0])
        v = np.zeros_like(t); acc = np.zeros_like(t)
        for k in range(1, len(t)):
            a = -thr[k - 1] - brk[k - 1] * v[k - 1]
            acc[k] = a
            v[k] = v[k - 1] + a * dt[k]
        y = np.cumsum(v * dt)
        out[i] = [v[t <= 50].mean(), v[t >= 50].mean(), acc.min(), y[-1]]
    return out


def features(spec: str, U: np.ndarray) -> np.ndarray:
    if arch.SPECS[spec]["model"] == "AT":
        return code_features.pool_features(spec, U)
    return _cc(spec, U)


NAMES = {"AT": ["df_up12", "df_up34", "df_down21", "df_down43"],
         "CC": ["lead_v_mean_0_50", "lead_v_mean_50_100", "lead_acc_min", "lead_disp_100"]}
