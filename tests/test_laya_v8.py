"""v8 pre-run unit tests: reward edge cases, probability normalisation, seed reset, v7 replay match, no leakage."""
import glob
import json
import re
from pathlib import Path

import numpy as np
import pytest

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v6 import tables as TB
from experiments.laya_v8 import exp2_analysis as E2A
from experiments.laya_v8 import replay_v8 as RP8
from experiments.laya_v8 import router_v8 as R8
from experiments.laya_v8 import run_campaigns as RC8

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


def test_reward_cases():
    # no-change
    assert R8.compute_reward(10.0, 10.0, False, "rel") == 0.0
    # worsening
    assert R8.compute_reward(10.0, 15.0, False, "rel") == 0.0
    # partial improvement (matches prompt example 563.84 -> 417.15)
    assert R8.compute_reward(563.84, 417.15, False, "rel") == pytest.approx(146.69 / 563.84, rel=1e-9)
    # falsification when rho_parent > 0 (clipped to 1.0; matches 0.999 -> -0.209)
    assert R8.compute_reward(0.999, -0.209, True, "rel") == 1.0
    # rho_parent == 0: 1 iff falsifies, else 0
    assert R8.compute_reward(0.0, -0.01, True, "rel") == 1.0
    assert R8.compute_reward(0.0, 0.0, False, "rel") == 0.0
    assert R8.compute_reward(0.0, 2.5, False, "rel") == 0.0
    # invalid child
    assert R8.compute_reward(10.0, None, False, "rel") == 0.0
    # count mode matches v7
    assert R8.compute_reward(10.0, 9.99, False, "count") == 1.0
    assert R8.compute_reward(10.0, 10.0, False, "count") == 0.0
    assert R8.compute_reward(10.0, 12.0, False, "count") == 0.0
    assert R8.compute_reward(10.0, None, False, "count") == 0.0


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize("mode", ["uniform", "s1"])
def test_probabilities_sum_to_one_and_update_formula(spec, mode):
    r = R8.V8Router(spec, s1(), f1_mode=mode, adapt=True, reward_mode="rel")
    for p in ("p0", "p1"):
        opts, p0 = r.f1(p)
        assert opts == ["throttle", "brake"]
        assert abs(p0.sum() - 1.0) < 1e-12
        # first edit uses p0; after 1st obs uses formula
        r.observe_reward(p, "throttle", 0.25)
        w = 2.0 * p0 + np.array([0.25, 0.0])
        exp = 0.8 * w / w.sum() + 0.1
        _, q = r.f1(p)
        assert abs(q.sum() - 1.0) < 1e-12
        assert np.allclose(q, exp)
        # zero reward also keeps sum=1
        r.observe_reward(p, "brake", 0.0)
        _, q2 = r.f1(p)
        assert abs(q2.sum() - 1.0) < 1e-12
        assert np.allclose(q2, exp)  # 0 added to brake keeps w identical


def test_zero_first_observation_behaviour_matches_v7():
    r_cnt = R8.V8Router("AT6b", s1(), "s1", True, "count")
    r_rel = R8.V8Router("AT6b", s1(), "s1", True, "rel")
    r_cnt.observe_reward("p0", "brake", 0.0)
    r_rel.observe_reward("p0", "brake", 0.0)
    assert np.allclose(r_cnt.f1("p0")[1], r_rel.f1("p0")[1])
    # p1 untouched until observed
    assert np.allclose(r_rel.f1("p1")[1], r_rel.p0["p1"][1])


@pytest.mark.parametrize("mode", ["uniform", "s1"])
def test_seed_reset_and_determinism(mode):
    sut1 = DE.TraceSUT("AT6b", sim_fn=fake_sim)
    rec1 = DE.Recorder(None, {})
    r1 = R8.V8Router("AT6b", s1(), f1_mode=mode, adapt=True, reward_mode="rel")
    t1 = []
    R8.run_campaign("AT6b", 4, r1, sut1, rec1, budget=40, traj=t1)

    # Fresh router on same seed must reproduce identically
    sut2 = DE.TraceSUT("AT6b", sim_fn=fake_sim)
    rec2 = DE.Recorder(None, {})
    r2 = R8.V8Router("AT6b", s1(), f1_mode=mode, adapt=True, reward_mode="rel")
    t2 = []
    R8.run_campaign("AT6b", 4, r2, sut2, rec2, budget=40, traj=t2)
    assert [r["x"] for r in rec1.rows] == [r["x"] for r in rec2.rows]
    assert t1 == t2

    # Different seeds use independent fresh routers starting at p0
    r_s5 = R8.V8Router("AT6b", s1(), f1_mode=mode, adapt=True, reward_mode="rel")
    assert all(r_s5.n_obs[p] == 0 and np.allclose(r_s5.reward_sum[p], 0.0) for p in r_s5.p0)
    assert np.allclose(r_s5.f1("p0")[1], r1.p0["p0"][1])


def test_v8_count_replays_all_v7_adapt_campaigns():
    fs = sorted(f for f in glob.glob("results/laya_v7/exp3/lane*/AT6*_ADAPT*_s*.jsonl")
                if not f.endswith("edits.jsonl") and not f.endswith("f1traj.jsonl"))
    if not fs:
        pytest.skip("v7 exp3 raw logs not present")
    assert len(fs) == 40
    for f in fs:
        mode = "uniform" if "_ADAPTU_" in f else "s1"
        assert RP8.replay(f, S1, mode, True, "count")["identical"]


def test_no_leakage_and_refuses_forbidden_specs(tmp_path):
    assert TB.sha256_file(S1) == TB.EXPECTED_S1_SHA
    for f in ("router_v8.py", "run_campaigns.py"):
        src = Path("experiments/laya_v8", f).read_text()
        assert not re.search(r"exp2|results/laya_v7|results/laya_v8", src), f
        assert "openai" not in src.lower() and "nebius" not in src.lower()
    for spec in ("AT6a", "AT6abc"):
        with pytest.raises(SystemExit):
            RC8.main(["--spec", spec, "--tasks", "1:RELU", "--s1-table", S1, "--out", str(tmp_path), "--i-am-launching"])


def test_exp2_analysis_consistency():
    p = Path("results/laya_v7/scores.json")
    if not p.exists():
        pytest.skip("v7 scores not present")
    res = E2A.analyze(p)
    assert res["n_parents"] == 20
    assert len(res["falsifying_parents"]) == 4
    s = res["summary"]
    assert s["strictly_different"] + s["agree"] + s["tie_freq"] + s["tie_best"] == 20
