"""Unit tests for Laya v12 prep, runner (B/C/D), edit_menu pool builder, and Holm analysis."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from experiments.laya_v12 import analyze_v12 as AN
from experiments.laya_v12 import pc_run_v12 as RUN
from experiments.laya_v12 import prep_v12 as PREP
from experiments.laya_v6 import direct_edit as DE


def _dummy_sim_factory(fail_on_eval: int | None = None):
    state = {"n": 0}

    def sim_fn(U):
        state["n"] += 1
        t = np.linspace(0.0, 30.0, 31)
        if fail_on_eval is not None and state["n"] >= fail_on_eval:
            # Violate AT6b: speed > 50 before t=8
            y = np.column_stack([np.full_like(t, 60.0), np.full_like(t, 1500.0), np.full_like(t, 3.0)])
        else:
            y = np.column_stack([np.full_like(t, 30.0), np.full_like(t, 1500.0), np.full_like(t, 3.0)])
        return t, y

    return sim_fn


def test_rand3_pre_distinct_and_deterministic(tmp_path):
    menus = json.loads(Path("results/laya_v11/menus_m1_m10.json").read_text(encoding="utf-8"))
    out1 = tmp_path / "r1.json"
    out2 = tmp_path / "r2.json"
    d1 = PREP.build_rand3_pre("results/laya_v11/menus_m1_m10.json", out1)
    d2 = PREP.build_rand3_pre("results/laya_v11/menus_m1_m10.json", out2)
    assert d1 == d2
    assert len(d1["menus"]) == len(menus["menus"]) == 20
    for m in d1["menus"]:
        assert len(m["rand3_idx"]) == 3
        assert len(set(m["rand3_idx"])) == 3
        assert all(0 <= i < 16 for i in m["rand3_idx"])


def test_arm_a_logs_verified():
    rows = PREP.verify_arm_a_logs("results/laya_v5/arch_ab/main")
    assert len(rows) == 20
    at6b = [r for r in rows if r["property"] == "AT6b"]
    at6c = [r for r in rows if r["property"] == "AT6c"]
    assert sum(r["outcome"] == "falsified" for r in at6b) == 5
    assert sum(r["outcome"] == "falsified" for r in at6c) == 9


def test_build_edit_menu_candidates_dedup_and_tags():
    rng = np.random.default_rng(0)
    X_tr = rng.uniform(0.2, 0.8, size=(3, 10))
    y_tr = np.array([10.0, 5.0, 20.0])
    seen = {np.round(r, 12).tobytes() for r in X_tr}
    base_C = rng.uniform(0.0, 1.0, size=(512, 10))
    C_edit, src_edit, metas = RUN.build_edit_menu_candidates("AT6b", 1, 1, X_tr, y_tr, seen, base_C)
    assert len(C_edit) == len(src_edit) == len(metas)
    assert 0 < len(C_edit) <= 48  # 3 parents * 16 edits
    assert all(s == "edit_menu" for s in src_edit)
    # Lowest robustness parent (idx 1, rho=5.0) should be parent_rank=0
    assert metas[0]["parent_tr_idx"] == 1
    assert metas[0]["parent_rank"] == 0
    # Deterministic on same inputs
    C2, s2, m2 = RUN.build_edit_menu_candidates("AT6b", 1, 1, X_tr, y_tr, seen, base_C)
    assert np.allclose(C_edit, C2)
    assert m2 == metas


def test_run_v12_campaign_arms_b_c_d_mock(tmp_path):
    menus = json.loads(Path("results/laya_v11/menus_m1_m10.json").read_text(encoding="utf-8"))
    pre_j = json.loads(Path("results/laya_v11/part_c_pre_matlab.json").read_text(encoding="utf-8"))
    v10 = json.loads(Path("results/laya_v10/matlab_results.json").read_text(encoding="utf-8"))

    menu = [m for m in menus["menus"] if m["menu_id"] == "AT6b_m1"][0]
    j_idx = [m for m in pre_j["menus"] if m["menu_id"] == "AT6b_m1"][0]["joint_top3_idx"]
    r_by_cid = {c["cid"]: dict(c, robustness=abs(float(c["robustness"])) + 1.0, violation=False)
                for m in v10["menus"] if m["menu_id"] == "AT6b_m1" for c in m["candidates"]}

    for arm in ("B", "C", "D"):
        sut = DE.TraceSUT("AT6b", sim_fn=_dummy_sim_factory(fail_on_eval=3))
        log_p = tmp_path / f"{arm}.jsonl"
        with log_p.open("w", encoding="utf-8") as f:
            rec = DE.Recorder(f, dict(property="AT6b", arm=arm, seed=1))
            outcome, ev, acq_s = RUN.run_v12_campaign(
                "AT6b", 1, arm, menu, r_by_cid, j_idx, sut, rec, budget=10
            )
        assert outcome == "falsified"
        assert ev.n == 6  # 3 start (positive rho) + 3 new sims -> fail on 3rd new sim
        assert rec.rows[0]["round"] == 0
        assert rec.rows[3]["round"] == 1
        assert rec.rows[3]["selected_by"] == "gp"
        if arm == "D":
            assert rec.rows[3]["n_candidates"] > rec.rows[3]["n_base_candidates"]
            assert rec.rows[3]["n_edit_candidates"] <= 48


def test_refuses_held_out_specs():
    for bad in ("AT6a", "AT6abc"):
        with pytest.raises(SystemExit):
            RUN.main(["--spec", bad, "--tasks", "1:B", "--menus", "x", "--pre-joint", "x",
                      "--pre-rand3", "x", "--v10-res", "x", "--m610-res", "x", "--out", "x", "--i-am-launching"])


def test_holm_adjust():
    adj = AN.holm_adjust([0.01, 0.04, 0.03])
    # Sorted: 0.01 (*3 = 0.03), 0.03 (*2 = 0.06), 0.04 (*1 = 0.04 -> max 0.06)
    assert np.allclose(adj, [0.03, 0.06, 0.06])
