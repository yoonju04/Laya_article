"""v20 R1x exploratory offline analyses (user t586u; deviations [12]-[15]). CPU only, no simulation.
python -m experiments.laya_v20.r1x_offline -> results/laya_v20/R1x/ and results/laya_v20/R2/logit_frozen.json
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from . import r1_offline as O
from . import routers as RT
from .routers_x import StochScore

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/laya_v20/R1x"
O.STREAM_REPLAY = 20400          # new stream (deviation block [12]-[15])
SPECS = ("AT6b", "AT6c")


def sp_group_prior(sp_fit, spec_table):
    """[12] SP* group mass over the 480 cells (both conditions), then mid-rank percentile -> m = .25 + .5u."""
    N = sp_fit["n_states"]
    cnt = {tuple(k.split("|")): v for k, v in sp_fit["counts"].items()}
    mass = {}
    for c in ("p0", "p1"):
        for sig in ("throttle", "brake"):
            for sc in (1, 2, 4, 8):
                for lo in range(1, sc + 1):
                    w = ((lo - 1) * 50 / sc, lo * 50 / sc)
                    for st in ("max", "min", "mean", "slope"):
                        for d in (1, -1):
                            key = (c, sig, str(sc), str(lo), st, str(d))
                            p = (cnt.get(key, 0) + 1) / (N + 480)
                            g = f"{sig}|{'back' if 0.5 * (w[0] + w[1]) >= 25 else 'front'}|{d:+d}"
                            mass[g] = mass.get(g, 0) + p
    groups = spec_table["groups"]
    v = np.array([mass[g] for g in groups])
    order = v.argsort(); ranks = np.empty(len(v)); i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j); i = j + 1
    u = np.full(len(v), .5) if np.all(v == v[0]) else ranks / (len(v) - 1)
    return dict(groups=groups, mass=v.tolist(), u=u.tolist(), m=(0.25 + 0.5 * u).tolist())


def desc_feats(T):
    return np.array([[t["signal"] == "brake", t["direction"], (t["signal"] == "brake") * t["direction"],
                      t["statistic"] == "slope", np.log2(t["scale"]), t["window"][0] / 50, t["window"][1] / 50]
                     for t in T], float)


def laya_feats(T):
    return np.array([np.log(np.concatenate([t["L_cond"]["p0"], t["L_cond"]["p1"]])) for t in T])


def fit_lr(F, camps, spec):
    X, y = [], []
    for s in O.dev_states(camps):
        if s["spec"] != spec:
            continue
        rho = np.asarray(s["rho"])
        for j, c in enumerate(s["cands"]):
            X.append(F[c]); y.append(float(rho[j] == rho.min()))
    X, y = np.array(X), np.array(y)
    mu, sd = X.mean(0), X.std(0); sd[sd == 0] = 1.0
    Xn = np.concatenate([np.ones((len(X), 1)), (X - mu) / sd], 1)

    def fg(w):
        z = Xn @ w
        g = Xn.T @ (1 / (1 + np.exp(-z)) - y); g[1:] += w[1:]
        return np.sum(np.logaddexp(0, z) - y * z) + 0.5 * (w[1:] @ w[1:]), g
    res = minimize(fg, np.zeros(Xn.shape[1]), jac=True, method="L-BFGS-B", options=dict(maxiter=1000))
    Fn = np.concatenate([np.ones((len(F), 1)), (F - mu) / sd], 1)
    return dict(w=res.x.tolist(), mu=mu.tolist(), sd=sd.tolist(), score=(Fn @ res.x).tolist(), n_rows=int(len(y)),
                n_pos=float(y.sum()), success=bool(res.success), nit=int(res.nit), objective=float(res.fun))


def signal_share(camps, seeds):
    out = {}
    for sp in SPECS + ("pooled",):
        thr = br = n = 0.0
        for (a, sd), states in camps.items():
            if sd not in seeds or (sp != "pooled" and a != sp):
                continue
            for s in states:
                rho = np.asarray(s["rho"]); best = np.flatnonzero(rho == rho.min())
                for b in best:
                    if s["cands"][b] < 8:
                        thr += 1 / len(best)
                    else:
                        br += 1 / len(best)
                n += 1
        out[sp] = dict(n_states=int(n), throttle=thr, brake=br,
                       throttle_share=thr / n if n else float("nan"), brake_share=br / n if n else float("nan"))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d, camps = O.load()
    tabs = d["spec_tables"]
    ctx = {sp: RT.SpecCtx(tabs[sp]) for sp in tabs}
    models = json.load(open(ROOT / "results/laya_v20/R1/r1_models.json"))
    # templates order check (cands < 8 = throttle)
    assert all(t["signal"] == ("throttle" if i < 8 else "brake") for sp in SPECS for i, t in enumerate(tabs[sp]["templates"]))

    rows, fits = {}, {}
    # 1a C-SP*
    pri = {sp: sp_group_prior(models["SPstar"][sp], tabs[sp]) for sp in SPECS}
    ctx_sp = {}
    for sp in SPECS:
        c = copy.copy(ctx[sp]); c.prior_m = np.array(pri[sp]["m"]); ctx_sp[sp] = c
    fits["C-SP*_prior"] = pri
    rows["C-SP*"] = O.aggregate(O.replay(lambda: RT.AOS(), ctx_sp, camps, set(O.EVAL), router_idx=0))
    rows["C (Laya prior, new stream)"] = O.aggregate(O.replay(lambda: RT.AOS(), ctx, camps, set(O.EVAL), router_idx=1))
    # 1b logistic routers
    k = 2
    for nm, fb in (("LR-desc", lambda T: desc_feats(T)),
                   ("LR-desc+Laya", lambda T: np.concatenate([desc_feats(T), laya_feats(T)], 1))):
        fits[nm] = {sp: fit_lr(fb(tabs[sp]["templates"]), camps, sp) for sp in SPECS}
        for mode, cls in (("argmax", RT.FixedScore), ("stochastic 0.9softmax+0.1U", StochScore)):
            per = {}
            for sp in SPECS:
                sc = np.array(fits[nm][sp]["score"])
                sub = {kk: v for kk, v in camps.items() if kk[0] == sp}
                per.update(O.replay(lambda sc=sc, cls=cls: cls(sc, nm), ctx, sub, set(O.EVAL), router_idx=k))
            rows[f"{nm} ({mode})"] = O.aggregate(per)
            k += 1
    # 1c signal shares
    shares = {"seeds 1-5": signal_share(camps, set(O.DEV)), "seeds 6-10": signal_share(camps, set(O.EVAL))}
    # state counts
    counts = {sp: {"states_6_10": sum(len(v) for (a, s), v in camps.items() if a == sp and s in O.EVAL),
                   "seeds_6_10": sorted(s for (a, s) in camps if a == sp and s in O.EVAL),
                   "states_1_5": sum(len(v) for (a, s), v in camps.items() if a == sp and s in O.DEV)} for sp in SPECS}
    res = dict(protocol="research/laya_v20_deviations.md [12]-[15] (exploratory, after R1)", stream=20400,
               rows=rows, fits=fits, signal_share=shares, counts=counts)
    (OUT / "r1x_results.json").write_text(json.dumps(res, indent=1))

    # frozen LOGIT model for the R2 exploratory arm (= LR-desc+Laya, seeds 1-5)
    lg = dict(arm="LOGIT", definition="deviation [13] (ii) LR-desc+Laya; choice ~ 0.9*softmax(score over pool) + 0.1/K",
              trained_on="v9 OR-BEST oracle states, seeds 1-5, per spec", s1_table_sha=d["s1_sha"],
              features=["is_brake", "direction", "is_brake*direction", "is_slope", "log2_scale", "win_start/50",
                        "win_end/50"] + [f"logL_F{f}_{c}" for c in ("p0", "p1") for f in range(1, 6)],
              template_order="experiments/laya_v7/exp2_candidates.candidates (cand id 0-15)",
              per_spec={sp: dict(w=fits["LR-desc+Laya"][sp]["w"], mu=fits["LR-desc+Laya"][sp]["mu"],
                                 sd=fits["LR-desc+Laya"][sp]["sd"], score_by_template=fits["LR-desc+Laya"][sp]["score"])
                        for sp in SPECS})
    p = ROOT / "results/laya_v20/R2/logit_frozen.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(lg, indent=1))
    print("logit sha256", hashlib.sha256(p.read_bytes()).hexdigest())
    for n, v in rows.items():
        print(f"{n:38s}", {sp: (round(v['per_spec'][sp]['mean_rank'], 3), round(v['per_spec'][sp]['top1'], 3),
                                round(v['per_spec'][sp]['top3'], 3)) for sp in SPECS}, round(v['macro']['mean_rank'], 3))
    print(json.dumps(shares, indent=1)); print(counts)
    for nm in ("LR-desc", "LR-desc+Laya"):
        for sp in SPECS:
            print(nm, sp, [round(x, 2) for x in fits[nm][sp]["score"]])
    print({sp: [round(x, 3) for x in pri[sp]["m"]] for sp in SPECS}, pri["AT6b"]["groups"])


if __name__ == "__main__":
    main()
