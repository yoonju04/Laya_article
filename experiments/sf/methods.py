"""Search methods. All share: the SUT evaluator (Evaluator), the budget accounting, the seed protocol and (where a
method has one) the same 12-point initial design = pool rows chosen by np.random.default_rng(seed).

Pool-based (candidate domain = the fixed Sobol pool of the spec, no replacement):
  random   B0   uniform random order over the pool after the shared initial design
  gp_*     B1/O2/A0..A3  GP regression of robustness on standardized features, LCB = mu - beta*sigma (beta = 2,
                         fixed a priori; LCB was the most practical acquisition in Ramezani et al. TECS 2025),
                         batch of 12 by Kriging-believer fantasies (hyper-parameters frozen within a batch)
  ridge_*  B2/O1/A4/A5   Bayesian linear regression (sklearn BayesianRidge, precisions estimated by evidence
                         maximisation) on [features, features^2]; batch of 12 by Thompson sampling of the weight
                         posterior N(coef_, sigma_) (uncertainty valid only under the linear-Gaussian model; NOT
                         presented as calibrated)
Continuous domain [0,1]^d (different candidate generation by design, documented):
  turbo1   B3a  TuRBO-1 reference code (uber-research/TuRBO), batch 12, first trust region started from the shared
                initial design (adaptation: the reference draws its own Latin hypercube)
  cmaes    B3b  pycma, popsize 12, sigma0 0.3, x0 = best point of the shared initial design, bounds [0,1]
"""
from __future__ import annotations

import time
import warnings

import numpy as np

INIT_N = 12
BATCH = 12
BETA = 2.0


class BudgetExhausted(Exception):
    pass


class Falsified(Exception):
    pass


class Evaluator:
    """Counts every attempted simulation against the budget (invalid ones too); stops at the first violation
    (ARCH-COMP convention); exact duplicate proposals are not re-simulated but still consume budget."""

    def __init__(self, sut_fn, budget: int, record_fn):
        self.sut_fn, self.budget, self.record = sut_fn, budget, record_fn
        self.n = 0
        self.cache: dict[bytes, dict] = {}
        self.X, self.y, self.valid = [], [], []

    def __call__(self, u, info: dict | None = None) -> float | None:
        if self.n >= self.budget:
            raise BudgetExhausted
        u = np.clip(np.asarray(u, float), 0.0, 1.0)
        key = np.round(u, 12).tobytes()
        dup = key in self.cache
        res = dict(self.cache[key]) if dup else self.sut_fn(u)
        if not dup:
            self.cache[key] = res
        self.n += 1
        self.record(dict(eval_idx=self.n, x=u.tolist(), duplicate=dup, **res, **(info or {})))
        self.X.append(u)
        self.y.append(res["robustness"])
        self.valid.append(res["status"] == "valid")
        if res["violation"]:
            raise Falsified
        return res["robustness"]

    def train(self):
        m = np.array(self.valid, bool)
        return np.asarray(self.X)[m], np.asarray([v for v, ok in zip(self.y, self.valid) if ok], float)


def init_indices(n_pool: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).choice(n_pool, INIT_N, replace=False)


# ------------------------------------------------------------------ surrogates
def _gp(X, y, seed, kernel=None):
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel
    if kernel is None:
        d = X.shape[1]
        kernel = ConstantKernel(1.0, (1e-2, 1e2)) * Matern(np.full(d, 1.0), (1e-2, 1e2), nu=2.5) + WhiteKernel(1e-3, (1e-6, 1e-1))
        gp = GaussianProcessRegressor(kernel, normalize_y=True, n_restarts_optimizer=2, random_state=seed)
    else:
        gp = GaussianProcessRegressor(kernel, normalize_y=True, optimizer=None)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gp.fit(X, y)
    return gp


def select_gp(F_tr, y_tr, F_pool, avail, seed):
    """Kriging believer batch of LCB minimisers among available pool rows."""
    gp = _gp(F_tr, y_tr, seed)
    k = gp.kernel_
    Xf, yf = F_tr.copy(), y_tr.copy()
    chosen, scores, preds = [], [], []
    av = np.array(sorted(avail))
    for _ in range(min(BATCH, len(av))):
        mu, sd = gp.predict(F_pool[av], return_std=True)
        lcb = mu - BETA * sd
        j = int(np.argmin(lcb))
        i = int(av[j])
        chosen.append(i); scores.append(float(lcb[j])); preds.append((float(mu[j]), float(sd[j])))
        Xf = np.vstack([Xf, F_pool[i]]); yf = np.append(yf, mu[j])
        av = np.delete(av, j)
        gp = _gp(Xf, yf, seed, kernel=k)
    return chosen, scores, preds, str(k)


def select_ridge(F_tr, y_tr, F_pool, avail, rng):
    from sklearn.linear_model import BayesianRidge
    P = lambda F: np.hstack([F, F ** 2])  # noqa: E731
    br = BayesianRidge(fit_intercept=True)
    br.fit(P(F_tr), y_tr)
    av = np.array(sorted(avail))
    Ppool = P(F_pool[av])
    mu = br.predict(Ppool)
    chosen, scores, preds = [], [], []
    taken = set()
    for _ in range(min(BATCH, len(av))):
        w = rng.multivariate_normal(br.coef_, br.sigma_)
        s = Ppool @ w + br.intercept_
        s[[j for j in range(len(av)) if j in taken]] = np.inf
        j = int(np.argmin(s))
        taken.add(j)
        chosen.append(int(av[j])); scores.append(float(s[j])); preds.append((float(mu[j]), None))
    return chosen, scores, preds, f"alpha_={br.alpha_:.4g} lambda_={br.lambda_:.4g}"


# ------------------------------------------------------------------ campaigns
def run_pool_method(ev: Evaluator, pool, F_pool, model: str, seed: int, H_pool=None):
    """model in {'random', 'gp', 'ridge'}; F_pool = standardized features per pool row (None for random)."""
    rng = np.random.default_rng(seed + 1000)
    avail = set(range(len(pool)))
    hint = lambda i: (H_pool[i].tolist() if H_pool is not None else None)  # noqa: E731
    for r, i in enumerate(init_indices(len(pool), seed)):
        avail.discard(int(i))
        ev(pool[i], dict(pool_index=int(i), round=0, laya_hints=hint(i), selected_by="init"))
    rnd = 0
    while True:
        rnd += 1
        if model == "random":
            av = np.array(sorted(avail))
            batch = rng.permutation(av)[:BATCH]
            info = [dict(score=None, pred_mu=None, pred_sd=None, surrogate=None)] * len(batch)
        else:
            Xtr, ytr = ev.train()
            # map trained points back to pool rows (pool methods only evaluate pool rows)
            rows = [_row(pool, x) for x in Xtr]
            F_tr = F_pool[rows]
            t0 = time.time()
            if model == "gp":
                batch, sc, pr, desc = select_gp(F_tr, ytr, F_pool, avail, seed)
            else:
                batch, sc, pr, desc = select_ridge(F_tr, ytr, F_pool, avail, rng)
            acq_s = time.time() - t0
            info = [dict(score=s, pred_mu=p[0], pred_sd=p[1], surrogate=desc, acq_s=round(acq_s, 3)) for s, p in zip(sc, pr)]
        for i, inf in zip(batch, info):
            avail.discard(int(i))
            ev(pool[i], dict(pool_index=int(i), round=rnd, laya_hints=hint(i), selected_by=model, **inf))


_ROWCACHE: dict[int, dict] = {}


def _row(pool, x) -> int:
    key = id(pool)
    if key not in _ROWCACHE:
        _ROWCACHE[key] = {np.round(p, 12).tobytes(): i for i, p in enumerate(pool)}
    return _ROWCACHE[key][np.round(np.clip(x, 0, 1), 12).tobytes()]


def run_turbo(ev: Evaluator, x_init: np.ndarray, d: int, seed: int, budget: int, turbo_ref: str):
    import sys
    sys.path.insert(0, turbo_ref)
    import torch
    from turbo import turbo_1 as T1
    np.random.seed(seed); torch.manual_seed(seed)
    first = {"done": False}
    orig = T1.latin_hypercube

    def lhs(n, dim):
        if not first["done"]:
            first["done"] = True
            return np.asarray(x_init, float)
        return orig(n, dim)
    T1.latin_hypercube = lhs
    try:
        def f(u):
            v = ev(u, dict(selected_by="turbo1"))
            return 1e6 if v is None else v   # invalid sim: worst value for the optimiser (still counted)
        t = T1.Turbo1(f=f, lb=np.zeros(d), ub=np.ones(d), n_init=INIT_N, max_evals=budget, batch_size=BATCH,
                      verbose=False, use_ard=True, max_cholesky_size=2000, n_training_steps=50, min_cuda=10 ** 9,
                      device="cpu", dtype="float64")
        t.optimize()
    finally:
        T1.latin_hypercube = orig


def run_cmaes(ev: Evaluator, x_init: np.ndarray, d: int, seed: int):
    import cma
    f0 = [ev(x, dict(selected_by="init", round=0)) for x in x_init]
    f0 = [1e6 if v is None else v for v in f0]
    x0 = np.asarray(x_init[int(np.argmin(f0))], float)
    es = cma.CMAEvolutionStrategy(x0, 0.3, {"popsize": BATCH, "bounds": [0, 1], "seed": seed, "verbose": -9})
    rnd = 0
    while True:
        rnd += 1
        X = es.ask()
        fx = []
        for x in X:
            v = ev(x, dict(selected_by="cmaes", round=rnd))
            fx.append(1e6 if v is None else v)
        es.tell(X, fx)
