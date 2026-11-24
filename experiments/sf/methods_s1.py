"""Arm B of the S1 A/B pre-registration (research/laya_v5_arch_ab_prereg.md): GP + S1 edit candidates.

Identical to methods_v2.run_v2(model='gp', featurize=identity, prior=None) (= arm A, B1_gp) except for the candidate
pool: after methods_v2.candidates() builds the regular pool of size N, round(MIX * N) regular candidates chosen
uniformly at random (rng 9500 + 1000*seed + rnd) are set aside as the fill reserve and replaced by S1 edit candidates
(experiments.laya_v5.router_arch). Pool size stays N; the same select_gp (LCB beta 2, Kriging-believer batch 12)
picks; same evaluator, init design, budget and stopping rule. S1 does NOT enter the GP prior or features.
With MIX = 0 the run is identical to arm A (tests/test_laya_v5_router_arch.py).
"""
from __future__ import annotations

import time

import numpy as np

from . import methods_v2 as M2
from .methods_v2 import BATCH, candidates, init_design, select_gp

MIX = 0.25
N_BASES = 4
DELTA = (0.1, 0.3)
MAX_TRIES = 5


def s1_pool(d, seed, rnd, Xtr, ytr, seen, spec, router, mix=MIX, log=None):
    C, src = candidates(d, seed, rnd, Xtr, ytr, seen)
    N = len(C)
    n_s1 = int(round(mix * N))
    meta = [None] * N
    if n_s1 == 0 or router is None:
        return C, src, meta, dict(n=N, n_s1=0, n_fill=0)
    rng = np.random.default_rng(9500 + 1000 * seed + rnd)
    drop = rng.permutation(N)[:n_s1]                       # set aside, in random order = fill order
    keep = np.setdiff1d(np.arange(N), drop)
    order = np.argsort(ytr)[:N_BASES]
    bases = [Xtr[i] for i in order]
    taken = set(seen) | {np.round(C[i], 12).tobytes() for i in keep}
    elog = [] if log is None else log
    edits = M2_edits(spec, router, bases, n_s1, rng, taken, elog)
    newC, newsrc, newmeta = [C[i] for i in keep], [src[i] for i in keep], [None] * len(keep)
    in_pool = {np.round(c, 12).tobytes() for c in newC} | {np.round(e[0], 12).tobytes() for e in edits if e is not None}
    fill_iter = iter(drop)
    n_fill = 0
    for e in edits:
        if e is None:                                      # failed slot -> next set-aside regular candidate
            j = next(fill_iter)
            while np.round(C[j], 12).tobytes() in in_pool:
                j = next(fill_iter)
            in_pool.add(np.round(C[j], 12).tobytes())
            newC.append(C[j]); newsrc.append(src[j] + "_fill"); newmeta.append(None); n_fill += 1
        else:
            newC.append(e[0]); newsrc.append("s1_edit"); newmeta.append(e[1])
    assert len(newC) == N
    return np.vstack(newC), newsrc, newmeta, dict(n=N, n_s1=n_s1 - n_fill, n_fill=n_fill,
                                                   n_attempts=len(elog))


def M2_edits(spec, router, bases, n, rng, taken, log):
    from ..laya_v5.router_arch import make_edits
    return make_edits(spec, router, bases, n, rng, taken, DELTA, MAX_TRIES, log)


def run_s1arm(ev, d, seed, spec, router, mix=MIX, edit_log=None):
    """Mirror of methods_v2.run_v2 for model 'gp', identity features, no prior."""
    seen = set()

    def evaluate(u, info):
        seen.add(np.round(np.clip(u, 0, 1), 12).tobytes())
        ev(u, info)
    for u in init_design(d, seed):
        evaluate(u, dict(round=0, selected_by="init"))
    rnd = 0
    while True:
        rnd += 1
        Xtr, ytr = ev.train()
        t0 = time.time()
        C, src, meta, pinfo = s1_pool(d, seed, rnd, Xtr, ytr, seen, spec, router, mix, edit_log)
        t_feat = time.time() - t0
        ch, sc, pr, desc = select_gp(Xtr, ytr, C, seed, None)
        acq = time.time() - t0
        for i, s, p in zip(ch, sc, pr):
            m = meta[i]
            s1 = None if m is None else {k: m[k] for k in ("predicate", "role", "signal", "scale", "location",
                                                           "statistic", "direction", "delta", "stat_before",
                                                           "stat_after", "table_source")}
            evaluate(C[i], dict(round=rnd, selected_by="gp_s1", cand_source=src[i], score=s, pred_mu=p[0],
                                pred_sd=p[1], surrogate=desc, acq_s=round(acq, 3), feat_s=round(t_feat, 3),
                                n_candidates=len(C), pool=pinfo, s1=s1))
