"""Shared Stage 1 & Stage 2 evaluation metrics, exact U baseline, campaign sign test, and pass rules."""
from __future__ import annotations

import math
from pathlib import Path
from statistics import median

import numpy as np
from scipy.stats import binomtest

from experiments.laya_v11.part_a_analyze import avg_ranks_asc


def uniform_step_expectations(rhos: list[float]) -> dict:
    n = len(rhos)
    min_r = min(rhos)
    n_best = sum(1 for r in rhos if r == min_r)
    k = min(3, n)
    p_top3 = 1.0 if (n - n_best) < k else 1.0 - (math.comb(n - n_best, k) / math.comb(n, k))
    return dict(
        expected_rank=(n + 1) / 2.0,
        expected_top1_hit=n_best / n,
        expected_top3_hit=p_top3,
        expected_regret=float(np.mean(rhos) - min_r),
    )


def score_step_ranking(step: dict, order_cand_ids: list[int]) -> dict:
    """Evaluate a router's ranking (list of cand ids, best-first) on a v9 oracle step."""
    cands = step["valid_cands"]
    rho_by_cid = {int(c["cand"]): float(c["robustness"]) for c in cands}
    cand_ids = [int(c["cand"]) for c in cands]
    rhos = [rho_by_cid[cid] for cid in cand_ids]
    true_rks = avg_ranks_asc(rhos)
    rk_by_cid = {cid: rk for cid, rk in zip(cand_ids, true_rks)}
    min_rho = min(rhos)
    best_cids = {cid for cid, r in zip(cand_ids, rhos) if r == min_rho}

    top1_cid = int(order_cand_ids[0])
    top3_cids = {int(c) for c in order_cand_ids[:3]}
    unif = uniform_step_expectations(rhos)
    return dict(
        step_id=step["step_id"],
        spec=step["spec"],
        seed=int(step["seed"]),
        eval_idx=int(step["eval_idx"]),
        parent_rho=float(step["parent_rho"]),
        n_valid=len(cands),
        top1_cand_id=top1_cid,
        top1_rho=rho_by_cid[top1_cid],
        min_rho=min_rho,
        regret=rho_by_cid[top1_cid] - min_rho,
        top1_true_rank=rk_by_cid[top1_cid],
        top1_is_true_best=top1_cid in best_cids,
        top3_has_true_best=bool(top3_cids & best_cids),
        uniform_expected_rank=unif["expected_rank"],
        uniform_expected_top1_hit=unif["expected_top1_hit"],
        uniform_expected_top3_hit=unif["expected_top3_hit"],
        uniform_expected_regret=unif["expected_regret"],
    )


def campaign_means(per_step_rows: list[dict]) -> list[dict]:
    by_camp: dict[tuple[str, int], list[dict]] = {}
    for r in per_step_rows:
        by_camp.setdefault((r["spec"], int(r["seed"])), []).append(r)
    out = []
    for (sp, sd) in sorted(by_camp):
        rs = by_camp[(sp, sd)]
        out.append(
            dict(
                spec=sp,
                seed=sd,
                n_steps=len(rs),
                mean_rank=float(np.mean([x["top1_true_rank"] for x in rs])),
                uniform_mean_rank=float(np.mean([x["uniform_expected_rank"] for x in rs])),
            )
        )
    return out


def paired_sign_lt(vals_a: list[float], vals_b: list[float], tol: float = 1e-12) -> dict:
    assert len(vals_a) == len(vals_b)
    lt = sum(1 for a, b in zip(vals_a, vals_b) if a < b - tol)
    gt = sum(1 for a, b in zip(vals_a, vals_b) if a > b + tol)
    eq = len(vals_a) - lt - gt
    n_eff = lt + gt
    p = float(binomtest(lt, n_eff, 0.5, alternative="two-sided").pvalue) if n_eff > 0 else 1.0
    return dict(n=len(vals_a), lt=lt, gt=gt, eq=eq, n_eff=n_eff, p_two_sided=round(p, 6))


def summarize_router(per_step_rows: list[dict], name: str, check_pass: bool = True) -> dict:
    def _sub(rs: list[dict]) -> dict:
        if not rs:
            return dict(n_steps=0)
        rks = [x["top1_true_rank"] for x in rs]
        regs = [x["regret"] for x in rs]
        return dict(
            n_steps=len(rs),
            mean_rank=round(float(np.mean(rks)), 4),
            median_rank=round(float(median(rks)), 4),
            top1_hit_rate=round(float(np.mean([x["top1_is_true_best"] for x in rs])), 4),
            top1_hits=sum(1 for x in rs if x["top1_is_true_best"]),
            top3_hit_rate=round(float(np.mean([x["top3_has_true_best"] for x in rs])), 4),
            top3_hits=sum(1 for x in rs if x["top3_has_true_best"]),
            regret_median=round(float(median(regs)), 4),
            regret_mean=round(float(np.mean(regs)), 4),
        )

    camps = campaign_means(per_step_rows)
    camp_test = paired_sign_lt(
        [c["mean_rank"] for c in camps],
        [c["uniform_mean_rank"] for c in camps],
    )
    step_test = paired_sign_lt(
        [x["top1_true_rank"] for x in per_step_rows],
        [x["uniform_expected_rank"] for x in per_step_rows],
    )
    pooled = _sub(per_step_rows)
    camp_mean_of_means = round(float(np.mean([c["mean_rank"] for c in camps])), 4) if camps else None
    passed = None
    if check_pass and pooled["n_steps"] > 0 and camp_mean_of_means is not None:
        passed = bool(
            pooled["mean_rank"] <= 4.0
            and camp_mean_of_means <= 4.0
            and camp_test["lt"] > camp_test["gt"]
            and camp_test["p_two_sided"] < 0.05
        )
    return dict(
        name=name,
        n_campaigns=len(camps),
        campaign_mean_of_means=camp_mean_of_means,
        pooled=pooled,
        AT6b=_sub([r for r in per_step_rows if r["spec"] == "AT6b"]),
        AT6c=_sub([r for r in per_step_rows if r["spec"] == "AT6c"]),
        parent_close_lt1=_sub([r for r in per_step_rows if r["parent_rho"] < 1.0]),
        parent_mid_1_10=_sub([r for r in per_step_rows if 1.0 <= r["parent_rho"] < 10.0]),
        parent_far_ge10=_sub([r for r in per_step_rows if r["parent_rho"] >= 10.0]),
        campaign_sign_vs_U=camp_test,
        step_sign_vs_U=step_test,
        campaigns=camps,
        passed=passed,
    )


def summarize_uniform_baseline(ds_steps: list[dict]) -> dict:
    rows = []
    for st in ds_steps:
        rhos = [float(c["robustness"]) for c in st["valid_cands"]]
        u = uniform_step_expectations(rhos)
        rows.append(
            dict(
                step_id=st["step_id"],
                spec=st["spec"],
                seed=int(st["seed"]),
                parent_rho=float(st["parent_rho"]),
                top1_true_rank=u["expected_rank"],
                top1_is_true_best=u["expected_top1_hit"],
                top3_has_true_best=u["expected_top3_hit"],
                regret=u["expected_regret"],
                uniform_expected_rank=u["expected_rank"],
            )
        )
    res = summarize_router(rows, "U (exact uniform)", check_pass=False)
    # Exact median of uniform on 16 = 8.5 (note step-wise expected ranks are mostly 8.5)
    return res
