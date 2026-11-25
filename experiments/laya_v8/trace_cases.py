"""Extract real diverging cases between ratio reward (REL-U / REL-S1) and count reward (ADAPT-U / ADAPT-S1)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ..laya_v6.score_direct_edit import load_rows
from .score_v8 import divergence_pair, find_logs


def extract(dirs):
    logs = find_logs(dirs)
    cases = []
    for x, y in [("RELU", "ADAPTU"), ("RELS1", "ADAPTS1")]:
        for spec in ("AT6b", "AT6c"):
            for seed in range(1, 11):
                px, py = logs.get((spec, x, seed)), logs.get((spec, y, seed))
                if not px or not py:
                    continue
                rx, ry = load_rows(px), load_rows(py)
                div = divergence_pair(rx, ry)
                if div["first_div_eval"] is None:
                    continue
                eidx = div["first_div_eval"]
                tx = load_rows(px.with_name(f"{spec}_{x}_s{seed}.f1traj.jsonl"))
                ty = load_rows(py.with_name(f"{spec}_{y}_s{seed}.f1traj.jsonl"))
                tx_by = {r["eval_idx"]: r for r in tx}
                ty_by = {r["eval_idx"]: r for r in ty}
                atom = rx[eidx - 1]["edit"]["predicate"]
                # Prior edits on the same atom before eidx (these caused the F1 difference!)
                prior_x = [r for r in tx if r["eval_idx"] < eidx and r["atom"] == atom]
                prior_y = [r for r in ty if r["eval_idx"] < eidx and r["atom"] == atom]
                cases.append(dict(
                    pair=f"{x}_vs_{y}", spec=spec, seed=seed,
                    ttff_x=div["ttff_x"], ttff_y=div["ttff_y"],
                    ttff_diff=(div["ttff_x"] != div["ttff_y"]),
                    first_div_eval=eidx, atom=atom,
                    n_diff=div["n_diff"], n_edit_shared=div["n_edit_shared"],
                    x_choice=rx[eidx - 1]["edit"]["signal"],
                    y_choice=ry[eidx - 1]["edit"]["signal"],
                    x_f1_at_div=tx_by[eidx]["f1_before"][atom],
                    y_f1_at_div=ty_by[eidx]["f1_before"][atom],
                    x_edit_at_div=rx[eidx - 1]["edit"],
                    y_edit_at_div=ry[eidx - 1]["edit"],
                    x_parent_at_div=dict(eval_idx=rx[eidx - 1]["parent_eval_idx"], rho=rx[eidx - 1]["parent_robustness"]),
                    x_child_rho=rx[eidx - 1]["robustness"],
                    y_child_rho=ry[eidx - 1]["robustness"],
                    prior_atom_edits_x=prior_x,
                    prior_atom_edits_y=prior_y,
                ))
    # Sort: prefer RELU_vs_ADAPTU and pairs with TTFF difference, earliest divergence
    cases.sort(key=lambda c: (0 if c["pair"] == "RELU_vs_ADAPTU" else 1, 0 if c["ttff_diff"] else 1, c["first_div_eval"], c["spec"], c["seed"]))
    return cases


if __name__ == "__main__":
    out = extract(sys.argv[1:])
    print(json.dumps(out[:6], indent=1, default=float))
