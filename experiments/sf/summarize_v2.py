"""v2-final aggregation: summary_v2.csv (per spec x arm, checkpoints 10/25/50/75/100) + paired comparisons with Holm.

Inputs: <raw>/campaigns.jsonl + per-eval jsonl of the surrogate family; B3 (LLM-Falsifier) from
<b3dir>/<spec>_B4_llmfals_s<seed>.evals.jsonl, counted ONLY when the campaign finished (.done) — in-progress campaigns
are excluded, never censored. TTFF censored at budget+1. Robustness for B3 = LLM-Falsifier's own (RTAMT dense)
value per evaluation (agreement with our SUT checked separately by replay).

  python -m experiments.sf.summarize_v2 --raw results/raw/v2_main --b3 results/raw/v2_b3 --out results/summary_v2.csv
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from .summarize import boot_ci, wilson

CHECK = (10, 25, 50, 75, 100)
PRICE_IN, PRICE_OUT = 0.25, 2.0


def surrogate_runs(raw: Path, budget: int):
    out = {}
    for p in sorted(raw.glob("*/*.jsonl")):
        if not p.with_suffix(".done").exists():
            continue
        spec = p.parent.name
        m, s = p.stem.rsplit("_s", 1)
        rhos = [json.loads(l) for l in p.open()]
        out[(spec, m, int(s))] = dict(rho=[r["robustness"] if r["status"] == "valid" else None for r in rhos],
                                      invalid=sum(r["status"] != "valid" for r in rhos),
                                      dup=sum(bool(r.get("duplicate")) for r in rhos),
                                      wall=rhos[-1]["t_wall"] if rhos else None, llm_cost=0.0, llm_calls=0, tokens=0)
    return out


def b3_runs(b3: Path):
    out = {}
    if not b3 or not b3.exists():
        return out
    for p in sorted(b3.glob("*_B4_llmfals_s*.evals.jsonl")):
        stem = p.name[: -len(".evals.jsonl")]
        if not (b3 / f"{stem}.done").exists():
            continue
        spec, s = stem.split("_B4_llmfals_s")
        ev = [json.loads(l) for l in p.open()]
        it = sum(e.get("input_tokens", 0) for e in ev); ot = sum(e.get("output_tokens", 0) for e in ev)
        out[(spec, "B3_llmfals", int(s))] = dict(rho=[e.get("robustness") for e in ev], invalid=0,
                                                dup=sum(bool(e.get("duplicate")) for e in ev),
                                                wall=sum(e.get("call_s", 0) or 0 for e in ev), llm_calls=len(ev),
                                                tokens=it + ot, llm_cost=it * PRICE_IN / 1e6 + ot * PRICE_OUT / 1e6)
    return out


def ttff(rho, budget):
    for i, r in enumerate(rho[:budget]):
        if r is not None and r < 0:
            return i + 1
    return budget + 1


def best_at(rho, B):
    v = [r for r in rho[:B] if r is not None]
    return min(v) if v else math.nan


def signflip_p(d, n_mc=20000, seed=0):
    d = np.asarray(d, float)
    if len(d) == 0 or np.all(d == 0):
        return 1.0
    obs = abs(d.mean())
    if len(d) <= 16:
        signs = np.array(list(itertools.product([-1, 1], repeat=len(d))))
    else:
        signs = np.random.default_rng(seed).choice([-1, 1], (n_mc, len(d)))
    return float((np.abs((signs * d).mean(1)) >= obs - 1e-12).mean())


def mcnemar_p(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return float(min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n))


def holm(ps):
    idx = np.argsort(ps); m = len(ps); adj = np.empty(m); run = 0.0
    for r, i in enumerate(idx):
        run = max(run, (m - r) * ps[i]); adj[i] = min(1.0, run)
    return adj


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, nargs="+", required=True)
    ap.add_argument("--b3", type=Path, default=None)
    ap.add_argument("--budget", type=int, default=100)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--refs", default="B1_gp,B0g_gen_random,P1_gp_human,O1_gp_hcode,O2_ridge_hcode,B3_llmfals")
    a = ap.parse_args(argv)
    runs = {}
    for r in a.raw:
        runs.update(surrogate_runs(r, a.budget))
    runs.update(b3_runs(a.b3))
    by = defaultdict(dict)
    for (spec, m, s), v in runs.items():
        by[(spec, m)][s] = v
    rows = []
    for (spec, m), d in sorted(by.items()):
        seeds = sorted(d)
        T = [ttff(d[s]["rho"], a.budget) for s in seeds]
        row = dict(property=spec, method=m, n=len(seeds), budget=a.budget, seeds=" ".join(map(str, seeds)))
        for B in CHECK:
            k = sum(t <= B for t in T)
            lo, hi = wilson(k, len(T))
            row[f"FR@{B}"] = round(k / len(T), 3); row[f"FR@{B}_lo"] = round(lo, 3); row[f"FR@{B}_hi"] = round(hi, 3)
        med = float(np.median(T))
        row["TTFF_median"] = med if med <= a.budget else f">{a.budget}"
        f = [t for t in T if t <= a.budget]
        row["TTFF_mean_falsified"] = round(float(np.mean(f)), 1) if f else ""
        for B in CHECK:
            row[f"best_rho@{B}_median"] = round(float(np.nanmedian([best_at(d[s]["rho"], B) for s in seeds])), 5)
        row["invalid_rate"] = round(sum(d[s]["invalid"] for s in seeds) / max(1, sum(len(d[s]["rho"]) for s in seeds)), 4)
        row["duplicate_rate"] = round(sum(d[s]["dup"] for s in seeds) / max(1, sum(len(d[s]["rho"]) for s in seeds)), 4)
        row["wall_s_mean"] = round(float(np.mean([d[s]["wall"] or 0 for s in seeds])), 1)
        row["llm_calls"] = sum(d[s]["llm_calls"] for s in seeds)
        row["llm_tokens"] = sum(d[s]["tokens"] for s in seeds)
        row["llm_cost_usd_est"] = round(sum(d[s]["llm_cost"] for s in seeds), 3)
        rows.append(row)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    # paired comparisons, Holm per (spec, reference, metric) family
    prs = []
    for ref in a.refs.split(","):
        for spec in sorted({k[0] for k in by}):
            if (spec, ref) not in by:
                continue
            fam = []
            for (sp, m), d in by.items():
                if sp != spec or m == ref:
                    continue
                common = sorted(set(d) & set(by[(spec, ref)]))
                if len(common) < 2:
                    continue
                tm = np.array([ttff(d[s]["rho"], a.budget) for s in common], float)
                tr = np.array([ttff(by[(spec, ref)][s]["rho"], a.budget) for s in common], float)
                diff = tm - tr
                fm = tm <= a.budget; fr = tr <= a.budget
                b = int((fm & ~fr).sum()); c = int((~fm & fr).sum())
                br = np.array([best_at(d[s]["rho"], a.budget) - best_at(by[(spec, ref)][s]["rho"], a.budget) for s in common])
                lo, hi = boot_ci(diff)
                fam.append(dict(property=spec, method=m, ref=ref, n_paired=len(common),
                                ttff_diff_mean=round(float(diff.mean()), 2), ttff_ci_lo=round(lo, 2), ttff_ci_hi=round(hi, 2),
                                ttff_p=signflip_p(diff), wins=int((diff < 0).sum()), ties=int((diff == 0).sum()),
                                losses=int((diff > 0).sum()), fr_m=round(fm.mean(), 3), fr_ref=round(fr.mean(), 3),
                                fr_only_m=b, fr_only_ref=c, fr_mcnemar_p=mcnemar_p(b, c),
                                bestrho_diff_median=round(float(np.nanmedian(br)), 4)))
            if fam:
                for key in ("ttff_p", "fr_mcnemar_p"):
                    adj = holm(np.array([x[key] for x in fam]))
                    for x, v in zip(fam, adj):
                        x[key + "_holm"] = round(float(v), 4)
                prs.extend(fam)
    if prs:
        with a.out.with_name(a.out.stem + "_paired.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(prs[0])); w.writeheader(); w.writerows(prs)
    for r in rows:
        print(r["property"], r["method"], f"n={r['n']}", f"FR@100={r['FR@100']}", f"TTFF={r['TTFF_median']}",
              f"best@100={r['best_rho@100_median']}")


if __name__ == "__main__":
    main()
