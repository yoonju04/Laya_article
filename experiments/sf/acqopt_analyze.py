"""v3-acqopt analysis (pre-registered before any v3 run; brief §5).

Outcome per campaign = sims-to-violation (TTFF), censored at budget+1 = 101 when not falsified (v2 convention,
summarize_v2.ttff). Only finished campaigns (.done) are used.
Tables : results/v3_acqopt/summary.csv  (spec x arm: n, FR@100 + Wilson CI, TTFF mean (censored 101), TTFF median,
         TTFF mean over falsified seeds, best-robustness median at 10/25/50/75/100) - v3 -cont arms next to the v2 pool arms
Pairs  : results/v3_acqopt/pairs.csv - the 5 pre-registered pairs (acqopt_config.PAIRS) on AT6b and AT6c (10 tests):
         two-sided Mann-Whitney U on censored TTFF, Vargha-Delaney A12 = P(TTFF_a < TTFF_b) + 0.5 P(=) (A12 > 0.5 means
         the FIRST arm needs fewer simulations), Holm over all 10 tests; alpha = 0.05.
Figures: robustness curves (median + IQR of best-so-far), m(x) of chosen points per round, FR/TTFF bar chart.
Diagnostics: results/v3_acqopt/diag.csv (acqopt_diag per campaign) and per-arm aggregate diag_arm.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import mannwhitneyu

from . import acqopt_config as C
from .summarize import wilson
from .summarize_v2 import best_at, holm, surrogate_runs, ttff

ROOT = Path(__file__).resolve().parents[2]
V2_ARMS = {"B0g_gen_random": "B0g", "B1_gp": "B1-pool", "O1_gp_hcode": "O1-pool", "P1_gp_human": "P1-pool",
           "O3_gp_laya": "O3-pool"}
V3_ARMS = {"B1_cont": "B1-cont", "O1_cont": "O1-cont", "P1_cont": "P1-cont", "O3_cont": "O3-cont",
           "O3shuf_cont": "O3-shuffle-cont"}
CHECK = (10, 25, 50, 75, 100)


def a12(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    gt = (x[:, None] < y[None, :]).sum() + 0.5 * (x[:, None] == y[None, :]).sum()
    return float(gt / (len(x) * len(y)))


def load(v3_raw, v2_raw, budget):
    runs = {}
    for k, v in surrogate_runs(v2_raw, budget).items():
        if k[0] in C.DEV_SPECS and k[1] in V2_ARMS and k[2] in C.SEEDS:
            runs[k] = v
    if v3_raw.exists():
        for k, v in surrogate_runs(v3_raw, budget).items():
            assert k[0] in C.DEV_SPECS, k
            if k[1] in V3_ARMS:
                runs[k] = v
    return runs


def summary(runs, budget):
    by = defaultdict(dict)
    for (spec, m, s), v in runs.items():
        by[(spec, m)][s] = v
    rows = []
    order = list(V2_ARMS) + list(V3_ARMS)
    for spec in C.DEV_SPECS:
        for m in order:
            d = by.get((spec, m))
            if not d:
                continue
            seeds = sorted(d)
            T = [ttff(d[s]["rho"], budget) for s in seeds]
            k = sum(t <= budget for t in T)
            lo, hi = wilson(k, len(T))
            f = [t for t in T if t <= budget]
            med = float(np.median(T))
            row = dict(spec=spec, arm=(V2_ARMS | V3_ARMS)[m], method=m, source=("v2 (reused)" if m in V2_ARMS else "v3"),
                       n=len(seeds), FR=round(k / len(T), 3), FR_lo=round(lo, 3), FR_hi=round(hi, 3),
                       TTFF_mean_cens=round(float(np.mean(T)), 1), TTFF_median=(med if med <= budget else f">{budget}"),
                       TTFF_mean_falsified=(round(float(np.mean(f)), 1) if f else ""),
                       invalid=sum(d[s]["invalid"] for s in seeds))
            for B in CHECK:
                row[f"best_rho@{B}_median"] = round(float(np.nanmedian([best_at(d[s]["rho"], B) for s in seeds])), 4)
            rows.append(row)
    return rows, by


def pairs(by, budget):
    out = []
    for spec in C.DEV_SPECS:
        for a, b in C.PAIRS:
            da, db = by.get((spec, a), {}), by.get((spec, b), {})
            if not da or not db:
                continue
            Ta = [ttff(da[s]["rho"], budget) for s in sorted(da)]
            Tb = [ttff(db[s]["rho"], budget) for s in sorted(db)]
            p = 1.0 if len(set(Ta + Tb)) == 1 else float(mannwhitneyu(Ta, Tb, alternative="two-sided").pvalue)
            out.append(dict(spec=spec, pair=f"{(V2_ARMS | V3_ARMS)[a]} vs {(V2_ARMS | V3_ARMS)[b]}", a=a, b=b,
                            n_a=len(Ta), n_b=len(Tb), FR_a=round(np.mean([t <= budget for t in Ta]), 3),
                            FR_b=round(np.mean([t <= budget for t in Tb]), 3), TTFF_mean_a=round(float(np.mean(Ta)), 1),
                            TTFF_mean_b=round(float(np.mean(Tb)), 1), A12=round(a12(Ta, Tb), 3), p_mwu=round(p, 5)))
    if out:
        adj = holm(np.array([r["p_mwu"] for r in out]))
        for r, v in zip(out, adj):
            r["p_holm"] = round(float(v), 5)
            r["verdict"] = ("a better" if v < 0.05 and r["A12"] > 0.5 else "a worse" if v < 0.05 and r["A12"] < 0.5
                            else "~ (n.s.)")
    return out


def rules(prs):
    """§6 interpretation rules applied mechanically per spec (wording verbatim in research/v3_acqopt_prereg.md)."""
    res = []
    for spec in C.DEV_SPECS:
        P = {(r["a"], r["b"]): r for r in prs if r["spec"] == spec}
        g = lambda a, b: P.get((a, b), {}).get("verdict")  # noqa: E731
        if None in (g("B1_cont", "B1_gp"), g("O3_cont", "B1_cont"), g("O3_cont", "O3shuf_cont"), g("O3_cont", "B0g_gen_random")):
            res.append(dict(spec=spec, rule="incomplete", fires="")); continue
        res.append(dict(spec=spec, rule="R1 B1-cont <= B1-pool -> suspect optimiser first",
                        fires=g("B1_cont", "B1_gp") != "a better"))
        res.append(dict(spec=spec, rule="R2 O3-cont significantly better than BOTH B1-cont and O3-shuffle-cont",
                        fires=g("O3_cont", "B1_cont") == "a better" and g("O3_cont", "O3shuf_cont") == "a better"))
        res.append(dict(spec=spec, rule="R3 O3-cont ~ B1-cont", fires=g("O3_cont", "B1_cont") == "~ (n.s.)"))
        res.append(dict(spec=spec, rule="R4 O3-cont ~ O3-shuffle-cont", fires=g("O3_cont", "O3shuf_cont") == "~ (n.s.)"))
        res.append(dict(spec=spec, rule="R5 O3-cont does not beat B0g", fires=g("O3_cont", "B0g_gen_random") != "a better"))
    return res


def write(path, rows):
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def figures(by, budget, v3_raw, outdir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import torch
    from .acqopt import FeatureMap
    outdir.mkdir(parents=True, exist_ok=True)
    arms = list(V2_ARMS) + list(V3_ARMS)
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.5))
    for ax, spec in zip(axs, C.DEV_SPECS):
        for m in arms:
            d = by.get((spec, m))
            if not d:
                continue
            B = np.arange(1, budget + 1)
            curves = np.array([[best_at(d[s]["rho"], b) if any(r is not None for r in d[s]["rho"][:b]) else np.nan
                                for b in B] for s in sorted(d)])
            curves = np.where(np.isnan(curves), np.nan, curves)
            med = np.nanmedian(curves, 0); q1, q3 = np.nanpercentile(curves, 25, 0), np.nanpercentile(curves, 75, 0)
            ls = "-" if m in V3_ARMS else ":"
            ax.plot(B, med, ls, label=(V2_ARMS | V3_ARMS)[m])
            if m in ("O3_cont", "B1_cont", "B1_gp"):
                ax.fill_between(B, q1, q3, alpha=0.12)
        ax.axhline(0, color="k", lw=0.6); ax.set_title(f"{spec}: best robustness so far (median, IQR shaded)")
        ax.set_xlabel("simulations"); ax.set_ylabel("best robustness"); ax.set_yscale("symlog", linthresh=1)
    axs[1].legend(fontsize=7, ncol=2)
    fig.tight_layout(); fig.savefig(outdir / "robustness_curves.png", dpi=130); plt.close(fig)
    # m(x) of chosen points per round (input-side feature, computed from x)
    for spec in C.DEV_SPECS:
        fm = FeatureMap(spec, "o3")
        k = fm.k
        fig, axs = plt.subplots(1, k, figsize=(3.2 * k, 3.4), squeeze=False)
        for j in range(k):
            ax = axs[0, j]
            for m, col in (("B1_gp", "C0"), ("B1_cont", "C1"), ("O3_cont", "C2"), ("O3shuf_cont", "C3"), ("O3_gp_laya", "C4")):
                d = by.get((spec, m))
                if not d:
                    continue
                raw = (ROOT / "results" / "raw" / "v2_main") if m in V2_ARMS else v3_raw
                per_round = defaultdict(list)
                for s in sorted(d):
                    for l in (raw / spec / f"{m}_s{s}.jsonl").open():
                        r = json.loads(l)
                        if r.get("round", 0) > 0:
                            per_round[r["round"]].append(r["x"])
                rr = sorted(per_round)
                meds = []
                for q in rr:
                    with torch.no_grad():
                        meds.append(float(np.median(fm(torch.as_tensor(np.array(per_round[q])))[:, j].numpy())))
                ax.plot(rr, meds, "o-", ms=3, color=col, label=(V2_ARMS | V3_ARMS)[m])
            X, W, agg = fm.feats[j]
            ax.set_title(f"{spec} {agg}({X},[{W[0]:g},{W[1]:g}])", fontsize=8); ax.set_xlabel("round")
        axs[0, 0].set_ylabel("median m(x) of chosen points"); axs[0, -1].legend(fontsize=6)
        fig.tight_layout(); fig.savefig(outdir / f"mx_{spec}.png", dpi=130); plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--v3", type=Path, default=ROOT / "results" / "v3_acqopt" / "raw")
    ap.add_argument("--v2", type=Path, default=ROOT / "results" / "raw" / "v2_main")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "v3_acqopt")
    ap.add_argument("--no-fig", action="store_true")
    a = ap.parse_args(argv)
    runs = load(a.v3, a.v2, C.BUDGET)
    rows, by = summary(runs, C.BUDGET)
    write(a.out / "summary.csv", rows)
    prs = pairs(by, C.BUDGET)
    write(a.out / "pairs.csv", prs)
    write(a.out / "rules.csv", rules(prs))
    if a.v3.exists():
        from .acqopt_diag import campaign
        diag = [campaign(p) for p in sorted(a.v3.glob("*/*_s*.jsonl")) if p.with_suffix(".done").exists()]
        write(a.out / "diag.csv", diag)
        agg = defaultdict(list)
        for r in diag:
            agg[(r["spec"], r["method"])].append(r)
        arm_rows = []
        for (spec, m), L in sorted(agg.items()):
            tot = lambda k: sum(x[k] for x in L)  # noqa: E731
            n_p = tot("n_picks")
            arm_rows.append(dict(spec=spec, method=m, n=len(L), picks=n_p,
                                 acq_s_per_round=round(float(np.mean([x["acq_s_per_round_mean"] for x in L if x["n_picks"]])), 2),
                                 frac_picks_improved_over_pool=round(sum(x["frac_picks_improved_over_pool"] * x["n_picks"] for x in L if x["n_picks"]) / max(1, n_p), 3),
                                 frac_rounds_first_pick_improved=round(float(np.mean([x["frac_rounds_first_pick_improved"] for x in L if x["n_picks"]])), 3),
                                 n_falsified_in_init=sum(1 for x in L if not x["n_picks"]),
                                 boundary_frac=round(sum(x["boundary_frac_mean"] * x["n_picks"] for x in L if x["n_picks"]) / max(1, n_p), 3),
                                 fallbacks=tot("fallbacks"), dedup_skips=tot("dedup_skips"), lbfgs_warn=tot("lbfgs_warn_nonzero"),
                                 lbfgs_nit_mean=round(float(np.mean([x["lbfgs_nit_mean"] for x in L if x["n_picks"]])), 1),
                                 refined=tot("origin_refined"), fallback_origin=tot("origin_fallback"),
                                 pool_start=tot("origin_pool_start"), sobol_start=tot("origin_sobol_start"),
                                 from_sobol_start=tot("src_sobol_start"), from_pool_sobol=tot("src_pool_sobol"),
                                 from_pool_extreme=tot("src_pool_extreme"), from_pool_local=tot("src_pool_local"),
                                 invalid=tot("invalid")))
        write(a.out / "diag_arm.csv", arm_rows)
    if not a.no_fig:
        figures(by, C.BUDGET, a.v3, a.out / "figures")
    for r in rows:
        print({k: r[k] for k in ("spec", "arm", "n", "FR", "TTFF_mean_cens", "TTFF_median")})
    for r in prs:
        print(r)


if __name__ == "__main__":
    main()
