"""Step-4 metrics, category-based first-input experiment (EXPLORATORY, t605u). NOT run yet. Numbers only, no verdicts.

  python -m experiments.laya_cat.analysis      # -> results/laya_cat/analysis.json and research/laya_category_init.md

Needs results/laya_cat/laya_scores_base_v1.json (sha256 file must match) and the step-2 rho source:
rho_offline.json if harness_agreement.json says agree=true, otherwise harness_all/<id>.json (harness values).
CE = valid simulation with rho < 0. An invalid simulation counts as "no CE" and is reported per arm.
Per spec (AT1 shown separately as the "does Laya read the spec" sanity check):
  main   (1) Sobol-300 CE rate, Wilson 95%;  (2) mean of the 32 per-category CE rates (= pick a category uniformly,
         then a point), stratified bootstrap 95% (resample 30 within every category, 10,000x,
         rng SeedSequence([20730, spec_idx, 0]));  (3) CE rate of Laya's top-1 category (n=30), Wilson 95%.
  second Spearman(Laya score, per-category CE rate) and Spearman(Laya score, -median rho) with stratified bootstrap
         95% (Laya scores fixed; rng [20730, spec_idx, 1] and [20730, spec_idx, 2]); pooled CE rate of Laya's top 3
         (n=90) and top 6 (n=180) categories, Wilson 95%; per-category table (CE k/30, rate, median rho, Laya score, rank).
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from . import categories as C

ROOT = Path(__file__).resolve().parents[2]
CAT = ROOT / "results" / "laya_cat"
SPECS = ("AT1", "AT51", "AT54", "AT6b", "AT6c")
STREAM_BOOT = 20730
N_BOOT = 10000


def wilson(k, n, z=1.959964):
    if n == 0:
        return [float("nan")] * 2
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def spearman(a, b):
    from scipy.stats import spearmanr
    if np.ptp(a) == 0 or np.ptp(b) == 0:
        return float("nan")
    return float(spearmanr(a, b).statistic)


def load_rho():
    agr = json.loads((CAT / "harness_agreement.json").read_text(encoding="utf-8"))
    plan = json.loads((CAT / "sim_plan.json").read_text(encoding="utf-8"))
    if agr["agree"]:
        rows = {r["id"]: r for r in json.loads((CAT / "rho_offline.json").read_text(encoding="utf-8"))["rows"]}
        get = lambda i, s: rows[i]["rho"][s] if rows[i]["status"] == "valid" else None
        src = "offline (agreement passed)"
    else:
        H = {it["id"]: json.loads((CAT / "harness_all" / f"{it['id']:04d}.json").read_text(encoding="utf-8")) for it in plan["items"]}
        get = lambda i, s: H[i]["harness"][s]["rho"] if H[i]["harness"][s]["status"] == "valid" else None
        src = "harness (agreement failed; re-scored by ArchSUT.simulate)"
    return plan, get, src


def main():
    sys.path.insert(0, str(ROOT))
    lb = (CAT / "laya_scores_base_v1.json").read_bytes()
    if hashlib.sha256(lb).hexdigest() != (CAT / "laya_scores_base_v1.sha256").read_text(encoding="utf-8").split()[0]:
        raise SystemExit("laya score hash mismatch")
    laya = json.loads(lb)
    plan, get, src = load_rho()
    cats = C.categories()
    res = dict(rho_source=src, version=C.VERSION, specs={})
    for si, spec in enumerate(SPECS):
        rho_c = [[get(it["id"], spec) for it in plan["items"] if it["kind"] == "cat" and it["cat"] == c] for c in range(32)]
        rho_s = [get(it["id"], spec) for it in plan["items"] if it["kind"] == "sobol"]
        ce_c = np.array([[r is not None and r < 0 for r in row] for row in rho_c], float)      # 32 x 30
        ce_s = np.array([r is not None and r < 0 for r in rho_s], float)
        rate_c = ce_c.mean(1)
        med_c = np.array([np.median([r for r in row if r is not None]) if any(r is not None for r in row) else np.nan for row in rho_c])
        sc = np.array(laya["specs"][spec]["score"]); order = laya["specs"][spec]["order"]
        rng0 = np.random.default_rng(np.random.SeedSequence([STREAM_BOOT, si, 0]))
        idx = rng0.integers(0, 30, (N_BOOT, 32, 30))
        boot2 = np.take_along_axis(np.broadcast_to(ce_c, (N_BOOT, 32, 30)), idx, 2).mean(2).mean(1)
        def boot_sp(stream, f):
            rng = np.random.default_rng(np.random.SeedSequence([STREAM_BOOT, si, stream]))
            vals = []
            for _ in range(N_BOOT // 10):          # 1,000 resamples for the rank correlations (cost)
                ii = rng.integers(0, 30, (32, 30))
                vals.append(f(ii))
            v = np.array([x for x in vals if not np.isnan(x)])
            return [float(np.quantile(v, .025)), float(np.quantile(v, .975))] if len(v) else [float("nan")] * 2
        rho_arr = np.array([[np.nan if r is None else r for r in row] for row in rho_c])
        sp_rate = spearman(sc, rate_c); sp_med = spearman(sc, -med_c)
        ci_rate = boot_sp(1, lambda ii: spearman(sc, np.take_along_axis(ce_c, ii, 1).mean(1)))
        ci_med = boot_sp(2, lambda ii: spearman(sc, -np.nanmedian(np.take_along_axis(rho_arr, ii, 1), 1)))
        k_top = lambda n: int(ce_c[order[:n]].sum())
        t1 = order[0]
        res["specs"][spec] = dict(
            sanity_check_only=(spec == "AT1"),
            main={"(1) Sobol": dict(k=int(ce_s.sum()), n=len(ce_s), rate=float(ce_s.mean()), ci95=wilson(int(ce_s.sum()), len(ce_s)),
                                    n_invalid=sum(r is None for r in rho_s)),
                  "(2) category mean": dict(rate=float(rate_c.mean()), ci95=[float(np.quantile(boot2, .025)), float(np.quantile(boot2, .975))],
                                            n_invalid=int(sum(r is None for row in rho_c for r in row))),
                  "(3) Laya top-1": dict(category=t1, key=cats[t1]["key"], tied=laya["specs"][spec]["top1_tied"], k=int(ce_c[t1].sum()), n=30,
                                         rate=float(rate_c[t1]), ci95=wilson(int(ce_c[t1].sum()), 30))},
            secondary=dict(spearman_score_vs_ce_rate=dict(value=sp_rate, ci95=ci_rate),
                           spearman_score_vs_neg_median_rho=dict(value=sp_med, ci95=ci_med),
                           top3=dict(k=k_top(3), n=90, rate=k_top(3) / 90, ci95=wilson(k_top(3), 90)),
                           top6=dict(k=k_top(6), n=180, rate=k_top(6) / 180, ci95=wilson(k_top(6), 180))),
            table=[dict(cat=c, key=cats[c]["key"], ce=int(ce_c[c].sum()), rate=float(rate_c[c]), median_rho=float(med_c[c]),
                        laya_score=float(sc[c]), laya_rank=order.index(c) + 1) for c in range(32)])
    (CAT / "analysis.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    write_md(res)


def write_md(res):
    f = lambda ci: "[%.3f, %.3f]" % tuple(ci)
    L = ["# Laya category-based first input — 탐색적 분석 (exploratory analysis)", "",
         "Protocol: `research/laya_category_init_protocol.md`. Numbers only, no verdicts. rho source: " + res["rho_source"] + ".", ""]
    for spec in ("AT51", "AT54", "AT6b", "AT6c", "AT1"):
        r = res["specs"][spec]; m = r["main"]
        L += [f"## {spec}" + (" — sanity check only (does Laya read the spec?)" if r["sanity_check_only"] else ""), "",
              "| arm | CE rate | 95% interval |", "|---|---|---|",
              f"| (1) Sobol one point | {m['(1) Sobol']['k']}/{m['(1) Sobol']['n']} = {m['(1) Sobol']['rate']:.3f} | {f(m['(1) Sobol']['ci95'])} |",
              f"| (2) uniform category, one point | {m['(2) category mean']['rate']:.3f} | {f(m['(2) category mean']['ci95'])} |",
              f"| (3) Laya top-1 category ({m['(3) Laya top-1']['key']}{', tied' if m['(3) Laya top-1']['tied'] else ''}) | {m['(3) Laya top-1']['k']}/30 = {m['(3) Laya top-1']['rate']:.3f} | {f(m['(3) Laya top-1']['ci95'])} |", ""]
        s = r["secondary"]
        L += [f"- Spearman(Laya score, CE rate) {s['spearman_score_vs_ce_rate']['value']:.3f} {f(s['spearman_score_vs_ce_rate']['ci95'])}; "
              f"Spearman(Laya score, -median rho) {s['spearman_score_vs_neg_median_rho']['value']:.3f} {f(s['spearman_score_vs_neg_median_rho']['ci95'])}",
              f"- Laya top 3: {s['top3']['k']}/90 = {s['top3']['rate']:.3f} {f(s['top3']['ci95'])}; top 6: {s['top6']['k']}/180 = {s['top6']['rate']:.3f} {f(s['top6']['ci95'])}",
              f"- invalid simulations: Sobol {m['(1) Sobol']['n_invalid']}, categories {m['(2) category mean']['n_invalid']}", "",
              "| cat | key | CE /30 | rate | median rho | Laya score | Laya rank |", "|---|---|---|---|---|---|---|"]
        L += [f"| {t['cat']} | {t['key']} | {t['ce']} | {t['rate']:.3f} | {t['median_rho']:.4g} | {t['laya_score']:.4f} | {t['laya_rank']} |" for t in r["table"]]
        L.append("")
    (ROOT / "research" / "laya_category_init.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
