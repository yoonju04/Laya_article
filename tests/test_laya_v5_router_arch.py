"""S1 router / editor / arm-B tests (user t473u). Placeholder and hand-made tables only (labelled); no simulation."""
import numpy as np
import pytest

from experiments.laya_ft import questions as QR
from experiments.laya_v5 import arch_questions as AQ
from experiments.laya_v5.router_arch import ProbTable, Router, apply_edit, check_edit, make_edits
from experiments.sf import methods_s1 as MS
from experiments.sf import methods_v2 as M


def table_with(spec, overrides, source="PLACEHOLDER"):
    base = ProbTable.placeholder([spec], seed=1, kind="uniform")
    rows = []
    for (sp, p, qid), pr in base.p.items():
        rows.append(dict(spec=sp, predicate=p, qid=qid, probabilities=overrides.get((p, qid), pr)))
    return ProbTable(rows, source)


def test_forbidden_specs_refused():
    for s in ("AT6a", "AT6abc"):
        with pytest.raises(ValueError):
            AQ.conditions(s)


def test_question_set_complete_and_q7_text_identical():
    qs = AQ.questions_for("AT6b")
    q7 = [q for q in qs if q[2].split(".")[1] == "Q7"]
    assert len(q7) == 2 * 2 * 15 * 4                       # conditions x signals x windows x stats, no top-8 cut
    c, _f, qid, qd, ctx = q7[0]
    stl = AQ._ren("(G[0,30] (rpm < 3000)) -> (G[0,8] (speed < 50))", "AT")
    assert qd == QR.render_eval_q7(stl, c["text"], c["role"], 50.0, ctx["signal"], ctx["scale"], ctx["location"], ctx["statistic"])
    roles = {c["predicate"]: c["role"] for c in AQ.conditions("AT6b")}
    assert roles == {"p0": "preserve", "p1": "violate"}
    assert all("robust" not in q[3]["instructions"].lower() for q in qs)


def test_signal_sampled_by_weight_not_argmax():
    t = table_with("AT6b", {("p0", "p0.Q1"): {"throttle": 0.3, "brake": 0.7}, ("p1", "p1.Q1"): {"throttle": 0.3, "brake": 0.7}})
    r, rng = Router("AT6b", t), np.random.default_rng(0)
    sig = [r.sample(rng)["signal"] for _ in range(3000)]
    assert 0.25 < sig.count("throttle") / 3000 < 0.35


def test_scale_tables_and_full_window():
    t = table_with("AT6b", {("p0", "p0.Q2.throttle"): {"1": 1, "2": 0, "4": 0, "8": 0},
                            ("p0", "p0.Q2.brake"): {"1": 0, "2": 0, "4": 0, "8": 1},
                            ("p0", "p0.Q5.brake.8"): {str(k): float(k == 7) for k in range(1, 9)},
                            ("p0", "p0.Q4.brake.4"): {str(k): float(k == 1) for k in range(1, 5)}})
    r, rng = Router("AT6b", t), np.random.default_rng(1)
    for _ in range(400):
        c = r.sample(rng)
        if c["predicate"] != "p0":
            continue
        if c["signal"] == "throttle":
            assert (c["scale"], c["location"], c["window"]) == (1, 1, (0.0, 50.0))
        else:
            assert (c["scale"], c["location"]) == (8, 7)      # Q5 table only, Q4 ignored
        assert c["stat_table"] == "per-signal (Q6)"


def test_q7_role_interpretation():
    ov = {}
    for p in ("p0", "p1"):
        for s in ("throttle", "brake"):
            ov[(p, f"{p}.Q2.{s}")] = {"1": 1, "2": 0, "4": 0, "8": 0}
            for st in ("max", "min", "mean", "slope"):
                ov[(p, f"{p}.Q7.{s}.1.1.{st}")] = {"lower": 1.0, "higher": 0.0}   # feature up -> margin down
    r, rng = Router("AT6b", table_with("AT6b", ov)), np.random.default_rng(2)
    for _ in range(300):
        c = r.sample(rng)
        # violate (consequent must fail): margin down is wanted -> increase; preserve: margin up wanted -> decrease
        assert c["direction"] == (1 if c["role"] == "violate" else -1)


def test_conditions_never_mixed():
    ov = {("p0", "p0.Q1"): {"throttle": 1.0, "brake": 0.0}, ("p1", "p1.Q1"): {"throttle": 0.0, "brake": 1.0}}
    r, rng = Router("AT6b", table_with("AT6b", ov)), np.random.default_rng(3)
    for _ in range(200):
        c = r.sample(rng)
        assert c["signal"] == ("throttle" if c["predicate"] == "p0" else "brake")
        assert c["role"] == ("preserve" if c["predicate"] == "p0" else "violate")


def test_f6_off_and_not_scoring():
    t = ProbTable.placeholder(["AT6b"], seed=4)
    with pytest.raises(NotImplementedError):
        Router("AT6b", t, use_f6=True)
    c = Router("AT6b", t).sample(np.random.default_rng(0))
    assert set(c["f6_logged_only"]) == set(AQ.STATE_Q)


def test_q7_cache():
    r = Router("AT6b", ProbTable.placeholder(["AT6b"], seed=5))
    rng = np.random.default_rng(0)
    for _ in range(500):
        r.sample(rng)
    assert len(r.q7_cache) < r.n_q7_lookups and len(r.q7_cache) <= 240


@pytest.mark.parametrize("spec", ["AT6b", "CC5"])
def test_first_half_mean_throttle_moves(spec):
    d = M.init_design(10 if spec.startswith("AT") else 20, 1)
    u0 = d[0]
    T = 50.0 if spec.startswith("AT") else 100.0
    for s in (1, -1):
        c = dict(signal_index=0, window=(0.0, T / 2), statistic="mean", direction=s)
        u1 = apply_edit(spec, u0, c, 0.2)
        chk = check_edit(spec, u0, u1, c)
        assert chk["effective"] and np.sign(chk["stat_after"] - chk["stat_before"]) == s
        k = 7 if spec.startswith("AT") else 10
        assert np.allclose(u1[k:], u0[k:])                    # other signal untouched


def test_saturation_logged_resampled_then_filled():
    t = table_with("AT6b", {(p, f"{p}.Q1"): {"throttle": 1.0, "brake": 0.0} for p in ("p0", "p1")} |
                   {(p, f"{p}.Q6.throttle"): {"max": 0, "min": 0, "mean": 1, "slope": 0} for p in ("p0", "p1")} |
                   {(p, f"{p}.Q7.throttle.{n}.{l}.mean"): {"lower": 0.0, "higher": 1.0}
                    for p in ("p0", "p1") for n in (1, 2, 4, 8) for l in range(1, n + 1)})
    # p1 = violate -> P(increase) = P(lower) = 0 -> decrease; p0 = preserve -> increase. Base all-0: decrease saturates.
    r, rng, log = Router("AT6b", t), np.random.default_rng(0), []
    out = make_edits("AT6b", r, [np.zeros(10)], 30, rng, set(), log=log)
    assert any(e["reason"] == "no_effective_change" for e in log)
    for e in out:
        assert e is None or e[1]["direction"] == 1
    # both conditions want a DECREASE of mean throttle; base all-0 -> every attempt saturates -> slot = None (fill)
    q7 = {"p0": {"lower": 1.0, "higher": 0.0}, "p1": {"lower": 0.0, "higher": 1.0}}
    ov = {(p, f"{p}.Q1"): {"throttle": 1.0, "brake": 0.0} for p in ("p0", "p1")}
    ov |= {(p, f"{p}.Q6.throttle"): {"max": 0, "min": 0, "mean": 1, "slope": 0} for p in ("p0", "p1")}
    ov |= {(p, f"{p}.Q7.throttle.{n}.{l}.mean"): q7[p] for p in ("p0", "p1") for n in (1, 2, 4, 8) for l in range(1, n + 1)}
    log2 = []
    out2 = make_edits("AT6b", Router("AT6b", table_with("AT6b", ov)), [np.zeros(10)], 6, np.random.default_rng(1), set(), log=log2)
    assert out2 == [None] * 6 and len(log2) == 6 * 5 and all(e["reason"] == "no_effective_change" for e in log2)


def _mock_sut(u):
    u = np.asarray(u)
    rho = float(np.sum((u - 0.8) ** 2) - 0.02)
    return dict(robustness=rho, status="valid", violation=rho < 0)


def _run(arm, seed, budget, table=None, mix=MS.MIX):
    ev = M.Evaluator(_mock_sut, budget, lambda r: None)
    try:
        if arm == "A":
            M.run_v2(ev, 10, seed, "gp", lambda U: np.asarray(U), None)
        else:
            MS.run_s1arm(ev, 10, seed, "AT6b", Router("AT6b", table) if table else None, mix)
    except (M.Falsified, M.BudgetExhausted):
        pass
    return np.asarray(ev.X), ev.n


def test_mix0_identical_to_arm_A():
    XA, nA = _run("A", 1, 36)
    XB, nB = _run("B", 1, 36, ProbTable.placeholder(["AT6b"], seed=0), mix=0.0)
    assert nA == nB and np.array_equal(XA, XB)


def test_pool_size_and_budget_matched():
    t = ProbTable.placeholder(["AT6b"], seed=0)
    d, seed = 10, 1
    X0 = M.init_design(d, seed)
    y0 = np.array([_mock_sut(u)["robustness"] for u in X0])
    seen = {np.round(u, 12).tobytes() for u in X0}
    C, src = M.candidates(d, seed, 1, X0, y0, seen)
    C2, src2, meta, info = MS.s1_pool(d, seed, 1, X0, y0, seen, "AT6b", Router("AT6b", t))
    assert len(C2) == len(C) and info["n_s1"] + info["n_fill"] == round(MS.MIX * len(C))
    assert len({np.round(c, 12).tobytes() for c in C2}) == len(C2)
    assert not ({np.round(c, 12).tobytes() for c in C2} & seen)
    XB, nB = _run("B", 1, 36, t)
    assert nB <= 36
