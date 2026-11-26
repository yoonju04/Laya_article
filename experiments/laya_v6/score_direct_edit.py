"""Score the v6 direct-edit campaigns (rules fixed in research/laya_v6_direct_edit_prereg.md before any run).

  python -m experiments.laya_v6.score_direct_edit RESULTS_DIR [--a-dir results/laya_v5/arch_ab/main] [--out scores.json]
RESULTS_DIR is searched recursively for <spec>_<cond>_s<seed>.jsonl campaign logs (lane sub-directories).
Exploratory dev results: AT6b / AT6c were used during development; 10 seeds; no equivalence or generalisation claims.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np

SPECS = ("AT6b", "AT6c")
CONDS = ("U", "L0", "L1")
SEEDS = range(1, 11)
CENSOR = 101
PAIRS = [("L0", "U"), ("L1", "L0"), ("L1", "U"), ("U", "A"), ("L0", "A"), ("L1", "A")]
PAT = re.compile(r"^(AT6b|AT6c)_(U|L0|L1)_s(\d+)\.jsonl$")


def load_rows(p):
    return [json.loads(l) for l in open(p)]


def campaign_summary(rows, budget=100):
    fals = bool(rows) and rows[-1]["robustness"] is not None and rows[-1]["robustness"] < 0
    n = len(rows)
    return dict(falsified=fals, ttff=n if fals else None, ttff_c=n if fals else CENSOR, sims=n,
                init_falsified=bool(fals and n <= 12),
                sim_s=sum((r.get("sim_s") or 0) for r in rows if not r.get("duplicate")),
                wall_s=rows[-1].get("t_wall") if rows else 0.0)


def binom_two_sided(k, n):
    if n == 0:
        return float("nan")
    from math import comb
    lo = min(k, n - k)
    p = sum(comb(n, i) for i in range(0, lo + 1)) / 2 ** n * 2
    return min(1.0, p)


def funnel(rows):
    by = {r["eval_idx"]: r for r in rows}
    E = [r for r in rows if r.get("cand_source") == "edit"]
    out = dict(n_edit=len(E), step1=0, step2=0, step2_tie=0, step2_unknown=0, step3=0, step3_tie=0,
               step1_and_2=0, step2_and_3=0, not2_and_3=0, falsified=0)
    for r in E:
        s1 = r["moved"] >= r["eps"]
        out["step1"] += s1
        pm, cm = r.get("parent_margins"), r.get("margins")
        a = r["edit"]["predicate"]
        s2 = None
        if pm and cm:
            d = cm[a] - pm[a]
            if d == 0:
                out["step2_tie"] += 1; s2 = False
            else:
                s2 = (d < 0) if r["edit"]["role"] == "violate" else (d > 0)
        else:
            out["step2_unknown"] += 1
        rp, rc = r.get("parent_robustness"), r.get("robustness")
        s3 = rp is not None and rc is not None and rc < rp
        if rp is not None and rc is not None and rc == rp:
            out["step3_tie"] += 1
        out["step2"] += bool(s2)
        out["step3"] += s3
        out["step1_and_2"] += bool(s1 and s2)
        out["step2_and_3"] += bool(s2 and s3)
        out["not2_and_3"] += bool((s2 is False) and s3)
        out["falsified"] += bool(rc is not None and rc < 0)
    return out


def a_summary(a_dir, spec, seed):
    rows = load_rows(Path(a_dir) / spec / f"{spec}_A_s{seed}.jsonl")
    s = campaign_summary(rows)
    acq = {}
    for r in rows:
        if r.get("round", 0) > 0 and r.get("acq_s") is not None:
            acq[r["round"]] = r["acq_s"]
    s["search_s"] = float(sum(acq.values()))
    return s


def stats(v):
    v = [x for x in v if x is not None]
    return dict(n=len(v), mean=round(float(np.mean(v)), 2) if v else None,
                median=round(float(np.median(v)), 2) if v else None)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--a-dir", default="results/laya_v5/arch_ab/main")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    camp, fun, logs = {}, {}, {}
    for p in sorted(Path(a.results).rglob("*.jsonl")):
        m = PAT.match(p.name)
        if not m:
            continue
        spec, cond, seed = m.group(1), m.group(2), int(m.group(3))
        if not (p.parent / f"{spec}_{cond}_s{seed}.done").exists():
            continue
        key = (spec, cond, seed)
        assert key not in camp, f"duplicate campaign {key}: {p}"
        rows = load_rows(p)
        s = campaign_summary(rows)
        rounds = {}
        for r in rows:
            if r.get("round", 0) > 0 and r.get("search_s_round") is not None:
                rounds[r["round"]] = r["search_s_round"]
        s["search_s"] = float(sum(rounds.values()))
        s["n_fallback"] = sum(r.get("cand_source") == "fallback_sobol" for r in rows)
        s["n_invalid"] = sum(r["status"] != "valid" for r in rows)
        s["table_sha"] = rows[0].get("table_sha")
        camp[key] = s
        fun[key] = funnel(rows)
        logs[key] = rows
    for spec in SPECS:
        for seed in SEEDS:
            camp[(spec, "A", seed)] = a_summary(a.a_dir, spec, seed)
    missing = [(s, c, k) for s in SPECS for c in CONDS for k in SEEDS if (s, c, k) not in camp]
    res = dict(missing=missing, per_spec={}, pairs={}, funnel={}, cases={})
    for spec in SPECS:
        res["per_spec"][spec] = {}
        for c in CONDS + ("A",):
            C = [camp[(spec, c, k)] for k in SEEDS if (spec, c, k) in camp]
            res["per_spec"][spec][c] = dict(
                n_campaigns=len(C), FR=sum(x["falsified"] for x in C),
                init_falsified=sum(x["init_falsified"] for x in C),
                ttff_success_only=stats([x["ttff"] for x in C]),
                ttff_censored101=stats([x["ttff_c"] for x in C]),
                ttff_per_seed={k: camp[(spec, c, k)]["ttff_c"] for k in SEEDS if (spec, c, k) in camp},
                sims_total=sum(x["sims"] for x in C),
                sim_s=round(sum(x["sim_s"] for x in C), 1),
                search_s=round(sum(x["search_s"] for x in C), 2),
                wall_s=round(sum((x["wall_s"] or 0) for x in C), 1),
                n_fallback=sum(x.get("n_fallback", 0) for x in C),
                n_invalid=sum(x.get("n_invalid", 0) for x in C))
    for x, y in PAIRS:
        tot = dict(faster=0, slower=0, ties=0, ties_both_censored=0, ties_init=0)
        for spec in SPECS:
            d = dict(faster=0, slower=0, ties=0, ties_both_censored=0, ties_init=0)
            for k in SEEDS:
                if (spec, x, k) not in camp or (spec, y, k) not in camp:
                    continue
                tx, ty = camp[(spec, x, k)]["ttff_c"], camp[(spec, y, k)]["ttff_c"]
                if tx < ty:
                    d["faster"] += 1
                elif tx > ty:
                    d["slower"] += 1
                else:
                    d["ties"] += 1
                    d["ties_both_censored"] += tx == CENSOR
                    d["ties_init"] += tx <= 12
            d["sign_test_p_exploratory"] = binom_two_sided(d["faster"], d["faster"] + d["slower"])
            res["pairs"][f"{x}_vs_{y}|{spec}"] = d
            for kk in tot:
                tot[kk] += d[kk]
        tot["sign_test_p_exploratory"] = binom_two_sided(tot["faster"], tot["faster"] + tot["slower"])
        res["pairs"][f"{x}_vs_{y}|pooled"] = tot
    for spec in SPECS:
        for c in CONDS:
            agg = {}
            for k in SEEDS:
                f = fun.get((spec, c, k))
                if f:
                    for kk, v in f.items():
                        agg[kk] = agg.get(kk, 0) + v
            res["funnel"][f"{spec}|{c}"] = agg
    # traced cases: one falsifying edit (success) and one edit that failed step 2, preferring L0, then L1, then U
    for c in ("L0", "L1", "U"):
        for (spec, cc, k), rows in sorted(logs.items()):
            if cc != c:
                continue
            last = rows[-1]
            if "succ" not in res["cases"] and last.get("cand_source") == "edit" and last["robustness"] < 0:
                res["cases"]["succ"] = dict(spec=spec, cond=c, seed=k, row=_case(last))
            if "fail" not in res["cases"]:
                for r in rows:
                    if r.get("cand_source") == "edit" and r.get("parent_margins") and r.get("margins"):
                        a_ = r["edit"]["predicate"]
                        d = r["margins"][a_] - r["parent_margins"][a_]
                        ok2 = (d < 0) if r["edit"]["role"] == "violate" else (d > 0)
                        if not ok2:
                            res["cases"]["fail"] = dict(spec=spec, cond=c, seed=k, row=_case(r)); break
    txt = json.dumps(res, indent=1, default=float)
    if a.out:
        Path(a.out).write_text(txt)
    print(txt)


def _case(r):
    e = r["edit"]
    return dict(eval_idx=r["eval_idx"], round=r["round"], parent_eval_idx=r["parent_eval_idx"],
                question_probabilities=e["probs"], chosen=dict(condition=e["predicate"], role=e["role"],
                                                               signal=e["signal"], scale=e["scale"],
                                                               location=e["location"], window=e["window"],
                                                               statistic=e["statistic"], direction=e["direction"],
                                                               p_increase=e["p_increase"]),
                delta=r["delta"], stat_before=r["stat_before"], stat_after=r["stat_after"],
                parent_margins=r["parent_margins"], child_margins=r["margins"],
                parent_rho=r["parent_robustness"], child_rho=r["robustness"])


if __name__ == "__main__":
    main()
