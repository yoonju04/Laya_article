"""v13 Stage 1 complete: R1/R2 on all 299 steps (seeds 1-10, 18 campaigns with steps) + seeds 6-10 primary; with U, L0, GP-ref, R3, R4.
Writes results/laya_v13/stage1_full_analysis.json (new file)."""
import json
from pathlib import Path
from experiments.laya_v13.metrics_v13 import score_step_ranking, summarize_router, summarize_uniform_baseline

R = Path("results/laya_v13")
ds = json.loads((R / "v9_oracle_dataset.json").read_text(encoding="utf-8"))
by = {s["step_id"]: s for s in ds["steps"]}
L = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
rows = lambda f: [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in L(f)["steps"]]
s610 = lambda rs: [r for r in rs if 6 <= int(r["seed"]) <= 10]
per = {"L0": rows("results/laya_v11/part_a_scores.json"),
       "R1": rows(R / "r1_scores_s6_10.json") + rows(R / "r1_scores_s1_5.json"),
       "R2": rows(R / "r2_scores_s6_10.json") + rows(R / "r2_scores_s1_5.json"),
       "R3": rows(R / "r3_scores_s6_10.json")}
gp = L(R / "gp_ref_scores.json")
out = dict(all_299={"U": summarize_uniform_baseline(ds["steps"]), "GP-ref": gp["summary_all_299"]},
           s6_10={"U": summarize_uniform_baseline([s for s in ds["steps"] if 6 <= int(s["seed"]) <= 10]), "GP-ref": gp["summary_s6_10"],
                  "R4": L(R / "r4_offline_results.json")["main_s1_5_to_s6_10"]["summary"]})
for k, rs in per.items():
    out["s6_10"][k] = summarize_router(s610(rs), k, check_pass=True)
    if len(rs) == 299:
        out["all_299"][k] = summarize_router(rs, k + " (all 299)", check_pass=True)
out["tokenization"] = {f: L(R / f)["tokenization_verified"] for f in
                       ["r1_scores_s6_10.json", "r1_scores_s1_5.json", "r2_scores_s6_10.json", "r2_scores_s1_5.json", "r3_scores_s6_10.json"]}
(R / "stage1_full_analysis.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
for rng in ("s6_10", "all_299"):
    for k, t in out[rng].items():
        p = t["pooled"]; c = t.get("campaign_sign_vs_U", {})
        print(rng, k, p["n_steps"], t.get("n_campaigns"), p["mean_rank"], t.get("campaign_mean_of_means"), p["median_rank"], p["top1_hit_rate"], p["top3_hit_rate"], p["regret_median"], f'{c.get("lt")}/{c.get("gt")}/{c.get("eq")}', c.get("p_two_sided"), t.get("step_sign_vs_U", {}).get("p_two_sided"), t.get("passed"))
