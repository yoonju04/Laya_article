"""Figures for the anti-windup pilot (runs in /workspace/.venv-plot)."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

d = Path(sys.argv[1]); S = json.loads((d / "summary.json").read_text()); A = np.load(d / "traces.npz")
t = np.arange(5001) * 0.01
models = sys.argv[2:] or ["syn_00209", "syn_00223", "syn_00380", "syn_00373"]
fig, ax = plt.subplots(len(models), 2, figsize=(12, 2.6 * len(models)), sharex=True)
for i, m in enumerate(models):
    for j, var in enumerate(("masked", "antiwindup")):
        a = ax[i, j]; k = 0                                   # example run index 1 (brake identically 0)
        a.plot(t, A[f"{m}|{var}|driver"][k], label="driver throttle", lw=1.2)
        a.plot(t, A[f"{m}|{var}|cmd"][k], label="cruise command", lw=1.2)
        a.plot(t, A[f"{m}|{var}|eng"][k], "k--", label="engine input = max", lw=0.9)
        a2 = a.twinx(); a2.plot(t, A[f"{m}|{var}|speed"][k], color="tab:green", alpha=0.5, lw=1); a2.set_ylabel("speed mph", color="tab:green")
        r = S[m][var]
        a.set_title(f"{m} {var}: driver passes {100*r['pass_fraction_brake_off']:.0f}% of time (brake-off runs)", fontsize=9)
        a.set_ylim(-5, 105); a.set_ylabel("throttle %")
        if i == 0 and j == 0:
            a.legend(fontsize=7, loc="lower right")
for a in ax[-1]:
    a.set_xlabel("time s")
fig.tight_layout(); fig.savefig(d / "traces.png", dpi=110)

ms = list(S)
fig, ax = plt.subplots(1, 2, figsize=(13, 4))
x = np.arange(len(ms))
for j, (key, lab) in enumerate((("pass_fraction_brake_off", "fraction of time driver input reaches engine (brake-off runs)"),
                                ("speed_range_of_mean_brake_off", "throttle effect: range of run-mean speed, mph (brake-off runs)"))):
    ax[j].bar(x - 0.2, [S[m]["masked"][key] for m in ms], 0.4, label="masked (v1)")
    ax[j].bar(x + 0.2, [S[m]["antiwindup"][key] for m in ms], 0.4, label="anti-windup")
    ax[j].set_xticks(x); ax[j].set_xticklabels([m[4:] for m in ms], rotation=60, fontsize=8); ax[j].set_title(lab, fontsize=9)
ax[0].legend(fontsize=8)
fig.tight_layout(); fig.savefig(d / "summary.png", dpi=110)
print("ok")
