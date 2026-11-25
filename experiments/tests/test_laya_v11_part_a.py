"""Unit tests for v11 Part A parent extraction, zero outcome leakage, and analysis."""
from __future__ import annotations

import json

from experiments.laya_v11 import part_a_analyze as A
from experiments.laya_v11 import part_a_prep as P


def test_part_a_extract_no_leakage():
    data = P.extract_parents()
    assert data["n_steps"] == 299
    assert data["n_steps_by_spec"] == {"AT6b": 172, "AT6c": 127}
    steps_txt = json.dumps(data["steps"])
    for bad_key in ("robustness", "margins", "chosen_rho", "parent_rho", "violation", "rho"):
        assert bad_key not in steps_txt, f"Leakage key {bad_key} found in Part A steps"
    allowed_cand_keys = {"cand", "signal", "scale", "location", "window", "statistic", "direction", "text"}
    for st in data["steps"]:
        assert 13 <= st["n_valid"] <= 16
        assert len(st["valid_cands"]) == st["n_valid"]
        assert len(st["parent_u"]) == 10
        assert "rho" not in st["parent_line"].lower()
        for c in st["valid_cands"]:
            assert set(c.keys()) == allowed_cand_keys


def test_avg_ranks_asc_ties():
    r = A.avg_ranks_asc([5.0, 1.0, 1.0, 3.0])
    assert r == [4.0, 1.5, 1.5, 3.0]
