"""v7 routers and campaign loop (research/laya_v7_protocol.md).

Everything is the v6 direct-edit procedure (experiments/laya_v6/direct_edit.py) except how F1 (signal choice) is
obtained. F2-F5 and the condition draw always come from the S1 table (L1); the inverse-CDF draws use the same
uniforms (common random numbers) as v6.

F1 modes:
  s1       : F1 = S1 table Q1                                   (= v6 L1)
  mix      : F1 = 0.5 * P_S1 + 0.5 * uniform                    (EXP1 MIX-F1)
  uniform  : F1 = uniform                                       (EXP3 FIX-U1, and the start of ADAPT-U)
  adapt=True (EXP3 ADAPT-U / ADAPT-S1): per campaign, per atom (predicate) and pedal (signal):
      count_a(s) = number of simulated edits with atom a and signal s whose child rho < parent rho
      n_a        = number of simulated edits with atom a (any signal)
      n_a == 0 -> P_a = p0_a (the initial F1, unchanged)
      n_a >= 1 -> w(s) = 2 * p0_a(s) + count_a(s);  P_a(s) = 0.8 * w(s) / sum(w) + 0.2 / |signals|
      (2 and 0.2 are fixed design constants). Fallback (Sobol) slots and init points never update.
Within-campaign robustness feedback drives ONLY this F1 update; it never enters Laya, a table, or F2-F5.

Sequential build: each slot's candidate is built right before it is simulated (needed for the adaptive F1). With a
non-adaptive F1 this is identical to v6's build-all-then-simulate (tested by replaying v6 L1 logs).
"""
from __future__ import annotations

import time

import numpy as np

from ..laya_ft import questions as QR
from ..laya_v5.router_arch import LOC_Q, apply_edit, check_edit
from ..laya_v6 import direct_edit as DE
from ..sf import arch
from ..sf import methods as M1
from ..sf import methods_v2 as M2

W_PRIOR = 2.0        # fixed design constant
EPS_UNIFORM = 0.2    # fixed design constant
MIX_RATIO = 0.5      # EXP1, single value


class V7Router(DE.DirectRouter):
    def __init__(self, spec, s1_table: DE.Table, f1_mode: str = "s1", adapt: bool = False):
        super().__init__(spec, s1_table)
        assert f1_mode in ("s1", "mix", "uniform"), f1_mode
        self.f1_mode, self.adapt = f1_mode, adapt
        self.p0 = {}
        for c in self.conds:
            p = c["predicate"]
            opts, w = self.t.get(spec, p, f"{p}.Q1")
            u = np.full(len(opts), 1.0 / len(opts))
            if f1_mode == "s1":
                q = w.copy()
            elif f1_mode == "mix":
                q = MIX_RATIO * w + (1 - MIX_RATIO) * u
            else:
                q = u
            self.p0[p] = (list(opts), q / q.sum())
        self.count = {p: np.zeros(len(o)) for p, (o, _q) in self.p0.items()}
        self.n_obs = {p: 0 for p in self.p0}

    def f1(self, pred):
        opts, p0 = self.p0[pred]
        if not self.adapt or self.n_obs[pred] == 0:
            return opts, p0
        w = W_PRIOR * p0 + self.count[pred]
        return opts, (1 - EPS_UNIFORM) * w / w.sum() + EPS_UNIFORM / len(opts)

    def observe(self, pred, signal, improved: bool):
        if not self.adapt:
            return
        opts = self.p0[pred][0]
        self.n_obs[pred] += 1
        if improved:
            self.count[pred][opts.index(signal)] += 1

    def f1_state(self):
        return {p: dict(zip(self.f1(p)[0], [round(float(x), 6) for x in self.f1(p)[1]])) for p in self.p0}

    def sample(self, u6):
        """Same chain and uniforms as v6 DirectRouter.sample; only the Q1 distribution comes from self.f1."""
        uc, us, usc, ul, ust, ud = u6
        c = self.conds[min(int(uc * len(self.conds)), len(self.conds) - 1)]
        p = c["predicate"]
        probs = {}

        def pick_dist(qid, opts, w, u):
            i = DE._icdf(opts, w, u)
            probs[qid] = dict(choice=opts[i], p=float(w[i]), dist={o: round(float(x), 6) for o, x in zip(opts, w)})
            return opts[i]

        def pick(qid, u):
            opts, w = self.t.get(self.spec, p, qid)
            return pick_dist(qid, opts, w, u)
        o1, w1 = self.f1(p)
        sig = pick_dist(f"{p}.Q1", o1, w1, us)
        scale = int(pick(f"{p}.Q2.{sig}", usc))
        loc = 1 if scale == 1 else int(pick(f"{p}.{LOC_Q[scale]}.{sig}.{scale}", ul))
        stat = pick(f"{p}.Q6.{sig}", ust)
        q7 = self.q7_qid(p, sig, scale, loc, stat)
        opts, w = self.t.get(self.spec, p, q7)
        pq = dict(zip(opts, w))
        p_up = float(pq["lower"] if c["role"] == "violate" else pq["higher"])
        direction = 1 if ud < p_up else -1
        probs[q7] = dict(choice=("increase" if direction > 0 else "decrease"), p=p_up if direction > 0 else 1 - p_up,
                         dist={o: round(float(x), 6) for o, x in pq.items()})
        a, b = QR.window(self.T, scale, loc)
        return dict(predicate=p, role=c["role"], signal=sig, signal_index=self.sigs.index(sig), scale=scale,
                    location=loc, window=(a, b), statistic=stat, direction=direction, p_increase=p_up,
                    p_condition=1.0 / len(self.conds), probs=probs)


def build_slot(spec, router, seed, rnd, slot, perm, Xb, base_ids, taken, fb, elog):
    """One slot exactly as v6 build_round's loop body."""
    nb = len(Xb)
    bi = int(perm[slot % nb])
    base = Xb[bi]
    for att in range(DE.MAX_TRIES):
        u6 = DE._rng(DE.STREAM["COND"], seed, rnd, slot, att).random(6)
        delta = float(DE._rng(DE.STREAM["MAG"], seed, rnd, slot, att).uniform(*DE.DELTA))
        c = router.sample(u6)
        u1 = apply_edit(spec, base, c, delta)
        chk = check_edit(spec, base, u1, c)
        key = np.round(np.clip(u1, 0, 1), 12).tobytes()
        reason = None if chk["effective"] else "no_effective_change"
        if reason is None and key in taken:
            reason = "duplicate"
        elog.append(dict(round=rnd, slot=slot, attempt=att, parent_eval_idx=base_ids[bi], delta=delta,
                         reason=reason, **{k: c[k] for k in ("predicate", "role", "signal", "scale", "location",
                                                              "statistic", "direction", "p_increase")}, **chk))
        if reason is None:
            return u1, dict(cand_source="edit", parent_eval_idx=base_ids[bi], parent_rank=bi, attempts=att + 1,
                            delta=delta, edit={k: c[k] for k in ("predicate", "role", "signal", "scale", "location",
                                                                 "window", "statistic", "direction", "p_increase",
                                                                 "p_condition", "probs")},
                            stat_before=chk["stat_before"], stat_after=chk["stat_after"], moved=chk["moved"],
                            eps=chk["eps"])
    u, idx = fb.next(taken)
    return u, dict(cand_source="fallback_sobol", fallback_index=idx, attempts=DE.MAX_TRIES)


def run_campaign(spec, seed, router: V7Router, sut, record, budget=DE.BUDGET, traj=None):
    """-> (outcome, evaluator, search_s, elog). traj (list) gets one row per simulated edit with the F1 state."""
    d = arch.dims(spec)
    ev = M1.Evaluator(sut, budget, record)
    fb = DE.FallbackStream(d, seed)
    elog, search_s, outcome = [], 0.0, "budget"
    best = float("inf")
    try:
        for u in M2.init_design(d, seed):
            r = ev(u, dict(round=0, slot=None, cand_source="init"))
            best = min(best, r) if r is not None else best
        rnd = 0
        while True:
            rnd += 1
            t0 = time.time()
            valid_ids = [i + 1 for i, ok in enumerate(ev.valid) if ok]
            Xtr, ytr = ev.train()
            order = np.argsort(ytr)[:DE.N_BASES]                   # identical to v5 / v6
            Xb = [Xtr[i] for i in order]
            base_ids = [valid_ids[i] for i in order]
            perm = DE._rng(DE.STREAM["PAR"], seed, rnd).permutation(len(Xb))
            search_s += time.time() - t0
            for slot in range(DE.ROUND):
                t1 = time.time()
                f1_before = router.f1_state()
                u, info = build_slot(spec, router, seed, rnd, slot, perm, Xb, base_ids, set(ev.cache), fb, elog)
                dt = time.time() - t1
                search_s += dt
                info = dict(info, round=rnd, slot=slot, search_s_slot=round(dt, 5), f1_before=f1_before)
                if info["cand_source"] == "edit":
                    pidx = info["parent_eval_idx"]
                    info["parent_robustness"] = ev.y[pidx - 1]
                    info["parent_margins"] = record.margins.get(pidx)
                try:
                    rho = ev(u, info)
                finally:
                    last = record.rows[-1]
                    if last.get("robustness") is not None:
                        best = min(best, last["robustness"])
                    if info["cand_source"] == "edit":
                        e = info["edit"]
                        rc = last.get("robustness")
                        imp = rc is not None and rc < info["parent_robustness"]
                        router.observe(e["predicate"], e["signal"], bool(imp))
                        if traj is not None:
                            traj.append(dict(eval_idx=last["eval_idx"], round=rnd, slot=slot, atom=e["predicate"],
                                             signal=e["signal"], improved=bool(imp),
                                             improvement=(info["parent_robustness"] - rc) if rc is not None else None,
                                             best_rho=best, f1_before=f1_before, f1_after=router.f1_state(),
                                             counts={p: v.tolist() for p, v in router.count.items()},
                                             n_obs=dict(router.n_obs)))
                del rho
    except M1.Falsified:
        outcome = "falsified"
    except M1.BudgetExhausted:
        pass
    return outcome, ev, search_s, elog
