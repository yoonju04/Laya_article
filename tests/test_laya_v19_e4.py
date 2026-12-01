"""v19 E4 code test on FABRICATED scores (no GPU, no model, no real result). Checks the prompt builders against the real
labels, the analysis pipeline end to end and the metric helpers. Fake data only lives in tmp_path."""
import json
import shutil
from pathlib import Path

import numpy as np

from experiments.laya_v19 import e4_analyze as A
from experiments.laya_v19 import e4_common as C

ROOT = Path(__file__).resolve().parents[1]


def test_avg_rank_and_helpers():
    x = np.array([3.0, 1.0, 1.0, 5.0])
    assert A.avg_rank(x, 1) == 1.5 and A.avg_rank(x, 3) == 4.0
    assert A.sign_test([1, 1, 1, 1], [2, 2, 2, 2])["p"] == 0.125
    assert A.campaign_of("A3_R3-D_AT6c_s22_e47") == "R3-D_AT6c_s22" and A.campaign_of("AT6b_s6_e13") == "AT6b_s6"
    r = A.state_row([1, 0, 2], 3, np.array([5.0, 1.0, 9.0]), 4.0, probs=np.array([0.2, 0.7, 0.1]))
    assert r["capture"] == 1.0 and abs(r["exp_imp"] - 0.7) < 1e-12 and r["hit1"] == 1.0
    assert A.state_row([2, 0, 1], 3, np.array([5.0, 1.0, 9.0]), 4.0)["capture"] == 0.0


def test_prompts_val_and_r3_5c():
    states = C.load_states_5c()
    v = C.val_states()
    assert len(v) == 120 and all("SEARCH STATE" in s["parent_line"] for s in v)
    r = C.r3_5c_val()
    assert len(r) == 120 and all("PARENT RESULT" in s["parent_line"] and "SEARCH STATE" not in s["parent_line"] for s in r)
    assert [s["options"] for s in v] == [s["options"] for s in r]
    assert states["AT6b"].startswith("SPEC: If RPM stays below 3000")


def _fake_run(tmp: Path):
    rng = np.random.default_rng(0)
    lab = json.loads((ROOT / "results/laya_v19/E2/labels.json").read_text(encoding="utf-8"))["states"]
    e4 = tmp / "E4"; e4.mkdir(parents=True)
    a3 = tmp / "A3"; (a3 / "states").mkdir(parents=True)
    for f in ("a3_states.json",):
        shutil.copy(ROOT / "results/laya_v19/A3" / f, a3 / f)
    a3st = json.loads((a3 / "a3_states.json").read_text(encoding="utf-8"))["states"]

    def rec(sid, cids, sset, spec, base=False):
        n = len(cids)
        sc = list(rng.random(n) * (0.2 if base else 1.0)) if base else list(rng.random(n) + 0.01); sc = [float(x) for x in sc]
        d = dict(sid=sid, set=sset, spec=spec, cand_ids=cids, scores=sc, order_local=sorted(range(n), key=lambda i: -sc[i]), t_s=1.0)
        return d

    out = {k: [] for k in ("r7a_val", "r7a_base_val", "r3_5c_val", "r7a_a3")}
    for s in lab:
        if s["split"] != "val":
            continue
        for k in ("r7a_val", "r7a_base_val", "r3_5c_val"):
            out[k].append(rec(s["sid"], s["cand_ids"], "e2_val", s["spec"], base=(k == "r7a_base_val")))
    for st in a3st:
        cids = [int(c["cand"]) for c in st["cands"]]
        out["r7a_a3"].append(rec(st["sid"], cids, "a3", st["spec"]))
        cs = [dict(cand=c, rho1=(None if rng.random() < 0.03 else float(rng.normal(st["parent_rho"], 8))), status="valid") for c in cids]
        atom = [dict(min_margin=1.0, t_min=2.0), dict(min_margin=2.0, t_min=3.0)]
        (a3 / "states" / f"{int(st['idx']):04d}.json").write_text(json.dumps(dict(
            idx=st["idx"], sid=st["sid"], spec=st["spec"], parent_check=dict(match=True), atom_summary=atom, cands=cs)), encoding="utf-8")
    (a3 / "A3_DONE").write_text("x")
    for k, rows in out.items():
        (e4 / f"{k}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return e4, a3


def test_analysis_end_to_end_on_fake_scores(tmp_path):
    e4, a3 = _fake_run(tmp_path)
    A.main(["--e4", str(e4), "--a3", str(a3)])
    res = json.loads((e4 / "e4_results.json").read_text(encoding="utf-8"))
    assert res["summary"]["R7a|val"]["n"] == 120 and res["summary"]["R7a|a3"]["n"] == 101
    assert res["scoring_speed_rule"]["online_scoring"] in ("base-option", "all-pairs")
    assert isinstance(res["gate"]["gate_pass"], bool)
    lo, hi = res["A3_bootstrap_R7a_minus_R3_mean_rank1"]["ci95"]; assert lo <= hi
    v21 = json.loads((e4 / "r7a_scores_for_v21.json").read_text(encoding="utf-8"))
    assert len(v21) == 221
    # fabricated random scores: ranks of a random model ~ uniform reference
    assert abs(res["summary"]["R7a|val"]["mean_rank1"] - res["uniform_reference"]["val"]["mean_rank1"]) < 1.5
