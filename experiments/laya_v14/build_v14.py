"""v14: build crisis features for all 299 steps, and leakage-stripped R6 / R2-short scoring inputs.

Usage: python -m experiments.laya_v14.build_v14 [--level 5]
Inputs : results/laya_v13/v9_oracle_dataset.json (read-only), results/laya_v14/parent_traj.{npz,json}
Outputs: results/laya_v14/v14_features.json, results/laya_v14/{r6,r2short}_inputs_L{level}.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from experiments.laya_v10.menu import DEV_SPECS
from experiments.laya_v10.prompts import build_state_text
from experiments.laya_v11.part_a_prep import format_parent_line
from experiments.laya_v13.data_v13 import R2_SPEC_REPLACEMENTS, V13_QUESTION
from experiments.laya_v14 import crit_features as CF

ROOT = Path("results/laya_v14")
DS = Path("results/laya_v13/v9_oracle_dataset.json")


def states_r2(level: int) -> dict:
    out = {}
    for sp in DEV_SPECS:
        st = build_state_text(sp, level=level)
        old, new = R2_SPEC_REPLACEMENTS[sp]
        assert old in st
        out[sp] = st.replace(old, new)
    return out


def build_features(ds: dict, traj_npz, traj_json: dict) -> list[dict]:
    assert traj_json["n_mismatch"] == 0, "parent re-simulation mismatches; stop and report"
    steps = []
    for st in ds["steps"]:
        key = f"{st['spec']}_s{st['seed']}_e{st['parent_eval_idx']}"
        tr = traj_npz[key]
        crisis = CF.parent_crisis(st["spec"], tr[:, 0], tr[:, 1], tr[:, 2], tr[:, 3])
        # consistency with the logged margins
        assert abs(crisis["p0"]["min_margin"] - st["parent_p0"]) <= 1e-6 * max(1, abs(st["parent_p0"])), key
        assert abs(crisis["p1"]["min_margin"] - st["parent_p1"]) <= 1e-6 * max(1, abs(st["parent_p1"])), key
        cands = []
        for c in st["valid_cands"]:
            cc = CF.candidate_crisis(st["spec"], st["parent_u"], st["delta"], c, crisis)
            cands.append(dict(cand=int(c["cand"]), **cc, rel_sentence=CF.relation_sentence(cc)))
        steps.append(dict(step_id=st["step_id"], spec=st["spec"], seed=int(st["seed"]), parent_key=key,
                          crisis=crisis, crisis_sentence=CF.crisis_sentence(crisis), cands=cands))
    return steps


def export_inputs(ds: dict, feats: list[dict], level: int) -> dict:
    fb = {f["step_id"]: f for f in feats}
    states = states_r2(level)
    out = {}
    for mode in ("r6", "r2short"):
        steps = []
        for st in ds["steps"]:
            f = fb[st["step_id"]]
            rel = {c["cand"]: c["rel_sentence"] for c in f["cands"]}
            pline = format_parent_line(st["parent_u"], st["delta"])
            if mode == "r6":
                parent_line = pline + f["crisis_sentence"]
            else:
                parent_line = st["parent_suffix"]  # v13 R2: PARENT + PARENT RESULT
                assert parent_line.startswith(pline)
            cands = []
            for c in st["valid_cands"]:
                cc = {k: v for k, v in c.items() if k not in ("robustness", "p0", "p1")}
                if mode == "r6":
                    cc["text"] = c["text"] + " " + rel[int(c["cand"])]
                cands.append(cc)
            steps.append(dict(step_id=st["step_id"], spec=st["spec"], seed=st["seed"], eval_idx=st["eval_idx"],
                              parent_line=parent_line, n_valid=st["n_valid"], valid_cands=cands))
        payload = dict(protocol=f"laya_v14_{mode}", encoder_level=level, dev_specs=ds["dev_specs"],
                       instruction=V13_QUESTION, states=states, n_steps=len(steps), steps=steps)
        p = ROOT / f"{mode}_inputs_L{level}.json"
        p.write_text(json.dumps(payload, indent=1), encoding="utf-8")
        out[mode] = str(p)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=5)
    a = ap.parse_args(argv)
    ds = json.loads(DS.read_text(encoding="utf-8"))
    assert ds["instruction"] == V13_QUESTION
    tj = json.loads((ROOT / "parent_traj.json").read_text(encoding="utf-8"))
    tz = np.load(ROOT / "parent_traj.npz")
    feats = build_features(ds, tz, tj)
    (ROOT / "v14_features.json").write_text(json.dumps(dict(protocol="laya_v14_features", n_steps=len(feats), steps=feats), indent=1), encoding="utf-8")
    print(json.dumps(export_inputs(ds, feats, a.level)))


if __name__ == "__main__":
    main()
