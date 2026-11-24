"""v3-acqopt: continuous acquisition optimisation for the GP arms (brief §2-§3; config in acqopt_config.py).

Unchanged from v2 (methods_v2): shared initial design, GP (sklearn Matern-5/2 ARD + White, normalize_y, ML-II with 2
restarts) refit once per round, LCB = mu - 2 sigma (minimised), Kriging-believer batch of 12 with frozen
hyper-parameters, v2 candidate generator. Changed: the point picked is the minimiser of LCB over [0,1]^d found by
  starts  = 1024 scrambled Sobol (seed 9700+1000*seed+round) + every v2-generator candidate of that round,
  refine  = top-20 starts by LCB, jointly refined by L-BFGS-B (box bounds, maxiter 200) with exact torch gradients of
            the sklearn posterior (same fitted hyper-parameters / Cholesky) through the hint features,
  safety  = if the best refined value is worse than the best start, the best start is used ('fallback', counted),
  dedup   = a point within Euclidean distance 1e-3 (unit cube) of an evaluated / already-picked point is skipped ->
            next ranked point (refined points and all starts ranked together by LCB).
Hint features (torch, differentiable): m(x) = max/min of a PCHIP input signal over a window (scipy-identical PCHIP),
P1 = v2 shift-schedule features via piecewise-linear interpolation. No simulation output is used by any feature.
"""
from __future__ import annotations

import time

import numpy as np
import torch
from scipy.optimize import fmin_l_bfgs_b
from scipy.stats import qmc

from . import acqopt_config as C
from . import arch
from . import methods_v2 as M

torch.set_default_dtype(torch.float64)
torch.set_num_threads(1)          # one thread per lane process (several lanes run in parallel on the PC)


# ------------------------------------------------------------------ PCHIP (scipy.interpolate.PchipInterpolator) in torch
def _pchip_slopes(h, y):
    """h: (k-1,) knot spacings; y: (n, k) values -> (n, k) derivatives, identical to scipy's PCHIP rules."""
    delta = (y[:, 1:] - y[:, :-1]) / h                                # (n, k-1)
    k = y.shape[1]
    d = torch.zeros_like(y)
    if k > 2:
        m0, m1 = delta[:, :-1], delta[:, 1:]
        h0, h1 = h[:-1], h[1:]
        w1, w2 = 2 * h1 + h0, h1 + 2 * h0
        cond = (torch.sign(m0) != torch.sign(m1)) | (m0 == 0) | (m1 == 0)
        s0 = torch.where(cond, torch.ones_like(m0), m0)
        s1 = torch.where(cond, torch.ones_like(m1), m1)
        whm = (w1 + w2) / (w1 / s0 + w2 / s1)
        d = torch.cat([d[:, :1], torch.where(cond, torch.zeros_like(whm), whm), d[:, -1:]], 1)

    def edge(h0, h1, m0, m1):
        dd = ((2 * h0 + h1) * m0 - h0 * m1) / (h0 + h1)
        dd = torch.where(torch.sign(dd) != torch.sign(m0), torch.zeros_like(dd), dd)
        big = (torch.sign(m0) != torch.sign(m1)) & (dd.abs() > 3 * m0.abs())
        return torch.where(big, 3 * m0, dd)
    if k == 2:
        d = torch.stack([delta[:, 0], delta[:, 0]], 1)
    else:
        d0 = edge(h[0], h[1], delta[:, 0], delta[:, 1])
        dn = edge(h[-1], h[-2], delta[:, -1], delta[:, -2])
        d = torch.cat([d0[:, None], d[:, 1:-1], dn[:, None]], 1)
    return d


def pchip_eval(xk, y, tq):
    """xk: (k,) numpy knots, y: (n,k) tensor, tq: (m,) numpy query times -> (n, m) tensor."""
    xk_t = torch.as_tensor(xk)
    h = xk_t[1:] - xk_t[:-1]
    d = _pchip_slopes(h, y)
    idx = np.clip(np.searchsorted(xk, tq, side="right") - 1, 0, len(xk) - 2)
    hi = h[idx]
    s = (torch.as_tensor(tq) - xk_t[idx]) / hi
    y0, y1, d0, d1 = y[:, idx], y[:, idx + 1], d[:, idx], d[:, idx + 1]
    h00 = 2 * s ** 3 - 3 * s ** 2 + 1
    h10 = s ** 3 - 2 * s ** 2 + s
    h01 = -2 * s ** 3 + 3 * s ** 2
    h11 = s ** 3 - s ** 2
    return h00 * y0 + h10 * hi * d0 + h01 * y1 + h11 * hi * d1


class PchipBasis:
    """Fixed knots + fixed query times -> precomputed Hermite basis; value = linear map of (y, slopes(y))."""

    def __init__(self, xk, tq):
        self.xk = np.asarray(xk, float)
        xk_t = torch.as_tensor(self.xk)
        self.h = xk_t[1:] - xk_t[:-1]
        idx = np.clip(np.searchsorted(self.xk, tq, side="right") - 1, 0, len(self.xk) - 2)
        self.i0 = torch.as_tensor(idx, dtype=torch.long)
        self.i1 = self.i0 + 1
        hi = self.h[self.i0]
        s = (torch.as_tensor(tq) - xk_t[self.i0]) / hi
        self.b00 = 2 * s ** 3 - 3 * s ** 2 + 1
        self.b10 = (s ** 3 - 2 * s ** 2 + s) * hi
        self.b01 = -2 * s ** 3 + 3 * s ** 2
        self.b11 = (s ** 3 - s ** 2) * hi

    def __call__(self, y):
        d = _pchip_slopes(self.h, y)
        return (y[:, self.i0] * self.b00 + d[:, self.i0] * self.b10 + y[:, self.i1] * self.b01
                + d[:, self.i1] * self.b11)


def _interp(x, xp, fp):
    """np.interp in torch (piecewise linear, clamped)."""
    xp_t, fp_t = torch.as_tensor(xp, dtype=torch.float64), torch.as_tensor(fp, dtype=torch.float64)
    xc = torch.clamp(x, float(xp[0]), float(xp[-1]))
    idx = torch.clamp(torch.searchsorted(xp_t, xc.detach().contiguous(), right=True) - 1, 0, len(xp) - 2)
    x0, x1, f0, f1 = xp_t[idx], xp_t[idx + 1], fp_t[idx], fp_t[idx + 1]
    w = torch.where(x1 > x0, (xc - x0) / torch.where(x1 > x0, x1 - x0, torch.ones_like(x1)), torch.zeros_like(xc))
    return f0 + w * (f1 - f0)


# ------------------------------------------------------------------ feature maps
class FeatureMap:
    """U (n,d) tensor in [0,1] -> (n,k) raw hint features (physical units)."""

    def __init__(self, spec, kind):
        self.spec, self.kind = spec, kind
        m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
        self.sig = {}
        k0 = 0
        for name, lo, hi, n in m["signals"]:
            self.sig[name] = (k0, n, lo, hi, np.linspace(0.0, m["T"], n))
            k0 += n
        self.ts = np.linspace(0.0, m["T"], int(m["T"] // arch.SAMPLING_STEP) + 2)
        self.feats = {None: [], "o3": C.O3_FEATURES.get(spec), "o3shuf": C.O3SHUF_FEATURES.get(spec),
                      "o1": C.O1_FEATURES.get(spec), "p1": "p1"}[kind]
        if kind == "p1":
            from . import code_features
            self.tab = code_features._at_tables()
            self.k = 4
        else:
            self.k = len(self.feats)
            self.bases = []
            for X, W, _a in self.feats:
                msk = (self.ts >= W[0]) & (self.ts <= W[1])
                self.bases.append(PchipBasis(self.sig[X][4], self.ts[msk]))

    def signal(self, U, name):
        k0, n, lo, hi, knots = self.sig[name]
        return lo + U[:, k0:k0 + n] * (hi - lo), knots

    def __call__(self, U):
        if self.k == 0:
            return U[:, :0]
        if self.kind == "p1":
            thr, _ = self.signal(U, "throttle")
            upth, uptab, downth, downtab = self.tab
            cols = [_interp(thr, upth, uptab[:, 0]).mean(1), _interp(thr, upth, uptab[:, 2]).mean(1),
                    _interp(thr, downth, downtab[:, 1]).mean(1), _interp(thr, downth, downtab[:, 3]).mean(1)]
            return torch.stack(cols, 1)
        out = []
        for (X, W, agg), basis in zip(self.feats, self.bases):
            vals, _knots = self.signal(U, X)
            seg = basis(vals)
            out.append(seg.max(1).values if agg == "max" else seg.min(1).values)
        return torch.stack(out, 1)


class Featurizer:
    """x -> [x, z(h(x))], z statistics from the v2 1024-row Sobol reference set (input side only)."""

    def __init__(self, spec, kind, ref):
        self.fm = FeatureMap(spec, kind)
        if self.fm.k == 0:
            return
        with torch.no_grad():
            Hr = self.fm(torch.as_tensor(ref))
        self.mu = Hr.mean(0)
        sd = Hr.std(0, unbiased=False)
        self.sd = torch.where(sd > 0, sd, torch.ones_like(sd))

    def __call__(self, U):
        if self.fm.k == 0:
            return U
        return torch.cat([U, (self.fm(U) - self.mu) / self.sd], 1)

    def np(self, U):
        with torch.no_grad():
            return self(torch.as_tensor(np.atleast_2d(U))).numpy()


# ------------------------------------------------------------------ sklearn GP posterior in torch
class TorchGP:
    def __init__(self, gp):
        k = gp.kernel_
        self.c = float(k.k1.k1.constant_value)
        self.ls = torch.as_tensor(np.atleast_1d(k.k1.k2.length_scale), dtype=torch.float64)
        self.noise = float(k.k2.noise_level)
        self.Xt = torch.as_tensor(gp.X_train_) / self.ls
        self.alpha = torch.as_tensor(gp.alpha_).reshape(-1)
        self.L = torch.as_tensor(gp.L_)
        self.ym = float(np.ravel(gp._y_train_mean)[0])
        self.ys = float(np.ravel(gp._y_train_std)[0])

    def __call__(self, F):
        A = F / self.ls
        d2 = (A ** 2).sum(1, keepdim=True) - 2 * A @ self.Xt.T + (self.Xt ** 2).sum(1)[None, :]
        r = torch.sqrt(torch.clamp(d2, min=1e-30))
        s5 = np.sqrt(5.0)
        Ks = self.c * (1 + s5 * r + 5.0 / 3.0 * r ** 2) * torch.exp(-s5 * r)
        mu = Ks @ self.alpha * self.ys + self.ym
        V = torch.linalg.solve_triangular(self.L, Ks.T, upper=False)
        var = torch.clamp(self.c + self.noise - (V ** 2).sum(0), min=1e-18)
        return mu, torch.sqrt(var) * self.ys


def lcb_t(tgp, feat, U):
    mu, sd = tgp(feat(U))
    return mu - M.BETA * sd


# ------------------------------------------------------------------ one pick
def pick(tgp, feat, starts, origins, avoid, d):
    """-> (u, info). starts: (N,d) numpy, origins: list of 'sobol_start' / 'pool:<src>'."""
    t0 = time.time()
    with torch.no_grad():
        v_st = lcb_t(tgp, feat, torch.as_tensor(starts)).numpy()
    is_pool = np.array([o.startswith("pool") for o in origins])
    top = np.argsort(v_st)[:C.N_REFINE]
    Z0 = starts[top].copy()
    nfev = [0]

    def fg(z):
        nfev[0] += 1
        Z = torch.as_tensor(z.reshape(-1, d)).requires_grad_(True)
        v = lcb_t(tgp, feat, Z)
        tot = v.sum()
        g, = torch.autograd.grad(tot, Z)
        return float(tot.detach()), g.numpy().ravel().astype(float)
    zf, _f, inf = fmin_l_bfgs_b(fg, Z0.ravel(), bounds=[(0.0, 1.0)] * Z0.size, maxiter=C.LBFGS_MAXITER)
    R = np.clip(zf.reshape(-1, d), 0, 1)
    with torch.no_grad():
        v_r = lcb_t(tgp, feat, torch.as_tensor(R)).numpy()
    best_start, best_r = float(v_st.min()), float(v_r.min())
    fallback = best_r > best_start + 1e-12
    # ranking: refined points (unless fallback) and all starts, by LCB
    cand = [] if fallback else [(float(v), R[i], "refined", origins[top[i]]) for i, v in enumerate(v_r)]
    cand += [(float(v), starts[i], ("pool_start" if is_pool[i] else "sobol_start"), origins[i]) for i, v in enumerate(v_st)]
    cand.sort(key=lambda t: t[0])
    A = np.asarray(avoid) if len(avoid) else np.zeros((0, d))
    chosen, n_skipped = None, 0
    for v, u, org, src in cand:
        if len(A) and np.min(np.linalg.norm(A - u, axis=1)) < C.DEDUP_DIST:
            n_skipped += 1
            continue
        chosen = (v, u, org, src)
        break
    v, u, org, src = chosen
    if fallback and org != "refined" and n_skipped == 0:
        org = "fallback"
    pool_best = float(v_st[is_pool].min()) if is_pool.any() else float("nan")
    bfrac = float(np.mean((u <= C.BOUND_EPS) | (u >= 1 - C.BOUND_EPS)))
    info = dict(origin=org, start_source=src, acq=v, acq_pool_best=pool_best, acq_start_best=best_start,
                acq_refined_best=best_r, improved_over_pool=bool(v < pool_best - 1e-9), fallback=bool(fallback),
                dedup_skipped=n_skipped, boundary_frac=bfrac, lbfgs_nfev=nfev[0], lbfgs_nit=int(inf.get("nit", -1)),
                lbfgs_warn=int(inf.get("warnflag", -1)), acq_opt_s=round(time.time() - t0, 3), n_starts=len(starts))
    return u, info


# ------------------------------------------------------------------ campaign
def run_cont(ev, d, seed, spec, arm, ref):
    assert spec in C.DEV_SPECS, f"v3-acqopt runs only on {C.DEV_SPECS}"
    kind = C.ARMS[arm]
    feat = Featurizer(spec, kind, ref)
    diag = FeatureMap(spec, "o3")           # logged for every arm: Laya m(x) at the chosen point (diagnostic only)
    seen = set()

    def evaluate(u, info):
        seen.add(np.round(np.clip(u, 0, 1), 12).tobytes())
        with torch.no_grad():
            info["m_laya"] = [round(float(v), 4) for v in diag(torch.as_tensor(np.atleast_2d(u)))[0]]
        ev(u, info)
    for u in M.init_design(d, seed):
        evaluate(u, dict(round=0, selected_by="init"))
    rnd = 0
    while True:
        rnd += 1
        Xtr, ytr = ev.train()
        t0 = time.time()
        Cpool, src = M.candidates(d, seed, rnd, Xtr, ytr, seen)
        S = qmc.Sobol(d, scramble=True, seed=C.SOBOL_START_SEED + 1000 * seed + rnd).random(C.N_SOBOL_START)
        starts = np.vstack([S, Cpool])
        origins = ["sobol_start"] * len(S) + [f"pool:{s}" for s in src]
        Ftr = feat.np(Xtr)
        gp = M._fit(M._make_gp(Ftr.shape[1], seed), Ftr, ytr)
        k = gp.kernel_
        fit_s = time.time() - t0
        Xb, yb = Ftr.copy(), ytr.copy()
        avoid = list(np.asarray(ev.X)) if len(ev.X) else []
        for b in range(M.BATCH):
            u, info = pick(TorchGP(gp), feat, starts, origins, avoid, d)
            Fu = feat.np(u)
            mu_u, sd_u = gp.predict(Fu, return_std=True)
            info.update(round=rnd, selected_by=arm, pick_in_round=b, score=info["acq"], pred_mu=float(mu_u[0]),
                        pred_sd=float(sd_u[0]), surrogate=str(k), fit_s=round(fit_s, 3), n_candidates=len(Cpool))
            evaluate(u, info)
            avoid.append(np.clip(u, 0, 1))
            Xb = np.vstack([Xb, Fu]); yb = np.append(yb, mu_u[0])
            gp = M._fit(M._make_gp(Ftr.shape[1], seed, kernel=k), Xb, yb)
