"""v14 analysis: table rows U, L0, GP-ref, R1, R2, R3 (if present), R4, R5, R2-short, R6, Oracle; histograms;
near/far split; by deciding condition; secondary sign tests. Reads v13 results read-only. Writes results/laya_v14/analysis_v14.json."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from experiments.laya_v13.metrics_v13 import (campaign_means, paired_sign_lt, score_step_ranking, summarize_router,
                                              summarize_uniform_baseline)

V13 = Path("results/laya_v13")
V14 = Path("results/laya_v14")


def _load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def score_file(by, path):
    sc = _load(path)
    return [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in sc["steps"]], sc.get("tokenization_verified")


def extras(rows, dec):
    hist = {}
    for r in rows:
        b = int(math.ceil(r["top1_true_rank"] - 1e-9))
        hist[b] = hist.get(b, 0) + 1
    by_dec = {}
    for d in ("p0", "p1"):
        rs = [r["top1_true_rank"] for r in rows if dec[r["step_id"]] == d]
        by_dec[d] = dict(n=len(rs), mean_rank=round(float(np.mean(rs)), 4) if rs else None)
    return dict(hist_top1_rank_ceil={str(k): hist[k] for k in sorted(hist)}, by_deciding=by_dec)


def campaign_vs(a_rows, b_rows):
    ca = {(c["spec"], c["seed"]): c["mean_rank"] for c in campaign_means(a_rows)}
    cb = {(c["spec"], c["seed"]): c["mean_rank"] for c in campaign_means(b_rows)}
    ks = sorted(set(ca) & set(cb))
    camp = paired_sign_lt([ca[k] for k in ks], [cb[k] for k in ks])
    sa = {r["step_id"]: r["top1_true_rank"] for r in a_rows}
    sb = {r["step_id"]: r["top1_true_rank"] for r in b_rows}
    ss = sorted(set(sa) & set(sb))
    return dict(campaign=camp, step=paired_sign_lt([sa[k] for k in ss], [sb[k] for k in ss]),
                per_campaign={f"{k[0]}_s{k[1]}": [round(ca[k], 3), round(cb[k], 3)] for k in ks})


def main():
    ds = _load(V13 / "v9_oracle_dataset.json")
    by = {s["step_id"]: s for s in ds["steps"]}
    dec = {f["step_id"]: f["crisis"]["deciding"] for f in _load(V14 / "v14_features.json")["steps"]}
    in610 = lambda r: 6 <= int(r["seed"]) <= 10
    s610 = [s for s in ds["steps"] if 6 <= s["seed"] <= 10]

    per = {}
    per["U"] = [dict(step_id=s["step_id"], spec=s["spec"], seed=s["seed"], parent_rho=s["parent_rho"],
                     top1_true_rank=(s["n_valid"] + 1) / 2) for s in ds["steps"]]
    l0 = _load("results/laya_v11/part_a_scores.json")
    per["L0"] = [score_step_ranking(by[s["step_id"]], s["order_cand_ids"]) for s in l0["steps"]]
    per["GP-ref"] = _load(V13 / "gp_ref_scores.json")["per_step"]
    tokinfo = {}
    for name, cands in [("R1", ["r1_scores_s6_10.json"]), ("R2", ["r2_scores_s6_10.json"]),
                        ("R3", ["r3_scores_s6_10.json"])]:
        rows = []
        for fn in cands:
            if (V13 / fn).exists():
                rr, tv = score_file(by, V13 / fn); rows += rr; tokinfo[name] = tv
        for fn in [f"{name.lower()}_scores_s1_5.json"]:
            if name in ("R1", "R2") and (V13 / fn).exists():
                rr, _ = score_file(by, V13 / fn); rows += rr
        if rows:
            per[name] = rows
    r5 = _load(V14 / "r5_results.json")
    per["R4"] = r5["r4_recomputed_main"]["per_step"]
    per["R5"] = r5["main_s1_5_to_s6_10"]["per_step"]
    for name, fn in [("R2-short", "r2short_scores_all.json"), ("R6", "r6_scores_all.json")]:
        if (V14 / fn).exists():
            per[name], tokinfo[name] = score_file(by, V14 / fn)

    table = {"U": summarize_uniform_baseline(s610)}
    table["U"].update(extras([r for r in per["U"] if in610(r)], dec))
    for name, rows in per.items():
        if name == "U":
            continue
        rs = [r for r in rows if in610(r)]
        if not rs:
            continue
        t = summarize_router(rs, name, check_pass=name not in ("GP-ref",))
        t.update(extras(rs, dec))
        table[name] = t
    table["Oracle"] = dict(name="Oracle", n_campaigns=9, pooled=dict(n_steps=len(s610), mean_rank=1.0, median_rank=1.0,
                           top1_hit_rate=1.0, top3_hit_rate=1.0, regret_median=0.0))

    all299 = {}
    for name in ("L0", "R1", "R2", "R2-short", "R6"):
        if name in per and len(per[name]) == 299:
            t = summarize_router(per[name], name + " (all 299)", check_pass=True); t.update(extras(per[name], dec))
            all299[name] = t

    secondary = {}
    if "R6" in per and "R2-short" in per:
        secondary["R6 vs R2-short (s6-10)"] = campaign_vs([r for r in per["R6"] if in610(r)], [r for r in per["R2-short"] if in610(r)])
        secondary["R6 vs R2-short (all 299, aux)"] = campaign_vs(per["R6"], per["R2-short"])
        secondary["R2-short vs R2 (s6-10, aux)"] = campaign_vs([r for r in per["R2-short"] if in610(r)], [r for r in per["R2"] if in610(r)])
        secondary["R6 vs R2 (s6-10, aux)"] = campaign_vs([r for r in per["R6"] if in610(r)], [r for r in per["R2"] if in610(r)])
    secondary["R5 vs R4 (s6-10)"] = campaign_vs(per["R5"], per["R4"])
    if "R3" in per:
        secondary["R5 vs R3 (s6-10, aux)"] = campaign_vs(per["R5"], [r for r in per["R3"] if in610(r)])

    def verdict(k, a, b):
        v = secondary.get(k)
        if not v:
            return None
        c = v["campaign"]
        return bool(c["lt"] > c["gt"] and c["p_two_sided"] < 0.05)

    verdicts = {
        "pass": {k: t.get("passed") for k, t in table.items() if k not in ("U", "Oracle", "GP-ref")},
        "위기 시각 문장이 Laya 선택을 개선한다 (R6 vs R2-short)": verdict("R6 vs R2-short (s6-10)", "R6", "R2-short"),
        "위기 시각 특징이 릿지 선택을 개선한다 (R5 vs R4)": verdict("R5 vs R4 (s6-10)", "R5", "R4"),
    }
    out = dict(table_s6_10=table, all_299=all299, secondary=secondary, verdicts=verdicts, tokenization=tokinfo,
               r5_r2={k: dict(p0=r5[k]["m_p0"], p1=r5[k]["m_p1"], n_features=r5[k]["n_features"],
                              pooled=r5[k]["summary"]["pooled"], campaign_sign_vs_U=r5[k]["summary"]["campaign_sign_vs_U"],
                              passed=r5[k]["summary"]["passed"])
                      for k in ("main_s1_5_to_s6_10", "cross_AT6b_to_AT6c", "cross_AT6c_to_AT6b", "r4_recomputed_main")})
    (V14 / "analysis_v14.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for k, t in table.items():
        p = t["pooled"]; c = t.get("campaign_sign_vs_U", {})
        print(f"{k:9s} mean={p.get('mean_rank')} med={p.get('median_rank')} camp={t.get('campaign_mean_of_means')} "
              f"top1={p.get('top1_hit_rate')} top3={p.get('top3_hit_rate')} regmed={p.get('regret_median')} "
              f"vsU={c.get('lt')}/{c.get('gt')}/{c.get('eq')} p={c.get('p_two_sided')} pass={t.get('passed')} "
              f"near={t.get('parent_close_lt1', {}).get('mean_rank')} far={t.get('parent_far_ge10', {}).get('mean_rank')} "
              f"dec={t.get('by_deciding')}")
    print(json.dumps(dict(secondary={k: v["campaign"] for k, v in secondary.items()}, verdicts=verdicts), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
