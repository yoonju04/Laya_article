"""Laya hint accuracy against the post-hoc pool oracle (true robustness of every pool row).
For each spec and hint: Spearman correlation with robustness (a useful 'violation' hint should correlate
NEGATIVELY with ρ), and AUROC of each hint for ρ < 0 when the pool contains violations. Also reports the same for
the deterministic code features (A1) and the pool's own minimum ρ / number of falsifying rows.
python -m experiments.sf.hint_accuracy --oracle results/oracle --hints results/laya_hints --pools results/pools --out results/hint_accuracy.csv"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from . import arch, code_features


def auroc(score, pos):
    pos = np.asarray(pos, bool)
    if pos.all() or (~pos).all():
        return None
    from scipy.stats import rankdata
    r = rankdata(score)
    n1, n0 = pos.sum(), (~pos).sum()
    return float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oracle", type=Path, required=True)
    ap.add_argument("--hints", type=Path, required=True)
    ap.add_argument("--pools", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    out = []
    for spec in arch.SPECS:
        op = a.oracle / f"{spec}.jsonl"
        if not op.exists():
            continue
        rows = {json.loads(l)["pool_index"]: json.loads(l) for l in op.read_text().splitlines() if l.strip()}
        idx = np.array(sorted(i for i, r in rows.items() if r["status"] == "valid"))
        rho = np.array([rows[i]["robustness"] for i in idx])
        viol = rho < 0
        base = dict(spec=spec, pool_rows_simulated=len(rows), valid=len(idx), invalid=len(rows) - len(idx),
                    pool_falsifying_rows=int(viol.sum()), pool_min_rho=float(rho.min()) if len(rho) else None,
                    pool_rho_unique=int(len(np.unique(np.round(rho, 9)))))
        feats = {}
        hp = a.hints / f"{spec}.npy"
        if hp.exists():
            H = np.load(hp)
            for k, n in enumerate(["h_violate", "h_switch", "h_guard"]):
                feats["laya_" + n] = H[idx, k]
        model = arch.SPECS[spec]["model"]
        pool = np.load(a.pools / ("AT_d10_n1024.npy" if model == "AT" else "CC_d20_n1024.npy"))
        DF = code_features.pool_features(spec, pool)
        for k, n in enumerate(code_features.NAMES[model]):
            feats["df_" + n] = DF[idx, k]
        if not feats:
            out.append(dict(base, feature="(none)"))
        for n, f in feats.items():
            sp = spearmanr(f, rho)
            out.append(dict(base, feature=n, spearman_vs_rho=round(float(sp.statistic), 4) if np.isfinite(sp.statistic) else None,
                            spearman_p=float(sp.pvalue) if np.isfinite(sp.pvalue) else None, auroc_violation=auroc(f, viol),
                            feature_std=round(float(f.std()), 5)))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    keys = sorted({k for r in out for k in r}, key=lambda k: list(out[0]).index(k) if k in out[0] else 99)
    with a.out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(out)
    for r in out:
        print(r)


if __name__ == "__main__":
    main()
