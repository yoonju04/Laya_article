"""v7 pre-run tests: normalisation, identical-apart-from-F1, seed reproduction, no result leakage."""
import glob
import json
import re
from pathlib import Path

import numpy as np
import pytest

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v6 import tables as TB
from experiments.laya_v7 import exp2_candidates as E2
from experiments.laya_v7 import replay as RP
from experiments.laya_v7 import router_v7 as R

S1 = "results/laya_v6/direct_edit/tables/s1_arch_table.jsonl"
SPECS = ("AT6b", "AT6c")


def fake_sim(U, scale=1.0):
    t = U[:, 0]
    th, br = U[:, 1], U[:, 2]
    speed = np.maximum(np.cumsum(0.02 * th - 0.004 * br) * (t[1] - t[0]) * 30 * scale, 0.0)
    return t, np.column_stack([speed, 900 + 28 * th + 5 * speed, np.ones_like(t)])


def s1():
    rows, src = TB.load(S1)
    return DE.Table(rows, src)


def camp(spec, seed, mode, adapt, sim=fake_sim):
    sut = DE.TraceSUT(spec, sim_fn=sim)
    rec = DE.Recorder(None, {})
    router = R.V7Router(spec, s1(), mode, adapt)
    traj = []
    out, ev, _s, elog = R.run_campaign(spec, seed, router, sut, rec, budget=100, traj=traj)
    return out, rec.rows, elog, traj, router


# ---------- normalisation ----------
@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize("mode", ["s1", "mix", "uniform"])
def test_f1_normalised_and_values(spec, mode):
    r = R.V7Router(spec, s1(), mode, adapt=True)
    t = s1()
    for p in r.p0:
        opts, q = r.f1(p)
        assert opts == ["throttle", "brake"] and abs(q.sum() - 1) < 1e-12
        o, w = t.get(spec, p, f"{p}.Q1")
        exp = {"s1": w, "mix": 0.5 * w + 0.25, "uniform": np.array([0.5, 0.5])}[mode]
        assert np.allclose(q, exp)
        # adaptive formula after observations
        r.observe(p, "throttle", True); r.observe(p, "brake", False); r.observe(p, "throttle", True)
        w2 = 2 * exp + np.array([2, 0])
        assert r.n_obs[p] == 3
        assert np.allclose(r.f1(p)[1], 0.8 * w2 / w2.sum() + 0.1) and abs(r.f1(p)[1].sum() - 1) < 1e-12


def test_non_adaptive_ignores_feedback():
    r = R.V7Router("AT6b", s1(), "uniform", adapt=False)
    before = r.f1_state(); r.observe("p0", "throttle", True); assert r.f1_state() == before


def test_first_edit_uses_initial_f1_and_atoms_independent():
    r = R.V7Router("AT6c", s1(), "s1", adapt=True)
    p1_0 = r.f1("p1")[1].copy()
    r.observe("p0", "throttle", True)
    assert np.allclose(r.f1("p1")[1], p1_0) and not np.allclose(r.f1("p0")[1], r.p0["p0"][1])


@pytest.mark.parametrize("spec", SPECS)
def test_exp2_s1_weights_normalised(spec):
    init = json.loads(Path("results/laya_v7/exp2_init_rows.json").read_text())
    pl = E2.plan_parent(spec, 1, s1(), E2.select_parent(init[f"{spec}|1"]))
    v = [c for c in pl["candidates"] if c["status"] == "valid"]
    assert abs(sum(c["s1_weight"] for c in v) - 1) < 1e-9 and pl["s1_draw"] in [c["cand"] for c in v]
    assert len({(c["signal"], c["scale"], c["location"], c["statistic"], c["direction"]) for c in pl["candidates"]}) == 16


# ---------- identical apart from F1 ----------
@pytest.mark.parametrize("spec", SPECS)
def test_s1_mode_sample_equals_v6_router(spec):
    a, b = DE.DirectRouter(spec, s1()), R.V7Router(spec, s1(), "s1", False)
    rng = np.random.default_rng(0)
    for _ in range(2000):
        u = rng.random(6)
        assert a.sample(u) == b.sample(u)


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize("mode", ["mix", "uniform"])
def test_only_q1_differs(spec, mode):
    """Same u6: everything after Q1 follows S1 given the chosen signal; Q1 dist is the only changed distribution."""
    a, b = DE.DirectRouter(spec, s1()), R.V7Router(spec, s1(), mode, False)
    rng = np.random.default_rng(1)
    for _ in range(2000):
        u = rng.random(6)
        cb = b.sample(u)
        if a.sample(u)["signal"] == cb["signal"]:
            assert {k: v for k, v in a.sample(u)["probs"].items() if not k.endswith(".Q1")} == \
                   {k: v for k, v in cb["probs"].items() if not k.endswith(".Q1")}
            assert {k: v for k, v in a.sample(u).items() if k != "probs"} == {k: v for k, v in cb.items() if k != "probs"}


def test_v7_s1_replays_every_v6_l1_campaign():
    fs = sorted(f for f in glob.glob("results/laya_v6/direct_edit/lane*/AT6*_L1_s*.jsonl") if not f.endswith("edits.jsonl"))
    if not fs:
        pytest.skip("v6 raw logs not present")
    assert len(fs) == 20
    assert all(RP.replay(f, S1, "s1", False)["identical"] for f in fs)


def test_v7_s1_campaign_equals_v6_campaign_fake_sim():
    for seed in (1, 4):
        sut = DE.TraceSUT("AT6b", sim_fn=fake_sim); rec = DE.Recorder(None, {})
        DE.run_campaign("AT6b", seed, DE.DirectRouter("AT6b", s1()), sut, rec, 100)
        _o, rows, _e, _t, _r = camp("AT6b", seed, "s1", False)
        k = ("x", "robustness", "cand_source", "parent_eval_idx", "delta", "edit")
        assert [{x: r.get(x) for x in k} for r in rec.rows] == [{x: r.get(x) for x in k} for r in rows]


# ---------- seed reproduction ----------
@pytest.mark.parametrize("mode,adapt", [("mix", False), ("uniform", True), ("s1", True), ("uniform", False)])
def test_seed_reproduction(mode, adapt):
    a = camp("AT6c", 3, mode, adapt); b = camp("AT6c", 3, mode, adapt)
    assert [r["x"] for r in a[1]] == [r["x"] for r in b[1]] and a[3] == b[3]
    assert [r["x"] for r in a[1][:12]] == [r["x"] for r in camp("AT6c", 3, "s1", False)[1][:12]]   # shared init


def test_adapt_trajectory_follows_rule():
    _o, rows, _e, traj, router = camp("AT6b", 2, "uniform", True)
    assert traj
    cnt = {p: np.zeros(2) for p in ("p0", "p1")}; n = {"p0": 0, "p1": 0}
    for t in traj:
        p0 = np.array([0.5, 0.5])
        exp = p0 if n[t["atom"]] == 0 else (lambda w: 0.8 * w / w.sum() + 0.1)(2 * p0 + cnt[t["atom"]])
        assert np.allclose(list(t["f1_before"][t["atom"]].values()), exp, atol=1e-6)
        n[t["atom"]] += 1; cnt[t["atom"]][["throttle", "brake"].index(t["signal"])] += t["improved"]


def test_exp2_plan_deterministic():
    init = json.loads(Path("results/laya_v7/exp2_init_rows.json").read_text())
    p = E2.select_parent(init["AT6c|7"])
    assert E2.plan_parent("AT6c", 7, s1(), p) == E2.plan_parent("AT6c", 7, s1(), p)


# ---------- no leakage ----------
def test_tables_unchanged():
    assert TB.sha256_file(S1) == TB.EXPECTED_S1_SHA


def test_no_exp2_or_result_paths_in_campaign_code():
    for f in ("router_v7.py", "run_campaigns.py"):
        src = Path("experiments/laya_v7", f).read_text()
        assert not re.search(r"exp2|results/laya_v7|laya_v6/direct_edit/lane", src), f
        assert "openai" not in src.lower() and "nebius" not in src.lower()


def test_feedback_only_touches_f1():
    """After observations the S1 table object used for F2-F5 is unchanged."""
    t = s1(); snap = json.dumps({str(k): v[1].tolist() for k, v in t.p.items()}, sort_keys=True)
    r = R.V7Router("AT6b", t, "s1", True)
    for _ in range(50):
        r.observe("p0", "throttle", True); r.observe("p1", "brake", False)
    assert json.dumps({str(k): v[1].tolist() for k, v in t.p.items()}, sort_keys=True) == snap


def test_runner_refuses_specs(tmp_path):
    from experiments.laya_v7 import run_campaigns as RC
    for spec in ("AT6a", "AT6abc"):
        with pytest.raises(SystemExit):
            RC.main(["--spec", spec, "--tasks", "1:MIXF1", "--s1-table", S1, "--out", str(tmp_path), "--i-am-launching"])
        with pytest.raises(SystemExit):
            E2.main(["--spec", spec, "--init-rows", "x", "--s1-table", S1, "--out", str(tmp_path), "--i-am-launching"])
