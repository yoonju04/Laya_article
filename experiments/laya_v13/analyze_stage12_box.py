"""Aggregate all Stage 1 & Stage 2 results available on box (U, L0, GP_ref, R4, Oracle + optional R1/R2/R3)."""
from __future__ import annotations

import json
from pathlib import Path

from experiments.laya_v13.metrics_v13 import (
    paired_sign_lt,
    score_step_ranking,
    summarize_router,
    summarize_uniform_baseline,
)


def main() -> None:
    root = Path("results/laya_v13")
    ds = json.loads((root / "v9_oracle_dataset.json").read_text(encoding="utf-8"))
    steps_by_id = {s["step_id"]: s for s in ds["steps"]}

    # U exact
    u_all = summarize_uniform_baseline(ds["steps"])
    u_s6_10 = summarize_uniform_baseline([s for s in ds["steps"] if 6 <= int(s["seed"]) <= 10])

    # L0 reused from v11 Part A
    v11_scores = json.loads(Path("results/laya_v11/part_a_scores.json").read_text(encoding="utf-8"))
    l0_rows = [score_step_ranking(steps_by_id[s["step_id"]], s["order_cand_ids"]) for s in v11_scores["steps"]]
    l0_all = summarize_router(l0_rows, "L0 (reused v11 Part A)", check_pass=False)
    l0_s6_10 = summarize_router([r for r in l0_rows if 6 <= int(r["seed"]) <= 10], "L0 (seed 6-10)", check_pass=False)

    # GP (reference)
    gp_ref = json.loads((root / "gp_ref_scores.json").read_text(encoding="utf-8"))

    # R4 offline
    r4 = json.loads((root / "r4_offline_results.json").read_text(encoding="utf-8"))

    out = dict(
        stage1_table_all_299=[
            u_all,
            l0_all,
            gp_ref["summary_all_299"],
        ],
        stage2_table_s6_10=[
            u_s6_10,
            l0_s6_10,
            gp_ref["summary_s6_10"],
            r4["main_s1_5_to_s6_10"]["summary"],
        ],
        r4_cross_spec=[
            r4["cross_AT6b_to_AT6c"]["summary"],
            r4["cross_AT6c_to_AT6b"]["summary"],
        ],
        r4_diagnostics=dict(
            main_m_p0=r4["main_s1_5_to_s6_10"]["m_p0_params"],
            main_m_p1=r4["main_s1_5_to_s6_10"]["m_p1_params"],
            cross_b2c_p0=r4["cross_AT6b_to_AT6c"]["m_p0_params"],
            cross_b2c_p1=r4["cross_AT6b_to_AT6c"]["m_p1_params"],
            cross_c2b_p0=r4["cross_AT6c_to_AT6b"]["m_p0_params"],
            cross_c2b_p1=r4["cross_AT6c_to_AT6b"]["m_p1_params"],
        ),
    )

    # Include R1, R2, R3 if scored files exist
    for key, fname, tbl in [
        ("R1", "r1_scores.json", "stage1_table_all_299"),
        ("R2", "r2_scores.json", "stage1_table_all_299"),
        ("R3", "r3_scores_s6_10.json", "stage2_table_s6_10"),
    ]:
        p = root / fname
        if p.exists():
            sc = json.loads(p.read_text(encoding="utf-8"))
            rows = [score_step_ranking(steps_by_id[s["step_id"]], s["order_cand_ids"]) for s in sc["steps"]]
            out[tbl].append(summarize_router(rows, key, check_pass=True))

    # If R3 exists, run campaign-level sign test R3 vs R4 on seed 6-10
    r3_match = [x for x in out["stage2_table_s6_10"] if x["name"] == "R3"]
    if r3_match:
        r3_c = r3_match[0]["campaigns"]
        r4_c = r4["main_s1_5_to_s6_10"]["summary"]["campaigns"]
        out["r3_vs_r4_campaign_sign"] = paired_sign_lt(
            [c["mean_rank"] for c in r3_c],
            [c["mean_rank"] for c in r4_c],
        )

    (root / "stage12_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved results/laya_v13/stage12_summary.json")
    for row in out["stage1_table_all_299"]:
        print(f"[all 299] {row['name']}: pooled={row['pooled']} camp_p={row['campaign_sign_vs_U']['p_two_sided']}")
    for row in out["stage2_table_s6_10"]:
        print(f"[s6-10]   {row['name']}: pooled={row['pooled']} camp_p={row['campaign_sign_vs_U']['p_two_sided']} passed={row['passed']}")


if __name__ == "__main__":
    main()
