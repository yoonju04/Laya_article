"""v20 R1 offline replay (CPU only, no simulation, no Laya inference). Protocol: research/laya_v20_R_protocol.md §4.

python -m experiments.laya_v20.r1_offline          -> results/laya_v20/R1/{r1_models.json, r1_results.json, r1_table.md}
"""
from __future__ import annotations

import json
import time
from collections import deque
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from . import routers as RT

ROOT = Path(__file__).resolve().parents[2]
R1 = ROOT / "results/laya_v20/R1"
SPEC_IDX = {"AT6b": 0, "AT6c": 1}
DEV, EVAL = range(1, 6), range(6, 11)
N_REP = 100
ETAS = (0.005, 0.02, 0.05, 0.1)
STREAM_REPLAY, STREAM_MOCK = 20100, 20200


def load():
    d = json.load(open(R1 / "r1_states.json"))
    camps = {}
    for s in d["states"]:
        camps.setdefault((s["spec"], s["seed"]), []).append(s)
    for v in camps.values():
        v.sort(key=lambda s: s["eval_idx"])
    return d, camps


# ------------------------------------------------------------------ metrics
def rank_scores(rho, i):
    rho = np.asarray(rho)
    B = int((rho < rho[i]).sum())
    E = int((rho == rho[i]).sum())
    return B + (E + 1) / 2, min(max((1 - B) / E, 0), 1), min(max((3 - B) / E, 0), 1)


def replay(router_factory, ctxs, camps, seeds, router_idx, n_rep=N_REP):
    """-> per (spec, seed): dict of state-mean metrics (RNG-averaged first)."""
    out = {}
    for (spec, seed), states in sorted(camps.items()):
        if seed not in seeds:
            continue
        acc = np.zeros((len(states), 6))
        for rep in range(n_rep):
            rng = np.random.default_rng(np.random.SeedSequence([STREAM_REPLAY, SPEC_IDX[spec], seed, router_idx, rep]))
            r = router_factory()
            r.reset(ctxs[spec], rng)
            prev_t, seen_inputs, best = None, set(), np.inf
            for k, s in enumerate(states):
                best = min(best, s["parent_rho"])
                i = r.route(s)
                rho_i = s["rho"][i]
                mr, t1, t3 = rank_scores(s["rho"], i)
                t = s["cands"][i]
                h = s["child_hash"][i]
                acc[k] += [mr, t1, t3, float(prev_t is not None and t == prev_t), float(h in seen_inputs),
                           float(rho_i < best)]
                prev_t = t
                seen_inputs.add(h)
                best = min(best, rho_i)
                r.update(i, rho_i)
        acc /= n_rep
        out[(spec, seed)] = dict(n_states=len(states), mean_rank=float(acc[:, 0].mean()), top1=float(acc[:, 1].mean()),
                                 top3=float(acc[:, 2].mean()),
                                 key_repeat=float(acc[1:, 3].mean()) if len(states) > 1 else float("nan"),
                                 input_dup=float(acc[:, 4].mean()), new_best=float(acc[:, 5].mean()))
    return out


def uniform_exact(camps, seeds):
    out = {}
    for (spec, seed), states in sorted(camps.items()):
        if seed not in seeds:
            continue
        mr, t1, t3 = [], [], []
        for s in states:
            K = len(s["rho"])
            sc = np.array([rank_scores(s["rho"], i) for i in range(K)])
            mr.append(sc[:, 0].mean()); t1.append(sc[:, 1].mean()); t3.append(sc[:, 2].mean())
        out[(spec, seed)] = dict(n_states=len(states), mean_rank=float(np.mean(mr)), top1=float(np.mean(t1)),
                                 top3=float(np.mean(t3)))
    return out


def aggregate(per):
    keys = ["mean_rank", "top1", "top3", "key_repeat", "input_dup", "new_best"]
    spec = {}
    for sp in ("AT6b", "AT6c"):
        rows = [v for (a, _), v in per.items() if a == sp]
        spec[sp] = {k: float(np.nanmean([r[k] for r in rows])) for k in keys if k in rows[0]}
        spec[sp]["n_seeds"] = len(rows)
    macro = {k: float(np.mean([spec[sp][k] for sp in spec])) for k in keys if k in spec["AT6b"]}
    return dict(per_seed={f"{a}_s{b}": v for (a, b), v in per.items()}, per_spec=spec, macro=macro)


# ------------------------------------------------------------------ E training
def mock_records(ctxs, camps, mask_time):
    recs = []
    for (spec, seed), states in sorted(camps.items()):
        if seed not in DEV:
            continue
        ctx = ctxs[spec]
        for rr in range(10):
            rng = np.random.default_rng(np.random.SeedSequence([STREAM_MOCK, SPEC_IDX[spec], seed, rr]))
            recent = deque(maxlen=8)
            for s in states:
                rate, same = RT.hist_feats(ctx, s["cands"], recent)
                rho = np.asarray(s["rho"])
                pairs = [(i, j) for i in range(len(rho)) for j in range(len(rho)) if rho[i] < rho[j]]
                recs.append(dict(camp=(spec, seed), z=RT.gate_z(s, rate, mask_time),
                                 V=RT.gate_v(ctx, s, same, mask_time), A=ctx.advice(s["cands"]),
                                 pi=np.array([p[0] for p in pairs], int), pj=np.array([p[1] for p in pairs], int)))
                j = int(rng.integers(len(rho)))
                recent.append((int(ctx.gidx[s["cands"][j]]), int(rho[j] < s["parent_rho"] - RT.EPS_IMP)))
    return recs


def train_gate(ctxs, camps, mask_time=False):
    recs = [r for r in mock_records(ctxs, camps, mask_time) if len(r["pi"])]
    Z = np.array([r["z"] for r in recs])
    zmu, zsd = Z.mean(0), Z.std(0)
    zsd[zsd == 0] = 1.0
    Vall = np.concatenate([r["V"][:, RT.V_NUMERIC] for r in recs])
    vmu, vsd = Vall.mean(0), Vall.std(0)
    vsd[vsd == 0] = 1.0
    camps_ = sorted(set(r["camp"] for r in recs))
    n_per = {c: sum(1 for r in recs if r["camp"] == c) for c in camps_}
    for r in recs:
        r["zs"] = (r["z"] - zmu) / zsd
        r["Vs"] = r["V"].copy(); r["Vs"][:, RT.V_NUMERIC] = (r["V"][:, RT.V_NUMERIC] - vmu) / vsd
        r["w"] = 1.0 / (len(r["pi"]) * n_per[r["camp"]] * len(camps_))
    nr, dz, dv = 7, Z.shape[1], recs[0]["V"].shape[1]

    def unpack(th):
        W = th[:nr * dz].reshape(nr, dz); b = th[nr * dz:nr * dz + nr]; beta = th[nr * dz + nr:]
        return W, b, beta

    def fg(th):
        W, b, beta = unpack(th)
        loss, gW, gb, gbeta = 0.0, np.zeros_like(W), np.zeros_like(b), np.zeros_like(beta)
        for r in recs:
            w = RT.softmax(W @ r["zs"] + b)
            mix = w @ r["A"] + 1e-9
            s = np.log(mix) + r["Vs"] @ beta
            dlt = s[r["pj"]] - s[r["pi"]]
            loss += r["w"] * np.logaddexp(0, dlt).sum()
            sg = r["w"] / (1 + np.exp(-dlt))
            gs = np.zeros(len(s))
            np.add.at(gs, r["pj"], sg)
            np.add.at(gs, r["pi"], -sg)
            gbeta += r["Vs"].T @ gs
            dw = r["A"] @ (gs / mix)
            dl = w * (dw - w @ dw)
            gW += np.outer(dl, r["zs"]); gb += dl
        loss += 0.01 * (th @ th)
        g = np.concatenate([gW.ravel(), gb, gbeta]) + 0.02 * th
        return loss, g

    th0 = np.zeros(nr * dz + nr + dv)
    t0 = time.time()
    res = minimize(fg, th0, jac=True, method="L-BFGS-B", options=dict(maxiter=200))
    W, b, beta = unpack(res.x)
    return dict(W=W.tolist(), b=b.tolist(), beta=beta.tolist(), z_mu=zmu.tolist(), z_sd=zsd.tolist(),
                v_mu=vmu.tolist(), v_sd=vsd.tolist(), loss0=float(fg(th0)[0]), loss=float(res.fun), nit=int(res.nit),
                success=bool(res.success), message=str(res.message), n_records=len(recs), n_campaigns=len(camps_),
                mask_time=mask_time, train_s=time.time() - t0)


# ------------------------------------------------------------------ F, G, SP*, logistic
def dev_states(camps):
    return [s for (sp, sd), v in sorted(camps.items()) if sd in DEV for s in v]


def fit_F(ctxs, camps):
    X = np.concatenate([RT.lin_feats(ctxs[s["spec"]], s) for s in dev_states(camps)])
    mu, sd = X[:, RT.F_NUMERIC].mean(0), X[:, RT.F_NUMERIC].std(0)
    sd[sd == 0] = 1.0
    return dict(mu=mu.tolist(), sd=sd.tolist())


def fit_G(ctxs, camps):
    st = dev_states(camps)
    Xs, ys, ws = [], [], []
    for s in st:
        X = RT.ridge_feats(ctxs[s["spec"]], s)
        Xs.append(X); ys.append(np.asarray(s["rho"])); ws.append(np.full(len(s["rho"]), 1.0 / len(s["rho"])))
    X, y, w = np.concatenate(Xs), np.concatenate(ys), np.concatenate(ws)
    mu, sd = X[:, 1:].mean(0), X[:, 1:].std(0)
    sd[sd == 0] = 1.0
    Xn = X.copy(); Xn[:, 1:] = (X[:, 1:] - mu) / sd
    ymu, ysd = float(y.mean()), float(y.std())
    yn = (y - ymu) / ysd
    XtX = (Xn * w[:, None]).T @ Xn
    Xty = (Xn * w[:, None]).T @ yn
    return dict(x_mu=mu.tolist(), x_sd=sd.tolist(), y_mu=ymu, y_sd=ysd, XtX=XtX.tolist(), Xty=Xty.tolist(),
                n_states=len(st), n_rows=int(len(y)))


def fit_SP(spec_tables, camps):
    """Add-one over 480 (condition, signal, scale, location, statistic, direction) cells; per spec."""
    out = {}
    for sp in ("AT6b", "AT6c"):
        T = spec_tables[sp]["templates"]
        cnt = {}
        N = 0.0
        for s in dev_states(camps):
            if s["spec"] != sp:
                continue
            rho = np.asarray(s["rho"])
            best = np.flatnonzero(rho == rho.min())
            cond = "p0" if -s["m0"] >= s["m1"] else "p1"
            for b in best:
                t = T[s["cands"][b]]
                key = (cond, t["signal"], t["scale"], t["location"], t["statistic"], t["direction"])
                cnt[key] = cnt.get(key, 0) + 1.0 / len(best)
            N += 1
        score = []
        for t in T:
            score.append(sum((cnt.get((c, t["signal"], t["scale"], t["location"], t["statistic"], t["direction"]), 0) + 1)
                             / (N + 480) for c in ("p0", "p1")))
        out[sp] = dict(score=score, n_states=N, counts={"|".join(map(str, k)): v for k, v in sorted(cnt.items())})
    return out


def fit_logistic(spec_tables, camps):
    out = {}
    for sp in ("AT6b", "AT6c"):
        T = spec_tables[sp]["templates"]
        F = np.array([np.log(np.concatenate([t["L_cond"]["p0"], t["L_cond"]["p1"]])) for t in T])   # [16, 10]
        X, y = [], []
        for s in dev_states(camps):
            if s["spec"] != sp:
                continue
            rho = np.asarray(s["rho"])
            for j, c in enumerate(s["cands"]):
                X.append(F[c]); y.append(float(rho[j] == rho.min()))
        X, y = np.array(X), np.array(y)
        mu, sd = X.mean(0), X.std(0)
        sd[sd == 0] = 1.0
        Xn = np.concatenate([np.ones((len(X), 1)), (X - mu) / sd], 1)

        def fg(w):
            z = Xn @ w
            loss = np.sum(np.logaddexp(0, z) - y * z) + 0.5 * (w[1:] @ w[1:])
            g = Xn.T @ (1 / (1 + np.exp(-z)) - y)
            g[1:] += w[1:]
            return loss, g
        res = minimize(fg, np.zeros(Xn.shape[1]), jac=True, method="L-BFGS-B", options=dict(maxiter=1000))
        Fn = np.concatenate([np.ones((len(F), 1)), (F - mu) / sd], 1)
        out[sp] = dict(score=(Fn @ res.x).tolist(), w=res.x.tolist(), n_rows=int(len(y)), n_pos=float(y.sum()),
                       success=bool(res.success))
    return out


# ------------------------------------------------------------------ main
def main():
    t_start = time.time()
    d, camps = load()
    tabs = d["spec_tables"]
    ctx = {sp: RT.SpecCtx(tabs[sp]) for sp in tabs}
    ctx_flat = {sp: RT.SpecCtx(tabs[sp], flat=True) for sp in tabs}

    # 1) EXP4 eta by leave-one-seed-out on seeds 1-5 (fixed before seeds 6-10 are replayed for B)
    cv = {}
    for ei, eta in enumerate(ETAS):
        per = replay(lambda: RT.EXP4(eta=eta), ctx, camps, set(DEV), router_idx=100 + ei)
        folds = []
        for sd in DEV:
            vals = [v["mean_rank"] for (sp, s), v in per.items() if s == sd]
            folds.append(float(np.mean(vals)))
        cv[eta] = dict(fold_scores=folds, cv=float(np.mean(folds)))
    best_cv = min(v["cv"] for v in cv.values())
    eta_star = min(e for e, v in cv.items() if v["cv"] == best_cv)

    # 2) fit learned components on seeds 1-5
    gate = train_gate(ctx, camps, mask_time=False)
    gate_m = train_gate(ctx, camps, mask_time=True)
    fF, fG = fit_F(ctx, camps), fit_G(ctx, camps)
    sp_star, logi = fit_SP(tabs, camps), fit_logistic(tabs, camps)
    models = dict(eta_cv={str(k): v for k, v in cv.items()}, eta_star=eta_star, gate=gate, gate_time_masked=gate_m,
                  F=fF, G={k: v for k, v in fG.items() if k not in ("XtX", "Xty")}, SPstar=sp_star, logistic=logi)
    (R1 / "r1_models.json").write_text(json.dumps(dict(models, G_full=fG), indent=1))

    # 3) replay seeds 6-10
    class SPR(RT.FixedScore):
        pass

    routers = [
        ("A", lambda: RT.TS(), ctx, "pure"),
        ("B", lambda: RT.EXP4(eta=eta_star), ctx, "pure"),
        ("C", lambda: RT.AOS(), ctx, "pure"),
        ("D", lambda: RT.ComboScore(), ctx, "pure"),
        ("E", lambda: RT.Gate(gate), ctx, "learned"),
        ("F", lambda: RT.LinUCB(fF["mu"], fF["sd"]), ctx, "learned"),
        ("G", lambda: RT.Ridge(fG), ctx, "surrogate"),
        ("U-sim", lambda: RT.Uniform(), ctx, "reference"),
        ("A-flat", lambda: RT.TS(), ctx_flat, "aux"),
        ("B-flat", lambda: RT.EXP4(eta=eta_star), ctx_flat, "aux"),
        ("C-flat", lambda: RT.AOS(), ctx_flat, "aux"),
        ("D-flat", lambda: RT.ComboScore(), ctx_flat, "aux"),
        ("B-fixed", lambda: RT.EXP4(eta=eta_star, fixed=True), ctx, "aux"),
        ("B-noJ", lambda: RT.EXP4(eta=eta_star, rows=("F1", "F2", "F3", "F4", "F5", "U")), ctx, "aux"),
        ("E-time-masked", lambda: RT.Gate(gate_m, mask_time=True), ctx, "aux"),
    ]
    res = {}
    for ri, (name, fac, cx, kind) in enumerate(routers):
        res[name] = dict(kind=kind, **aggregate(replay(fac, cx, camps, set(EVAL), router_idx=ri)))
    for name, tabk in (("SP*", "SPstar"), ("logistic", "logistic")):
        src = models[tabk]
        per = {}
        for sp in ("AT6b", "AT6c"):
            sc = np.array(src[sp]["score"])
            sub = {k: v for k, v in camps.items() if k[0] == sp}
            per.update(replay(lambda sc=sc: RT.FixedScore(sc, name), ctx, sub, set(EVAL),
                              router_idx=50 + (name == "logistic")))
        res[name] = dict(kind="extra", **aggregate(per))
    ue = uniform_exact(camps, set(EVAL))
    res["U (exact)"] = dict(kind="reference", **aggregate(ue))

    # 4) selection rule (report §1.4)
    order = {"B": 0, "A": 1, "D": 2, "C": 3}
    pure = sorted("ABCD", key=lambda n: (round(res[n]["macro"]["mean_rank"], 12), -round(res[n]["macro"]["top3"], 12),
                                          order[n]))
    P = pure[0]
    out = dict(protocol="research/laya_v20_R_protocol.md", eta_cv=models["eta_cv"], eta_star=eta_star,
               selected_P=P, pure_order=pure, E_frozen="E (gate, models.gate)", results=res,
               gate_fit={k: gate[k] for k in ("loss0", "loss", "nit", "success", "message", "n_records")},
               gate_masked_fit={k: gate_m[k] for k in ("loss0", "loss", "nit", "success", "message")},
               wall_s=time.time() - t_start)
    (R1 / "r1_results.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(dict(eta_cv=models["eta_cv"], eta_star=eta_star, P=P, pure=pure), indent=1))
    for n, v in res.items():
        m = v["macro"]
        print(f"{n:15s} rank {m['mean_rank']:.3f} top1 {m['top1']:.3f} top3 {m['top3']:.3f} "
              f"| AT6b {v['per_spec']['AT6b']['mean_rank']:.3f} AT6c {v['per_spec']['AT6c']['mean_rank']:.3f}"
              + (f" rep {m['key_repeat']:.3f} dup {m['input_dup']:.3f} nb {m['new_best']:.3f}" if 'key_repeat' in m else ""))


if __name__ == "__main__":
    main()
