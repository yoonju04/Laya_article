"""v2 figures from per-eval logs: FR vs budget, median best-rho vs budget, TTFF ECDF, per spec; gate table image."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .summarize_v2 import b3_runs, surrogate_runs, ttff  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, nargs="+", required=True)
    ap.add_argument("--b3", type=Path, default=None)
    ap.add_argument("--budget", type=int, default=100)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--gate", type=Path, default=None)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    runs = {}
    for r in a.raw:
        runs.update(surrogate_runs(r, a.budget))
    runs.update(b3_runs(a.b3))
    by = defaultdict(dict)
    for (spec, m, s), v in runs.items():
        by[spec].setdefault(m, {})[s] = v["rho"]
    a.out.mkdir(parents=True, exist_ok=True)
    Bs = np.arange(1, a.budget + 1)
    for spec, arms in sorted(by.items()):
        fig, ax = plt.subplots(1, 3, figsize=(17, 4.8))
        for m, d in sorted(arms.items()):
            T = np.array([ttff(r, a.budget) for r in d.values()])
            ls = "--" if m.startswith(("B", "P")) else "-"
            ax[0].plot(Bs, [(T <= b).mean() for b in Bs], ls, label=f"{m} (n={len(T)})")
            best = []
            for r in d.values():
                v = np.array([x if x is not None else np.nan for x in r[: a.budget]], float)
                c = np.fmin.accumulate(np.where(np.isnan(v), np.inf, v))
                c = np.concatenate([c, np.full(a.budget - len(c), c[-1] if len(c) else np.nan)])
                best.append(c)
            ax[1].plot(Bs, np.nanmedian(np.array(best), 0), ls, label=m)
            ts = np.sort(T)
            ax[2].step(ts, np.arange(1, len(ts) + 1) / len(ts), ls, where="post", label=m)
        ax[0].set(title=f"{spec}: FR vs budget", xlabel="simulations", ylabel="FR")
        ax[1].set(title=f"{spec}: median best robustness", xlabel="simulations", ylabel="best rho")
        ax[1].set_yscale("symlog", linthresh=0.1)
        ax[2].set(title=f"{spec}: TTFF ECDF (censored at {a.budget + 1})", xlabel="TTFF", ylabel="fraction", xlim=(0, a.budget + 2))
        for x in ax:
            x.axhline(0, color="k", lw=0.5)
        ax[0].legend(fontsize=7, loc="upper left")
        fig.tight_layout()
        fig.savefig(a.out / f"{spec}{a.tag}_fr_bestrho_ttff.png", dpi=110)
        plt.close(fig)
    if a.gate and a.gate.exists():
        rows = list(csv.DictReader(a.gate.open()))
        cols = ["spec", "family", "n_sims", "rho_unique", "flat", "max_abs_spearman", "perm_p", "best_feature", "gate_pass"]
        fig, ax = plt.subplots(figsize=(13, 0.4 * len(rows) + 1))
        ax.axis("off")
        t = ax.table(cellText=[[r[c] for c in cols] for r in rows], colLabels=cols, loc="center")
        t.auto_set_font_size(False); t.set_fontsize(8); t.scale(1, 1.3)
        fig.savefig(a.out / "gate_correlation_table.png", dpi=120, bbox_inches="tight")
        plt.close(fig)


if __name__ == "__main__":
    main()
