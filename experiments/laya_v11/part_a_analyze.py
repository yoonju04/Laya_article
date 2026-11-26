"""Analyze Part A rankings against v9 OR-BEST logged robustness values and emit pre-committed verdict."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
from scipy.stats import binomtest


def avg_ranks_asc(values: list[float]) -> list[float]:
    n = len(values)
    order = sorted(range(n), key=lambda i: values[i])
    ranks = [0.0] * n
    k = 0
    while k < n:
        end = k + 1
        while end < n and values[order[end]] == values[order[k]]:
            end += 1
        avg_r = 0.5 * ((k + 1) + end)
        for p in range(k, end):
            ranks[order[p]] = avg_r
        k = end
    return ranks


def load_v9_rhos(v9_glob: str = "results/laya_v9/lane*/*.oracle.jsonl") -> dict[str, dict]:
    out = {}
    for ofile in sorted(glob.glob(v9_glob)):
        op = Path(ofile)
        spec = "AT6b" if "AT6b_" in op.name else "AT6c"
        seed = int(op.stem.split("_s")[1].split(".")[0])
        for line in op.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            sid = f"{spec}_s{seed}_e{int(row['eval_idx'])}"
            valid_rhos = {int(c["cand"]): float(c["robustness"]) for c in row["candidates"] if c["status"] == "valid"}
            out[sid] = dict(valid_rhos=valid_rhos, chosen_cand=int(row["chosen_cand"]), parent_rho=float(row["parent_rho"]))
    return out


def summarize_subset(rows: list[dict], label: str) -> dict:
    n = len(rows)
    ranks = [r["top1_true_rank"] for r in rows]
    e_unifs = [r["uniform_expected_rank"] for r in rows]
    mean_rk = float(np.mean(ranks))
    mean_unif = float(np.mean(e_unifs))
    lt_unif = sum(1 for r, u in zip(ranks, e_unifs) if r < u)
    gt_unif = sum(1 for r, u in zip(ranks, e_unifs) if r > u)
    eq_unif = n - lt_unif - gt_unif
    n_non_tied = lt_unif + gt_unif
    p_sign = float(binomtest(lt_unif, n_non_tied, 0.5).pvalue) if n_non_tied > 0 else 1.0

    # Also test specifically against 8.5 on full-16 steps or all steps
    lt_85 = sum(1 for r in ranks if r < 8.5)
    gt_85 = sum(1 for r in ranks if r > 8.5)
    p_sign_85 = float(binomtest(lt_85, lt_85 + gt_85, 0.5).pvalue) if (lt_85 + gt_85) > 0 else 1.0

    top1_best = sum(1 for r in rows if r["top1_is_true_best"])
    top3_best = sum(1 for r in rows if r["top3_has_true_best"])
    return dict(
        label=label,
        n_steps=n,
        mean_top1_true_rank=round(mean_rk, 4),
        median_top1_true_rank=round(float(np.median(ranks)), 4),
        uniform_expected_rank_mean=round(mean_unif, 4),
        sign_test_vs_step_unif=dict(lt=lt_unif, gt=gt_unif, eq=eq_unif, p_two_sided=round(p_sign, 6)),
        sign_test_vs_8_5=dict(lt=lt_85, gt=gt_85, p_two_sided=round(p_sign_85, 6)),
        top1_true_best_hits=top1_best,
        top1_true_best_rate=round(top1_best / n, 4),
        top3_true_best_hits=top3_best,
        top3_true_best_rate=round(top3_best / n, 4),
        mean_top1_rho_diff_from_parent=round(float(np.mean([r["top1_rho"] - r["parent_rho"] for r in rows])), 4),
    )


def analyze(scores_path: str | Path, out_path: str | Path) -> dict:
    sc = json.loads(Path(scores_path).read_text(encoding="utf-8"))
    v9_map = load_v9_rhos()

    per_step = []
    for st in sc["steps"]:
        sid = st["step_id"]
        v9 = v9_map[sid]
        cand_ids = st["cand_ids"]
        rhos = [v9["valid_rhos"][cid] for cid in cand_ids]
        true_rks = avg_ranks_asc(rhos)
        rk_by_cid = {cid: rk for cid, rk in zip(cand_ids, true_rks)}
        min_rho = min(rhos)
        best_cids = {cid for cid, r in zip(cand_ids, rhos) if r == min_rho}

        top1_cid = st["top1_cand_id"]
        top3_cids = set(st["top3_cand_ids"])
        per_step.append(
            dict(
                step_id=sid,
                spec=st["spec"],
                seed=st["seed"],
                eval_idx=st["eval_idx"],
                n_valid=st["n_valid"],
                uniform_expected_rank=(st["n_valid"] + 1) / 2.0,
                parent_rho=v9["parent_rho"],
                top1_cand_id=top1_cid,
                top1_rho=v9["valid_rhos"][top1_cid],
                top1_true_rank=rk_by_cid[top1_cid],
                top1_is_true_best=top1_cid in best_cids,
                top3_has_true_best=bool(top3_cids & best_cids),
                min_rho=min_rho,
            )
        )

    pooled_all = summarize_subset(per_step, "pooled_all_299")
    pooled_16 = summarize_subset([r for r in per_step if r["n_valid"] == 16], "pooled_full16_only")
    by_spec = {
        s: summarize_subset([r for r in per_step if r["spec"] == s], f"{s}_all")
        for s in ("AT6b", "AT6c")
    }
    by_spec_16 = {
        s: summarize_subset([r for r in per_step if r["spec"] == s and r["n_valid"] == 16], f"{s}_full16")
        for s in ("AT6b", "AT6c")
    }

    # Pre-committed verdict rule:
    # pooled mean true rank <= 6.5 AND sign test p < 0.05 (favoring Laya < uniform)
    useful = (
        pooled_all["mean_top1_true_rank"] <= 6.5
        and pooled_all["sign_test_vs_step_unif"]["p_two_sided"] < 0.05
        and pooled_all["sign_test_vs_step_unif"]["lt"] > pooled_all["sign_test_vs_step_unif"]["gt"]
    )
    verdict = "JOINT edit routing useful" if useful else "JOINT edit routing not useful"

    summary = dict(
        protocol="laya_v11_part_a",
        tokenization_verified=sc["tokenization_verified"],
        elapsed_s=sc["elapsed_s"],
        verdict=verdict,
        verdict_rule="pooled mean top1 true rank <= 6.5 AND two-sided sign test p < 0.05 (Laya < uniform)",
        pooled_all=pooled_all,
        pooled_full16=pooled_16,
        by_spec=by_spec,
        by_spec_full16=by_spec_16,
        per_step=per_step,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    import sys

    res = analyze(sys.argv[1], sys.argv[2])
    print("VERDICT:", res["verdict"])
    print("POOLED ALL:", json.dumps(res["pooled_all"], indent=2))
    print("POOLED 16 :", json.dumps(res["pooled_full16"], indent=2))
    print("BY SPEC   :", json.dumps(res["by_spec"], indent=2))
