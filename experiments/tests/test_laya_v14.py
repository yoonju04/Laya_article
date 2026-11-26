"""Unit tests for Laya v14 crisis-time features, change intervals, relations, sentences and R5 featurizer."""
from __future__ import annotations

import numpy as np

from experiments.laya_v14 import crit_features as CF
from experiments.laya_v14 import r5_ridge as R5
from experiments.sf import arch


def _traj(spec="AT6b"):
    tg = np.round(np.arange(0, 50.0001, 0.01), 6)
    speed = 40 + 5 * np.exp(-((tg - 6.2) ** 2))          # speed peak 45 at 6.2 s -> p1 margin min +5
    rpm = 2000 + 900 * np.exp(-((tg - 14.8) ** 2) / 4)   # rpm peak 2900 at 14.8 s -> p0 margin min +100
    gear = np.where(tg < 10, 2, 3).astype(float)
    return tg, speed, rpm, gear


def test_parent_crisis_values_and_determinism():
    tg, s, r, g = _traj()
    c = CF.parent_crisis("AT6b", tg, s, r, g)
    assert abs(c["p1"]["t_star"] - 6.2) < 1e-9 and abs(c["p1"]["min_margin"] - 5.0) < 1e-9 and c["p1"]["gear"] == 2
    assert abs(c["p0"]["t_star"] - 14.8) < 1e-9 and abs(c["p0"]["min_margin"] - 100.0) < 1e-9 and c["p0"]["gear"] == 3
    assert abs(c["p1"]["slope"]) < 1e-6 and c["deciding"] == "p1"
    assert c == CF.parent_crisis("AT6b", tg, s, r, g)


def test_parent_crisis_window_and_deciding_p0():
    tg, s, r, g = _traj()
    r2 = r + 1000                                          # RPM above 3000 -> p0 < 0 decides
    c = CF.parent_crisis("AT6c", tg, s + 30 * (tg > 9), r2, g)
    assert c["deciding"] == "p0" and c["p0"]["min_margin"] < 0
    c8 = CF.parent_crisis("AT6b", tg, s + 30 * (tg > 9), r2, g)   # speed jump after 8 s is outside AT6b's window
    assert c8["p1"]["t_star"] <= 8.0 and c["p1"]["t_star"] > 9.0


def test_relation_categories():
    assert CF.relation((0.0, 5.0), 6.2, 8.0) == "before"
    assert CF.relation((5.0, 7.0), 6.2, 8.0) == "spans"
    assert CF.relation((6.5, 7.0), 6.2, 8.0) == "after"
    assert CF.relation((8.5, 20.0), 6.2, 8.0) == "outside"
    assert CF.relation(None, 6.2, 8.0) == "none"


def test_change_interval_and_pre_sums():
    u = np.full(10, 0.5)
    cand = dict(cand=4, signal="throttle")                  # E2 cand 4: throttle mean over [12.5,25] (+)
    cu = CF.candidate_input("AT6b", u, 4, 0.2)
    iv, ts, dthr, dbrk = CF.change_interval("AT6b", u, cu, "throttle")
    assert iv is not None and iv[0] < 12.5 + 8.4 and iv[1] > 12.5   # PCHIP spreads beyond knots
    assert np.allclose(dbrk, 0)
    T0, T1 = arch.input_table("AT6b", u), arch.input_table("AT6b", cu)
    big = np.abs(T1[:, 1] - T0[:, 1]) > 1.0
    assert abs(ts[big][0] - iv[0]) < 1e-9 and abs(ts[big][-1] - iv[1]) < 1e-9
    tg, s, r, g = _traj()
    cr = CF.parent_crisis("AT6b", tg, s, r, g)
    cc = CF.candidate_crisis("AT6b", u, 0.2, cand, cr)
    assert cc["p1"]["pre_brk"] == 0.0
    pre = ts <= cr["p0"]["t_star"] + 1e-9
    assert abs(cc["p0"]["pre_thr"] - np.sum(dthr[pre]) * 0.05) < 1e-9


def test_sentences_format():
    tg, s, r, g = _traj()
    cr = CF.parent_crisis("AT6b", tg, s, r, g)
    sent = CF.crisis_sentence(cr)
    assert sent == ("\nThe speed check is closest to failing at 6.2 s (margin +5, gear 2). "
                    "The RPM check is closest at 14.8 s (margin +100, gear 3). The speed check currently decides rho.")
    cc = dict(interval=[0.0, 9.0], p0=dict(relation="before"), p1=dict(relation="outside"))
    assert CF.relation_sentence(cc) == "Change 0-9 s: outside speed window, before RPM crisis."
    cc = dict(interval=[12.55, 18.75], p0=dict(relation="spans"), p1=dict(relation="after"))
    assert CF.relation_sentence(cc).startswith("Change 12.6-18.8 s: after speed crisis, spans RPM crisis")
    assert CF.relation_sentence(dict(interval=None)) == "Change under 1% of range."


def test_r5_featurizer_shape():
    tg, s, r, g = _traj()
    cr = CF.parent_crisis("AT6b", tg, s, r, g)
    u = list(np.full(10, 0.5))
    vc = [dict(cand=0, signal="throttle", scale=2, location=1, window=[0.0, 25.0], statistic="mean", direction=1),
          dict(cand=15, signal="brake", scale=1, location=1, window=[0.0, 50.0], statistic="slope", direction=-1)]
    feat = dict(crisis=cr, cands=[dict(cand=c["cand"], **CF.candidate_crisis("AT6b", u, 0.2, c, cr)) for c in vc])
    st = dict(spec="AT6b", parent_rho=5.0, parent_p0=100.0, parent_p1=5.0, delta=0.2, valid_cands=vc)
    X = R5.featurize_r5(st, feat)
    assert X.shape == (2, len(R5.FEATURE_NAMES)) and np.all(np.isfinite(X))
    i = R5.FEATURE_NAMES.index("thr_x_dec_p1")
    assert X[0, i] == 1.0 and X[1, i] == 0.0
