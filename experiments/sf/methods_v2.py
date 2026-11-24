"""Protocol v2 search machinery (research/experiment_protocol_v2.md).

Candidate generation (identical for every surrogate arm; replaces the fixed 1024-row pool of v1):
  initial design  = first 12 points of a scrambled Sobol sequence, scramble seed = 9100 + seed (shared by EVERY arm,
                    incl. random, TuRBO and CMA-ES)
  each round      = 256 fresh scrambled-Sobol points (scramble seed 9200 + 1000*seed + round) + 256 local Gaussian
                    perturbations (sd 0.1 per unit coordinate, clipped to [0,1]), 64 around each of the 4 best valid
                    points so far (rng 9300 + 1000*seed + round). Exact duplicates of evaluated points are removed.
Surrogates (inputs = raw unit coordinates x, plus z-scored hint features where the arm has them; z-score statistics
from the 1024-row Sobol reference set of v1, INPUT-side only):
  gp     Matern-5/2 ARD + White (sklearn), LCB beta=2, Kriging-believer batch of 12 (as v1). Optional ARD PRIOR for hint
         dims: log lengthscale_k ~ N(log(1/sqrt(v_k)), 1^2) added to the negative log marginal likelihood (MAP-II),
         v_k = Laya importance normalised to mean 1, clipped to [0.05, 20]. x dims: no prior (flat within bounds).
  ridge  B2: sklearn BayesianRidge on [F, F^2] + Thompson sampling (as v1).
  pridge O1: Bayesian linear regression on [F, F^2] with per-feature prior variances tau^2 * v (x dims v=1, hint dims
         v_k on both terms), tau^2 and noise sigma^2 by evidence maximisation on a log grid; Thompson batch of 12.
"""
from __future__ import annotations

import time
import warnings

import numpy as np
from scipy.optimize import fmin_l_bfgs_b
from scipy.stats import qmc

from .methods import BATCH, BETA, INIT_N, BudgetExhausted, Evaluator, Falsified  # noqa: F401

# v2-final generator (protocol §6.1): ratios fixed before running
N_SOBOL, N_EXTREME, N_LOCAL, TR_LEN = 192, 64, 256, 0.2
N_TOP, LOCAL_SD = 1, None          # (kept for config logging; local = trust region around the incumbent)
PRIOR_SD = 1.0


def init_design(d: int, seed: int) -> np.ndarray:
    return qmc.Sobol(d, scramble=True, seed=9100 + seed).random(16)[:INIT_N]


def signal_blocks(d: int):
    """Index blocks of the per-signal control points (AT: 7+3, CC: 10+10); generic fallback = one block."""
    return {10: [range(0, 7), range(7, 10)], 20: [range(0, 10), range(10, 20)]}.get(d, [range(0, d)])


def extremes(d: int, n: int, rng) -> np.ndarray:
    """Extreme/corner samples, per signal one of 4 patterns with equal probability:
    all-min / all-max / random corner (each control point 0 or 1) / hold segment (a contiguous run of control points
    held at 0 or 1, the rest uniform)."""
    out = np.empty((n, d))
    for i in range(n):
        for blk in signal_blocks(d):
            idx = np.array(list(blk)); k = len(idx)
            pat = rng.integers(4)
            if pat == 0:
                v = np.zeros(k)
            elif pat == 1:
                v = np.ones(k)
            elif pat == 2:
                v = rng.integers(0, 2, k).astype(float)
            else:
                v = rng.random(k)
                a = rng.integers(k); b = rng.integers(a, k) + 1
                v[a:b] = float(rng.integers(2))
            out[i, idx] = v
    return out


def candidates(d: int, seed: int, rnd: int, X_tr: np.ndarray, y_tr: np.ndarray, seen: set):
    """-> (C, source labels). 192 scrambled Sobol (seed 9200+1000*seed+rnd) + 64 extremes (rng 9400+1000*seed+rnd)
    + 256 trust-region samples x_best + U(-L/2, L/2), L = 0.2, clipped (rng 9300+1000*seed+rnd; TuRBO-style box around
    the incumbent = best valid point so far). Already evaluated points removed."""
    S = qmc.Sobol(d, scramble=True, seed=9200 + 1000 * seed + rnd).random(N_SOBOL)
    E = extremes(d, N_EXTREME, np.random.default_rng(9400 + 1000 * seed + rnd))
    rng = np.random.default_rng(9300 + 1000 * seed + rnd)
    parts, src = [S, E], ["sobol"] * N_SOBOL + ["extreme"] * N_EXTREME
    if len(y_tr):
        xb = X_tr[int(np.argmin(y_tr))]
        parts.append(np.clip(xb + rng.uniform(-TR_LEN / 2, TR_LEN / 2, size=(N_LOCAL, d)), 0, 1))
        src += ["local"] * N_LOCAL
    C = np.vstack(parts)
    keep, seen_c = [], set()
    for i, c in enumerate(C):
        key = np.round(c, 12).tobytes()
        if key not in seen and key not in seen_c:
            keep.append(i); seen_c.add(key)
    return C[keep], [src[i] for i in keep]


# ------------------------------------------------------------------ GP with optional ARD prior
def _make_gp(D, seed, prior_mu=None, kernel=None):
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel
    if kernel is not None:
        return GaussianProcessRegressor(kernel, normalize_y=True, optimizer=None)
    k = ConstantKernel(1.0, (1e-2, 1e2)) * Matern(np.full(D, 1.0), (1e-2, 1e2), nu=2.5) + WhiteKernel(1e-3, (1e-6, 1e-1))
    if prior_mu is None:
        return GaussianProcessRegressor(k, normalize_y=True, n_restarts_optimizer=2, random_state=seed)
    mu = np.asarray(prior_mu, float)          # NaN = no prior for that dim; theta = [log C, log l_1..D, log noise]
    m = ~np.isnan(mu)

    def opt(obj_func, theta0, bounds):
        def f(th):
            v, g = obj_func(th, eval_gradient=True)
            ls = th[1:1 + D]
            dv = np.zeros_like(th)
            v = v + 0.5 * np.sum(((ls[m] - mu[m]) / PRIOR_SD) ** 2)
            dv[1:1 + D][m] = (ls[m] - mu[m]) / PRIOR_SD ** 2
            return v, g + dv
        th0 = np.array(theta0, float)
        th0[1:1 + D][m] = np.clip(mu[m], bounds[1:1 + D][m, 0], bounds[1:1 + D][m, 1])
        x, fv, _ = fmin_l_bfgs_b(f, th0, bounds=bounds)
        return x, fv
    return GaussianProcessRegressor(k, normalize_y=True, n_restarts_optimizer=2, random_state=seed, optimizer=opt)


def _fit(gp, X, y):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gp.fit(X, y)
    return gp


def select_gp(F_tr, y_tr, F_c, seed, prior_mu=None):
    gp = _fit(_make_gp(F_tr.shape[1], seed, prior_mu), F_tr, y_tr)
    k = gp.kernel_
    Xf, yf = F_tr.copy(), y_tr.copy()
    av = np.arange(len(F_c))
    chosen, scores, preds = [], [], []
    for _ in range(min(BATCH, len(av))):
        mu, sd = gp.predict(F_c[av], return_std=True)
        lcb = mu - BETA * sd
        j = int(np.argmin(lcb)); i = int(av[j])
        chosen.append(i); scores.append(float(lcb[j])); preds.append((float(mu[j]), float(sd[j])))
        Xf = np.vstack([Xf, F_c[i]]); yf = np.append(yf, mu[j]); av = np.delete(av, j)
        gp = _fit(_make_gp(F_tr.shape[1], seed, kernel=k), Xf, yf)
    return chosen, scores, preds, str(k)


def select_ridge(F_tr, y_tr, F_c, rng):
    from sklearn.linear_model import BayesianRidge
    P = lambda F: np.hstack([F, F ** 2])  # noqa: E731
    br = BayesianRidge(fit_intercept=True).fit(P(F_tr), y_tr)
    Pc = P(F_c); mu = br.predict(Pc)
    chosen, scores, preds, taken = [], [], [], set()
    for _ in range(min(BATCH, len(F_c))):
        w = rng.multivariate_normal(br.coef_, br.sigma_)
        s = Pc @ w + br.intercept_
        s[list(taken)] = np.inf
        j = int(np.argmin(s)); taken.add(j)
        chosen.append(j); scores.append(float(s[j])); preds.append((float(mu[j]), None))
    return chosen, scores, preds, f"alpha_={br.alpha_:.4g} lambda_={br.lambda_:.4g}"


def _blr_posterior(Phi, y, pv, tau2, s2):
    A = Phi.T @ Phi / s2 + np.diag(1.0 / (tau2 * pv))
    L = np.linalg.cholesky(A)
    Sig = np.linalg.solve(L.T, np.linalg.solve(L, np.eye(len(pv))))
    m = Sig @ Phi.T @ y / s2
    return m, Sig


def _blr_evidence(Phi, y, pv, tau2, s2):
    n = len(y)
    K = s2 * np.eye(n) + Phi @ np.diag(tau2 * pv) @ Phi.T
    L = np.linalg.cholesky(K)
    a = np.linalg.solve(L, y)
    return -0.5 * a @ a - np.log(np.diag(L)).sum() - 0.5 * n * np.log(2 * np.pi)


def select_pridge(F_tr, y_tr, F_c, rng, v):
    P = lambda F: np.hstack([F, F ** 2])  # noqa: E731
    pv = np.concatenate([v, v])
    Phi = P(F_tr); y0 = y_tr.mean(); ys = y_tr.std() or 1.0
    y = (y_tr - y0) / ys
    best = None
    for tau2 in np.logspace(-4, 1, 11):
        for s2 in np.logspace(-3, 0.5, 8):
            e = _blr_evidence(Phi, y, pv, tau2, s2)
            if best is None or e > best[0]:
                best = (e, tau2, s2)
    _, tau2, s2 = best
    m, Sig = _blr_posterior(Phi, y, pv, tau2, s2)
    Pc = P(F_c); mu = Pc @ m * ys + y0
    chosen, scores, preds, taken = [], [], [], set()
    for _ in range(min(BATCH, len(F_c))):
        w = rng.multivariate_normal(m, Sig)
        s = (Pc @ w) * ys + y0
        s[list(taken)] = np.inf
        j = int(np.argmin(s)); taken.add(j)
        chosen.append(j); scores.append(float(s[j])); preds.append((float(mu[j]), None))
    return chosen, scores, preds, f"tau2={tau2:.3g} s2={s2:.3g}"


# ------------------------------------------------------------------ campaign
def run_v2(ev: Evaluator, d: int, seed: int, model: str, featurize, prior=None):
    """model in {'random','b0g','gp','ridge','pridge'}; featurize(U) -> surrogate input matrix (x + z-scored hints);
    prior = GP prior means per surrogate dim (NaN = none) for 'gp', or prior variances per dim for 'pridge'."""
    rng = np.random.default_rng(seed + 1000)
    seen = set()

    def evaluate(u, info):
        seen.add(np.round(np.clip(u, 0, 1), 12).tobytes())
        ev(u, info)
    for u in init_design(d, seed):
        evaluate(u, dict(round=0, selected_by="init"))
    rnd = 0
    while True:
        rnd += 1
        if model == "random":
            for u in rng.random((BATCH, d)):
                evaluate(u, dict(round=rnd, selected_by="random"))
            continue
        Xtr, ytr = ev.train()
        t0 = time.time()
        C, src = candidates(d, seed, rnd, Xtr, ytr, seen)
        if model == "b0g":
            ch = rng.choice(len(C), min(BATCH, len(C)), replace=False)
            for i in ch:
                evaluate(C[i], dict(round=rnd, selected_by="b0g", cand_source=src[i], n_candidates=len(C)))
            continue
        F_all = featurize(np.vstack([Xtr, C]))
        F_tr, F_c = F_all[:len(Xtr)], F_all[len(Xtr):]
        t_feat = time.time() - t0
        if model == "gp":
            ch, sc, pr, desc = select_gp(F_tr, ytr, F_c, seed, prior)
        elif model == "ridge":
            ch, sc, pr, desc = select_ridge(F_tr, ytr, F_c, rng)
        else:
            ch, sc, pr, desc = select_pridge(F_tr, ytr, F_c, rng, prior)
        acq = time.time() - t0
        for i, s, p in zip(ch, sc, pr):
            evaluate(C[i], dict(round=rnd, selected_by=model, cand_source=src[i], score=s, pred_mu=p[0], pred_sd=p[1], surrogate=desc,
                                acq_s=round(acq, 3), feat_s=round(t_feat, 3), n_candidates=len(C)))
