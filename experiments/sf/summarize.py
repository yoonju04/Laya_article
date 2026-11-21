"""Aggregate campaigns.jsonl -> summary.csv (+ paired comparisons vs a reference method).

Per (property, method): n campaigns, FR = falsified/n with Wilson 95% CI, TTFF median over all campaigns with
non-falsified campaigns censored at budget+1 (reported as '>B' if the median is censored), mean TTFF over falsified
campaigns only, best_rho median, invalid/duplicate totals, mean wall/sim/acquisition seconds.
Paired (same property, same seed): wins/ties/losses on censored TTFF vs reference, mean difference with a 95%
percentile bootstrap CI over seeds (10000 resamples, rng 0). With 3 seeds these intervals are descriptive only."""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np


def wilson(k, n, z=1.96):
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def boot_ci(d, B=10000, seed=0):
    d = np.asarray(d, float)
    if len(d) < 2:
        return (math.nan, math.nan)
    rng = np.random.default_rng(seed)
    m = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return (float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)))


def load(paths):
    rows = {}
    for p in paths:
        for line in Path(p).read_text().splitlines():
            r = json.loads(line)
            rows[(r["property"], r["method"], r["seed"])] = r   # last write wins (resume-safe)
    return list(rows.values())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("campaigns", nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ref", default="B1_gp")
    a = ap.parse_args(argv)
    rows = load(a.campaigns)
    g = defaultdict(list)
    for r in rows:
        g[(r["property"], r["method"])].append(r)
    out = []
    for (prop, m), rs in sorted(g.items()):
        B = rs[0]["budget"]
        n = len(rs); k = sum(r["outcome"] == "falsified" for r in rs)
        cens = [r["ttff"] if r["ttff"] else B + 1 for r in rs]
        med = float(np.median(cens))
        lo, hi = wilson(k, n)
        best = [r["best_rho"] for r in rs if r["best_rho"] is not None]
        out.append(dict(property=prop, method=m, n=n, budget=B, falsified=k, FR=round(k / n, 3), FR_lo=round(lo, 3), FR_hi=round(hi, 3),
                        TTFF_median=(f">{B}" if med > B else med), TTFF_mean_falsified=(round(np.mean([r["ttff"] for r in rs if r["ttff"]]), 2) if k else ""),
                        best_rho_median=(round(float(np.median(best)), 5) if best else ""), invalid=sum(r["invalid"] for r in rs),
                        duplicates=sum(r["duplicates"] for r in rs), sim_s_mean=(round(float(np.mean([r["sim_s"] for r in rs if r.get("sim_s") is not None])), 1) if any(r.get("sim_s") is not None for r in rs) else ""),
                        acq_s_mean=round(np.mean([r.get("acq_s") or 0 for r in rs]), 2), wall_s_mean=round(np.mean([r["wall_s"] for r in rs]), 1), llm_calls=sum(r.get("llm_calls") or 0 for r in rs), llm_tokens=sum(r.get("llm_tokens") or 0 for r in rs), llm_cost_usd_est=round(sum(r.get("llm_cost_usd_est") or 0 for r in rs), 3),
                        seeds=" ".join(str(r["seed"]) for r in sorted(rs, key=lambda r: r["seed"]))))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    # paired
    by = {(r["property"], r["method"], r["seed"]): r for r in rows}
    pr = []
    for (prop, m), rs in sorted(g.items()):
        if m == a.ref:
            continue
        pairs = [(r, by.get((prop, a.ref, r["seed"]))) for r in rs]
        pairs = [(x, y) for x, y in pairs if y]
        if not pairs:
            continue
        B = pairs[0][0]["budget"]
        dx = [(x["ttff"] or B + 1) - (y["ttff"] or B + 1) for x, y in pairs]
        lo, hi = boot_ci(dx)
        pr.append(dict(property=prop, method=m, ref=a.ref, n_pairs=len(pairs), wins=sum(d < 0 for d in dx), ties=sum(d == 0 for d in dx),
                       losses=sum(d > 0 for d in dx), mean_dTTFF_censored=round(float(np.mean(dx)), 2), ci_lo=round(lo, 2), ci_hi=round(hi, 2)))
    if pr:
        p2 = a.out.with_name(a.out.stem + f"_paired_vs_{a.ref}.csv")
        with p2.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(pr[0])); w.writeheader(); w.writerows(pr)
    for r in out:
        print(r["property"], r["method"], f"FR={r['falsified']}/{r['n']}", "TTFFmed", r["TTFF_median"], "best", r["best_rho_median"])


if __name__ == "__main__":
    main()
