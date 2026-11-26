"""v13 Phase-1 box analysis: Stage 1 (R1, R2 on seeds 6-10) + Stage 3 (U, A, R4-online; seeds 11-20).
New file; does not modify protocol or earlier outputs."""
from __future__ import annotations
import json
from pathlib import Path
from scipy.stats import binomtest
from experiments.laya_v13.metrics_v13 import score_step_ranking, summarize_router, summarize_uniform_baseline

ROOT = Path("results/laya_v13")


def stage1():
    ds = json.loads((ROOT / "v9_oracle_dataset.json").read_text(encoding="utf-8"))
    by = {s["step_id"]: s for s in ds["steps"]}
    s610 = [s for s in ds["steps"] if 6 <= int(s["seed"]) <= 10]
    rows = {"U": summarize_uniform_baseline(s610)}
    v11 = json.loads(Path("results/laya_v11/part_a_scores.json").read_text(encoding="utf-8"))
    l0 = [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in v11["steps"]]
    rows["L0"] = summarize_router([r for r in l0 if 6 <= int(r["seed"]) <= 10], "L0", check_pass=True)
    rows["GP-ref"] = json.loads((ROOT / "gp_ref_scores.json").read_text(encoding="utf-8"))["summary_s6_10"]
    for k in ["R1", "R2"]:
        sc = json.loads((ROOT / f"{k.lower()}_scores_s6_10.json").read_text(encoding="utf-8"))
        rr = [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in sc["steps"]]
        rows[k] = summarize_router(rr, k, check_pass=True)
        rows[k]["tokenization_verified"] = sc["tokenization_verified"]
    rows["R4"] = json.loads((ROOT / "r4_offline_results.json").read_text(encoding="utf-8"))["main_s1_5_to_s6_10"]["summary"]
    rows["Oracle"] = dict(name="Oracle", pooled=dict(n_steps=len(s610), mean_rank=1.0, top1_hit_rate=1.0, top3_hit_rate=1.0, regret_median=0.0))
    return rows


def sign_faster(a, b):
    lt = sum(x < y for x, y in zip(a, b)); gt = sum(x > y for x, y in zip(a, b)); eq = len(a) - lt - gt
    p = binomtest(lt, lt + gt, 0.5).pvalue if lt + gt else 1.0
    return dict(n=len(a), faster=lt, slower=gt, ties=eq, p_raw=p)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i]); m = len(ps); adj = [0.0] * m; run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (m - r) * ps[i])); adj[i] = run
    return adj


def stage3():
    recs = []
    for sp in ["at6b", "at6c"]:
        recs += [json.loads(l) for l in (ROOT / f"stage3_{sp}.out").read_text(encoding="utf-8").splitlines() if l.strip()]
    key = lambda r: (r["property"], r["seed"])
    arms = {}
    for r in recs:
        arms.setdefault(r["arm"], {})[key(r)] = r
    keys = sorted(arms["U"])
    summ = {}
    for a, d in arms.items():
        t = [d[k]["ttff_censored101"] for k in keys]
        summ[a] = dict(n=len(t), successes=sum(d[k]["outcome"] == "falsified" for k in keys),
                       mean_ttff_c101=sum(t) / len(t), median_ttff_c101=sorted(t)[len(t) // 2 - 1: len(t) // 2 + 1],
                       sims=sum(d[k]["attempted"] for k in keys),
                       per_spec={sp: dict(successes=sum(d[k]["outcome"] == "falsified" for k in keys if k[0] == sp),
                                          mean_ttff_c101=sum(d[k]["ttff_censored101"] for k in keys if k[0] == sp) / 10)
                                 for sp in ["AT6b", "AT6c"]})
    T = lambda a: [arms[a][k]["ttff_censored101"] for k in keys]
    prim = {"R4-online vs U": sign_faster(T("R4-online"), T("U")), "R4-online vs A": sign_faster(T("R4-online"), T("A"))}
    adj = holm([v["p_raw"] for v in prim.values()])
    for (k, v), pa in zip(prim.items(), adj):
        v["p_holm"] = pa
    ref = {"A vs U (reference, not primary)": sign_faster(T("A"), T("U"))}
    v_u = prim["R4-online vs U"]["p_holm"] < 0.05 and prim["R4-online vs U"]["faster"] > prim["R4-online vs U"]["slower"]
    v_a = (prim["R4-online vs A"]["p_holm"] < 0.05 and prim["R4-online vs A"]["faster"] > prim["R4-online vs A"]["slower"]
           and summ["R4-online"]["successes"] >= summ["A"]["successes"])
    # CRN / initial design check: first 12 evals identical across arms per campaign
    crn = {}
    for k in keys:
        sp, sd = k; xs = {}
        for a in arms:
            f = ROOT / "stage3" / sp.lower() / f"{sp}_{a}_s{sd}.jsonl"
            xs[a] = [json.loads(l)["x"] for l in f.read_text(encoding="utf-8").splitlines() if l.strip()][:12]
        n = min(len(v) for v in xs.values())
        crn[f"{sp}_s{sd}"] = all(xs[a][:n] == xs["U"][:n] for a in xs)
    first_pts = {f"{k[0]}_s{k[1]}": None for k in keys}
    return dict(per_campaign={f"{k[0]}_s{k[1]}": {a: arms[a][k]["ttff_censored101"] for a in arms} for k in keys},
                summary=summ, primaries=prim, reference=ref,
                verdicts={"R4-online vs U (릿지 라우팅이 무작위 편집보다 낫다)": v_u,
                          "R4-online vs A (릿지 라우팅이 GP를 대체할 수 있다)": v_a},
                crn_init_identical_across_arms=crn)


if __name__ == "__main__":
    out = dict(stage1_s6_10=stage1(), stage3=stage3())
    (ROOT / "phase1_box_analysis.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for k, r in out["stage1_s6_10"].items():
        p = r["pooled"]; c = r.get("campaign_sign_vs_U", {})
        print(k, p.get("mean_rank"), r.get("campaign_mean_of_means"), p.get("top1_hit_rate"), p.get("top3_hit_rate"), p.get("regret_median"),
              c.get("lt"), c.get("gt"), c.get("p_two_sided"), r.get("step_sign_vs_U", {}).get("p_two_sided"), r.get("passed"))
    print(json.dumps({k: v for k, v in out["stage3"].items() if k != "per_campaign"}, indent=1, ensure_ascii=False))
