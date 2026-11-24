"""Pilot / main figures from per-eval jsonl files: best-ρ-so-far vs simulations (median over seeds, one panel per
spec) and falsification counts. python -m experiments.sf.figures --raw results/raw/pilot --out results/figures/pilot"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ORDER = ["B0_random", "B1_gp", "B2_ridge", "B3a_turbo1", "B3b_cmaes", "B4_llmfals", "O1_ridge_laya", "O2_gp_laya",
         "A1_gp_df", "A2_gp_df_laya", "A3_gp_df_laya_perm"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--budget", type=int, default=48)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    specs = sorted(p.name for p in a.raw.iterdir() if p.is_dir())
    fig, axes = plt.subplots(1, len(specs), figsize=(4.2 * len(specs), 3.6), squeeze=False)
    for ax, spec in zip(axes[0], specs):
        curves = defaultdict(list)
        for p in sorted((a.raw / spec).glob("*_s*.jsonl")):
            m = p.stem.rsplit("_s", 1)[0]
            rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
            y = np.full(a.budget, np.nan)
            best = np.inf
            for r in rows:
                if r.get("robustness") is not None:
                    best = min(best, r["robustness"])
                if r["eval_idx"] <= a.budget:
                    y[r["eval_idx"] - 1] = best
            last = rows[-1]["eval_idx"] if rows else 0
            if last < a.budget and best < 0:
                y[last:] = best           # stopped at first violation: hold the value
            curves[m].append(y)
        for m in [m for m in ORDER if m in curves]:
            Y = np.array(curves[m])
            ax.plot(np.arange(1, a.budget + 1), np.nanmedian(Y, 0), label=f"{m} (n={len(Y)})", lw=1.3)
        ax.axhline(0, color="k", lw=0.6)
        ax.set_title(spec); ax.set_xlabel("simulations"); ax.set_ylabel("best ρ so far (median over seeds)")
        ax.set_yscale("symlog", linthresh=1.0)
    axes[0][-1].legend(fontsize=6, loc="upper right")
    fig.tight_layout()
    fig.savefig(a.out / "best_rho_vs_sims.png", dpi=130)
    print(a.out / "best_rho_vs_sims.png")


if __name__ == "__main__":
    main()
