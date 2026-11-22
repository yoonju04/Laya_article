"""Z6 heatmaps of the Laya feature-map prior u_norm (rows: 15 windows; cols: signal x filter)."""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = Path("results/v4/laya_prior"); OUT = Path("results/v4/figures"); OUT.mkdir(parents=True, exist_ok=True)
CONDS = [("", "original"), ("_thr", "threshold-changed"), ("_ren", "name-hidden")]
for mode in sys.argv[1:] or ["names", "v2ctx"]:
    fig, axs = plt.subplots(2, 3, figsize=(15, 10), constrained_layout=True)
    for i, base in enumerate(["AT6b", "AT6c"]):
        for j, (suf, lab) in enumerate(CONDS):
            ax = axs[i, j]; f = D / f"{base}{suf}.{mode}.prior.json"
            if not f.exists():
                ax.set_axis_off(); ax.set_title(f"{base}{suf}: missing"); continue
            r = json.loads(f.read_text()); u = np.array(r["u_norm"])          # (sig, win, filt)
            M = np.concatenate([u[s] for s in range(u.shape[0])], axis=1)      # (15, sig*4)
            im = ax.imshow(M, aspect="auto", cmap="viridis", vmin=0, vmax=1)
            ax.set_xticks(range(M.shape[1]), [f"{s}\n{fl}" for s in r["signals"] for fl in r["filters"]], fontsize=7)
            ax.set_yticks(range(15), [f"[{a:g},{b:g}]" for a, b in r["windows"]], fontsize=7)
            ax.axvline(len(r["filters"]) - 0.5, color="w", lw=1)
            for k in (0.5, 2.5, 6.5):
                ax.axhline(k, color="w", lw=0.5, ls=":")
            ax.set_title(f"{base}{suf} ({lab})  max/mean={r['max_over_mean']:.2f}\n"
                         + "; ".join(p["text"] for p in r["perspectives"]), fontsize=9)
    fig.colorbar(im, ax=axs, shrink=0.6, label="u / max(u)")
    fig.suptitle(f"v4 Z6 Laya feature-map prior, input mode = {mode}")
    fig.savefig(OUT / f"z6_laya_prior_{mode}.png", dpi=110); print(OUT / f"z6_laya_prior_{mode}.png")
