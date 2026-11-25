"""Tests for the v6 GP-free direct-edit comparison (no MATLAB: a fake AT-like simulator)."""
import json
from pathlib import Path

import numpy as np
import pytest

from experiments.laya_v5.router_arch import _block, check_edit
from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v6 import tables as TB
from experiments.sf import arch

ROOT = Path(__file__).resolve().parents[1]
S1 = ROOT / "results/laya_v5/arch_ab/s1_arch_table.jsonl"


def fake_sim(U, scale=1.0):
    """t, y = [speed, rpm, gear]; deterministic function of the input table."""
    t = U[:, 0]
    th, br = U[:, 1], U[:, 2]
    acc = 0.02 * th - 0.004 * br
    speed = np.maximum(np.cumsum(acc) * (t[1] - t[0]) * 30 * scale, 0.0)
    rpm = 900 + 28 * th + 5 * speed
    return t, np.column_stack([speed, rpm, np.ones_like(t)])


def tables():
    rows_u = TB.uniform_rows()
    rows_s, _ = TB.load(S1)
    return DE.Table(rows_u, "UNIFORM"), DE.Table(rows_s, "S1")


def run(spec, seed, table, sim=fake_sim, budget=100):
    sut = DE.TraceSUT(spec, sim_fn=sim)
    rec = DE.Recorder(None, {})
    out, ev, s, elog = DE.run_campaign(spec, seed, DE.DirectRouter(spec, table), sut, rec, budget)
    return out, ev, rec.rows, elog


def test_uniform_table_matches_s1_keys_and_order():
    u = TB.uniform_rows()
    s, src = TB.load(S1)
    assert src == "S1" and len(u) == len(s) == 938
    for a, b in zip(u, s):
        assert (a["spec"], a["predicate"], a["qid"], a["family"]) == (b["spec"], b["predicate"], b["qid"], b["family"])
        assert list(a["probabilities"]) == list(b["probabilities"])
        assert len(set(a["probabilities"].values())) == 1


def test_s1_table_sha():
    assert TB.sha256_file(S1) == TB.EXPECTED_S1_SHA


@pytest.mark.parametrize("spec", ["AT6a", "AT6abc", "CC4"])
def test_refuses_specs(spec):
    with pytest.raises(SystemExit):
        DE.main(["--spec", spec, "--tasks", "1:U", "--tables", "U=x", "--expect-sha", "U=x", "--out", "/tmp/x",
                 "--i-am-launching"])


def test_refuses_without_flag(tmp_path):
    with pytest.raises(SystemExit):
        DE.main(["--spec", "AT6b", "--tasks", "1:U", "--tables", "U=x", "--expect-sha", "U=x", "--out",
                 str(tmp_path)])


def test_role_mapping_direction():
    tu, _ = tables()
    r = DE.DirectRouter("AT6b", tu)
    # force a violate (p1) condition and a skewed Q7 to check the mapping
    rows = TB.uniform_rows()
    for x in rows:
        if x["spec"] == "AT6b" and ".Q7." in x["qid"]:
            x["probabilities"] = {"lower": 0.9, "higher": 0.1}
    r = DE.DirectRouter("AT6b", DE.Table(rows, "UNIFORM"))
    c_v = r.sample([0.99, 0.1, 0.1, 0.1, 0.1, 0.5])      # condition index 1 = p1 (violate)
    c_p = r.sample([0.01, 0.1, 0.1, 0.1, 0.1, 0.5])      # p0 (preserve)
    assert c_v["role"] == "violate" and c_v["p_increase"] == pytest.approx(0.9) and c_v["direction"] == 1
    assert c_p["role"] == "preserve" and c_p["p_increase"] == pytest.approx(0.1) and c_p["direction"] == -1


def test_uniform_direction_is_half():
    tu, _ = tables()
    r = DE.DirectRouter("AT6c", tu)
    for k in range(20):
        c = r.sample(np.random.default_rng(k).random(6))
        assert c["p_increase"] == pytest.approx(0.5)


def test_determinism_and_budget():
    tu, ts = tables()
    for tab in (tu, ts):
        o1, ev1, r1, e1 = run("AT6b", 3, tab)
        o2, ev2, r2, e2 = run("AT6b", 3, tab)
        assert o1 == o2 and ev1.n == ev2.n and ev1.n <= 100
        assert [r["x"] for r in r1] == [r["x"] for r in r2]
        assert e1 == e2


def test_crn_same_table_two_labels_identical_and_shared_init():
    tu, ts = tables()
    _, _, ra, _ = run("AT6c", 2, tu)
    _, _, rb, _ = run("AT6c", 2, DE.Table(TB.uniform_rows(), "UNIFORM"))
    assert [r["x"] for r in ra] == [r["x"] for r in rb]
    _, _, rs, _ = run("AT6c", 2, ts)
    from experiments.sf import methods_v2 as M2
    init = M2.init_design(arch.dims("AT6c"), 2)
    for rows in (ra, rs):
        assert np.allclose([r["x"] for r in rows[:12]], np.clip(init, 0, 1))


def test_edits_structure():
    _, ts = tables()
    o, ev, rows, elog = run("AT6b", 5, ts)
    by = {r["eval_idx"]: r for r in rows}
    for r in rows:
        if r.get("cand_source") != "edit":
            continue
        rnd = r["round"]
        prior = [x for x in rows if x["round"] < rnd and x["status"] == "valid"]
        top = sorted(prior, key=lambda x: x["robustness"])[:4]
        assert r["parent_eval_idx"] in {x["eval_idx"] for x in top}
        p = by[r["parent_eval_idx"]]
        assert r["parent_robustness"] == p["robustness"] and r["parent_margins"] == p["margins"]
        e = r["edit"]
        j = ["throttle", "brake"].index(e["signal"])
        k0, k, *_ = _block("AT6b", j)
        dx = np.array(r["x"]) - np.array(p["x"])
        mask = np.ones(10, bool); mask[k0:k0 + k] = False
        assert np.all(dx[mask] == 0)
        chk = check_edit("AT6b", np.array(p["x"]), np.array(r["x"]), dict(e, signal_index=j))
        assert chk["effective"]
        assert 0.1 <= r["delta"] <= 0.3
        assert abs(max(-r["margins"]["p0"], r["margins"]["p1"]) - r["robustness"]) < 1e-9
    xs = [tuple(np.round(r["x"], 12)) for r in rows]
    assert len(xs) == len(set(xs))                     # no duplicates proposed
    assert all(r["round"] == 0 for r in rows[:12])
    assert all(len([r for r in rows if r["round"] == k]) <= 12 for k in range(1, 10))


def test_stops_at_first_violation_and_flags_init():
    _, ts = tables()
    # scale speed up so that some init points falsify (speed >= vmax with rpm < 3000)
    o, ev, rows, _ = run("AT6b", 1, ts, sim=lambda U: fake_sim(U, scale=4.0))
    assert o in ("falsified", "budget")
    if o == "falsified":
        assert rows[-1]["robustness"] < 0 and all(r["robustness"] >= 0 for r in rows[:-1])


def test_fallback_when_edits_fail(monkeypatch):
    _, ts = tables()
    monkeypatch.setattr(DE, "check_edit", lambda *a, **k: dict(stat_before=0, stat_after=0, moved=0, eps=1,
                                                               effective=False))
    o, ev, rows, elog = run("AT6b", 4, ts, sim=lambda U: fake_sim(U, scale=0.05), budget=30)
    assert o == "budget" and ev.n == 30
    fb = [r for r in rows if r.get("cand_source") == "fallback_sobol"]
    assert len(fb) == 18 and all(e["reason"] == "no_effective_change" for e in elog)
    assert len(elog) == 5 * 24                          # 2 rounds x 12 slots x 5 attempts built
    assert [r["fallback_index"] for r in fb] == list(range(18))


def test_replay_identical(tmp_path):
    from experiments.laya_v6 import replay_check as RC
    rows, src = TB.load(S1)
    p = tmp_path / "c.jsonl"
    with p.open("w") as f:
        rec = DE.Recorder(f, dict(property="AT6c", seed=7, table_source=src, table_sha=TB.sha256_file(S1)))
        DE.run_campaign("AT6c", 7, DE.DirectRouter("AT6c", DE.Table(rows, src)),
                        DE.TraceSUT("AT6c", sim_fn=lambda U: fake_sim(U, 0.5)), rec)
    assert RC.replay(p, S1)["identical"]
