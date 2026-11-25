"""Score v7 (rules fixed in research/laya_v7_protocol.md).
  python -m experiments.laya_v7.score_v7 --v6 V6_LANES --a-dir results/laya_v5/arch_ab/main --exp1 D --exp2 D --exp3 D --out scores.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np

from ..laya_v6.score_direct_edit import CENSOR, a_summary, binom_two_sided, campaign_summary, funnel, load_rows, stats

SPECS = ("AT6b", "AT6c")
SEEDS = range(1, 11)
CONDS = ("U", "L0", "L1", "A", "MIXF1", "ADAPTU", "ADAPTS1", "FIXU1")
PAIRS = [("MIXF1", "L1"), ("MIXF1", "U"), ("ADAPTS1", "ADAPTU"), ("ADAPTS1", "L1"), ("ADAPTU", "FIXU1")]
PAT = re.compile(r"^(AT6b|AT6c)_(U|L0|L1|MIXF1|ADAPTU|ADAPTS1|FIXU1)_s(\d+)\.jsonl$")


def find_logs(dirs):
    out = {}
    for d in dirs:
        for p in Path(d).rglob("*.jsonl"):
            m = PAT.match(p.name)
            if m:
                out[(m[1], m[2], int(m[3]))] = p
    return out


def pedal_funnel(rows, elog):
    E = [r for r in rows if r.get("cand_source") == "edit"]
    th = lambda xs: (round(float(np.mean([x == "throttle" for x in xs])), 4), len(xs)) if xs else (None, 0)
    a = [r["edit"]["probs"][f"{r['edit']['predicate']}.Q1"]["dist"]["throttle"] for r in E]
    return dict(
        a_f1_prob=(round(float(np.mean(a)), 4), len(a)) if a else (None, 0),
        b_attempts=th([e["signal"] for e in elog]),
        c_effective=th([e["signal"] for e in elog if e["effective"]]),
        d_executed=th([r["edit"]["signal"] for r in E]),          # simulated edits
        accepted_built=th([e["signal"] for e in elog if e["reason"] is None]),
        rejects={s: {k: sum(e["signal"] == s and e["reason"] == k for e in elog) for k in ("no_effective_change", "duplicate")}
                 for s in ("throttle", "brake")},
        n_fallback=sum(r.get("cand_source") == "fallback_sobol" for r in rows))


def merge_funnels(fs):
    out = {}
    for k in ("a_f1_prob", "b_attempts", "c_effective", "d_executed"):
        n = sum(f[k][1] for f in fs)
        out[k] = (round(sum((f[k][0] or 0) * f[k][1] for f in fs) / n, 4) if n else None, n)
    out["rejects"] = {s: {k: sum(f["rejects"][s][k] for f in fs) for k in ("no_effective_change", "duplicate")}
                      for s in ("throttle", "brake")}
    out["n_fallback"] = sum(f["n_fallback"] for f in fs)
    stages = ["a_f1_prob", "b_attempts", "c_effective", "d_executed"]
    out["divergence_stage"] = next((stages[i] for i in range(1, 4)
                                    if out[stages[i]][0] is not None and out[stages[i - 1]][0] is not None
                                    and abs(out[stages[i]][0] - out[stages[i - 1]][0]) > 0.05), "none(>5pt)")
    return out


def signal_stats(rows):
    E = [r for r in rows if r.get("cand_source") == "edit"]
    o = {}
    for s in ("throttle", "brake"):
        xs = [r for r in E if r["edit"]["signal"] == s]
        imp = [r["robustness"] is not None and r["robustness"] < r["parent_robustness"] for r in xs]
        o[s] = dict(n=len(xs), improved=int(sum(imp)), rate=round(float(np.mean(imp)), 4) if xs else None)
    return o


def score_exp2(d):
    parents = []
    for spec in SPECS:
        for seed in SEEDS:
            pp = Path(d) / f"{spec}_s{seed}.plan.json"
            rp = Path(d) / f"{spec}_s{seed}.results.jsonl"
            if not pp.exists() or not rp.exists():
                continue
            plan = json.loads(pp.read_text())
            res = {r["cand"]: r for r in load_rows(rp)}
            V = [c for c in plan["candidates"] if c["status"] == "valid"]
            imp = {c["cand"]: res[c["cand"]]["improvement"] for c in V}
            impv = {k: (v if v is not None else -np.inf) for k, v in imp.items()}
            improving = [k for k, v in impv.items() if v > 0]
            w = {c["cand"]: c["s1_weight"] for c in V}
            fin = {k: v for k, v in imp.items() if v is not None}
            s1_mass = sum(w[k] for k in improving)
            share = len(improving) / len(V)
            cls = "C" if not improving else ("A" if s1_mass < share else "B")
            best = max(V, key=lambda c: impv[c["cand"]])
            parents.append(dict(
                spec=spec, seed=seed, parent_k=plan["parent_k"], parent_rho=plan["parent_rho"], delta=plan["delta"],
                n_valid=len(V), n_uneditable=plan["n_uneditable"], n_duplicate=plan["n_duplicate"],
                n_improving=len(improving), any_improved=bool(improving),
                any_falsified=any(res[c["cand"]]["falsified"] for c in V),
                best_improvement=impv[best["cand"]],
                best_cand=dict(signal=best["signal"], scale=best["scale"], location=best["location"],
                               statistic=best["statistic"], direction=best["direction"], s1_weight=best["s1_weight"]),
                s1_expected_improvement=sum(w[k] * fin[k] for k in fin) / sum(w[k] for k in fin) if fin else None,
                uniform_expected_improvement=float(np.mean(list(fin.values()))) if fin else None,
                s1_draw=plan["s1_draw"], s1_draw_improvement=imp.get(plan["s1_draw"]),
                s1_mass_on_improving=round(s1_mass, 4), uniform_share_improving=round(share, 4), cls=cls,
                s1_throttle_mass=round(sum(c["s1_weight"] for c in V if c["signal"] == "throttle"), 4),
                improving_by_signal={s: sum(1 for c in V if c["cand"] in improving and c["signal"] == s)
                                     for s in ("throttle", "brake")},
                mean_imp_by_signal={s: float(np.mean([fin[c["cand"]] for c in V if c["signal"] == s and c["cand"] in fin]))
                                    for s in ("throttle", "brake")},
                cands=[dict(cand=c["cand"], signal=c["signal"], scale=c["scale"], location=c["location"],
                            statistic=c["statistic"], direction=c["direction"], s1_weight=round(c["s1_weight"], 4),
                            rho=res[c["cand"]]["robustness"], improvement=imp[c["cand"]],
                            margins=res[c["cand"]]["margins"], falsified=res[c["cand"]]["falsified"],
                            off_window=c["off_window"]) for c in V]))
    done = [json.loads(p.read_text()) for p in Path(d).glob("*.done")]
    cost = dict(candidate_sims=sum(x["n_candidate_sims"] for x in done), extra_init_sims=sum(x["n_extra_init"] for x in done),
                wall_s=round(sum(x["wall_s"] for x in done), 1))
    return parents, cost


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--v6", required=True)
    ap.add_argument("--a-dir", required=True)
    ap.add_argument("--exp1", required=True)
    ap.add_argument("--exp2", required=True)
    ap.add_argument("--exp3", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    logs = find_logs([a.v6, a.exp1, a.exp3])
    S = {}
    for spec in SPECS:
        for seed in SEEDS:
            S[(spec, "A", seed)] = a_summary(a.a_dir, spec, seed)
            for c in CONDS:
                if c != "A" and (spec, c, seed) in logs:
                    rows = load_rows(logs[(spec, c, seed)])
                    s = campaign_summary(rows)
                    s["funnel"] = funnel(rows)
                    s["signals"] = signal_stats(rows)
                    ep = logs[(spec, c, seed)].with_name(f"{spec}_{c}_s{seed}.edits.jsonl")
                    s["pedal"] = pedal_funnel(rows, load_rows(ep)) if ep.exists() else None
                    S[(spec, c, seed)] = s
    table, pairs, pedal, sig = {}, {}, {}, {}
    for spec in SPECS + ("pooled",):
        sp = SPECS if spec == "pooled" else (spec,)
        for c in CONDS:
            ss = [S[(x, c, s)] for x in sp for s in SEEDS if (x, c, s) in S]
            if not ss:
                continue
            opp = [x for x in ss if not x["init_falsified"]]
            table[f"{spec}|{c}"] = dict(n=len(ss), succ=sum(x["falsified"] for x in ss),
                                        succ_post_init=sum(x["falsified"] for x in opp), opportunities=len(opp),
                                        ttff_success=stats([x["ttff"] for x in ss if x["falsified"]]),
                                        ttff_censored=stats([x["ttff_c"] for x in ss]),
                                        sims=sum(x["sims"] for x in ss))
            if c != "A":
                pf = [x["pedal"] for x in ss if x.get("pedal")]
                if pf:
                    pedal[f"{spec}|{c}"] = merge_funnels(pf)
                sig[f"{spec}|{c}"] = {s: dict(n=sum(x["signals"][s]["n"] for x in ss),
                                              improved=sum(x["signals"][s]["improved"] for x in ss)) for s in ("throttle", "brake")}
                fn = [x["funnel"] for x in ss]
                n = sum(f["n_edit"] for f in fn)
                table[f"{spec}|{c}"]["funnel"] = dict(n_edit=n, step2=round(sum(f["step2"] for f in fn) / n, 4) if n else None,
                                                      step3=round(sum(f["step3"] for f in fn) / n, 4) if n else None)
        for x, y in PAIRS:
            f = sl = t = 0
            for s in SEEDS:
                for z in sp:
                    if (z, x, s) in S and (z, y, s) in S:
                        dx, dy = S[(z, x, s)]["ttff_c"], S[(z, y, s)]["ttff_c"]
                        f += dx < dy; sl += dx > dy; t += dx == dy
            pairs[f"{spec}|{x}_vs_{y}"] = dict(faster=f, slower=sl, tie=t, p=round(binom_two_sided(f, f + sl), 4) if f + sl else None)
    # exp3 F1 trajectories
    traj = {}
    for spec in SPECS:
        for c in ("ADAPTU", "ADAPTS1"):
            fin = []
            for s in SEEDS:
                p = logs.get((spec, c, s))
                if p is None:
                    continue
                tr = load_rows(p.with_name(f"{spec}_{c}_s{s}.f1traj.jsonl"))
                if tr:
                    last = tr[-1]["f1_after"]
                    fin.append(dict(seed=s, n_edits=len(tr), p0_throttle=last["p0"]["throttle"], p1_throttle=last["p1"]["throttle"],
                                    p_throttle_at={k: (tr[min(k, len(tr)) - 1]["f1_after"]) for k in (10, 40, 88)}))
            traj[f"{spec}|{c}"] = fin
    e2, e2cost = score_exp2(a.exp2)
    out = dict(table=table, pairs=pairs, pedal=pedal, signal_stats=sig, f1_traj=traj, exp2=e2, exp2_cost=e2cost,
               per_campaign={f"{k[0]}|{k[1]}|{k[2]}": {kk: v for kk, v in s.items() if kk not in ("funnel", "pedal", "signals")}
                             for k, s in S.items()})
    Path(a.out).write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(dict(table=table, pairs=pairs), default=float)[:3000])


if __name__ == "__main__":
    main()
