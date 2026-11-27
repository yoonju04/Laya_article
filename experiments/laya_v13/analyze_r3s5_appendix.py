"""v13 Appendix A analysis: A.1 exploratory R3-s5 Stage 3 arm vs U/A (+R4-online, Holm over 4); A.2 AT6b->AT6c R3 cross-spec.
Writes results/laya_v13/r3s5_appendix_analysis.json. Works with whatever parts exist."""
from __future__ import annotations
import json
from pathlib import Path
from scipy.stats import binomtest

R = Path("results/laya_v13")


def sign_faster(a, b):
    lt = sum(x < y for x, y in zip(a, b)); gt = sum(x > y for x, y in zip(a, b))
    return dict(n=len(a), faster=lt, slower=gt, ties=len(a) - lt - gt, p_raw=binomtest(lt, lt + gt, 0.5).pvalue if lt + gt else 1.0)


def holm(ps):
    o = sorted(range(len(ps)), key=lambda i: ps[i]); m = len(ps); adj = [0.0] * m; run = 0.0
    for r, i in enumerate(o):
        run = max(run, min(1.0, (m - r) * ps[i])); adj[i] = run
    return adj


def stage3():
    recs = []
    for sp in ("at6b", "at6c"):
        p = R / f"stage3_{sp}.out"
        recs += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        q = R / "stage3_r3s5" / sp / "campaigns.jsonl"
        if q.exists():
            recs += [json.loads(l) for l in q.read_text(encoding="utf-8").splitlines() if l.strip()]
    arms = {}
    for r in recs:
        arms.setdefault(r["arm"], {})[(r["property"], r["seed"])] = r
    if "R3-s5" not in arms:
        return dict(status="R3-s5 not run yet")
    keys = sorted(set(arms["U"]) & set(arms["R3-s5"]))
    T = lambda a: [arms[a][k]["ttff_censored101"] for k in keys]
    summ = {}
    for a in ("U", "A", "R4-online", "R3-s5"):
        t = T(a)
        summ[a] = dict(n=len(t), successes=sum(arms[a][k]["outcome"] == "falsified" for k in keys), mean_ttff_c101=sum(t) / len(t),
                       sims=sum(arms[a][k]["attempted"] for k in keys),
                       per_spec={sp: dict(successes=sum(arms[a][k]["outcome"] == "falsified" for k in keys if k[0] == sp),
                                          mean_ttff_c101=sum(arms[a][k]["ttff_censored101"] for k in keys if k[0] == sp) / max(1, sum(1 for k in keys if k[0] == sp)))
                                 for sp in ("AT6b", "AT6c")})
    fam = {"R3-s5 vs U": sign_faster(T("R3-s5"), T("U")), "R3-s5 vs A": sign_faster(T("R3-s5"), T("A")),
           "R4-online vs U": sign_faster(T("R4-online"), T("U")), "R4-online vs A": sign_faster(T("R4-online"), T("A"))}
    for (k, v), pa in zip(fam.items(), holm([v["p_raw"] for v in fam.values()])):
        v["p_holm"] = pa
    f_u, f_a = fam["R3-s5 vs U"], fam["R3-s5 vs A"]
    verdicts = {"(탐색적) R3-s5 라우팅이 무작위 편집보다 빠르다": f_u["p_holm"] < 0.05 and f_u["faster"] > f_u["slower"],
                "(탐색적) R3-s5 라우팅이 GP를 대체할 수 있다": f_a["p_holm"] < 0.05 and f_a["faster"] > f_a["slower"] and summ["R3-s5"]["successes"] >= summ["A"]["successes"]}
    return dict(n_campaigns=len(keys), summary=summ, family_holm4=fam, exploratory_verdicts=verdicts,
                per_campaign={f"{k[0]}_s{k[1]}": {a: arms[a][k]["ttff_censored101"] for a in ("U", "A", "R4-online", "R3-s5")} for k in keys})


def cross():
    f = R / "r3xb2c_scores_at6c_s6_10.json"
    if not f.exists():
        return dict(status="cross-spec not run yet")
    from experiments.laya_v13.metrics_v13 import score_step_ranking, summarize_router, summarize_uniform_baseline
    ds = json.loads((R / "v9_oracle_dataset.json").read_text(encoding="utf-8"))
    by = {s["step_id"]: s for s in ds["steps"]}
    sc = json.loads(f.read_text(encoding="utf-8"))
    rows = [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in sc["steps"]]
    out = dict(router=summarize_router(rows, "R3 AT6b(s1-5)->AT6c(s6-10)", check_pass=True), tokenization=sc["tokenization_verified"],
               U=summarize_uniform_baseline([by[s["step_id"]] for s in sc["steps"]]),
               note="5 campaigns: min two-sided campaign sign p = 0.0625, campaign p<0.05 unattainable (declared in Appendix A.2)")
    ok = n = sok = sn = 0
    for s in sc["steps"]:
        rho = {int(c["cand"]): float(c["robustness"]) for c in by[s["step_id"]]["valid_cands"]}
        cids = [int(c) for c in s["cand_ids"]]
        for key, (pa, pb) in s["pair_probs"].items():
            i, j = (int(x) for x in key.split(","))
            if abs(rho[cids[i]] - rho[cids[j]]) < 0.01:
                continue
            n += 1; ok += (pa > pb) == (rho[cids[i]] < rho[cids[j]])
        scb = dict(zip(cids, s["scores"]))
        for x in range(len(cids)):
            for y in range(x + 1, len(cids)):
                a, b = cids[x], cids[y]
                if abs(rho[a] - rho[b]) < 0.01 or scb[a] == scb[b]:
                    continue
                sn += 1; sok += (scb[a] > scb[b]) == (rho[a] < rho[b])
    out["pairwise_acc"] = dict(raw=ok / n if n else None, raw_n=n, symmetrized=sok / sn if sn else None, sym_n=sn)
    main = R / "r3_scores_s6_10.json"
    if main.exists():
        ids = {s["step_id"] for s in sc["steps"]}
        mr = [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in json.loads(main.read_text(encoding="utf-8"))["steps"] if s["step_id"] in ids]
        out["reference_main_R3_same_steps"] = summarize_router(mr, "R3 main (s1-5 both specs) on AT6c s6-10", check_pass=True)
    return out


if __name__ == "__main__":
    res = dict(stage3_r3s5=stage3(), cross_b2c=cross())
    (R / "r3s5_appendix_analysis.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: (v.get("summary"), v.get("family_holm4"), v.get("exploratory_verdicts")) if k == "stage3_r3s5" else
                      ({kk: v["router"].get(kk) for kk in ("pooled", "campaign_sign_vs_U", "step_sign_vs_U", "passed")} if "router" in v else v)
                      for k, v in res.items()}, indent=1, ensure_ascii=False, default=str))
