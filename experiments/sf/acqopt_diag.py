"""Per-campaign / per-arm diagnostics of v3-acqopt logs (optimiser behaviour only; no outcome statistics).
  python -m experiments.sf.acqopt_diag <raw dir> [--out csv]"""
from __future__ import annotations

import argparse
import collections
import csv
import glob
import json
import os

import numpy as np


def campaign(path):
    rows = [json.loads(l) for l in open(path)]
    sel = [r for r in rows if r.get("origin")]
    rounds = collections.defaultdict(list)
    for r in sel:
        rounds[r["round"]].append(r)
    rt = [sum(x["acq_opt_s"] for x in v) + v[0].get("fit_s", 0) for v in rounds.values()]
    org = collections.Counter(r["origin"] for r in sel)
    src = collections.Counter(r["start_source"].split(":")[-1] for r in sel)
    return dict(file=os.path.basename(path), spec=rows[0]["property"], method=rows[0]["method"], seed=rows[0]["seed"],
                n_evals=len(rows), n_picks=len(sel), n_rounds=len(rounds),
                acq_s_per_round_mean=round(float(np.mean(rt)), 2) if rt else None,
                acq_s_per_pick_mean=round(float(np.mean([r["acq_opt_s"] for r in sel])), 3) if sel else None,
                frac_picks_improved_over_pool=round(float(np.mean([r["improved_over_pool"] for r in sel])), 3) if sel else None,
                frac_rounds_first_pick_improved=round(float(np.mean([v[0]["improved_over_pool"] for v in rounds.values()])), 3) if rounds else None,
                boundary_frac_mean=round(float(np.mean([r["boundary_frac"] for r in sel])), 3) if sel else None,
                fallbacks=sum(r["fallback"] for r in sel), dedup_skips=sum(r["dedup_skipped"] for r in sel),
                lbfgs_nit_mean=round(float(np.mean([r["lbfgs_nit"] for r in sel])), 1) if sel else None,
                lbfgs_warn_nonzero=sum(r["lbfgs_warn"] != 0 for r in sel),
                origin_refined=org["refined"], origin_fallback=org["fallback"], origin_pool_start=org["pool_start"],
                origin_sobol_start=org["sobol_start"], src_sobol_start=src["sobol_start"], src_pool_sobol=src["sobol"],
                src_pool_extreme=src["extreme"], src_pool_local=src["local"],
                invalid=sum(r.get("status") != "valid" for r in rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--out")
    a = ap.parse_args()
    out = [campaign(p) for p in sorted(glob.glob(os.path.join(a.raw, "*", "*_s*.jsonl")))]
    if a.out and out:
        with open(a.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    for r in out:
        print({k: r[k] for k in ("spec", "method", "seed", "n_evals", "acq_s_per_round_mean", "frac_picks_improved_over_pool",
                                 "boundary_frac_mean", "fallbacks", "dedup_skips", "lbfgs_warn_nonzero", "origin_refined",
                                 "origin_pool_start", "origin_sobol_start", "src_sobol_start", "src_pool_sobol",
                                 "src_pool_extreme", "src_pool_local", "invalid")})


if __name__ == "__main__":
    main()
