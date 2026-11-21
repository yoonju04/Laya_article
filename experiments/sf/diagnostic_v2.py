"""Step E diagnostic (POST-HOC, protocol v2 §7): on the existing 1024-row pool ground truth (results/oracle), Spearman
correlation with robustness of (a) the v1 per-candidate Laya hints, (b) the new Laya-weighted score
s(u) = sum_k importance_k * direction_k * z_k(u) over the menu (a correct Laya would give s negatively correlated with
rho), (c) each generated feature (O3 code-reading and spec-only), (d) the A1 hand features, (e) the filled templates.
Output: results/diagnostic_v2/spearman_long.csv, spearman_summary.csv. Never fed back into any arm."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from . import code_features, hint_lib as H

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "diagnostic_v2"


def oracle(spec):
    rows = [json.loads(l) for l in (ROOT / "results" / "oracle" / f"{spec}.jsonl").open()]
    rho = np.full(1024, np.nan)
    for r in rows:
        if r["status"] == "valid":
            rho[r["pool_index"]] = r["robustness"]
    return rho


def sp(x, y):
    m = np.isfinite(x) & np.isfinite(y)
    if np.nanstd(x[m]) < 1e-12 or np.nanstd(y[m]) < 1e-12:
        return float("nan")
    return float(spearmanr(x[m], y[m]).correlation)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    long, summ = [], []
    for spec in ("AT1", "AT51", "AT54", "CC1", "CC4"):
        pool = np.load(H.ROOT / "results" / "pools" / f"{'AT_d10' if spec.startswith('AT') else 'CC_d20'}_n1024.npy")
        rho = oracle(spec)
        groups = {}
        p = ROOT / "results" / "laya_hints" / f"{spec}.npy"
        if p.exists():
            Hh = np.load(p)
            groups["a_laya_v1"] = {n: Hh[:, j] for j, n in enumerate(["h_violate", "h_switch", "h_guard"])}
        menu = H.menu(spec)
        Fm = H.feature_matrix(menu, spec, pool)
        Z = (Fm - Fm.mean(0)) / np.where(Fm.std(0) > 0, Fm.std(0), 1)
        imp = H.menu_importance(spec)["features"]
        w = np.array([r["importance"] * r["direction"] for r in imp])
        groups["b_laya_v2_score"] = {"s_laya": Z @ w}
        for v in ("code", "spec"):
            g = H.generated(spec, v)
            F = H.feature_matrix(g, spec, pool)
            groups[f"c_O3_{v}"] = {f["name"]: F[:, j] for j, f in enumerate(g)}
        if spec.startswith("AT"):
            DF = code_features.pool_features(spec, pool)
            groups["d_A1_hand"] = {n: DF[:, j] for j, n in enumerate(["df_up12", "df_up34", "df_down21", "df_down43"])}
        tp = H.filled_templates(spec)
        Ft = H.feature_matrix(tp, spec, pool)
        groups["e_templates_filled"] = {f["name"]: Ft[:, j] for j, f in enumerate(tp)}
        rho_unique = len(np.unique(rho[np.isfinite(rho)]))
        for gname, feats in groups.items():
            vals = []
            for n, x in feats.items():
                r = sp(np.asarray(x, float), rho)
                vals.append(r)
                long.append(dict(spec=spec, group=gname, feature=n, spearman=round(r, 4) if np.isfinite(r) else "",
                                 rho_unique=rho_unique))
            a = np.abs([v for v in vals if np.isfinite(v)])
            summ.append(dict(spec=spec, group=gname, n_features=len(vals), n_defined=len(a),
                             max_abs=round(float(a.max()), 3) if a.size else "",
                             median_abs=round(float(np.median(a)), 3) if a.size else "",
                             n_abs_ge_0_3=int((a >= 0.3).sum()) if a.size else 0,
                             signed_if_single=(round(vals[0], 3) if len(vals) == 1 and np.isfinite(vals[0]) else ""),
                             rho_unique=rho_unique))
    for name, rows in (("spearman_long.csv", long), ("spearman_summary.csv", summ)):
        with (OUT / name).open("w", newline="") as f:
            w_ = csv.DictWriter(f, fieldnames=list(rows[0]))
            w_.writeheader(); w_.writerows(rows)
    for r in summ:
        print(r)


if __name__ == "__main__":
    main()
