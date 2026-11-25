"""v8 routers and campaign loop (research/laya_v8_protocol.md).

Identical to v7 (experiments/laya_v7/router_v7.py) except the F1 reward can be either:
  count : 1.0 if drho > 0 else 0.0                                       (v7 ADAPT-U / ADAPT-S1)
  rel   : clip(drho / rho_parent, 0.0, 1.0) if rho_parent > 0            (v8 REL-U / REL-S1)
          else (1.0 if violation else 0.0) if rho_parent == 0 else 0.0
where drho = rho_parent - rho_child for valid runs, and 0.0 for invalid runs (rho_child is None).
w_a(s) = 2 * p0_a(s) + sum_reward_a(s); P_a(s) = 0.8 * w_a(s) / sum(w_a) + 0.2 / |signals| once n_obs_a >= 1.
F6 is off (never read or updated; log-only / unused in table).
"""
from __future__ import annotations

import time

import numpy as np

from ..laya_v6 import direct_edit as DE
from ..laya_v7 import router_v7 as R7
from ..sf import arch
from ..sf import methods as M1
from ..sf import methods_v2 as M2


def compute_reward(rho_parent: float, rho_child: float | None, violation: bool, reward_mode: str = "rel") -> float:
    assert reward_mode in ("count", "rel"), reward_mode
    if rho_child is None:
        return 0.0
    drho = float(rho_parent) - float(rho_child)
    if reward_mode == "count":
        return 1.0 if drho > 0.0 else 0.0
    if rho_parent > 0.0:
        return float(np.clip(drho / float(rho_parent), 0.0, 1.0))
    if rho_parent == 0.0:
        return 1.0 if (violation or float(rho_child) < 0.0) else 0.0
    return 0.0


class V8Router(R7.V7Router):
    def __init__(self, spec, s1_table: DE.Table, f1_mode: str = "s1", adapt: bool = True, reward_mode: str = "rel"):
        super().__init__(spec, s1_table, f1_mode=f1_mode, adapt=adapt)
        assert reward_mode in ("count", "rel"), reward_mode
        self.reward_mode = reward_mode
        # Keep self.count as the alias to accumulated reward sums for compatibility with v7 inspection
        self.reward_sum = self.count

    def observe_reward(self, pred, signal, reward: float):
        if not self.adapt:
            return
        opts = self.p0[pred][0]
        self.n_obs[pred] += 1
        self.reward_sum[pred][opts.index(signal)] += float(reward)

    def observe(self, pred, signal, improved_or_reward):
        self.observe_reward(pred, signal, float(improved_or_reward))


def run_campaign(spec, seed, router: V8Router, sut, record, budget=DE.BUDGET, traj=None):
    """-> (outcome, evaluator, search_s, elog). traj gets one row per simulated edit with drho, reward, F1 state."""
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
            order = np.argsort(ytr)[:DE.N_BASES]
            Xb = [Xtr[i] for i in order]
            base_ids = [valid_ids[i] for i in order]
            perm = DE._rng(DE.STREAM["PAR"], seed, rnd).permutation(len(Xb))
            search_s += time.time() - t0
            for slot in range(DE.ROUND):
                t1 = time.time()
                f1_before = router.f1_state()
                u, info = R7.build_slot(spec, router, seed, rnd, slot, perm, Xb, base_ids, set(ev.cache), fb, elog)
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
                        rp = info["parent_robustness"]
                        rc = last.get("robustness")
                        viol = bool(last.get("violation"))
                        drho = (rp - rc) if rc is not None else None
                        rew = compute_reward(rp, rc, viol, router.reward_mode)
                        imp = rc is not None and rc < rp
                        router.observe_reward(e["predicate"], e["signal"], rew)
                        if traj is not None:
                            traj.append(dict(
                                eval_idx=last["eval_idx"], round=rnd, slot=slot, atom=e["predicate"],
                                signal=e["signal"], parent_rho=rp, child_rho=rc, violation=viol,
                                drho=drho, reward=rew, improved=bool(imp), improvement=drho,
                                best_rho=best, f1_before=f1_before, f1_after=router.f1_state(),
                                scores={p: v.tolist() for p, v in router.reward_sum.items()},
                                n_obs=dict(router.n_obs),
                            ))
                del rho
    except M1.Falsified:
        outcome = "falsified"
    except M1.BudgetExhausted:
        pass
    return outcome, ev, search_s, elog
