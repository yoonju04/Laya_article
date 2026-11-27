"""MATLAB-free tests for v15 part B (experiments/laya_v15b). Run: python -m pytest experiments/tests/test_v15b.py -q"""
from __future__ import annotations

import sys
import types

import numpy as np
import pytest

if "matlab" not in sys.modules:                      # fake MATLAB Engine module (tests only)
    fake = types.ModuleType("matlab")
    fake.double = lambda rows: np.asarray(rows, float)
    sys.modules["matlab"] = fake

from experiments.laya_v15b import b_run as R
from experiments.laya_v15b import b_sut as B
from experiments.sf import arch

TG = np.round(np.arange(0.0, 50.0 + 1e-9, 0.01), 6)


def trace_from_stays(stays, base=3, tgt=4, n=len(TG)):
    """gear = base everywhere except [k, k+L) = tgt; also a coarse speed."""
    g = np.full(n, float(base))
    for k, L in stays:
        g[k:k + L] = tgt
    v = 40 + 10 * np.sin(TG / 7)
    return TG.copy(), np.column_stack([v, 2000 + 0 * v, g])


def U_const(th=20.0):
    ts = np.linspace(0, 50, int(50 // 0.05) + 2)
    return np.column_stack([ts, np.full_like(ts, th), np.zeros_like(ts)])


def test_tables_match_mat():
    import scipy.io as sio
    d = sio.loadmat(str(arch.MODELS / "sldemo_autotrans_data.mat"))
    assert np.allclose(d["upth"].ravel(), B.UPTH) and np.allclose(d["uptab"], B.UPTAB)
    assert np.allclose(d["downth"].ravel(), B.DOWNTH) and np.allclose(d["downtab"], B.DOWNTAB)


@pytest.mark.parametrize("spec,base,tgt", [("AT54", 3, 4), ("AT51", 2, 1)])
def test_pred_equals_official_rho(spec, base, tgt):
    rng = np.random.default_rng(0)
    cases = [[(k, L)] for k in (1, 5, 1000, 3000, 3009, 3010, 3011, 3020) for L in (100, 249, 250, 251, 252, 300)]
    for _ in range(300):
        m = int(rng.integers(0, 4))
        st, k = [], int(rng.integers(1, 400))
        for _ in range(m):
            L = int(rng.choice([int(rng.integers(1, 600)), int(rng.integers(245, 256))]))
            st.append((k, L))
            k += L + int(rng.integers(1, 800))
        cases.append([s for s in st if s[0] < len(TG)])
    cases.append([(4000, 1001)])                            # to the trace end: censored, outside window
    cases.append([(2900, len(TG) - 2900)])                  # censored stay inside window
    for st in cases:
        t, y = trace_from_stays(st, base, tgt)
        rho = arch.robustness_from_trace(spec, t, y)
        f = B.gear_features(t, y, U_const(), B.TARGET_GEAR[spec])
        assert f["stl_violation_pred"] == (rho < 0), (st, rho, f)
        if f["d_min"] is not None:
            P = dict(D_CAP=10.0, M_SCALE=20.0, BRANCH="gray", V_REF=50.0)
            assert (B.J(f, P) <= 0) == (rho < 0)


def test_censoring_and_window():
    t, y = trace_from_stays([(2900, len(TG) - 2900)])
    f = B.gear_features(t, y, U_const(), 4)
    assert f["d_min_censored"] is True and f["n_entries"] == 1 and f["d_min"] == pytest.approx((len(TG) - 2900) * 0.01)
    t, y = trace_from_stays([(3011, 50)])                   # entry at 30.11 s: not qualifying
    f = B.gear_features(t, y, U_const(), 4)
    assert f["n_entries"] == 0 and f["d_min"] is None and f["first_entry_any_t"] == pytest.approx(30.11)


def test_J_branches_ordered():
    P = dict(D_CAP=10.0, M_SCALE=20.0, BRANCH="gray", V_REF=50.0)
    t, y = trace_from_stays([(100, 4000)])
    fe = B.gear_features(t, y, U_const(), 4)
    t, y = trace_from_stays([])
    fn = B.gear_features(t, y, U_const(), 4)
    assert B.J(fe, P) < 1.0 <= B.J(fn, P) <= 2.0
    y1 = y.copy(); y1[:, 2] = 1.0
    f1 = B.gear_features(t, y1, U_const(), 4)
    assert B.J(f1, P) > B.J(fn, P)                       # gear 1 only is farther than gear 3
    for br in ("gray", "black"):
        Pb = dict(P, BRANCH=br)
        for gfix in (1.0, 2.0, 3.0):
            yy = y.copy(); yy[:, 2] = gfix
            for spec in B.B_SPECS:
                ff = B.gear_features(t, yy, U_const(), B.TARGET_GEAR[spec])
                if ff["d_min"] is None:
                    assert 1.0 <= B.J(ff, Pb) <= 2.0


class FakeEng:
    """arch_sim_i1 stand-in: gear rises with throttle level so inputs matter; deterministic."""

    def arch_sim_i1(self, mdl, T, U, nargout=2):
        U = np.asarray(U, float)
        t = TG.copy()
        th = np.interp(t, U[:, 0], U[:, 1])
        br = np.interp(t, U[:, 0], U[:, 2])
        v = np.cumsum(0.01 * (th / 10 - br / 40 - 0.5))
        v = np.maximum(v, 0)
        g = np.ones_like(v) + (v > 10) + (v > 25) + (v > 45)
        return t, np.column_stack([v, 1000 + 30 * th, g])


def test_b0_bit_identical_fake_engine():
    eng = FakeEng()
    ref, new = arch.ArchSUT("AT54", eng=eng), B.ArchSUTTraj("AT54", eng=eng)
    for u in R.b0_inputs():
        r0, r1, r2 = ref.simulate(u), new.simulate(u, return_traj=True), new.simulate(u)
        assert r0["robustness"] == r1["robustness"] == r2["robustness"]
        assert r1["traj"]["y"].shape[1] == 3 and "feat" in r1 and "traj" not in r2


def test_refusals():
    with pytest.raises(SystemExit):
        B.assert_b_spec("AT52")
    with pytest.raises(SystemExit):
        B.assert_b_spec("AT6a")
    with pytest.raises(SystemExit):
        R.main(["camp", "--spec", "AT51", "--tasks", "1:U-J", "--out", "/tmp/x", "--i-am-launching"])
    with pytest.raises(SystemExit):
        R.main(["b1", "--spec", "AT53", "--out", "/tmp/x", "--i-am-launching"])


@pytest.mark.parametrize("arm", R.ARMS)
def test_campaign_arms_run_fake(arm):
    P = dict(D_CAP=10.0, M_SCALE=20.0, BRANCH="gray", V_REF=50.0, frozen=True)
    sim = R.Sim("AT54", eng=FakeEng(), P=P)
    rows = []
    outcome, ev = R.run_campaign("AT54", 1, arm, sim, rows.append, budget=26 if arm.startswith("GP") else 30)
    assert outcome in ("budget", "falsified") and ev.n == len(rows)
    assert all(r["J"] is not None for r in rows if r["status"] == "valid")
    if arm.endswith("-J"):
        assert ev.y[0] == rows[0]["J"]
    else:
        assert ev.y[0] == rows[0]["robustness"]


def test_u_arms_share_streams_differ_only_in_parent_ranking():
    P = dict(D_CAP=10.0, M_SCALE=20.0, BRANCH="gray", V_REF=50.0, frozen=True)
    a, b = [], []
    R.run_campaign("AT54", 3, "U-rho", R.Sim("AT54", eng=FakeEng(), P=P), a.append, budget=12)
    R.run_campaign("AT54", 3, "U-J", R.Sim("AT54", eng=FakeEng(), P=P), b.append, budget=12)
    assert [r["x"] for r in a] == [r["x"] for r in b]       # shared 12 Sobol starts
