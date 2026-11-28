"""Build the part-b probe input (regenerated candidates for sampled R3-s5 steps). No simulation. Box-side, venv-bench."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiments.laya_v13.r3s5_candidates import SPECS, load_campaign, pick_positions, regenerate, step_rows, verify_step


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True, help="dir with at6b/ at6c/ containing <SPEC>_R3-s5_s<seed>.jsonl")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    steps = []
    camp_info = []
    for spec in SPECS:
        for seed in range(11, 21):
            p = Path(a.logs) / spec.lower() / f"{spec}_R3-s5_s{seed}.jsonl"
            rows = load_campaign(p)
            sr = step_rows(rows)
            pos = pick_positions(len(sr))
            camp_info.append(dict(spec=spec, seed=seed, n_steps=len(sr), positions=pos))
            for k, pn in enumerate(pos, 1):
                row = sr[pn - 1]
                assert row["round"] == pn, (spec, seed, pn, row["round"])
                v = verify_step(rows, row)
                assert all(v.values()), (spec, seed, pn, v)
                delta, cands = regenerate(rows, row)
                parent = {r["eval_idx"]: r for r in rows}[row["parent_eval_idx"]]
                steps.append(dict(
                    spec=spec, seed=seed, round=pn, sample_pos=k, n_steps=len(sr), eval_idx=row["eval_idx"],
                    parent_eval_idx=row["parent_eval_idx"], parent_rank=row["parent_rank"], parent_rho=row["parent_rho"],
                    delta=delta, chosen_cand=row["edit"]["cand"], logged_rho=row["robustness"], logged_status=row["status"],
                    cands=[dict(cand=c["cand"], u=[float(x) for x in u],
                                edit={k2: c[k2] for k2 in ("signal", "scale", "location", "window", "statistic", "direction")})
                           for u, c in cands]))
    out = dict(n_steps=len(steps), n_sims=sum(len(s["cands"]) for s in steps), campaigns=camp_info, steps=steps)
    Path(a.out).write_text(json.dumps(out), encoding="utf-8")
    print(out["n_steps"], out["n_sims"])


if __name__ == "__main__":
    main()
