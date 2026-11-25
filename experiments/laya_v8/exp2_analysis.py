"""Pre-run diagnostic on v7 EXP2 (20 parents x 16 candidates = 320):
1(a) 4 parents with falsifying candidates: k, edits, uniform k/16, summed S1 weight.
1(b) All 20 parents per pedal: improving fraction, mean improvement (incl. worsening), best improvement,
     more-frequent vs largest-improvement pedal mismatches and ties.
Diagnostic only; outputs are never read by run_campaigns.py or router_v8.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def analyze(scores_path: str | Path) -> dict:
    d = json.loads(Path(scores_path).read_text())
    exp2 = d["exp2"]
    fals_parents = []
    for p in exp2:
        fals = [c for c in p["cands"] if c["falsified"]]
        if fals:
            fals_parents.append(dict(
                spec=p["spec"], seed=p["seed"], parent_k=p["parent_k"], parent_rho=p["parent_rho"],
                k=len(fals), uniform_prob=len(fals) / len(p["cands"]),
                s1_prob_sum=round(float(sum(c["s1_weight"] for c in fals)), 6),
                falsifying_cands=[dict(
                    cand=c["cand"], signal=c["signal"], scale=c["scale"], location=c["location"],
                    statistic=c["statistic"], direction=c["direction"],
                    s1_weight=c["s1_weight"], rho=c["rho"], improvement=c["improvement"],
                ) for c in fals],
            ))
    per_parent = []
    diff_strict = tie_freq = tie_best = agree = 0
    for p in exp2:
        by = {}
        for sig in ("throttle", "brake"):
            cs = [c for c in p["cands"] if c["signal"] == sig]
            imps = [c["improvement"] for c in cs]
            by[sig] = dict(
                n=len(cs),
                n_improving=sum(x > 0 for x in imps),
                improving_frac=round(sum(x > 0 for x in imps) / len(cs), 4),
                mean_imp=round(float(np.mean(imps)), 4),
                best_imp=round(float(max(imps)), 4),
            )
        tf, bf = by["throttle"]["improving_frac"], by["brake"]["improving_frac"]
        tb, bb = by["throttle"]["best_imp"], by["brake"]["best_imp"]
        more_freq = "tie" if tf == bf else ("throttle" if tf > bf else "brake")
        largest = "tie" if tb == bb else ("throttle" if tb > bb else "brake")
        if more_freq == "tie":
            tie_freq += 1
        if largest == "tie":
            tie_best += 1
        if more_freq != "tie" and largest != "tie":
            if more_freq != largest:
                diff_strict += 1
            else:
                agree += 1
        per_parent.append(dict(
            spec=p["spec"], seed=p["seed"], parent_k=p["parent_k"], parent_rho=p["parent_rho"],
            throttle=by["throttle"], brake=by["brake"],
            more_freq_pedal=more_freq, largest_imp_pedal=largest,
            strictly_different=(more_freq != "tie" and largest != "tie" and more_freq != largest),
        ))
    return dict(
        n_parents=len(exp2),
        falsifying_parents=fals_parents,
        per_parent=per_parent,
        summary=dict(strictly_different=diff_strict, agree=agree, tie_freq=tie_freq, tie_best=tie_best),
    )


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--v7-scores", default="results/laya_v7/scores.json")
    ap.add_argument("--out", default="results/laya_v8/exp2_analysis.json")
    a = ap.parse_args(argv)
    out = analyze(a.v7_scores)
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps(out["summary"]))


if __name__ == "__main__":
    main()
