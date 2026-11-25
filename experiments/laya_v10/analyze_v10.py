"""Analyze v10 pre-MATLAB Laya rankings against PC MATLAB simulation outcomes."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from experiments.laya_v10.prompts import ALL_VIEWS, VIEWS_MULTI, tie_keys


def uniform_exact_stats(rhos: list[float | None], violations: list[bool]) -> dict:
    """Exact closed-form expectations for uniform random order without replacement (N=16)."""
    n = len(rhos)
    assert n == 16
    valid_rhos = [r for r in rhos if r is not None]
    m = sum(1 for v in violations if v)
    mean_rho = float(sum(valid_rhos) / len(valid_rhos)) if valid_rhos else None
    exp_true_rank = (n + 1) / 2.0  # 8.5

    def p_first_at(t: int) -> float:
        if m == 0 or t < 1 or t > n - m + 1:
            return 0.0
        return math.comb(n - t, m - 1) / math.comb(n, m)

    budgets = {}
    for k in (1, 3, 5):
        if m == 0:
            hit_prob = 0.0
            exp_sims = float(k)
            cond_idx = None
        else:
            hit_prob = sum(p_first_at(t) for t in range(1, k + 1))
            exp_sims = sum(t * p_first_at(t) for t in range(1, k + 1)) + k * (1.0 - hit_prob)
            cond_idx = (
                sum(t * p_first_at(t) for t in range(1, k + 1)) / hit_prob
                if hit_prob > 0
                else None
            )
        budgets[f"top{k}"] = dict(
            hit_prob=round(hit_prob, 6),
            expected_sims_spent=round(exp_sims, 6),
            cond_expected_ce_index=round(cond_idx, 6) if cond_idx is not None else None,
        )
    exp_idx_all = (n + 1) / (m + 1) if m > 0 else None
    return dict(
        m_ce=m,
        expected_rank1_rho=mean_rho,
        expected_rank1_true_rank=exp_true_rank,
        first_try_hit_prob=m / n,
        expected_ce_index_all=round(exp_idx_all, 6) if exp_idx_all is not None else None,
        budgets=budgets,
    )


def true_ranks_by_rho(rhos: list[float | None]) -> list[float]:
    """1-based average ranks by lowest rho (1 = best / lowest rho). Invalid runs sort last."""
    n = len(rhos)
    vals = [r if r is not None else float("inf") for r in rhos]
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    k = 0
    while k < n:
        end = k + 1
        while end < n and vals[order[end]] == vals[order[k]]:
            end += 1
        avg_r = 0.5 * ((k + 1) + end)
        for p in range(k, end):
            ranks[order[p]] = avg_r
        k = end
    return ranks


def evaluate_order(
    order: list[int],
    rhos: list[float | None],
    violations: list[bool],
    true_ranks: list[float],
) -> dict:
    top1 = order[0]
    ce_positions = [pos + 1 for pos, idx in enumerate(order) if violations[idx]]
    first_ce_all = ce_positions[0] if ce_positions else None
    budgets = {}
    for k in (1, 3, 5):
        sub = order[:k]
        hits = [pos + 1 for pos, idx in enumerate(sub) if violations[idx]]
        found = len(hits) > 0
        first_idx = hits[0] if found else None
        sims_spent = first_idx if found else k
        budgets[f"top{k}"] = dict(
            found=found,
            first_ce_index=first_idx,
            sims_spent=sims_spent,
        )
    return dict(
        top1_idx=top1,
        rank1_rho=rhos[top1],
        rank1_true_rank=true_ranks[top1],
        first_try_ce=bool(violations[top1]),
        first_ce_index_all=first_ce_all,
        budgets=budgets,
    )


def analyze(
    menus_path: str | Path,
    rankings_path: str | Path,
    matlab_path: str | Path,
    out_path: str | Path,
) -> dict:
    menus_data = json.loads(Path(menus_path).read_text(encoding="utf-8"))
    rank_data = json.loads(Path(rankings_path).read_text(encoding="utf-8"))
    mat_data = json.loads(Path(matlab_path).read_text(encoding="utf-8"))

    rank_by_id = {m["menu_id"]: m for m in rank_data["menus"]}
    mat_by_id = {m["menu_id"]: m for m in mat_data["menus"]}

    per_menu = []
    for menu in menus_data["menus"]:
        mid = menu["menu_id"]
        spec = menu["spec"]
        rk = rank_by_id[mid]
        mt = mat_by_id[mid]

        rhos = [c["robustness"] for c in mt["candidates"]]
        violations = [bool(c["violation"]) for c in mt["candidates"]]
        valid_mask = [c["status"] == "valid" for c in mt["candidates"]]
        tr_ranks = true_ranks_by_rho(rhos)

        valid_pairs = [(i, rhos[i]) for i in range(16) if valid_mask[i]]
        min_rho = min(r for _, r in valid_pairs)
        otk = tie_keys(spec, mid, "ORACLE")
        oracle_idx = min((i for i, _r in valid_pairs), key=lambda i: (rhos[i], otk[i]))

        n_ce = sum(1 for v in violations if v)
        ce_indices = [i for i in range(16) if violations[i]]

        unif = uniform_exact_stats(rhos, violations)
        joint_eval = evaluate_order(rk["laya_joint"]["order"], rhos, violations, tr_ranks)
        multi_eval = evaluate_order(rk["laya_multi"]["order"], rhos, violations, tr_ranks)
        view_evals = {
            v: evaluate_order(rk["views"][v]["order"], rhos, violations, tr_ranks)
            for v in ALL_VIEWS
        }

        oracle_eval = dict(
            oracle_idx=oracle_idx,
            oracle_cid=menu["candidates"][oracle_idx]["cid"],
            rank1_rho=rhos[oracle_idx],
            rank1_true_rank=tr_ranks[oracle_idx],
            first_try_ce=bool(violations[oracle_idx]),
            real_cost_sims=16,
            would_have_been_1sim_ce=bool(violations[oracle_idx]),
        )

        # Rank shifts: positive = moved earlier (smaller rank number) in MULTI vs JOINT
        j_ord_ranks = rk["laya_joint"]["ordinal_ranks"]
        m_ord_ranks = rk["laya_multi"]["ordinal_ranks"]

        lowest_rho_rank_joint = j_ord_ranks[oracle_idx]
        lowest_rho_rank_multi = m_ord_ranks[oracle_idx]
        lowest_rho_shift = lowest_rho_rank_joint - lowest_rho_rank_multi

        if n_ce > 0:
            earliest_ce_joint = joint_eval["first_ce_index_all"]
            earliest_ce_multi = multi_eval["first_ce_index_all"]
            earliest_ce_shift = earliest_ce_joint - earliest_ce_multi
            mean_ce_shift = float(
                np.mean([j_ord_ranks[i] - m_ord_ranks[i] for i in ce_indices])
            )
        else:
            earliest_ce_joint = None
            earliest_ce_multi = None
            earliest_ce_shift = None
            mean_ce_shift = None

        # View agreement & rank correlations
        v_orders = {v: rk["views"][v]["ordinal_ranks"] for v in ALL_VIEWS}
        v_orders["multi"] = rk["laya_multi"]["ordinal_ranks"]
        pair_corrs = {}
        keys = list(ALL_VIEWS) + ["multi"]
        for a_i in range(len(keys)):
            for b_i in range(a_i + 1, len(keys)):
                ka, kb = keys[a_i], keys[b_i]
                rho_s = float(spearmanr(v_orders[ka], v_orders[kb]).statistic)
                pair_corrs[f"{ka}__vs__{kb}"] = round(rho_s, 4)

        per_menu.append(
            dict(
                menu_id=mid,
                spec=spec,
                dev_spec=True,
                seed=menu["seed"],
                menu_quality=dict(
                    n_valid=sum(valid_mask),
                    has_ce=n_ce > 0,
                    n_ce=n_ce,
                    min_rho=min_rho,
                    mean_rho=unif["expected_rank1_rho"],
                    max_rho=max(r for _, r in valid_pairs),
                ),
                uniform=unif,
                laya_joint=joint_eval,
                laya_multi=multi_eval,
                oracle_start=oracle_eval,
                views=view_evals,
                parallel_contribution=dict(
                    has_ce=n_ce > 0,
                    lowest_rho_rank_joint=lowest_rho_rank_joint,
                    lowest_rho_rank_multi=lowest_rho_rank_multi,
                    lowest_rho_rank_shift=lowest_rho_shift,
                    earliest_ce_rank_joint=earliest_ce_joint,
                    earliest_ce_rank_multi=earliest_ce_multi,
                    earliest_ce_rank_shift=earliest_ce_shift,
                    mean_ce_rank_shift=round(mean_ce_shift, 4) if mean_ce_shift is not None else None,
                ),
                view_agreement=dict(
                    top1_cids={v: menu["candidates"][rk["view_top1"][v]]["cid"] for v in ALL_VIEWS},
                    multi_top1_cid=menu["candidates"][rk["laya_multi"]["top1"]]["cid"],
                    distinct_multi_top1=rk["distinct_multi_top1"],
                    multi_equals_joint_top1=bool(rk["laya_multi"]["top1"] == rk["laya_joint"]["top1"]),
                    spearman_corrs=pair_corrs,
                ),
                paired_comparison=dict(
                    multi_vs_joint_rho_diff=round(multi_eval["rank1_rho"] - joint_eval["rank1_rho"], 6),
                    multi_vs_joint_true_rank_diff=round(
                        multi_eval["rank1_true_rank"] - joint_eval["rank1_true_rank"], 4
                    ),
                    joint_vs_unif_rho_diff=round(joint_eval["rank1_rho"] - unif["expected_rank1_rho"], 6),
                    multi_vs_unif_rho_diff=round(multi_eval["rank1_rho"] - unif["expected_rank1_rho"], 6),
                ),
            )
        )

    def summarize_subset(rows: list[dict]) -> dict:
        n_m = len(rows)
        ce_rows = [r for r in rows if r["menu_quality"]["has_ce"]]

        def agg_method(key: str) -> dict:
            return dict(
                mean_rank1_rho=round(float(np.mean([r[key]["rank1_rho"] for r in rows])), 4),
                mean_rank1_true_rank=round(float(np.mean([r[key]["rank1_true_rank"] for r in rows])), 3),
                first_try_ce_count=sum(1 for r in rows if r[key]["first_try_ce"]),
                top1_ce_count=sum(1 for r in rows if r[key]["budgets"]["top1"]["found"]),
                top3_ce_count=sum(1 for r in rows if r[key]["budgets"]["top3"]["found"]),
                top5_ce_count=sum(1 for r in rows if r[key]["budgets"]["top5"]["found"]),
                mean_sims_top3=round(float(np.mean([r[key]["budgets"]["top3"]["sims_spent"] for r in rows])), 3),
                mean_sims_top5=round(float(np.mean([r[key]["budgets"]["top5"]["sims_spent"] for r in rows])), 3),
                mean_earliest_ce_all=(
                    round(float(np.mean([r[key]["first_ce_index_all"] for r in ce_rows])), 3)
                    if ce_rows
                    else None
                ),
            )

        unif_sum = dict(
            mean_rank1_rho=round(float(np.mean([r["uniform"]["expected_rank1_rho"] for r in rows])), 4),
            mean_rank1_true_rank=8.5,
            expected_top1_ce_sum=round(float(sum(r["uniform"]["budgets"]["top1"]["hit_prob"] for r in rows)), 4),
            expected_top3_ce_sum=round(float(sum(r["uniform"]["budgets"]["top3"]["hit_prob"] for r in rows)), 4),
            expected_top5_ce_sum=round(float(sum(r["uniform"]["budgets"]["top5"]["hit_prob"] for r in rows)), 4),
            mean_expected_sims_top3=round(
                float(np.mean([r["uniform"]["budgets"]["top3"]["expected_sims_spent"] for r in rows])), 3
            ),
            mean_expected_sims_top5=round(
                float(np.mean([r["uniform"]["budgets"]["top5"]["expected_sims_spent"] for r in rows])), 3
            ),
            mean_expected_ce_index_all=(
                round(float(np.mean([r["uniform"]["expected_ce_index_all"] for r in ce_rows])), 3)
                if ce_rows
                else None
            ),
        )
        oracle_sum = dict(
            mean_rank1_rho=round(float(np.mean([r["oracle_start"]["rank1_rho"] for r in rows])), 4),
            mean_rank1_true_rank=round(float(np.mean([r["oracle_start"]["rank1_true_rank"] for r in rows])), 3),
            menus_with_ce=len(ce_rows),
            real_total_sims=16 * n_m,
            would_have_been_1sim_ce=len(ce_rows),
        )

        # Paired wins
        def wlt(diffs):
            wins = sum(1 for d in diffs if d < -1e-12)
            losses = sum(1 for d in diffs if d > 1e-12)
            ties = len(diffs) - wins - losses
            return dict(wins=wins, losses=losses, ties=ties)

        return dict(
            n_menus=n_m,
            menus_with_ce=len(ce_rows),
            total_ce_in_menus=sum(r["menu_quality"]["n_ce"] for r in rows),
            mean_min_rho=round(float(np.mean([r["menu_quality"]["min_rho"] for r in rows])), 4),
            uniform=unif_sum,
            laya_joint=agg_method("laya_joint"),
            laya_multi=agg_method("laya_multi"),
            oracle_start=oracle_sum,
            paired=dict(
                multi_vs_joint_rho=wlt([r["paired_comparison"]["multi_vs_joint_rho_diff"] for r in rows]),
                multi_vs_joint_true_rank=wlt([r["paired_comparison"]["multi_vs_joint_true_rank_diff"] for r in rows]),
                joint_vs_unif_rho=wlt([r["paired_comparison"]["joint_vs_unif_rho_diff"] for r in rows]),
                multi_vs_unif_rho=wlt([r["paired_comparison"]["multi_vs_unif_rho_diff"] for r in rows]),
                mean_lowest_rho_rank_shift=round(
                    float(np.mean([r["parallel_contribution"]["lowest_rho_rank_shift"] for r in rows])), 3
                ),
                mean_earliest_ce_rank_shift=(
                    round(
                        float(np.mean([r["parallel_contribution"]["earliest_ce_rank_shift"] for r in ce_rows])), 3
                    )
                    if ce_rows
                    else None
                ),
            ),
            view_agreement=dict(
                mean_distinct_multi_top1=round(
                    float(np.mean([r["view_agreement"]["distinct_multi_top1"] for r in rows])), 3
                ),
                all_3_same_top1_count=sum(
                    1 for r in rows if r["view_agreement"]["distinct_multi_top1"] == 1
                ),
                all_3_distinct_top1_count=sum(
                    1 for r in rows if r["view_agreement"]["distinct_multi_top1"] == 3
                ),
                multi_equals_joint_top1_count=sum(
                    1 for r in rows if r["view_agreement"]["multi_equals_joint_top1"]
                ),
            ),
        )

    summary = dict(
        protocol="laya_v10",
        tokenization_verified=rank_data["tokenization_verified"],
        matlab_execution=dict(
            total_menu_slots=mat_data["total_menu_slots"],
            unique_matlab_sims=mat_data["unique_matlab_sims"],
            reused_trace_hits=mat_data["reused_trace_hits"],
            total_sim_s=mat_data["total_sim_s"],
            wall_s=mat_data["wall_s"],
        ),
        overall=summarize_subset(per_menu),
        by_spec={
            spec: summarize_subset([r for r in per_menu if r["spec"] == spec])
            for spec in menus_data["dev_specs"]
        },
        per_menu=per_menu,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    import sys

    analyze(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
