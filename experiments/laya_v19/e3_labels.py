"""Laya v19: assemble E2 labels (box). Reads the frozen plan + the PC per-state results; writes
results/laya_v19/E2/labels.json (texts at level 5C with the REAL atom summaries, cand ids, rho1, V2, flags),
results/laya_v19/E2/label_summary.json, results/laya_v19/E1/e1_final_texts.json (for the E1.4 re-audit) and
results/laya_v19/E1/states_5C.json (the 2 model summaries at level 5C).

  /workspace/.venv-laya/bin/python -m experiments.laya_v19.e3_labels /workspace/v19_e2_pc/states
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

from experiments.laya_v19 import e1_text as T
from experiments.laya_v19.e1_audit import summary_states

OUT = Path("results/laya_v19")
DROP = 1e-3


def pairs(vals, cids):
    out = []
    n = len(vals)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(vals[i] - vals[j]) < DROP:
                continue
            out.append((cids[i], cids[j], "A" if vals[i] < vals[j] else "B"))
    return out


def main(states_dir):
    plan = json.loads((OUT / "E2" / "plan.json").read_text(encoding="utf-8"))
    R = {}
    for f in glob.glob(f"{states_dir}/*.json"):
        r = json.loads(Path(f).read_text(encoding="utf-8")); R[int(r["idx"])] = r
    assert sorted(R) == list(range(len(plan["states"])))
    lab, texts = [], []
    summ = dict(states=dict(oracle_train=0, direct=0, oracle_val=0), direct_dead_end_log=0, true_dead_end=dict(train=0, val=0),
                pairs=dict(R7a_train=0, R7b_train=0, R7a_val=0, R7b_val=0), pairs_all_train=0, dropped=dict(R7a=0, R7b=0),
                pref_differ=dict(train=[0, 0], val=[0, 0]), parent_check_mismatch=0, verify_mismatch=0, invalid_children=0)
    for st in plan["states"]:
        r = R[st["idx"]]
        assert r["sid"] == st["sid"]
        if st["src"] != 0:
            assert r["parent_check"]["match"], st["sid"]
            asum = r["atom_summary"]
            assert abs(asum[0]["min_margin"] - st["parent_margins"][0]) <= 1e-6 * max(1, abs(st["parent_margins"][0]))
            assert abs(asum[1]["min_margin"] - st["parent_margins"][1]) <= 1e-6 * max(1, abs(st["parent_margins"][1]))
        else:
            asum = st["atom_summary"]
        if "verify" in r and not r["verify"]["match"]:
            summ["verify_mismatch"] += 1
        rec = st["record"]
        block = T.situation_block(st["spec"], st["parent_rho"], asum, rec["best_rho"], rec["steps_since_impr"], rec["n_tried"], rec["failed_types"])
        pline = T.format_parent_line(st["parent_u"], st["delta"]) + block
        cs = [(c, cr) for c, cr in zip(st["cands"], r["cands"]) if cr["status"] == "valid" and cr["V2"] is not None]
        summ["invalid_children"] += len(st["cands"]) - len(cs)
        cids = [c["cand"] for c, _ in cs]
        r1 = [float(cr["rho1"]) for _, cr in cs]; v2 = [float(cr["V2"]) for _, cr in cs]
        pa, pb = pairs(r1, cids), pairs(v2, cids)
        n_all = len(cids) * (len(cids) - 1) // 2
        sp = "train" if st["split"] == "train" else "val"
        summ["pairs"][f"R7a_{sp}"] += len(pa); summ["pairs"][f"R7b_{sp}"] += len(pb)
        if sp == "train":
            summ["pairs_all_train"] += n_all; summ["dropped"]["R7a"] += n_all - len(pa); summ["dropped"]["R7b"] += n_all - len(pb)
        da = {(a, b): x for a, b, x in pa}; db = {(a, b): x for a, b, x in pb}
        both = [k for k in da if k in db]
        summ["pref_differ"][sp][0] += sum(da[k] != db[k] for k in both); summ["pref_differ"][sp][1] += len(both)
        true_dead = min(r1) >= st["parent_rho"]
        key = "oracle_train" if st["src"] == 0 and sp == "train" else ("direct" if st["src"] != 0 else "oracle_val")
        summ["states"][key] += 1
        summ["direct_dead_end_log"] += bool(st.get("dead_end_log"))
        summ["true_dead_end"][sp] += bool(true_dead)
        opts = {c["cand"]: T.format_edit_option(c, st["delta"]) for c, _ in cs}
        lab.append(dict(idx=st["idx"], sid=st["sid"], source=st["source"], split=st["split"], spec=st["spec"], seed=st["seed"],
                        parent_rho=st["parent_rho"], dead_end_log=bool(st.get("dead_end_log")), true_dead_end=bool(true_dead),
                        parent_line=pline, cand_ids=cids, options=[opts[c] for c in cids], rho1=r1, V2=v2,
                        pairs_R7a=pa, pairs_R7b=pb))
        texts.append(dict(sid=st["sid"], spec=st["spec"], parent_line=pline, options=[opts[c] for c in cids], split=st["split"],
                          source=st["source"], atom_summary_known=True, n_failed=len(rec["failed_types"])))
    for sp in ("train", "val"):
        d, n = summ["pref_differ"][sp]; summ["pref_differ"][sp] = dict(differ=d, both_kept=n, share=round(d / n, 4) if n else None)
    st5 = summary_states("5C")
    (OUT / "E1" / "states_5C.json").write_text(json.dumps(dict(level="5C", question=T.QUESTION, base_option=T.BASE_OPTION, states=st5), indent=1), encoding="utf-8")
    (OUT / "E2" / "labels.json").write_text(json.dumps(dict(protocol="laya_v19_E2_labels", level="5C", question=T.QUESTION, drop=DROP, states=lab)), encoding="utf-8")
    (OUT / "E2" / "label_summary.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    (OUT / "E1" / "e1_final_texts.json").write_text(json.dumps(dict(protocol="laya_v19_E1_final_texts", question=T.QUESTION, base_option=T.BASE_OPTION, states=texts), indent=1), encoding="utf-8")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
