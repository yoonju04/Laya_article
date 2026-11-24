"""Trajectory-direction check of the S1 input editor on real ARCH inputs (no simulation; user t473u step 3).
Bases = the shared 12-point initial design (methods_v2.init_design) of seeds 1-3 per spec + 4 corner bases
(all-0, all-1, all-0.5, throttle-1/brake-0). For every (signal, 15 windows, 4 statistics, direction +/-) and
delta = 0.2 the edit is applied and the target statistic is measured on the FINAL simulator input
(arch.input_table: clip -> PCHIP -> 0.05 s), and cross-checked with the label feature extractor (v4_features).
  python -m experiments.laya_v5.edit_direction_check OUT.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict

import numpy as np

from ..laya_ft import questions as QR
from ..laya_ft.laya_labels import SCALES, STATS
from ..sf import arch, v4_features
from ..sf.methods_v2 import init_design
from .router_arch import apply_edit, check_edit

SPECS = ["AT6b", "AT6c", "CC4", "CC5"]


def bases(spec):
    d = arch.dims(spec)
    B = [u for s in (1, 2, 3) for u in init_design(d, s)]
    k0 = arch.MODELS_I1[arch.SPECS[spec]["model"]]["signals"][0][3]
    tb = np.zeros(d); tb[:k0] = 1.0
    return B + [np.zeros(d), np.ones(d), np.full(d, 0.5), tb]


def main(out):
    res = {}
    for spec in SPECS:
        m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
        T = m["T"]
        cnt = defaultdict(Counter)
        agree = Counter()
        examples = []
        for bi, u0 in enumerate(bases(spec)):
            F0 = v4_features.map_features(m["signals"], T, u0[None])[0]
            for j, (name, *_r) in enumerate(m["signals"]):
                for n in SCALES:
                    for loc in range(1, n + 1):
                        a, b = QR.window(T, n, loc)
                        widx = n - 1 + loc - 1
                        for st in STATS:
                            for s in (1, -1):
                                c = dict(signal_index=j, window=(a, b), statistic=st, direction=s)
                                u1 = apply_edit(spec, u0, c, 0.2)
                                chk = check_edit(spec, u0, u1, c)
                                F1 = v4_features.map_features(m["signals"], T, u1[None])[0]
                                col = j * 60 + widx * 4 + STATS.index(st)
                                fmove = s * (F1[col] - F0[col])
                                agree["agree" if ((chk["moved"] > 0) == (fmove > 0) or (abs(chk["moved"]) < 1e-9 and abs(fmove) < 1e-9)) else "disagree"] += 1
                                kind = "corner" if bi >= 36 else "sobol"
                                cnt[(kind, st)]["effective" if chk["effective"] else
                                                ("wrong_direction" if chk["moved"] < -1e-9 else "no_change")] += 1
                                if bi == 0 and n == 2 and loc == 1 and st == "mean" and j == 0:
                                    examples.append(dict(base="init seed1 #0", signal=name, window=[a, b], stat=st,
                                                         direction=s, before=round(chk["stat_before"], 4),
                                                         after=round(chk["stat_after"], 4)))
        res[spec] = dict(n_bases=len(bases(spec)),
                         by_kind_stat={f"{k}|{st}": dict(v) for (k, st), v in sorted(cnt.items())},
                         input_table_vs_feature_extractor_sign_agreement=dict(agree),
                         example_first_half_mean_throttle=examples)
    json.dump(res, open(out, "w"), indent=1)
    return res


if __name__ == "__main__":
    r = main(sys.argv[1])
    for spec, v in r.items():
        print(spec, v["input_table_vs_feature_extractor_sign_agreement"], v["example_first_half_mean_throttle"])
        for k, c in v["by_kind_stat"].items():
            print("  ", k, c)
