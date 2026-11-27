"""v13 R3 (fine-tuned on oracle pairs, seeds 1-5) scored on seeds 6-10: Section-1 metrics, pass rule, R3 vs R4 sign test, pairwise accuracy, cases."""
from __future__ import annotations
import json
from pathlib import Path
from experiments.laya_v13.metrics_v13 import paired_sign_lt, score_step_ranking, summarize_router, summarize_uniform_baseline

ROOT = Path("results/laya_v13")


def main():
    ds = json.loads((ROOT / "v9_oracle_dataset.json").read_text(encoding="utf-8"))
    by = {s["step_id"]: s for s in ds["steps"]}
    sc = json.loads((ROOT / "r3_scores_s6_10.json").read_text(encoding="utf-8"))
    rows = [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in sc["steps"]]
    r3 = summarize_router(rows, "R3", check_pass=True)
    u = summarize_uniform_baseline([s for s in ds["steps"] if 6 <= int(s["seed"]) <= 10])
    r4 = json.loads((ROOT / "r4_offline_results.json").read_text(encoding="utf-8"))["main_s1_5_to_s6_10"]["summary"]
    r4c = {(c.get("spec"), c.get("seed")): c["mean_rank"] for c in r4["campaigns"]}
    r3c = {(c.get("spec"), c.get("seed")): c["mean_rank"] for c in r3["campaigns"]}
    ks = sorted(set(r3c) & set(r4c))
    r3_vs_r4 = paired_sign_lt([r3c[k] for k in ks], [r4c[k] for k in ks])
    r3_vs_r4["campaign_keys"] = [list(k) for k in ks]
    # pairwise accuracy (raw ordered pairs; symmetrized pairs) vs true rho, pairs with |drho|>=0.01
    raw_ok = raw_n = sym_ok = sym_n = 0
    for s in sc["steps"]:
        rho = {int(c["cand"]): float(c["robustness"]) for c in by[s["step_id"]]["valid_cands"]}
        pp = s["pair_probs"]; cids = [int(c) for c in s["cand_ids"]]
        for key, (pa, pb) in pp.items():
            i, j = (int(x) for x in key.split(","))
            ci, cj = cids[i], cids[j]
            if abs(rho[ci] - rho[cj]) < 0.01:
                continue
            truth_a = rho[ci] < rho[cj]
            raw_n += 1; raw_ok += (pa > pb) == truth_a
        # symmetrized via final scores
        sc_by = {cids[k]: v for k, v in enumerate(s["scores"])}
        for a in range(len(cids)):
            for b in range(a + 1, len(cids)):
                ca, cb = cids[a], cids[b]
                if abs(rho[ca] - rho[cb]) < 0.01 or sc_by[ca] == sc_by[cb]:
                    continue
                sym_n += 1; sym_ok += (sc_by[ca] > sc_by[cb]) == (rho[ca] < rho[cb])
    rowd = {r["step_id"]: r for r in rows}
    hits = sorted([r for r in rows if r["top1_is_true_best"]], key=lambda r: -r["parent_rho"])
    miss = sorted(rows, key=lambda r: -r["regret"])

    def case(r):
        st = by[r["step_id"]]; cmap = {int(c["cand"]): c for c in st["valid_cands"]}
        best = min(st["valid_cands"], key=lambda c: c["robustness"])
        return dict(step_id=r["step_id"], parent_suffix=st["parent_suffix"].strip(), n_valid=r["n_valid"],
                    r3_pick=cmap[r["top1_cand_id"]]["text"], r3_pick_rho=r["top1_rho"], r3_pick_true_rank=r["top1_true_rank"],
                    best=best["text"], best_rho=best["robustness"], regret=r["regret"])

    out = dict(r3=r3, u_s6_10=u, r4_s6_10=r4, r3_vs_r4_campaign_sign=r3_vs_r4,
               pairwise_acc=dict(raw=raw_ok / raw_n, raw_n=raw_n, symmetrized=sym_ok / sym_n, sym_n=sym_n),
               tokenization=sc["tokenization_verified"], cases=dict(hit=case(hits[0]) if hits else None, big_miss=case(miss[0])),
               n_hits=len(hits))
    (ROOT / "r3_analysis.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    p = r3["pooled"]
    print("R3 pooled", p); print("camp mean", r3["campaign_mean_of_means"], "n_camp", r3["n_campaigns"])
    for k in ["AT6b", "AT6c", "parent_close_lt1", "parent_mid_1_10", "parent_far_ge10"]:
        print(k, {x: r3[k][x] for x in ("n_steps", "mean_rank", "top1_hit_rate", "top3_hit_rate", "regret_median")})
    print("camp vs U", r3["campaign_sign_vs_U"]); print("step vs U", r3["step_sign_vs_U"]); print("passed", r3["passed"])
    print("R3 vs R4", {k: v for k, v in r3_vs_r4.items() if k != "campaign_keys"})
    print("pairwise", out["pairwise_acc"]); print(json.dumps(out["cases"], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
