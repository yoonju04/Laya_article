"""Unit tests for Laya v13 data prep, R4 ridge router, R4-online Thompson sampling, GP ref, Stage 3 arms."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v13 import data_v13 as D13
from experiments.laya_v13 import metrics_v13 as M13
from experiments.laya_v13 import pc_stage3_run as S3
from experiments.laya_v13 import r4_ridge as R4


def _dummy_sim_factory(fail_on_eval: int | None = None):
    state = {"n": 0}

    def sim_fn(U):
        state["n"] += 1
        t = np.linspace(0.0, 30.0, 31)
        if fail_on_eval is not None and state["n"] >= fail_on_eval:
            y = np.column_stack([np.full_like(t, 60.0), np.full_like(t, 1500.0), np.full_like(t, 3.0)])
        else:
            # Slightly vary speed based on input so rho varies smoothly across candidates
            spd = 30.0 + 0.1 * float(np.mean(U[:, 1]))
            y = np.column_stack([np.full_like(t, spd), np.full_like(t, 1500.0), np.full_like(t, 3.0)])
        return t, y

    return sim_fn


def test_v13_dataset_and_splits(tmp_path):
    res = D13.export_v13_inputs(out_dir=tmp_path)
    assert res["n_steps"] == 299
    r1 = json.loads((tmp_path / "r1_inputs.json").read_text(encoding="utf-8"))
    r2 = json.loads((tmp_path / "r2_inputs.json").read_text(encoding="utf-8"))
    assert r1["instruction"] == D13.V13_QUESTION
    assert r2["instruction"] == D13.V13_QUESTION
    assert "PARENT RESULT:" in r1["steps"][0]["parent_line"]
    assert "If RPM stays below 3000" in r2["states"]["AT6b"]
    # Zero leakage in r1/r2 inputs
    for c in r1["steps"][0]["valid_cands"]:
        assert "robustness" not in c and "p0" not in c and "p1" not in c
    # Pair-preserving 2-row blocks in R3 train JSONL
    rows = [json.loads(l) for l in (tmp_path / "r3_train_s1_5.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == res["r3_row_counts"]["r3_train_s1_5"]
    assert len(rows) % 2 == 0
    assert rows[0]["expected"]["q"] != rows[1]["expected"]["q"]
    assert rows[0]["questions"]["q"]["criteria"]["A"] == rows[1]["questions"]["q"]["criteria"]["B"]
    assert rows[0]["meta"]["seed"] in (1, 2, 3, 4, 5)


def test_r4_features_and_online_thompson():
    cands = [
        {"signal": "throttle", "scale": 2, "window": [0.0, 25.0], "statistic": "mean", "direction": 1},
        {"signal": "brake", "scale": 1, "window": [0.0, 50.0], "statistic": "slope", "direction": -1},
    ]
    phi = R4.featurize_candidates("AT6b", 10.0, 80.0, 10.0, 0.2, cands)
    assert phi.shape == (2, len(R4.FEATURE_NAMES))
    sel = R4.R4OnlineSelector(1.0, 1.0, 1.0, 1.0)
    rng = np.random.default_rng(42)
    idx0, meta0 = sel.select("AT6b", 10.0, 80.0, 10.0, 0.2, cands, rng)
    assert idx0 in (0, 1) and meta0["n_obs"] == 0
    sel.add_observation(phi[idx0], -5.0, -2.0)
    idx1, meta1 = sel.select("AT6b", 10.0, 80.0, 10.0, 0.2, cands, rng)
    assert idx1 in (0, 1) and meta1["n_obs"] == 1


def test_stage3_arms_u_a_r4online_mock(tmp_path):
    priors = dict(lambda_0=1.0, alpha_0=0.01, lambda_1=1.0, alpha_1=0.05)
    for arm in ("U", "A", "R4-online"):
        sut = DE.TraceSUT("AT6b", sim_fn=_dummy_sim_factory(fail_on_eval=15))
        with (tmp_path / f"{arm}.jsonl").open("w", encoding="utf-8") as f:
            rec = DE.Recorder(f, dict(property="AT6b", arm=arm, seed=11))
            outcome, ev = S3.run_stage3_campaign("AT6b", 11, arm, sut, rec, priors=priors, budget=20)
        assert outcome == "falsified"
        assert ev.n == 15
        if arm == "R4-online":
            # Eval 13 (1st edit) has n_obs=0, eval 14 has n_obs=1, eval 15 has n_obs=2
            assert rec.rows[12]["n_obs"] == 0
            assert rec.rows[13]["n_obs"] == 1
            assert rec.rows[14]["n_obs"] == 2


def test_stage3_refuses_held_out_specs():
    for bad in ("AT6a", "AT6abc"):
        with pytest.raises(SystemExit):
            S3.main(["--spec", bad, "--tasks", "11:U", "--r4-priors", "x", "--out", "x", "--i-am-launching"])
