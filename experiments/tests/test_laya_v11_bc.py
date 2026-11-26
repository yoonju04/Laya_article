"""Unit tests for v11 Part B & Part C menu generation, leakage guard, mock campaigns, and v6 SOBOL-12 reuse."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v6 import tables as TB
from experiments.laya_v11 import menus_v11 as MV
from experiments.laya_v11 import part_c_analyze as CA
from experiments.laya_v11 import pc_part_b_oracle as PB
from experiments.laya_v11 import pc_part_c_startpoint as PC


def _mock_sim_factory(mode: str = "always_safe"):
    def sim_fn(U):
        t = np.linspace(0.0, 50.0, 501)
        if mode == "always_safe":
            v = np.full(501, 20.0)
            w = np.full(501, 2000.0)
        elif mode == "ce_on_high_thr":
            # U[:, 0] is throttle in [0, 100]
            v = np.where(U[:, 0] > 75.0, 60.0, 20.0)
            w = np.full(501, 2000.0)
        else:
            raise ValueError(mode)
        g = np.ones(501)
        return t, np.column_stack([v, w, g])

    return sim_fn


def test_menus_m1_m5_match_v10_and_no_leakage(tmp_path):
    d = MV.generate_all_menus_v11()
    assert d["total_menus"] == 20
    assert d["total_menu_slots"] == 320
    m_path = tmp_path / "menus.json"
    m_path.write_text(json.dumps(d), encoding="utf-8")
    l0_path = tmp_path / "l0_in.json"
    payload = MV.export_m6_m10_l0_inputs(m_path, l0_path)
    assert payload["n_tasks"] == 2400
    txt = json.dumps(payload["tasks"])
    for fk in ("robustness", "margins", "violation", "rho"):
        assert fk not in txt


def test_part_b_mock_start_falsified_and_budget():
    menu = MV.generate_menu_v11("AT6b", 6)
    merged_ce = [
        (c, dict(cid=c["cid"], status="valid", robustness=(-1.5 if i == 0 else 5.0), violation=(i == 0), sim_s=0.1, margins=None))
        for i, c in enumerate(menu["candidates"])
    ]
    bundle_ce = dict(menu=menu, merged=merged_ce)
    rec1 = DE.Recorder(None, {})
    sut1 = DE.TraceSUT("AT6b", sim_fn=_mock_sim_factory("always_safe"))
    res1 = PB.run_part_b_campaign("AT6b", 6, bundle_ce, sut1, rec1, budget=10, oracle_cap=50)
    assert res1["outcome"] == "falsified"
    assert res1["ev"].n == 1
    assert res1["oracle_sims"] == 0

    merged_safe = [
        (c, dict(cid=c["cid"], status="valid", robustness=5.0 + i, violation=False, sim_s=0.1, margins=None))
        for i, c in enumerate(menu["candidates"])
    ]
    bundle_safe = dict(menu=menu, merged=merged_safe)
    rec2 = DE.Recorder(None, {})
    sut2 = DE.TraceSUT("AT6b", sim_fn=_mock_sim_factory("always_safe"))
    res2 = PB.run_part_b_campaign("AT6b", 6, bundle_safe, sut2, rec2, budget=4, oracle_cap=200)
    assert res2["outcome"] == "budget"
    assert res2["ev"].n == 4
    assert res2["oracle_sims"] > 0


def test_part_c_mock_arms_and_v6_sobol12():
    sobol = CA.load_sobol12_from_v6()
    assert len(sobol) == 20
    assert sum(1 for r in sobol if r["property"] == "AT6b" and r["outcome"] == "falsified") == 5
    assert sum(1 for r in sobol if r["property"] == "AT6c" and r["outcome"] == "falsified") == 6

    menu = MV.generate_menu_v11("AT6b", 6)
    r_by_cid = {
        c["cid"]: dict(cid=c["cid"], status="valid", robustness=(10.0 + i if i != 2 else -0.5), violation=(i == 2), sim_s=0.1, margins=None)
        for i, c in enumerate(menu["candidates"])
    }
    rows, src = TB.load("results/laya_v6/direct_edit/tables/uniform_table.jsonl")
    router = DE.DirectRouter("AT6b", DE.Table(rows, src))
    rec = DE.Recorder(None, {})
    sut = DE.TraceSUT("AT6b", sim_fn=_mock_sim_factory("always_safe"))
    # JOINT-3 with CE at 3rd position -> TTFF=3
    out, ev, _s, _e = PC.run_part_c_campaign("AT6b", 6, "JOINT-3", menu, r_by_cid, [0, 1, 2], router, sut, rec, budget=10)
    assert out == "falsified"
    assert ev.n == 3
