"""v20 R1x batch 2 (user t588u; deviations [18]-[20]). CPU only; no simulation, no GPU, no new Laya inference.
python -m experiments.laya_v20.r1x2_offline -> results/laya_v20/R1x/{basetable_compare.json, r1x2_results.json}
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import numpy as np

from . import r1_offline as O
from . import r1_prep as P
from . import r1x_offline as X
from . import routers as RT
from .routers_x import StochScore

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/laya_v20/R1x"
L0 = ROOT / "results/laya_v6/direct_edit/tables/l0_base_table.jsonl"
L0_SHA = "a51f1500ee328019dded3bfc87b8f02826c5cfffa68e8be2d4c2475e36fa63fb"
SPECS = ("AT6b", "AT6c")


def load_tab(path, sha):
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha
    return {(r["spec"], r["qid"]): r["probabilities"] for r in map(json.loads, open(path))}


def fam_summary(tab, spec):
    """Mean option probability per family and condition (averaged over the family's question cells)."""
    out = {}
    for (sp, qid), pr in tab.items():
        if sp != spec:
            continue
        pred, q = qid.split(".")[:2]
        fam = {"Q1": "F1", "Q2": "F2", "Q3": "F3/Q3", "Q4": "F3/Q4", "Q5": "F3/Q5", "Q6": "F4", "Q7": "F5"}.get(q)
        if fam is None:
            continue
        d = out.setdefault(f"{fam}|{pred}", {})
        d.setdefault("_n", 0); d["_n"] += 1
        for o, v in pr.items():
            d[o] = d.get(o, 0) + v
    return {k: {o: v / d["_n"] for o, v in d.items() if o != "_n"} | {"n_cells": d["_n"]} for k, d in sorted(out.items())}


def replay_x(router_factory, ctxs, camps, seeds, router_idx, stream):
    """r1_offline.replay plus chosen-child improvement max(0, rho_parent - rho_child) (RNG -> state -> seed -> spec)."""
    O.STREAM_REPLAY = stream
    per = O.replay(router_factory, ctxs, camps, seeds, router_idx)
    imp = {}
    for (spec, seed), states in sorted(camps.items()):
        if seed not in seeds:
            continue
        acc = np.zeros(len(states))
        for rep in range(O.N_REP):
            rng = np.random.default_rng(np.random.SeedSequence([stream, O.SPEC_IDX[spec], seed, router_idx, rep]))
            r = router_factory(); r.reset(ctxs[spec], rng)
            for k, s in enumerate(states):
                i = r.route(s)
                acc[k] += max(0.0, s["parent_rho"] - s["rho"][i])
                r.update(i, s["rho"][i])
        per[(spec, seed)]["improvement"] = float((acc / O.N_REP).mean())
    return per


def refs(camps, seeds):
    per = {}
    for (spec, seed), states in sorted(camps.items()):
        if seed not in seeds:
            continue
        ob = [max(0.0, s["parent_rho"] - min(s["rho"])) for s in states]
        un = [np.mean([max(0.0, s["parent_rho"] - x) for x in s["rho"]]) for s in states]
        per[(spec, seed)] = dict(oracle=float(np.mean(ob)), uniform=float(np.mean(un)))
    out = {}
    for k in ("oracle", "uniform"):
        sp = {a: float(np.mean([v[k] for (b, _), v in per.items() if b == a])) for a in SPECS}
        out[k] = dict(per_spec=sp, macro=float(np.mean(list(sp.values()))))
    return out


def agg(per):
    a = O.aggregate(per)
    for sp in SPECS:
        a["per_spec"][sp]["improvement"] = float(np.mean([v["improvement"] for (b, _), v in per.items() if b == sp]))
    a["macro"]["improvement"] = float(np.mean([a["per_spec"][sp]["improvement"] for sp in SPECS]))
    return a


def main():
    d, camps = O.load()
    tabs = d["spec_tables"]
    ctx = {sp: RT.SpecCtx(tabs[sp]) for sp in tabs}
    ctx_flat = {sp: RT.SpecCtx(tabs[sp], flat=True) for sp in tabs}
    m1 = json.load(open(ROOT / "results/laya_v20/R1/r1_models.json"))
    x1 = json.load(open(OUT / "r1x_results.json"))
    eta = m1["eta_star"]

    # ---- [19] base table compare + C-baseLaya
    s1 = load_tab(P.S1_TABLE, P.S1_SHA)
    l0 = load_tab(L0, L0_SHA)
    base_tables = {sp: P.spec_tables(l0, sp) for sp in SPECS}
    cmp_ = {sp: dict(S1=fam_summary(s1, sp), BASE=fam_summary(l0, sp),
                     F1_brake_over_throttle={src: {c: t[(sp, f"{c}.Q1")]["brake"] / t[(sp, f"{c}.Q1")]["throttle"]
                                                   for c in ("p0", "p1")} for src, t in (("S1", s1), ("BASE", l0))},
                     support_L_F1={src: {"throttle": tb["templates"][0]["L"][0], "brake": tb["templates"][8]["L"][0]}
                                   for src, tb in (("S1", tabs[sp]), ("BASE", base_tables[sp]))},
                     prior_m={src: dict(zip(tb["groups"], [tb["prior"][g]["m"] for g in tb["groups"]]))
                              for src, tb in (("S1", tabs[sp]), ("BASE", base_tables[sp]))})
            for sp in SPECS}
    (OUT / "basetable_compare.json").write_text(json.dumps(dict(s1_sha=P.S1_SHA, base_sha=L0_SHA, specs=cmp_), indent=1))
    ctx_base = {sp: RT.SpecCtx(base_tables[sp]) for sp in SPECS}

    # ---- [20] all routers with improvement (R1 rows on 20100 with their indices; R1x rows on 20400)
    gate, gate_m = m1["gate"], m1["gate_time_masked"]
    r1_rows = [
        ("A", lambda: RT.TS(), ctx), ("B", lambda: RT.EXP4(eta=eta), ctx), ("C", lambda: RT.AOS(), ctx),
        ("D", lambda: RT.ComboScore(), ctx), ("E", lambda: RT.Gate(gate), ctx),
        ("F", lambda: RT.LinUCB(m1["F"]["mu"], m1["F"]["sd"]), ctx), ("G", lambda: RT.Ridge(m1["G_full"]), ctx),
        ("U-sim", lambda: RT.Uniform(), ctx), ("A-flat", lambda: RT.TS(), ctx_flat),
        ("B-flat", lambda: RT.EXP4(eta=eta), ctx_flat), ("C-flat", lambda: RT.AOS(), ctx_flat),
        ("D-flat", lambda: RT.ComboScore(), ctx_flat), ("B-fixed", lambda: RT.EXP4(eta=eta, fixed=True), ctx),
        ("B-noJ", lambda: RT.EXP4(eta=eta, rows=("F1", "F2", "F3", "F4", "F5", "U")), ctx),
        ("E-time-masked", lambda: RT.Gate(gate_m, mask_time=True), ctx)]
    res = {}
    for ri, (n, f, cx) in enumerate(r1_rows):
        res[n] = agg(replay_x(f, cx, camps, set(O.EVAL), ri, 20100))

    def fixed(name, scores, idx, stream, cls=RT.FixedScore):
        per = {}
        for sp in SPECS:
            sc = np.array(scores[sp]["score"])
            sub = {k: v for k, v in camps.items() if k[0] == sp}
            per.update(replay_x(lambda sc=sc: cls(sc, name), ctx, sub, set(O.EVAL), idx, stream))
        return agg(per)
    res["SP*"] = fixed("SP*", m1["SPstar"], 50, 20100)
    res["logistic (Laya table only)"] = fixed("logistic", m1["logistic"], 51, 20100)
    # R1x rows (stream 20400, same indices as r1x_offline)
    pri = x1["fits"]["C-SP*_prior"]
    ctx_sp = {}
    for sp in SPECS:
        c = copy.copy(ctx[sp]); c.prior_m = np.array(pri[sp]["m"]); ctx_sp[sp] = c
    res["C-SP*"] = agg(replay_x(lambda: RT.AOS(), ctx_sp, camps, set(O.EVAL), 0, 20400))
    res["C (Laya prior, stream 20400)"] = agg(replay_x(lambda: RT.AOS(), ctx, camps, set(O.EVAL), 1, 20400))
    k = 2
    for nm in ("LR-desc", "LR-desc+Laya"):
        for mode, cls in (("argmax", RT.FixedScore), ("stochastic", StochScore)):
            res[f"{nm} ({mode})"] = fixed(nm, x1["fits"][nm], k, 20400, cls)
            k += 1
    res["C-baseLaya"] = agg(replay_x(lambda: RT.AOS(), ctx_base, camps, set(O.EVAL), 6, 20400))
    rf = refs(camps, set(O.EVAL))

    # reproduction check against committed numbers
    r1c = json.load(open(ROOT / "results/laya_v20/R1/r1_results.json"))["results"]
    chk = {}
    for n in [r[0] for r in r1_rows] + ["SP*"]:
        chk[n] = abs(res[n]["macro"]["mean_rank"] - r1c[n]["macro"]["mean_rank"]) < 1e-12
    chk["logistic"] = abs(res["logistic (Laya table only)"]["macro"]["mean_rank"] - r1c["logistic"]["macro"]["mean_rank"]) < 1e-12
    for n in x1["rows"]:
        nn = {"C (Laya prior, new stream)": "C (Laya prior, stream 20400)",
              "LR-desc (stochastic 0.9softmax+0.1U)": "LR-desc (stochastic)",
              "LR-desc+Laya (stochastic 0.9softmax+0.1U)": "LR-desc+Laya (stochastic)"}.get(n, n)
        chk[nn] = abs(res[nn]["macro"]["mean_rank"] - x1["rows"][n]["macro"]["mean_rank"]) < 1e-12
    out = dict(protocol="research/laya_v20_deviations.md [18]-[20]", rows=res, references=rf, reproduces_committed=chk)
    (OUT / "r1x2_results.json").write_text(json.dumps(out, indent=1))
    print("reproduces:", all(chk.values()), [k for k, v in chk.items() if not v])
    print("refs", json.dumps(rf))
    for n, v in res.items():
        print(f"{n:30s}", " | ".join(f"{sp} {v['per_spec'][sp]['mean_rank']:.3f} {v['per_spec'][sp]['top3']:.3f} {v['per_spec'][sp]['improvement']:.2f}" for sp in SPECS),
              f"| macro {v['macro']['mean_rank']:.3f} {v['macro']['top3']:.3f} {v['macro']['improvement']:.2f}")
    for sp in SPECS:
        print(sp, json.dumps(cmp_[sp]["F1_brake_over_throttle"]), json.dumps(cmp_[sp]["support_L_F1"]))
        print("  prior BASE", {g: round(v, 3) for g, v in cmp_[sp]["prior_m"]["BASE"].items()})


if __name__ == "__main__":
    main()
