"""Analyze Laya v12 results (Arm A reused from v5 + Arms B, C, D from results/laya_v12)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median

import numpy as np
from scipy.stats import binomtest

from experiments.laya_v12.prep_v12 import verify_arm_a_logs

SPECS = ("AT6b", "AT6c")
ARMS = ("A", "B", "C", "D")


def holm_adjust(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * float(pvals[idx]))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return adj


def paired_sign_test(x: list[int], y: list[int]) -> dict:
    """Compare x (treatment) vs y (baseline) on censored@101 TTFF: faster means x < y."""
    assert len(x) == len(y)
    faster = sum(1 for a, b in zip(x, y) if a < b)
    slower = sum(1 for a, b in zip(x, y) if a > b)
    ties = sum(1 for a, b in zip(x, y) if a == b)
    n_eff = faster + slower
    p_raw = float(binomtest(faster, n_eff, 0.5, alternative="two-sided").pvalue) if n_eff > 0 else 1.0
    return dict(
        n_pairs=len(x),
        faster=faster,
        slower=slower,
        ties=ties,
        n_eff=n_eff,
        p_raw=p_raw,
    )


def summarize_arm_rows(rows: list[dict]) -> dict:
    def _stats(sub: list[dict]) -> dict:
        n = len(sub)
        vals = [int(r["ttff_censored101"]) for r in sub]
        succ = [int(r["ttff"]) for r in sub if r["outcome"] == "falsified"]
        return dict(
            n=n,
            n_falsified=len(succ),
            mean_censored101=round(float(np.mean(vals)), 2) if vals else None,
            median_censored101=round(float(median(vals)), 2) if vals else None,
            mean_success_only=round(float(np.mean(succ)), 2) if succ else None,
            median_success_only=round(float(median(succ)), 2) if succ else None,
            ttffs_censored101=vals,
        )

    out = {"pooled": _stats(rows)}
    for sp in SPECS:
        out[sp] = _stats([r for r in rows if r["property"] == sp])
    return out


def load_arm_a_with_evals(v5_dir: Path) -> tuple[list[dict], dict[tuple[str, int], list[dict]]]:
    rows = verify_arm_a_logs(v5_dir)
    evals: dict[tuple[str, int], list[dict]] = {}
    for r in rows:
        sp, sd = r["property"], int(r["seed"])
        lines = [json.loads(l) for l in Path(r["source_log"]).read_text(encoding="utf-8").splitlines() if l.strip()]
        evals[(sp, sd)] = lines
        r["ce_round"] = lines[-1]["round"] if r["outcome"] == "falsified" else None
        r["ce_source"] = (lines[-1].get("cand_source") or lines[-1].get("selected_by")) if r["outcome"] == "falsified" else None
        r["acq_s"] = round(sum(float(x.get("acq_s") or 0.0) for x in lines if x.get("acq_s") is not None), 3)
        r["sim_s"] = round(sum(float(x.get("sim_s") or 0.0) for x in lines), 2)
    return rows, evals


def load_bcd_with_evals(v12_dir: Path) -> tuple[list[dict], dict[tuple[str, str, int], list[dict]]]:
    rows: list[dict] = []
    evals: dict[tuple[str, str, int], list[dict]] = {}
    for sp in SPECS:
        for arm in ("B", "C", "D"):
            for seed in range(1, 11):
                stem = f"{sp}_{arm}_s{seed}"
                matches = list(v12_dir.rglob(f"{stem}.jsonl"))
                if not matches:
                    raise FileNotFoundError(f"Missing v12 log for {stem} under {v12_dir}")
                p = matches[0]
                lines = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
                evals[(arm, sp, seed)] = lines
                fals = bool(lines[-1]["violation"])
                # Also look for matching summary in campaigns.jsonl in same dir
                camp_p = p.parent / "campaigns.jsonl"
                camp_row = None
                if camp_p.exists():
                    for cl in camp_p.read_text(encoding="utf-8").splitlines():
                        if not cl.strip():
                            continue
                        co = json.loads(cl)
                        if co["property"] == sp and co["arm"] == arm and int(co["seed"]) == seed:
                            camp_row = co
                if camp_row is not None:
                    camp_row["source_log"] = str(p)
                    rows.append(camp_row)
                else:
                    rows.append(
                        dict(
                            property=sp,
                            arm=arm,
                            seed=seed,
                            outcome="falsified" if fals else "budget",
                            ttff=len(lines) if fals else None,
                            ttff_censored101=len(lines) if fals else 101,
                            attempted=len(lines),
                            start_falsified=bool(fals and len(lines) <= 3),
                            ce_round=lines[-1]["round"] if fals else None,
                            ce_source=(lines[-1].get("cand_source") or lines[-1].get("selected_by")) if fals else None,
                            new_matlab_sims=sum(
                                1 for r in lines if not r.get("duplicate") and not str(r.get("cand_source", "")).endswith("_start")
                            ),
                            sim_s=round(
                                sum(float(r.get("sim_s") or 0.0) for r in lines if not str(r.get("cand_source", "")).endswith("_start")),
                                2,
                            ),
                            acq_s=round(sum(float(r.get("acq_s") or 0.0) for r in lines if r.get("acq_s") is not None), 3),
                            wall_s=round(float(lines[-1].get("t_wall") or 0.0), 2),
                            engine_start_s=0.0,
                            source_log=str(p),
                        )
                    )
    return rows, evals


def compute_start_rank_diagnostics(
    menus_path: Path,
    pre_joint_path: Path,
    pre_rand3_path: Path,
    v10_res_path: Path,
    m610_res_path: Path,
) -> dict:
    menus = json.loads(menus_path.read_text(encoding="utf-8"))
    pre_j = {m["menu_id"]: m for m in json.loads(pre_joint_path.read_text(encoding="utf-8"))["menus"]}
    pre_r = {m["menu_id"]: m for m in json.loads(pre_rand3_path.read_text(encoding="utf-8"))["menus"]}
    res_by_id = {}
    for p in (v10_res_path, m610_res_path):
        for m in json.loads(p.read_text(encoding="utf-8"))["menus"]:
            res_by_id[m["menu_id"]] = {c["cid"]: c for c in m["candidates"]}

    out = {}
    for name, sel_map, key_name in [("JOINT-3 (B,D)", pre_j, "joint_top3_idx"), ("RAND-3 (C)", pre_r, "rand3_idx")]:
        all_ranks = []
        best_of_3_ranks = []
        top1_hits = 0
        top3_hits = 0
        start_fals = 0
        per_menu = {}
        for m in menus["menus"]:
            mid = m["menu_id"]
            r_map = res_by_id[mid]
            # True rank 1..16 (1 = smallest robustness)
            ordered = sorted(m["candidates"], key=lambda c: float(r_map[c["cid"]]["robustness"]))
            rank_by_idx = {c["idx"]: rk + 1 for rk, c in enumerate(ordered)}
            chosen = [int(x) for x in sel_map[mid][key_name]]
            ranks = [rank_by_idx[idx] for idx in chosen]
            rhos = [float(r_map[m["candidates"][idx]["cid"]]["robustness"]) for idx in chosen]
            all_ranks.extend(ranks)
            best_of_3_ranks.append(min(ranks))
            if 1 in ranks:
                top1_hits += 1
            if min(ranks) <= 3:
                top3_hits += 1
            if any(r < 0.0 for r in rhos):
                start_fals += 1
            per_menu[mid] = dict(chosen_idx=chosen, true_ranks=ranks, rhos=rhos, best_rank=min(ranks))
        out[name] = dict(
            n_menus=len(menus["menus"]),
            mean_pick_rank=round(float(np.mean(all_ranks)), 2),
            median_pick_rank=round(float(median(all_ranks)), 2),
            mean_best_of_3_rank=round(float(np.mean(best_of_3_ranks)), 2),
            median_best_of_3_rank=round(float(median(best_of_3_ranks)), 2),
            top1_in_3_count=top1_hits,
            top3_in_3_count=top3_hits,
            start_falsified_count=start_fals,
            per_menu=per_menu,
        )
    return out


def analyze(
    v5_dir: Path,
    v12_dir: Path,
    v11_summary_path: Path,
    menus_path: Path,
    pre_joint_path: Path,
    pre_rand3_path: Path,
    v10_res_path: Path,
    m610_res_path: Path,
) -> dict:
    a_rows, a_evals = load_arm_a_with_evals(v5_dir)
    bcd_rows, bcd_evals = load_bcd_with_evals(v12_dir)

    by_arm: dict[str, list[dict]] = {"A": a_rows, "B": [], "C": [], "D": []}
    for r in bcd_rows:
        by_arm[r["arm"]].append(r)

    # Sort deterministically by (AT6b/AT6c, seed 1..10)
    def sort_key(r):
        return (SPECS.index(r["property"]), int(r["seed"]))

    for arm in ARMS:
        by_arm[arm] = sorted(by_arm[arm], key=sort_key)

    arm_summaries = {arm: summarize_arm_rows(by_arm[arm]) for arm in ARMS}

    # Primary comparisons + Holm correction
    vec = {arm: [int(r["ttff_censored101"]) for r in by_arm[arm]] for arm in ARMS}
    fr = {arm: arm_summaries[arm]["pooled"]["n_falsified"] for arm in ARMS}

    p1 = paired_sign_test(vec["B"], vec["A"])
    p2 = paired_sign_test(vec["B"], vec["C"])
    p3 = paired_sign_test(vec["D"], vec["B"])
    raw_ps = [p1["p_raw"], p2["p_raw"], p3["p_raw"]]
    holm_ps = holm_adjust(raw_ps)
    p1["p_holm"], p2["p_holm"], p3["p_holm"] = holm_ps

    p1["name"] = "Primary 1: B vs A (Laya start + GP vs Sobol-12 + GP)"
    p1["fr_left"], p1["fr_right"] = fr["B"], fr["A"]
    p1["verdict"] = (
        "Laya 시작 + GP가 기존 GP보다 빠름"
        if (p1["faster"] > p1["slower"] and p1["p_holm"] < 0.05 and fr["B"] >= fr["A"])
        else "Laya 시작 + GP 우위 미확인 (기각 실패)"
    )

    p2["name"] = "Primary 2: B vs C (JOINT-3 + GP vs RAND-3 + GP)"
    p2["fr_left"], p2["fr_right"] = fr["B"], fr["C"]
    p2["verdict"] = (
        "효과가 Laya 선택 덕"
        if (p2["faster"] > p2["slower"] and p2["p_holm"] < 0.05)
        else "메뉴 효과와 구분 불가"
    )

    p3["name"] = "Primary 3: D vs B (Edit menu in GP pool vs base GP pool)"
    p3["fr_left"], p3["fr_right"] = fr["D"], fr["B"]
    p3["verdict"] = (
        "편집 메뉴를 GP에 주면 더 빨라짐"
        if (p3["faster"] > p3["slower"] and p3["p_holm"] < 0.05)
        else "편집 메뉴 추가 효과 미확인 (기각 실패)"
    )

    # Reference-only v11 Part C
    v11_c = json.loads(v11_summary_path.read_text(encoding="utf-8"))
    v11_vecs = {}
    for name in ("JOINT-3", "SOBOL-12"):
        sub = sorted(
            v11_c["arms"][name]["per_seed"],
            key=lambda r: (SPECS.index(r["property"]), int(r["seed"])),
        )
        v11_vecs[name] = [int(r["ttff_censored101"]) for r in sub]

    exploratory = {
        "D_vs_A": paired_sign_test(vec["D"], vec["A"]),
        "D_vs_C": paired_sign_test(vec["D"], vec["C"]),
        "C_vs_A": paired_sign_test(vec["C"], vec["A"]),
        "B_vs_v11_JOINT3": paired_sign_test(vec["B"], v11_vecs["JOINT-3"]),
        "D_vs_v11_JOINT3": paired_sign_test(vec["D"], v11_vecs["JOINT-3"]),
        "B_vs_v11_SOBOL12": paired_sign_test(vec["B"], v11_vecs["SOBOL-12"]),
        "D_vs_v11_SOBOL12": paired_sign_test(vec["D"], v11_vecs["SOBOL-12"]),
    }

    # Diagnostics: GP candidate source shares (round >= 1), CE round & CE source
    gp_sources: dict[str, dict] = {}
    ce_rounds: dict[str, dict] = {}
    ce_sources: dict[str, dict] = {}
    for arm in ARMS:
        src_cnt: dict[str, int] = {}
        ce_r: dict[str, int] = {}
        ce_s: dict[str, int] = {}
        for sp in SPECS:
            for sd in range(1, 11):
                lines = a_evals[(sp, sd)] if arm == "A" else bcd_evals[(arm, sp, sd)]
                for row in lines:
                    if int(row.get("round", 0)) >= 1:
                        cs = str(row.get("cand_source"))
                        src_cnt[cs] = src_cnt.get(cs, 0) + 1
                if lines[-1]["violation"]:
                    rr = str(lines[-1]["round"])
                    ss = str((lines[-1].get("cand_source") or lines[-1].get("selected_by")))
                    ce_r[rr] = ce_r.get(rr, 0) + 1
                    ce_s[ss] = ce_s.get(ss, 0) + 1
        tot_gp = sum(src_cnt.values())
        gp_sources[arm] = {
            "total_gp_evals": tot_gp,
            "counts": src_cnt,
            "pct": {k: round(100.0 * v / tot_gp, 1) if tot_gp else 0.0 for k, v in src_cnt.items()},
        }
        ce_rounds[arm] = ce_r
        ce_sources[arm] = ce_s

    start_ranks = compute_start_rank_diagnostics(
        menus_path, pre_joint_path, pre_rand3_path, v10_res_path, m610_res_path
    )

    # Costs
    costs = {}
    for arm in ("B", "C", "D"):
        rs = by_arm[arm]
        costs[arm] = dict(
            new_matlab_sims=sum(int(r["new_matlab_sims"]) for r in rs),
            sim_s=round(sum(float(r["sim_s"]) for r in rs), 2),
            acq_s=round(sum(float(r["acq_s"]) for r in rs), 2),
            wall_s=round(sum(float(r["wall_s"]) for r in rs), 2),
            engine_start_s=round(sum(float(r.get("engine_start_s") or 0.0) for r in rs), 2),
        )
    costs["total_new"] = dict(
        new_matlab_sims=sum(costs[a]["new_matlab_sims"] for a in ("B", "C", "D")),
        sim_s=round(sum(costs[a]["sim_s"] for a in ("B", "C", "D")), 2),
        acq_s=round(sum(costs[a]["acq_s"] for a in ("B", "C", "D")), 2),
        wall_s=round(sum(costs[a]["wall_s"] for a in ("B", "C", "D")), 2),
        engine_start_s=round(sum(costs[a]["engine_start_s"] for a in ("B", "C", "D")), 2),
        laya_new_s=0.0,
        laya_reused_s=73.3,
    )

    # Paired per-campaign table
    paired_table = []
    for sp in SPECS:
        for sd in range(1, 11):
            row = {"property": sp, "seed": sd}
            for arm in ARMS:
                match = [r for r in by_arm[arm] if r["property"] == sp and int(r["seed"]) == sd][0]
                row[arm] = int(match["ttff_censored101"])
                row[f"{arm}_ce_source"] = match.get("ce_source")
                row[f"{arm}_ce_round"] = match.get("ce_round")
            paired_table.append(row)

    return dict(
        arm_summaries=arm_summaries,
        primary_comparisons=[p1, p2, p3],
        exploratory_comparisons=exploratory,
        diagnostics=dict(
            start_ranks=start_ranks,
            gp_candidate_sources=gp_sources,
            ce_rounds=ce_rounds,
            ce_sources=ce_sources,
        ),
        reference_only=dict(
            v11_part_c={k: v["pooled"] for k, v in v11_c["arms"].items() if k in ("JOINT-3", "SOBOL-12")},
            v11_part_b_oracle=dict(falsified="20/20", median=3.0, mean=7.9),
            v2_llm_falsifier_median=dict(AT6b=4.0, AT6c=5.0),
        ),
        costs=costs,
        paired_table=paired_table,
    )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v5-dir", default="results/laya_v5/arch_ab/main")
    ap.add_argument("--v12-dir", default="results/laya_v12")
    ap.add_argument("--v11-summary", default="results/laya_v11/part_c_summary.json")
    ap.add_argument("--menus", default="results/laya_v11/menus_m1_m10.json")
    ap.add_argument("--pre-joint", default="results/laya_v11/part_c_pre_matlab.json")
    ap.add_argument("--pre-rand3", default="results/laya_v12/rand3_pre.json")
    ap.add_argument("--v10-res", default="results/laya_v10/matlab_results.json")
    ap.add_argument("--m610-res", default="results/laya_v11/m6_m10_matlab_results.json")
    ap.add_argument("--out", default="results/laya_v12/v12_summary.json")
    a = ap.parse_args(argv)

    res = analyze(
        Path(a.v5_dir),
        Path(a.v12_dir),
        Path(a.v11_summary),
        Path(a.menus),
        Path(a.pre_joint),
        Path(a.pre_rand3),
        Path(a.v10_res),
        Path(a.m610_res),
    )
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res["primary_comparisons"], indent=2, ensure_ascii=False))
    print(json.dumps(res["costs"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
