"""Unit tests for laya v10 menu generation, duplicate checking, rank combination, and uniform math."""
from __future__ import annotations

import math

import pytest

from experiments.laya_v10 import analyze_v10 as A
from experiments.laya_v10 import menu as M
from experiments.laya_v10 import prompts as P


def test_forbidden_specs_refused():
    for bad in ("AT6a", "AT6abc", "CC4", "CC5", "AT1"):
        with pytest.raises(ValueError):
            M.check_spec(bad)
        with pytest.raises(ValueError):
            M.generate_menu(bad, 1)
        with pytest.raises(ValueError):
            P.build_state_text(bad)


def test_menus_unique_and_diverse():
    data = M.generate_all_menus()
    assert data["total_menus"] == 10
    assert data["total_menu_slots"] == 160
    for menu in data["menus"]:
        assert menu["n_candidates"] == 16
        assert menu["n_unique_post_interp"] == 16
        # Verify all 16 (throttle_regime, brake_regime) cells present once
        pairs = {(c["throttle_regime"], c["brake_regime"]) for c in menu["candidates"]}
        assert len(pairs) == 16
        # Verify bounds and format
        for c in menu["candidates"]:
            assert len(c["throttle"]) == 7
            assert len(c["brake"]) == 3
            assert all(0 <= x <= 100 for x in c["throttle"])
            assert all(0 <= x <= 325 for x in c["brake"])
            assert len(c["u"]) == 10
            assert all(0.0 <= x <= 1.0 for x in c["u"])


def test_no_leakage_in_tasks():
    data = M.generate_all_menus()
    tasks = P.build_pairwise_tasks(data)
    assert len(tasks) == 10 * 4 * 240  # 9600
    sample = tasks[0]
    for k in ("robustness", "rho", "violation", "sim_s"):
        assert k not in sample


def test_pairwise_and_multi_rank_combination():
    # Synthetic 16-candidate scores: cand 3 clearly beats everyone in all views
    pair_probs = {}
    for i in range(16):
        for j in range(16):
            if i == j:
                continue
            if i == 3:
                pair_probs[(i, j)] = (0.9, 0.1)
            elif j == 3:
                pair_probs[(i, j)] = (0.1, 0.9)
            else:
                pair_probs[(i, j)] = (0.5, 0.5)
    agg = P.aggregate_pairwise_scores(pair_probs, n=16)
    assert abs(agg["scores"][3] - 0.9) < 1e-9
    rk = P.rank_single_view(agg["scores"], "AT6b", "AT6b_m1", "joint")
    assert rk["top1"] == 3
    assert rk["avg_ranks"][3] == 1.0

    # Test multi-view mean rank + tie-breaking
    v1 = P.rank_single_view([0.9 if i == 2 else (0.8 if i == 5 else 0.1) for i in range(16)], "AT6b", "AT6b_m1", "v1_preserve")
    v2 = P.rank_single_view([0.9 if i == 5 else (0.8 if i == 2 else 0.1) for i in range(16)], "AT6b", "AT6b_m1", "v2_violate")
    # Mean rank ties between 2 and 5 at 1.5; v3 breaks tie in favor of 5
    v3 = P.rank_single_view([0.9 if i == 5 else (0.7 if i == 2 else 0.1) for i in range(16)], "AT6b", "AT6b_m1", "v3_both")
    multi = P.rank_multi_views({"v1_preserve": v1, "v2_violate": v2, "v3_both": v3}, "AT6b", "AT6b_m1")
    assert multi["top1"] == 5


def test_uniform_exact_combinatorics():
    # 0 counterexamples
    u0 = A.uniform_exact_stats([float(i + 1) for i in range(16)], [False] * 16)
    assert u0["m_ce"] == 0
    assert u0["first_try_hit_prob"] == 0.0
    assert u0["budgets"]["top3"]["hit_prob"] == 0.0
    assert u0["budgets"]["top3"]["expected_sims_spent"] == 3.0

    # 1 counterexample
    rhos = [-1.0] + [float(i + 1) for i in range(15)]
    viols = [True] + [False] * 15
    u1 = A.uniform_exact_stats(rhos, viols)
    assert math.isclose(u1["first_try_hit_prob"], 1.0 / 16.0)
    assert math.isclose(u1["budgets"]["top3"]["hit_prob"], 3.0 / 16.0)
    assert math.isclose(u1["budgets"]["top5"]["hit_prob"], 5.0 / 16.0)
    assert math.isclose(u1["expected_ce_index_all"], 17.0 / 2.0)

    # 2 counterexamples: hit within top 3 = 1 - C(14,3)/C(16,3) = 1 - 364/560 = 196/560 = 0.35
    viols2 = [True, True] + [False] * 14
    u2 = A.uniform_exact_stats(rhos, viols2)
    assert math.isclose(u2["budgets"]["top3"]["hit_prob"], 1.0 - math.comb(14, 3) / math.comb(16, 3))
    assert math.isclose(u2["expected_ce_index_all"], 17.0 / 3.0, abs_tol=1e-6)
