"""v20 routers A-G (+ SP*, logistic, U) over the frozen 16-candidate menu. NumPy only (runs on box and PC .venv-bench).
Definitions: research/v20_router_design_external.md (report) with research/laya_v20_R_protocol.md §3-4.

A state passed to route() is a dict with: spec, cands (template ids, len K), parent_rho, m0, m1, t0, t1, delta,
eval_idx, parent_u (10). Child outcomes are never in the state; update() receives only the chosen child's rho.
"""
from __future__ import annotations

from collections import deque

import numpy as np

EPS_IMP = 1e-9
FAMS = 5


def softmax(x):
    x = np.asarray(x, float)
    e = np.exp(x - x.max())
    return e / e.sum()


def random_argmax(v, rng):
    v = np.asarray(v, float)
    m = v.max()
    idx = np.flatnonzero(v >= m - 0.0)
    return int(idx[rng.integers(len(idx))]) if len(idx) > 1 else int(idx[0])


def random_argmin(v, rng):
    return random_argmax(-np.asarray(v, float), rng)


class SpecCtx:
    """Cached per-spec expert quantities for the 16 templates (protocol §3). flat=True -> F1-F5 tables uniform."""

    def __init__(self, spec_table: dict, flat: bool = False):
        T = spec_table["templates"]
        self.flat = flat
        self.n_t = len(T)
        self.L = np.ones((self.n_t, FAMS)) if flat else np.array([t["L"] for t in T])          # [16, 5]
        self.Lc = np.ones((self.n_t, 2, FAMS)) if flat else np.array([[t["L_cond"]["p0"], t["L_cond"]["p1"]] for t in T])
        self.J = np.ones(self.n_t) if flat else np.array([t["J"] for t in T])
        self.groups = list(spec_table["groups"])
        self.gidx = np.array([self.groups.index(t["group"]) for t in T])
        self.prior_m = np.array([0.5 if flat else spec_table["prior"][g]["m"] for g in self.groups])
        self.support = np.exp(np.log(self.L).mean(axis=1))                                  # geo-mean of 5 L
        self.meanlogL = np.log(self.L).mean(axis=1)
        self.sig = np.array([0 if t["signal"] == "throttle" else 1 for t in T])
        self.dir = np.array([t["direction"] for t in T], float)
        self.win = np.array([t["window"] for t in T], float)
        self.key_k = np.arange(self.n_t)                                                     # (signal, interval, dir)
        self.key_h = self.sig * 2 + (self.dir < 0)                                           # (signal, dir)
        self.sd_onehot = np.eye(4)[self.sig * 2 + (self.dir < 0)]                            # signal x direction

    def advice(self, cands, rows=("F1", "F2", "F3", "F4", "F5", "J", "U")):
        c = np.asarray(cands)
        out = []
        for r in rows:
            if r == "U":
                v = np.ones(len(c))
            elif r == "J":
                v = self.J[c]
            else:
                v = self.L[c, int(r[1]) - 1]
            out.append(v / v.sum())
        return np.array(out)                                                                  # [rows, K]


def in_window(ctx, cands, t):
    w = ctx.win[np.asarray(cands)]
    return ((t >= w[:, 0] - 1e-9) & (t <= w[:, 1] + 1e-9)).astype(float)


class Router:
    name = "base"

    def reset(self, ctx: SpecCtx, rng):
        self.ctx, self.rng, self.pending = ctx, rng, None

    def route(self, state):
        raise NotImplementedError

    def update(self, chosen, child_rho):
        i, parent = self.pending[0], self.pending[1]
        assert i == chosen
        self.pending = None
        return int(child_rho < parent - EPS_IMP)


class Uniform(Router):
    name = "U"

    def route(self, s):
        i = int(self.rng.integers(len(s["cands"])))
        self.pending = (i, s["parent_rho"])
        return i


class TS(Router):
    """A: per-group Dirichlet/Beta Thompson sampling (report 'A · Thompson sampling')."""
    name = "A"

    def reset(self, ctx, rng):
        super().reset(ctx, rng)
        G = len(ctx.groups)
        self.wins, self.losses = np.zeros(G), np.zeros(G)

    def route(self, s):
        c = np.asarray(s["cands"])
        g_of = self.ctx.gidx[c]
        present = sorted(set(g_of.tolist()))
        m = self.ctx.prior_m
        draws = np.array([self.rng.beta(2 * m[g] + self.wins[g], 2 * (1 - m[g]) + self.losses[g]) for g in present])
        g = present[random_argmax(draws, self.rng)]
        ix = np.flatnonzero(g_of == g)
        sup = self.ctx.support[c[ix]]
        i = int(ix[self.rng.choice(len(ix), p=sup / sup.sum())])
        self.pending = (i, s["parent_rho"], g)
        return i

    def update(self, chosen, child_rho):
        g = self.pending[2]
        r = super().update(chosen, child_rho)
        self.wins[g] += r
        self.losses[g] += 1 - r
        return r


class EXP4(Router):
    """B: EXP4 over 7 advice policies (F1-F5, J, U). fixed=True: weights stay at h=0. rows: policy subset."""

    def __init__(self, eta=0.005, fixed=False, rows=("F1", "F2", "F3", "F4", "F5", "J", "U"), name="B"):
        self.eta, self.fixed, self.rows, self.name = eta, fixed, tuple(rows), name

    def reset(self, ctx, rng):
        super().reset(ctx, rng)
        self.h = np.zeros(len(self.rows))

    def route(self, s):
        A = self.ctx.advice(s["cands"], self.rows)
        K = A.shape[1]
        pi = 0.9 * (softmax(self.h) @ A) + 0.1 / K
        pi = pi / pi.sum()
        i = int(self.rng.choice(K, p=pi))
        self.pending = (i, s["parent_rho"], A[:, i].copy(), float(pi[i]))
        self.last_pi = pi
        return i

    def update(self, chosen, child_rho):
        votes, prob = self.pending[2], self.pending[3]
        r = super().update(chosen, child_rho)
        if not self.fixed:
            self.h += self.eta * r * votes / prob
            self.h -= self.h.max()
        return r


class AOS(Router):
    """C: adaptive pursuit basic form over A's groups."""
    name = "C"

    def reset(self, ctx, rng):
        super().reset(ctx, rng)
        m = ctx.prior_m
        self.G = len(m)
        self.Q = m.copy()
        self.P = 0.1 / self.G + 0.9 * m / m.sum()

    def route(self, s):
        c = np.asarray(s["cands"])
        g_of = self.ctx.gidx[c]
        present = np.array(sorted(set(g_of.tolist())))
        p = self.P[present] / self.P[present].sum()
        g = int(present[self.rng.choice(len(present), p=p)])
        ix = np.flatnonzero(g_of == g)
        i = int(ix[self.rng.integers(len(ix))])
        self.pending = (i, s["parent_rho"], g)
        return i

    def update(self, chosen, child_rho):
        g = self.pending[2]
        r = super().update(chosen, child_rho)
        self.Q[g] = 0.8 * self.Q[g] + 0.2 * r
        best = random_argmax(self.Q, self.rng)
        target = np.full(self.G, 0.1 / self.G)
        target[best] = 1 - 0.1 + 0.1 / self.G
        self.P = 0.8 * self.P + 0.2 * target
        return r


class ComboScore(Router):
    """D: combination improvement rate with reuse penalty (last 32 choices)."""
    name = "D"

    def reset(self, ctx, rng):
        super().reset(ctx, rng)
        self.q = deque(maxlen=32)
        self.prev_k = None

    def route(self, s):
        c = np.asarray(s["cands"])
        K = len(c)
        if self.rng.random() < 0.1:
            i = int(self.rng.integers(K))
        else:
            ks, hs = self.ctx.key_k[c], self.ctx.key_h[c]
            Sk, Nk, Sh, Nh = {}, {}, {}, {}
            for k, h, r in self.q:
                Sk[k] = Sk.get(k, 0) + r; Nk[k] = Nk.get(k, 0) + 1
                Sh[h] = Sh.get(h, 0) + r; Nh[h] = Nh.get(h, 0) + 1
            vh = np.array([(1 + Sh.get(h, 0)) / (2 + Nh.get(h, 0)) for h in hs])
            vk = np.array([(3 * vh[j] + Sk.get(k, 0)) / (3 + Nk.get(k, 0)) for j, k in enumerate(ks)])
            score = vk + 0.1 * np.tanh(self.ctx.meanlogL[c]) - 0.1 * (ks == self.prev_k)
            i = random_argmax(score, self.rng)
        self.pending = (i, s["parent_rho"], int(self.ctx.key_k[c[i]]), int(self.ctx.key_h[c[i]]))
        return i

    def update(self, chosen, child_rho):
        k, h = self.pending[2], self.pending[3]
        r = super().update(chosen, child_rho)
        self.q.append((k, h, r))
        self.prev_k = k
        return r


# ---------------------------------------------------------------- E: contextual rank gate
def gate_z(s, recent_rate, mask_time=False):
    t0, t1 = (0.0, 0.0) if mask_time else (s["t0"] / 50.0, s["t1"] / 50.0)
    return np.array([s["eval_idx"] / 100.0, recent_rate, s["m0"], s["m1"], t0, t1], float)


def gate_v(ctx, s, same_ratio, mask_time=False):
    c = np.asarray(s["cands"])
    K = len(c)
    if mask_time:
        iw = np.zeros((K, 2))
    else:
        iw = np.stack([in_window(ctx, c, s["t0"]), in_window(ctx, c, s["t1"])], axis=1)
    return np.concatenate([iw, ctx.sd_onehot[c], np.full((K, 1), s["delta"]), same_ratio[:, None]], axis=1)  # [K, 8]


V_NUMERIC = [6, 7]          # delta, same-combination ratio are standardised; binary columns are not


def hist_feats(ctx, cands, recent):
    rate = float(np.mean([r for _, r in recent])) if recent else 0.5
    g = ctx.gidx[np.asarray(cands)]
    same = np.array([np.mean([gg == x for gg, _ in recent]) if recent else 0.0 for x in g], float)
    return rate, same


class Gate(Router):
    name = "E"

    def __init__(self, model: dict, mask_time=False, name="E"):
        self.m, self.mask_time, self.name = model, mask_time, name
        self.W, self.b, self.beta = np.array(model["W"]), np.array(model["b"]), np.array(model["beta"])
        self.zmu, self.zsd = np.array(model["z_mu"]), np.array(model["z_sd"])
        self.vmu, self.vsd = np.array(model["v_mu"]), np.array(model["v_sd"])

    def reset(self, ctx, rng):
        super().reset(ctx, rng)
        self.recent = deque(maxlen=8)

    def scores(self, s):
        ctx = self.ctx
        rate, same = hist_feats(ctx, s["cands"], self.recent)
        z = (gate_z(s, rate, self.mask_time) - self.zmu) / self.zsd
        V = gate_v(ctx, s, same, self.mask_time)
        V[:, V_NUMERIC] = (V[:, V_NUMERIC] - self.vmu) / self.vsd
        A = ctx.advice(s["cands"])
        w = softmax(self.W @ z + self.b)
        return np.log(w @ A + 1e-9) + V @ self.beta

    def route(self, s):
        sc = self.scores(s)
        K = len(sc)
        p = 0.9 * softmax(sc) + 0.1 / K
        i = int(self.rng.choice(K, p=p / p.sum()))
        self.pending = (i, s["parent_rho"], int(self.ctx.gidx[s["cands"][i]]))
        return i

    def update(self, chosen, child_rho):
        g = self.pending[2]
        r = super().update(chosen, child_rho)
        self.recent.append((g, r))
        return r


# ---------------------------------------------------------------- F / G features
def lin_feats(ctx, s):
    """Raw F features [K, 20]: 1, 5 logL, 4 sig x dir one-hot, 2 in-window, 5 progress x logL, m0*dir, m1*dir, delta."""
    c = np.asarray(s["cands"])
    K = len(c)
    logL = np.log(ctx.L[c])
    prog = s["eval_idx"] / 100.0
    iw = np.stack([in_window(ctx, c, s["t0"]), in_window(ctx, c, s["t1"])], axis=1)
    d = ctx.dir[c][:, None]
    return np.concatenate([np.ones((K, 1)), logL, ctx.sd_onehot[c], iw, prog * logL,
                           s["m0"] * d, s["m1"] * d, np.full((K, 1), s["delta"])], axis=1)


F_NUMERIC = list(range(1, 6)) + list(range(12, 20))


class LinUCB(Router):
    name = "F"

    def __init__(self, mu, sd, alpha=0.5):
        self.mu, self.sd, self.alpha = np.array(mu), np.array(sd), alpha

    def reset(self, ctx, rng):
        super().reset(ctx, rng)
        d = 20
        self.Ainv, self.bv = np.eye(d), np.zeros(d)

    def x(self, s):
        X = lin_feats(self.ctx, s)
        X[:, F_NUMERIC] = np.clip((X[:, F_NUMERIC] - self.mu) / self.sd, -3, 3)
        return X

    def route(self, s):
        X = self.x(s)
        th = self.Ainv @ self.bv
        ucb = X @ th + self.alpha * np.sqrt(np.einsum("ij,jk,ik->i", X, self.Ainv, X))
        i = random_argmax(ucb, self.rng)
        self.pending = (i, s["parent_rho"], X[i].copy())
        return i

    def update(self, chosen, child_rho):
        x = self.pending[2]
        r = super().update(chosen, child_rho)
        Ax = self.Ainv @ x
        self.Ainv -= np.outer(Ax, Ax) / (1.0 + x @ Ax)                                       # Sherman-Morrison
        self.bv += r * x
        return r


def ridge_feats(ctx, s):
    X = lin_feats(ctx, s)
    K = X.shape[0]
    return np.concatenate([X, np.tile(np.asarray(s["parent_u"], float), (K, 1)), np.full((K, 1), s["parent_rho"])], 1)


class Ridge(Router):
    """G: child-rho ridge, eps=.1 uniform else argmin prediction; online sufficient-statistic update."""
    name = "G"

    def __init__(self, model):
        self.mu, self.sd = np.array(model["x_mu"]), np.array(model["x_sd"])
        self.ymu, self.ysd = model["y_mu"], model["y_sd"]
        self.XtX0, self.Xty0 = np.array(model["XtX"]), np.array(model["Xty"])
        d = self.XtX0.shape[0]
        self.Lam = np.eye(d); self.Lam[0, 0] = 0.0

    def reset(self, ctx, rng):
        super().reset(ctx, rng)
        self.XtX, self.Xty = self.XtX0.copy(), self.Xty0.copy()
        self.theta = np.linalg.solve(self.XtX + self.Lam, self.Xty)

    def x(self, s):
        X = ridge_feats(self.ctx, s)
        X[:, 1:] = (X[:, 1:] - self.mu) / self.sd
        return X

    def route(self, s):
        X = self.x(s)
        K = X.shape[0]
        if self.rng.random() < 0.1:
            i = int(self.rng.integers(K))
        else:
            i = random_argmin(X @ self.theta, self.rng)
        self.pending = (i, s["parent_rho"], X[i].copy())
        return i

    def update(self, chosen, child_rho):
        x = self.pending[2]
        r = super().update(chosen, child_rho)
        y = (child_rho - self.ymu) / self.ysd
        self.XtX += np.outer(x, x)
        self.Xty += x * y
        self.theta = np.linalg.solve(self.XtX + self.Lam, self.Xty)
        return r


class FixedScore(Router):
    """SP* / logistic: fixed per-template score, argmax with router-RNG tie break, no update."""

    def __init__(self, score_by_template: np.ndarray, name):
        self.sc, self.name = np.asarray(score_by_template, float), name

    def route(self, s):
        i = random_argmax(self.sc[np.asarray(s["cands"])], self.rng)
        self.pending = (i, s["parent_rho"])
        return i
