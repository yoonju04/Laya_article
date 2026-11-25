"""Score v8 campaigns (rules fixed in research/laya_v8_protocol.md before any v8 MATLAB run).

  python -m experiments.laya_v8.score_v8 --v6 V6 --a-dir A --v7-exp3 V7E3 --v8 V8 --out scores.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np

from ..laya_v6.score_direct_edit import CENSOR, a_summary, binom_two_sided, campaign_summary, funnel, load_rows, stats
from ..laya_v7.score_v7 import merge_funnels, pedal_funnel, signal_stats

SPECS = ("AT6b", "AT6c")
SEEDS = range(1, 11)
CONDS = ("U", "A", "L1", "FIXU1", "ADAPTU", "ADAPTS1", "RELU", "RELS1")
PAIRS = [
    ("RELU", "ADAPTU"),      # main: reward effect starting uniform
    ("RELS1", "ADAPTS1"),    # secondary: reward effect starting S1
    ("RELS1", "RELU"),       # secondary: S1 start vs uniform start under ratio reward
    ("ADAPTS1", "ADAPTU"),   # reference from v7
]
PAT = re.compile(r"^(AT6b|AT6c)_(U|L1|FIXU1|ADAPTU|ADAPTS1|RELU|RELS1)_s(\d+)\.jsonl$")


def find_logs(dirs):
    out = {}
    for d in dirs:
        if not Path(d).exists():
            continue
        for p in Path(d).rglob("*.jsonl"):
            m = PAT.match(p.name)
            if m:
                out[(m[1], m[2], int(m[3]))] = p
    return out


def divergence_pair(rows_x, rows_y):
    """Compare executed edit pedals at matching post-init eval_idx up to min(len(rows_x), len(rows_y))."""
    n_shared = min(len(rows_x), len(rows_y))
    first_div = None
    n_edit_shared = 0
    n_diff = 0
    for i in range(12, n_shared):
        rx, ry = rows_x[i], rows_y[i]
        if rx.get("cand_source") == "edit" and ry.get("cand_source") == "edit":
            n_edit_shared += 1
            if rx["edit"]["signal"] != ry["edit"]["signal"]:
                n_diff += 1
                if first_div is None:
                    first_div = rx["eval_idx"]
    return dict(
        first_div_eval=first_div,
        never_diverged=(first_div is None),
        n_shared_evals=n_shared,
        n_edit_shared=n_edit_shared,
        n_diff=n_diff,
        ttff_x=rows_x[-1]["eval_idx"] if rows_x[-1]["robustness"] is not None and rows_x[-1]["robustness"] < 0 else CENSOR,
        ttff_y=rows_y[-1]["eval_idx"] if rows_y[-1]["robustness"] is not None and rows_y[-1]["robustness"] < 0 else CENSOR,
    )


def summarize_divergence(divs):
    fvals = [d["first_div_eval"] for d in divs if d["first_div_eval"] is not None]
    n_edit_tot = sum(d["n_edit_shared"] for d in divs)
    n_diff_tot = sum(d["n_diff"] for d in divs)
    return dict(
        n_campaigns=len(divs),
        n_diverged=len(fvals),
        n_never_diverged=sum(d["never_diverged"] for d in divs),
        first_div_eval_stats=dict(
            n=len(fvals),
            mean=round(float(np.mean(fvals)), 2) if fvals else None,
            median=round(float(np.median(fvals)), 2) if fvals else None,
            min=int(min(fvals)) if fvals else None,
            max=int(max(fvals)) if fvals else None,
        ),
        n_edit_shared=n_edit_tot,
        n_diff_evals=n_diff_tot,
        frac_diff_evals=round(n_diff_tot / n_edit_tot, 4) if n_edit_tot else None,
        per_seed=[dict(seed=i + 1, **d) for i, d in enumerate(divs)],
    )


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--v6", required=True)
    ap.add_argument("--a-dir", required=True)
    ap.add_argument("--v7-exp3", required=True)
    ap.add_argument("--v8", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    logs = find_logs([a.v6, a.v7_exp3, a.v8])
    raw_rows = {}
    S = {}
    for spec in SPECS:
        for seed in SEEDS:
            S[(spec, "A", seed)] = a_summary(a.a_dir, spec, seed)
            for c in CONDS:
                if c != "A" and (spec, c, seed) in logs:
                    rows = load_rows(logs[(spec, c, seed)])
                    raw_rows[(spec, c, seed)] = rows
                    s = campaign_summary(rows)
                    s["funnel"] = funnel(rows)
                    s["signals"] = signal_stats(rows)
                    ep = logs[(spec, c, seed)].with_name(f"{spec}_{c}_s{seed}.edits.jsonl")
                    s["pedal"] = pedal_funnel(rows, load_rows(ep)) if ep.exists() else None
                    S[(spec, c, seed)] = s

    # wall times from campaigns.jsonl when available
    wall_by = {}
    for d in (a.v6, a.v7_exp3, a.v8):
        if not Path(d).exists():
            continue
        for cp in Path(d).rglob("campaigns.jsonl"):
            for r in load_rows(cp):
                wall_by[(r["property"], r["cond"], r["seed"])] = r.get("wall_s", 0.0)

    table, pairs, pedal, sig, div_table = {}, {}, {}, {}, {}
    for spec in SPECS + ("pooled",):
        sp = SPECS if spec == "pooled" else (spec,)
        for c in CONDS:
            ss = [S[(x, c, s)] for x in sp for s in SEEDS if (x, c, s) in S]
            if not ss:
                continue
            opp = [x for x in ss if not x["init_falsified"]]
            ws = [wall_by.get((x, c, s), S[(x, c, s)]["wall_s"] or 0.0) for x in sp for s in SEEDS if (x, c, s) in S]
            table[f"{spec}|{c}"] = dict(
                n=len(ss),
                succ=sum(x["falsified"] for x in ss),
                succ_post_init=sum(x["falsified"] for x in opp),
                opportunities=len(opp),
                ttff_success=stats([x["ttff"] for x in ss if x["falsified"]]),
                ttff_censored=stats([x["ttff_c"] for x in ss]),
                sims=sum(x["sims"] for x in ss),
                sim_s=round(sum(x["sim_s"] for x in ss), 2),
                wall_s=round(sum(ws), 2),
            )
            if c != "A":
                pf = [x["pedal"] for x in ss if x.get("pedal")]
                if pf:
                    pedal[f"{spec}|{c}"] = merge_funnels(pf)
                sig[f"{spec}|{c}"] = {
                    s: dict(n=sum(x["signals"][s]["n"] for x in ss), improved=sum(x["signals"][s]["improved"] for x in ss))
                    for s in ("throttle", "brake")
                }
                fn = [x["funnel"] for x in ss]
                n = sum(f["n_edit"] for f in fn)
                table[f"{spec}|{c}"]["funnel"] = dict(
                    n_edit=n,
                    step2=round(sum(f["step2"] for f in fn) / n, 4) if n else None,
                    step3=round(sum(f["step3"] for f in fn) / n, 4) if n else None,
                )

        for x, y in PAIRS:
            f = sl = t = 0
            divs = []
            for z in sp:
                for s in SEEDS:
                    if (z, x, s) in S and (z, y, s) in S:
                        dx, dy = S[(z, x, s)]["ttff_c"], S[(z, y, s)]["ttff_c"]
                        f += dx < dy; sl += dx > dy; t += dx == dy
                    if (z, x, s) in raw_rows and (z, y, s) in raw_rows:
                        divs.append(divergence_pair(raw_rows[(z, x, s)], raw_rows[(z, y, s)]))
            pairs[f"{spec}|{x}_vs_{y}"] = dict(
                faster=f, slower=sl, tie=t, p=round(binom_two_sided(f, f + sl), 4) if f + sl else None
            )
            if divs:
                div_table[f"{spec}|{x}_vs_{y}"] = summarize_divergence(divs)

    traj = {}
    for spec in SPECS:
        for c in ("ADAPTU", "ADAPTS1", "RELU", "RELS1"):
            fin = []
            for s in SEEDS:
                p = logs.get((spec, c, s))
                if p is None:
                    continue
                fp = p.with_name(f"{spec}_{c}_s{s}.f1traj.jsonl")
                if not fp.exists():
                    continue
                tr = load_rows(fp)
                if tr:
                    last = tr[-1]["f1_after"]
                    fin.append(dict(
                        seed=s, n_edits=len(tr),
                        p0_throttle=last["p0"]["throttle"], p1_throttle=last["p1"]["throttle"],
                        mean_reward=round(float(np.mean([r.get("reward", float(r["improved"])) for r in tr])), 4),
                    ))
            traj[f"{spec}|{c}"] = fin

    out = dict(
        table=table, pairs=pairs, divergence=div_table, pedal=pedal, signal_stats=sig, f1_traj=traj,
        per_campaign={f"{k[0]}|{k[1]}|{k[2]}": {kk: v for kk, v in s.items() if kk not in ("funnel", "pedal", "signals")}
                      for k, s in S.items()},
    )
    Path(a.out).write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(dict(table=table, pairs=pairs), default=float)[:2500])


if __name__ == "__main__":
    main()
