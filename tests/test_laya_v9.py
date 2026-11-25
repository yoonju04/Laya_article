"""v9 pre-run tests: min-rho oracle selection, budget vs oracle separation, tie-break, invalid/dup/short-slot,
seed reproduction, forbidden specs, and Section-6 mechanical verdict rules."""
import numpy as np
import pytest

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v9 import oracle_v9 as OV9
from experiments.laya_v9 import score_v9 as SV9


def fake_sim(U, scale=1.0):
    t = U[:, 0]
    th, br = U[:, 1], U[:, 2]
    speed = np.maximum(np.cumsum(0.02 * th - 0.004 * br) * (t[1] - t[0]) * 30 * scale, 0.0)
    return t, np.column_stack([speed, 900 + 28 * th + 5 * speed, np.ones_like(t)])


def test_oracle_picks_min_overall_rho_and_budget_separation():
    calls = {"n": 0}

    def counting_sim(U):
        calls["n"] += 1
        return fake_sim(U)

    sut = DE.TraceSUT("AT6b", sim_fn=counting_sim)
    rec = DE.Recorder(None, {})
    res = OV9.run_oracle_campaign("AT6b", seed=1, sut=sut, record=rec, budget=15)
    ev = res["ev"]
    # Budget used = 15 (12 init + 3 edit steps) -> or fewer if falsified early
    assert ev.n <= 15
    assert len(rec.rows) == ev.n
    assert len(sut.traces) == ev.n
    n_edit_steps = sum(1 for r in rec.rows if r.get("cand_source") == "oracle_edit")
    assert n_edit_steps == len(res["oracle_steps"])
    # Each step ran <= 16 oracle sims, and winner was NOT re-simulated in MATLAB
    assert res["oracle_sims"] <= 16 * n_edit_steps
    assert calls["n"] == 12 + res["oracle_sims"] + sum(1 for r in rec.rows if r.get("cand_source") == "fallback_sobol")
    # Every oracle step picked the exact minimum overall rho in its valid simulated menu
    for r, st in zip([x for x in rec.rows if x.get("cand_source") == "oracle_edit"], res["oracle_steps"]):
        valid_rhos = [c["robustness"] for c in st["candidates"] if c["status"] == "valid"]
        assert st["chosen_rho"] == min(valid_rhos)
        assert r["robustness"] == st["chosen_rho"]
        assert r["edit"]["oracle_cand"] == st["chosen_cand"]


def _strip_t(steps):
    return [{k: (v if k != "candidates" else [{kk: vv for kk, vv in c.items() if kk != "sim_s"} for c in v])
             for k, v in st.items()} for st in steps]


def test_seeded_tie_break_and_constant_sim():
    def const_sim(U):
        t = U[:, 0]
        return t, np.column_stack([np.full_like(t, 20.0), np.full_like(t, 1500.0), np.ones_like(t)])

    r1 = OV9.run_oracle_campaign("AT6b", 2, DE.TraceSUT("AT6b", sim_fn=const_sim), DE.Recorder(None, {}), budget=14)
    r2 = OV9.run_oracle_campaign("AT6b", 2, DE.TraceSUT("AT6b", sim_fn=const_sim), DE.Recorder(None, {}), budget=14)
    assert r1["oracle_steps"][0]["n_tied_min"] > 1
    assert _strip_t(r1["oracle_steps"]) == _strip_t(r2["oracle_steps"])


def test_invalid_candidate_and_all_invalid_fallback_and_cap():
    # Sim that fails once every 3 calls (invalid), and still completes
    cnt = {"k": 0}

    def flaky_sim(U):
        cnt["k"] += 1
        if cnt["k"] > 12 and cnt["k"] % 3 == 0:
            raise RuntimeError("boom")
        return fake_sim(U)

    res = OV9.run_oracle_campaign("AT6c", 1, DE.TraceSUT("AT6c", sim_fn=flaky_sim), DE.Recorder(None, {}), budget=14)
    assert any(st["n_invalid"] > 0 for st in res["oracle_steps"])
    # Selected step must still be valid
    for st in res["oracle_steps"]:
        if st["chosen_cand"] is not None:
            chosen = next(c for c in st["candidates"] if c["cand"] == st["chosen_cand"])
            assert chosen["status"] == "valid"

    # All candidates invalid -> fallback Sobol
    cnt2 = {"k": 0}

    def all_edit_invalid(U):
        cnt2["k"] += 1
        if cnt2["k"] > 12 and cnt2["k"] <= 28:
            raise RuntimeError("all invalid")
        return fake_sim(U)

    res_fb = OV9.run_oracle_campaign("AT6c", 1, DE.TraceSUT("AT6c", sim_fn=all_edit_invalid), DE.Recorder(None, {}), budget=13)
    assert res_fb["ev"].n == 13
    assert res_fb["oracle_steps"][0]["chosen_signal"] == "fallback_sobol"

    # Oracle cap triggers cleanly when set small
    res_cap = OV9.run_oracle_campaign("AT6b", 1, DE.TraceSUT("AT6b", sim_fn=fake_sim), DE.Recorder(None, {}), budget=20, oracle_cap=10)
    assert res_cap["outcome"] == "cap_exceeded"
    assert res_cap["oracle_sims"] == 10


def test_seed_reproduction():
    a = OV9.run_oracle_campaign("AT6c", 4, DE.TraceSUT("AT6c", sim_fn=fake_sim), DE.Recorder(None, {}), budget=16)
    b = OV9.run_oracle_campaign("AT6c", 4, DE.TraceSUT("AT6c", sim_fn=fake_sim), DE.Recorder(None, {}), budget=16)
    assert a["outcome"] == b["outcome"]
    assert a["oracle_sims"] == b["oracle_sims"]
    assert _strip_t(a["oracle_steps"]) == _strip_t(b["oracle_steps"])


def test_refuses_forbidden_specs(tmp_path):
    for spec in ("AT6a", "AT6abc"):
        with pytest.raises(SystemExit):
            OV9.main(["--spec", spec, "--seeds", "1", "--out", str(tmp_path), "--i-am-launching"])
        with pytest.raises(AssertionError):
            OV9.run_oracle_campaign(spec, 1, DE.TraceSUT("AT6b", sim_fn=fake_sim), DE.Recorder(None, {}), budget=13)


def test_section6_mechanical_verdict_rules():
    # succ(A) = 14
    assert SV9.stage1_verdict(17, 14, 6, 0, 0.0312) == "upper_bound_gt_gp"
    assert SV9.stage1_verdict(17, 14, 5, 1, 0.2188) == "inconclusive"     # p >= 0.05
    assert SV9.stage1_verdict(16, 14, 6, 0, 0.0312) == "inconclusive"     # < 17
    assert SV9.stage1_verdict(14, 14, 4, 2, 0.6875) == "upper_bound_le_gp"
    assert SV9.stage1_verdict(11, 14, 1, 5, 0.2188) == "upper_bound_le_gp"
