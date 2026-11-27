"""v15 part A: MATLAB-free tests."""
import json

import numpy as np
import pytest

from experiments.laya_v15 import a_common as C
from experiments.laya_v15 import a_analyze as AN
from experiments.laya_v15 import a1_leak_check as LK
from experiments.laya_v15 import a0_transfer as A0
from experiments.laya_v15 import a2_u_thr as A2
from experiments.sf import arch


def test_job_order_interleaved():
    o = C.a1_job_order()
    assert len(o) == 40
    assert o[:5] == [("AT6b_thr", 11), ("AT6c_thr", 11), ("AT6b_ren", 11), ("AT6c_ren", 11), ("AT6b_thr", 12)]


def test_forbidden():
    for sp in ("AT6a", "AT6abc", "AT52", "AT53", "AT51", "CC2"):
        with pytest.raises(SystemExit):
            C.assert_allowed(sp)
    for sp in C.A_SPECS:
        C.assert_allowed(sp)


def test_read_utf16(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_bytes(('{"eval_idx": 1, "robustness": 2.0}\n{"eval_idx": 2, "robustness": -1.0}\n').encode("utf-16"))
    rows = C.read_jsonl(p)
    assert C.ttff(rows) == 2 and C.cens(None) == 101


def test_sign_test():
    assert AN.sign_test([(5, 3)] * 10)[3] == pytest.approx(2 / 1024)
    assert AN.sign_test([(3, 3)] * 5)[3] == 1.0
    assert AN.verdict(3.0, 1.0, 0.01) == "memorisation signal"
    assert AN.verdict(1.2, 1.0, 0.5) == "no signal"
    assert AN.verdict(1.8, 1.0, 0.5) == "undetermined"


def fake_trace(v_peak, w_peak):
    t = np.linspace(0, 50, 501)
    v = np.minimum(t * v_peak / 10, v_peak)
    w = np.full_like(t, w_peak)
    g = np.ones_like(t)
    return t.reshape(-1, 1), np.column_stack([v, w, g])


def test_thr_sut_margins_and_rho():
    # rpm 2950: AT6b antecedent true (rho = speed margin), AT6b_thr antecedent false (rho = 2950-2900 side)
    for vp, wp in ((60.0, 2950.0), (45.0, 2800.0), (61.0, 2800.0)):
        sim = lambda U, vp=vp, wp=wp: fake_trace(vp, wp)
        for sp in ("AT6b", "AT6b_thr", "AT6c", "AT6c_thr"):
            r = A2.EvalSpecTraceSUT(sp, sim_fn=sim)(np.full(10, 0.5))
            t, y = sim(None)
            assert r["status"] == "valid", r
            assert r["robustness"] == arch.robustness_from_trace(sp, t, y)
    t, y = fake_trace(61.0, 2800.0)   # v(8 s) = 48.8
    assert arch.robustness_from_trace("AT6b", t, y) > 0 and arch.robustness_from_trace("AT6b_thr", t, y) < 0
    assert arch.robustness_from_trace("AT6b_ren", t, y) == arch.robustness_from_trace("AT6b", t, y)


def test_u_loop_runs_with_thr_sut_and_base_streams():
    """the v13 U loop runs unchanged with base spec name + _thr SUT; with eval spec = base it is the same SUT logic"""
    rng = np.random.default_rng(0)

    def sim(U):
        thr = U[:, 1].mean()
        return fake_trace(30 + thr * 0.2, 2500 + 5 * thr)
    seqs = {}
    for sp in ("AT6b", "AT6b_thr"):
        out, ev, rec = A2.run_one("AT6b", sp, 11, A2.EvalSpecTraceSUT(sp, sim_fn=sim))
        seqs[sp] = [tuple(np.round(r["x"], 12)) for r in rec.rows]
        assert rec.rows[0]["property"] == sp and rec.rows[0]["base_spec"] == "AT6b"
    assert seqs["AT6b"][:12] == seqs["AT6b_thr"][:12]      # common Sobol-12 init


def test_a0_summarize():
    rows = []
    for s, seq in ((11, [(5, 5, 5), (-1, -2, -1)]), (12, [(-1, 3, -1)])):
        for i, (l, th, o) in enumerate(seq, 1):
            rows.append(dict(base="AT6b", seed=s, eval_idx=i, llmf_rho=l, rho_orig=o, rho_thr=th, rho_ren=o))
    sm = A0.summarize(rows)
    assert sm["T"]["AT6b_thr"] == dict(hits=1, n=2, T=0.5)
    ps = {r["seed"]: r for r in sm["per_seed"]}
    assert ps[11]["replay_ttff_thr"] == 2 and ps[12]["replay_ttff_thr"] is None and ps[12]["replay_censored_at"] == 1
    assert sm["identities"]["verdict_disagree_orig"] == 0 and sm["identities"]["ren_equal_orig"]


def test_leak_split():
    sep = "=" * 80
    txt = (f"\n{sep}\nPROMPT #1 (Evaluation #0)\n{sep}\nSTL Formula: (G[0, 30] (sig04 <= 3000))\nInput sig01 at t=0.0s\n"
           f"{sep}\n\n{'=' * 40}\nLLM Final Response:\nraise the throttle\n{sep}\nPROMPT #2 (Evaluation #1)\n{sep}\nrpm here\n")
    pr, rs = LK.split_prompts(txt)
    assert len(pr) == 2 and LK.count(pr[:1])["throttle"] == 0 and LK.count(rs)["throttle"] == 1
    assert LK.count(pr)["rpm"] == 1 and LK.count(["sig05 gearbox"])["gear"] == 0
