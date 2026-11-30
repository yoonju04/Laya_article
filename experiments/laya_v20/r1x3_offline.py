"""v20 R1x batch 3 (user t590u; deviations [21]-[22]). CPU only; no simulation, no GPU.
python -m experiments.laya_v20.r1x3_offline -> results/laya_v20/R1x/r1x3_capture.{json,md}, results/laya_v20/R2/cbase_frozen.json
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import numpy as np

from . import r1_offline as O
from . import r1_prep as P
from . import r1x2_offline as X2
from . import routers as RT
from .routers_x import StochScore

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/laya_v20/R1x"
SPECS = ("AT6b", "AT6c")


def replay_cap(factory, ctxs, camps, seeds, idx, stream):
    O.STREAM_REPLAY = stream
    per, pooled = {}, {sp: [] for sp in SPECS}
    for (spec, seed), states in sorted(camps.items()):
        if seed not in seeds:
            continue
        rank = np.zeros(len(states)); cap = np.zeros(len(states)); imp = np.zeros(len(states))
        elig = np.array([s["parent_rho"] - min(s["rho"]) > 0 for s in states])
        for rep in range(O.N_REP):
            rng = np.random.default_rng(np.random.SeedSequence([stream, O.SPEC_IDX[spec], seed, idx, rep]))
            r = factory(); r.reset(ctxs[spec], rng)
            for k, s in enumerate(states):
                i = r.route(s)
                rank[k] += O.rank_scores(s["rho"], i)[0]
                im = max(0.0, s["parent_rho"] - s["rho"][i]); imp[k] += im
                pooled[spec].append(im)
                if elig[k]:
                    cap[k] += im / (s["parent_rho"] - min(s["rho"]))
                r.update(i, s["rho"][i])
        per[(spec, seed)] = dict(mean_rank=float((rank / O.N_REP).mean()), improvement=float((imp / O.N_REP).mean()),
                                 capture=float((cap[elig] / O.N_REP).mean()) if elig.any() else None,
                                 n_states=len(states), n_eligible=int(elig.sum()))
    return per, pooled


def summarize(per, pooled):
    out = {"per_seed": {f"{a}_s{b}": v for (a, b), v in per.items()}, "per_spec": {}}
    for sp in SPECS:
        rows = [v for (a, _), v in per.items() if a == sp]
        caps = [v["capture"] for v in rows if v["capture"] is not None]
        out["per_spec"][sp] = dict(mean_rank=float(np.mean([v["mean_rank"] for v in rows])),
                                   capture=float(np.mean(caps)), n_seeds_capture=len(caps),
                                   improvement=float(np.mean([v["improvement"] for v in rows])),
                                   median_improvement=float(np.median(pooled[sp])))
    out["macro"] = {k: float(np.mean([out["per_spec"][sp][k] for sp in SPECS]))
                    for k in ("mean_rank", "capture", "improvement", "median_improvement")}
    return out


def references(camps, seeds):
    res = {}
    for name in ("oracle", "uniform"):
        per_spec = {}
        for sp in SPECS:
            caps, pooled, rk = [], [], []
            for (a, sd), states in sorted(camps.items()):
                if a != sp or sd not in seeds:
                    continue
                c = []
                for s in states:
                    b = s["parent_rho"] - min(s["rho"])
                    ims = [max(0.0, s["parent_rho"] - x) for x in s["rho"]]
                    if name == "oracle":
                        pooled.append(max(0.0, b))
                        if b > 0:
                            c.append(1.0)
                    else:
                        pooled.extend(ims)
                        if b > 0:
                            c.append(float(np.mean(ims)) / b)
                if c:
                    caps.append(np.mean(c))
            per_spec[sp] = dict(capture=float(np.mean(caps)), median_improvement=float(np.median(pooled)))
        res[name] = dict(per_spec=per_spec, macro={k: float(np.mean([per_spec[s][k] for s in SPECS]))
                                                   for k in ("capture", "median_improvement")})
    return res


def main():
    d, camps = O.load()
    tabs = d["spec_tables"]
    ctx = {sp: RT.SpecCtx(tabs[sp]) for sp in tabs}
    ctx_flat = {sp: RT.SpecCtx(tabs[sp], flat=True) for sp in tabs}
    m1 = json.load(open(ROOT / "results/laya_v20/R1/r1_models.json"))
    x1 = json.load(open(OUT / "r1x_results.json"))
    eta, gate, gate_m = m1["eta_star"], m1["gate"], m1["gate_time_masked"]
    l0 = X2.load_tab(X2.L0, X2.L0_SHA)
    base_tables = {sp: P.spec_tables(l0, sp) for sp in SPECS}
    ctx_base = {sp: RT.SpecCtx(base_tables[sp]) for sp in SPECS}
    E = set(O.EVAL)
    rows = {}
    r1_rows = [
        ("A", lambda: RT.TS(), ctx), ("B", lambda: RT.EXP4(eta=eta), ctx), ("C", lambda: RT.AOS(), ctx),
        ("D", lambda: RT.ComboScore(), ctx), ("E", lambda: RT.Gate(gate), ctx),
        ("F", lambda: RT.LinUCB(m1["F"]["mu"], m1["F"]["sd"]), ctx), ("G", lambda: RT.Ridge(m1["G_full"]), ctx),
        ("U-sim", lambda: RT.Uniform(), ctx), ("A-flat", lambda: RT.TS(), ctx_flat),
        ("B-flat", lambda: RT.EXP4(eta=eta), ctx_flat), ("C-flat", lambda: RT.AOS(), ctx_flat),
        ("D-flat", lambda: RT.ComboScore(), ctx_flat), ("B-fixed", lambda: RT.EXP4(eta=eta, fixed=True), ctx),
        ("B-noJ", lambda: RT.EXP4(eta=eta, rows=("F1", "F2", "F3", "F4", "F5", "U")), ctx),
        ("E-time-masked", lambda: RT.Gate(gate_m, mask_time=True), ctx)]
    for ri, (n, f, cx) in enumerate(r1_rows):
        rows[n] = summarize(*replay_cap(f, cx, camps, E, ri, 20100))

    def fixed(name, scores, idx, stream, cls=RT.FixedScore):
        per, pooled = {}, {sp: [] for sp in SPECS}
        for sp in SPECS:
            sc = np.array(scores[sp]["score"] if isinstance(scores[sp], dict) else scores[sp])
            sub = {k: v for k, v in camps.items() if k[0] == sp}
            p, q = replay_cap(lambda sc=sc: cls(sc, name), ctx, sub, E, idx, stream)
            per.update(p); pooled[sp] += q[sp]
        return summarize(per, pooled)
    rows["SP*"] = fixed("SP*", m1["SPstar"], 50, 20100)
    rows["logistic (Laya table only)"] = fixed("logistic", m1["logistic"], 51, 20100)
    pri = x1["fits"]["C-SP*_prior"]
    ctx_sp = {}
    for sp in SPECS:
        c = copy.copy(ctx[sp]); c.prior_m = np.array(pri[sp]["m"]); ctx_sp[sp] = c
    rows["C-SP*"] = summarize(*replay_cap(lambda: RT.AOS(), ctx_sp, camps, E, 0, 20400))
    rows["C (Laya prior, stream 20400)"] = summarize(*replay_cap(lambda: RT.AOS(), ctx, camps, E, 1, 20400))
    k = 2
    for nm in ("LR-desc", "LR-desc+Laya"):
        for mode, cls in (("argmax", RT.FixedScore), ("stochastic", StochScore)):
            rows[f"{nm} ({mode})"] = fixed(nm, x1["fits"][nm], k, 20400, cls)
            k += 1
    rows["C-BASE (= C-baseLaya)"] = summarize(*replay_cap(lambda: RT.AOS(), ctx_base, camps, E, 6, 20400))
    onehot = {sp: np.eye(16)[1] for sp in SPECS}
    rows["FIX-T1 (throttle mean [0,25] lower)"] = fixed("FIX-T1", onehot, 7, 20400)
    refs = references(camps, E)

    # reproduction of committed mean ranks
    r2 = json.load(open(OUT / "r1x2_results.json"))["rows"]
    chk = {n: abs(rows[n if n != "C-BASE (= C-baseLaya)" else n]["macro"]["mean_rank"] -
                  r2["C-baseLaya" if n.startswith("C-BASE") else n]["macro"]["mean_rank"]) < 1e-12
           for n in rows if not n.startswith("FIX")}
    elig = {sp: dict(states=sum(len(v) for (a, s), v in camps.items() if a == sp and s in E),
                     eligible=sum(1 for (a, s), v in camps.items() if a == sp and s in E for st in v
                                  if st["parent_rho"] - min(st["rho"]) > 0)) for sp in SPECS}
    out = dict(protocol="research/laya_v20_deviations.md [21]", rows=rows, references=refs, eligible=elig,
               reproduces_committed_mean_rank=chk)
    (OUT / "r1x3_capture.json").write_text(json.dumps(out, indent=1))

    # frozen C-BASE for R2 (Addendum 2)
    cb = dict(arm="C-BASE", definition="router C (adaptive pursuit basic form, report) with the base-Laya expert table; "
              "support/prior computed exactly as protocol §3 (experiments/laya_v20/r1_prep.spec_tables)",
              table="results/laya_v6/direct_edit/tables/l0_base_table.jsonl", table_sha256=X2.L0_SHA,
              template_order="experiments/laya_v7/exp2_candidates.candidates (cand id 0-15)",
              router_stream="SeedSequence([20520, spec_idx, seed, step])",
              spec_tables=base_tables)
    p = ROOT / "results/laya_v20/R2/cbase_frozen.json"
    p.write_text(json.dumps(cb, indent=1))
    print("cbase sha256", hashlib.sha256(p.read_bytes()).hexdigest())
    print("reproduces:", all(chk.values()), [k for k, v in chk.items() if not v], elig)
    print("refs", json.dumps(refs))
    for n, v in rows.items():
        a, b, m = v["per_spec"]["AT6b"], v["per_spec"]["AT6c"], v["macro"]
        print(f"{n:38s} AT6b {a['mean_rank']:.3f} {a['capture']:.3f} {a['median_improvement']:.2f} | "
              f"AT6c {b['mean_rank']:.3f} {b['capture']:.3f} {b['median_improvement']:.2f} | "
              f"macro {m['mean_rank']:.3f} {m['capture']:.3f} {m['median_improvement']:.2f} {m['improvement']:.2f}")


if __name__ == "__main__":
    main()
