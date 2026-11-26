"""Analyze Part C Start-Point experiment (RAND-1, JOINT-1, JOINT-3 vs reused v6 U SOBOL-12)."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

UNIFORM_SHA = "1338df2218637cda199ce4484feab8c66816da83b5a0993eaf434b238d140368"


def load_sobol12_from_v6(v6_dir: str | Path = "results/laya_v6/direct_edit") -> list[dict]:
    """Verify exact config identity of v6 U logs and extract SOBOL-12 per-seed records."""
    rows_out = []
    for spec in ("AT6b", "AT6c"):
        for seed in range(1, 11):
            matches = sorted(glob.glob(str(Path(v6_dir) / "lane*" / f"{spec}_U_s{seed}.jsonl")))
            assert len(matches) == 1, f"Expected 1 v6 U log for {spec} s{seed}, got {matches}"
            lines = [json.loads(l) for l in Path(matches[0]).read_text(encoding="utf-8").splitlines() if l.strip()]
            assert len(lines) <= 100
            init_rows = [r for r in lines if r.get("cand_source") == "init"]
            assert len(init_rows) == 12 or (lines[-1]["violation"] and len(lines) <= 12)
            assert lines[0]["table_source"] == "UNIFORM"
            assert lines[0]["table_sha"] == UNIFORM_SHA
            falsified = bool(lines[-1]["violation"])
            ttff = len(lines) if falsified else None
            rows_out.append(
                dict(
                    property=spec,
                    arm="SOBOL-12",
                    seed=seed,
                    menu_id=f"{spec}_m{seed}",
                    budget=100,
                    outcome="falsified" if falsified else "budget",
                    ttff=ttff,
                    ttff_censored101=ttff if falsified else 101,
                    attempted=len(lines),
                    start_n=12,
                    start_falsified=bool(falsified and len(lines) <= 12),
                    best_rho=float(min(r["robustness"] for r in lines if r["robustness"] is not None)),
                    n_edit=sum(r.get("cand_source") == "edit" for r in lines),
                    n_fallback=sum(r.get("cand_source") == "fallback_sobol" for r in lines),
                    new_matlab_sims=0,
                    source_log=matches[0],
                )
            )
    return rows_out


def summarize_arm(rows: list[dict], label: str) -> dict:
    ttffs = [r["ttff_censored101"] for r in rows]
    succ = [r["ttff"] for r in rows if r["outcome"] == "falsified"]
    return dict(
        label=label,
        n_campaigns=len(rows),
        FR=len(succ),
        start_falsified=sum(1 for r in rows if r["start_falsified"]),
        ttff_censored101=dict(
            mean=round(float(np.mean(ttffs)), 4),
            median=round(float(np.median(ttffs)), 4),
        ),
        ttff_success_only=dict(
            n=len(succ),
            mean=round(float(np.mean(succ)), 4) if succ else None,
            median=round(float(np.median(succ)), 4) if succ else None,
        ),
        new_matlab_sims_total=sum(int(r.get("new_matlab_sims") or 0) for r in rows),
    )


def paired_comparison(a_rows: list[dict], b_rows: list[dict], name_a: str, name_b: str) -> dict:
    a_map = {(r["property"], int(r["seed"])): r for r in a_rows}
    b_map = {(r["property"], int(r["seed"])): r for r in b_rows}
    keys = sorted(set(a_map) & set(b_map))
    wins_a = wins_b = ties = 0
    diffs = []
    per_spec = {}
    for k in keys:
        ta = a_map[k]["ttff_censored101"]
        tb = b_map[k]["ttff_censored101"]
        diffs.append(ta - tb)
        if ta < tb:
            wins_a += 1
        elif ta > tb:
            wins_b += 1
        else:
            ties += 1
    n_non_tied = wins_a + wins_b
    p_sign = float(binomtest(wins_a, n_non_tied, 0.5).pvalue) if n_non_tied > 0 else 1.0
    for spec in ("AT6b", "AT6c"):
        sk = [k for k in keys if k[0] == spec]
        wa = sum(1 for k in sk if a_map[k]["ttff_censored101"] < b_map[k]["ttff_censored101"])
        wb = sum(1 for k in sk if a_map[k]["ttff_censored101"] > b_map[k]["ttff_censored101"])
        ts = len(sk) - wa - wb
        per_spec[spec] = dict(wins_a=wa, wins_b=wb, ties=ts)
    return dict(
        comparison=f"{name_a} vs {name_b}",
        n_pairs=len(keys),
        wins_a=wins_a,
        wins_b=wins_b,
        ties=ties,
        p_sign_two_sided=round(p_sign, 6),
        mean_ttff_diff_a_minus_b=round(float(np.mean(diffs)), 4),
        median_ttff_diff_a_minus_b=round(float(np.median(diffs)), 4),
        fr_a=sum(1 for k in keys if a_map[k]["outcome"] == "falsified"),
        fr_b=sum(1 for k in keys if b_map[k]["outcome"] == "falsified"),
        per_spec=per_spec,
    )


def analyze(part_c_dir: str | Path, v6_dir: str | Path, out_path: str | Path) -> dict:
    p = Path(part_c_dir)
    raw_rows = []
    for cf in sorted(glob.glob(str(p / "**/campaigns.jsonl"), recursive=True)):
        for line in Path(cf).read_text(encoding="utf-8").splitlines():
            if line.strip():
                raw_rows.append(json.loads(line))
    by_arm: dict[str, dict[tuple[str, int], dict]] = {a: {} for a in ("RAND-1", "JOINT-1", "JOINT-3")}
    for r in raw_rows:
        by_arm[r["arm"]][(r["property"], int(r["seed"]))] = r

    sobol_rows = load_sobol12_from_v6(v6_dir)
    arm_lists = {"SOBOL-12": sobol_rows}
    for arm in ("RAND-1", "JOINT-1", "JOINT-3"):
        ordered = [by_arm[arm][(spec, s)] for spec in ("AT6b", "AT6c") for s in range(1, 11) if (spec, s) in by_arm[arm]]
        assert len(ordered) == 20, f"Expected 20 rows for {arm}, got {len(ordered)}"
        arm_lists[arm] = ordered

    arms_summary = {}
    for arm, rows in arm_lists.items():
        arms_summary[arm] = dict(
            pooled=summarize_arm(rows, f"{arm}_pooled"),
            by_spec={spec: summarize_arm([r for r in rows if r["property"] == spec], f"{arm}_{spec}") for spec in ("AT6b", "AT6c")},
            per_seed=[
                {
                    k: r[k]
                    for k in ("property", "seed", "menu_id", "outcome", "ttff", "ttff_censored101", "start_falsified", "best_rho", "new_matlab_sims")
                }
                for r in rows
            ],
        )

    comparisons = dict(
        primary_joint1_vs_sobol12=paired_comparison(arm_lists["JOINT-1"], arm_lists["SOBOL-12"], "JOINT-1", "SOBOL-12"),
        primary_joint1_vs_rand1=paired_comparison(arm_lists["JOINT-1"], arm_lists["RAND-1"], "JOINT-1", "RAND-1"),
        secondary_joint3_vs_joint1=paired_comparison(arm_lists["JOINT-3"], arm_lists["JOINT-1"], "JOINT-3", "JOINT-1"),
        extra_joint3_vs_sobol12=paired_comparison(arm_lists["JOINT-3"], arm_lists["SOBOL-12"], "JOINT-3", "SOBOL-12"),
        extra_rand1_vs_sobol12=paired_comparison(arm_lists["RAND-1"], arm_lists["SOBOL-12"], "RAND-1", "SOBOL-12"),
    )

    out_obj = dict(
        protocol="laya_v11_part_c",
        arms=arms_summary,
        comparisons=comparisons,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_obj, indent=2), encoding="utf-8")
    return out_obj


if __name__ == "__main__":
    import sys

    res = analyze(sys.argv[1], sys.argv[2], sys.argv[3])
    print("COMPARISONS:", json.dumps(res["comparisons"], indent=2))
    for arm, d in res["arms"].items():
        print(arm, "POOLED:", json.dumps(d["pooled"], indent=2))
