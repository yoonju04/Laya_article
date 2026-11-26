"""Stage 3 runner on PC MATLAB (seeds 11-20, AT6b & AT6c, arms U, A, R4-online, optional R).

Arms:
  U         : Sobol-12 init -> step-by-step v6 top-4 parent rotation -> v7 16 candidates -> uniform 1 (budget 1)
  A         : Sobol-12 init -> standard M2 GP (Sobol192+Extreme64+TR256, Matern-5/2 ARD, LCB beta=2, batch 12)
  R4-online : Sobol-12 init -> step-by-step v6 top-4 parent rotation -> v7 16 candidates -> Thompson sampling over
              two Bayesian linear models (dp0, dp1) with prior mean 0 & fixed variance from Stage 2 R4, updated ONLY
              on executed edits within this campaign.
  R         : (Optional, ONLY if a router passed Stage 1-2) same loop using the winning router's top-1 choice.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from experiments.laya_v5 import arch_questions as AQ
from experiments.laya_v5.router_arch import apply_edit, check_edit
from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v7 import exp2_candidates as E2
from experiments.laya_v13.r4_ridge import R4OnlineSelector, featurize_candidates
from experiments.sf import arch
from experiments.sf import methods as M1
from experiments.sf import methods_v2 as M2

ARMS = ("U", "A", "R4-online", "R")
STREAM_DELTA = 13200
STREAM_U_DRAW = 13300
STREAM_FB = 13400
STREAM_TS = 13500


class StepFallbackStream:
    def __init__(self, d: int, seed: int):
        self.P = qmc.Sobol(d, scramble=True, seed=STREAM_FB + seed).random(1024)
        self.i = 0

    def next(self, taken: set[bytes]):
        while True:
            u = self.P[self.i]
            self.i += 1
            k = np.round(u, 12).tobytes()
            if k not in taken:
                return u, self.i - 1


def generate_step_candidates(spec: str, seed: int, step: int, parent_u: np.ndarray, taken: set[bytes]):
    """Generate distinct effective v7-exp2 candidates for one parent with one shared delta."""
    s_idx = 0 if spec == "AT6b" else 1
    delta = float(DE._rng(STREAM_DELTA, s_idx, seed, step).uniform(*DE.DELTA))
    templates = E2.candidates(spec)
    cands = []
    seen_local = set(taken)
    for c_idx, c in enumerate(templates):
        u1 = apply_edit(spec, parent_u, c, delta)
        chk = check_edit(spec, parent_u, u1, c)
        if not chk["effective"]:
            continue
        key = np.round(np.clip(u1, 0, 1), 12).tobytes()
        if key in seen_local:
            continue
        seen_local.add(key)
        cands.append((np.clip(u1, 0, 1), dict(c, cand=c_idx)))
    return delta, cands


def run_stage3_campaign(
    spec: str,
    seed: int,
    arm: str,
    sut,
    record,
    priors: dict | None = None,
    budget: int = DE.BUDGET,
    r_selector=None,
) -> tuple[str, M1.Evaluator]:
    assert spec in DE.ALLOWED_SPECS, spec
    assert arm in ARMS, arm
    if arm == "A":
        ev = M1.Evaluator(sut, budget, record)
        outcome = "budget"
        try:
            M2.run_v2(ev, arch.dims(spec), seed, "gp", lambda U: np.asarray(U, float), None)
        except M1.Falsified:
            outcome = "falsified"
        except M1.BudgetExhausted:
            pass
        return outcome, ev

    d = arch.dims(spec)
    s_idx = 0 if spec == "AT6b" else 1
    ev = M1.Evaluator(sut, budget, record)
    fb = StepFallbackStream(d, seed)
    r4_sel = None
    if arm == "R4-online":
        assert priors is not None
        r4_sel = R4OnlineSelector(
            priors["lambda_0"], priors["alpha_0"], priors["lambda_1"], priors["alpha_1"]
        )

    outcome = "budget"
    try:
        for u in M2.init_design(d, seed):
            ev(u, dict(round=0, cand_source="init"))

        step = 0
        while True:
            step += 1
            valid_ids = [i + 1 for i, ok in enumerate(ev.valid) if ok]
            Xtr, ytr = ev.train()
            order = np.argsort(ytr)[:DE.N_BASES]
            pick_pos = (step - 1) % len(order)
            tr_idx = int(order[pick_pos])
            parent_idx = valid_ids[tr_idx]
            parent_u = Xtr[tr_idx]
            parent_rho = float(ytr[tr_idx])
            parent_mg = record.margins.get(parent_idx) or {"p0": 0.0, "p1": 0.0}
            parent_p0 = float(parent_mg["p0"])
            parent_p1 = float(parent_mg["p1"])

            delta, cands = generate_step_candidates(spec, seed, step, parent_u, set(ev.cache))
            if not cands:
                u_fb, fb_idx = fb.next(set(ev.cache))
                ev(u_fb, dict(round=step, cand_source="fallback_sobol", fallback_index=fb_idx, parent_eval_idx=parent_idx))
                continue

            u_list = [u for u, _ in cands]
            c_dicts = [c for _, c in cands]
            if arm == "U":
                rng_u = DE._rng(STREAM_U_DRAW, s_idx, seed, step)
                ch_i = int(rng_u.integers(len(cands)))
                sel_meta = dict(n_valid_cands=len(cands))
            elif arm == "R4-online":
                rng_ts = DE._rng(STREAM_TS, s_idx, seed, step)
                ch_i, sel_meta = r4_sel.select(spec, parent_rho, parent_p0, parent_p1, delta, c_dicts, rng_ts)
                sel_meta["n_valid_cands"] = len(cands)
            elif arm == "R":
                assert r_selector is not None
                ch_i, sel_meta = r_selector(spec, seed, step, parent_u, parent_rho, parent_p0, parent_p1, delta, c_dicts)
                sel_meta["n_valid_cands"] = len(cands)
            else:
                raise ValueError(arm)

            chosen_u = u_list[ch_i]
            chosen_c = c_dicts[ch_i]
            raw_phi = featurize_candidates(spec, parent_rho, parent_p0, parent_p1, delta, [chosen_c])[0]
            info = dict(
                round=step,
                cand_source=arm,
                parent_eval_idx=parent_idx,
                parent_rank=pick_pos,
                parent_rho=parent_rho,
                delta=delta,
                edit=chosen_c,
                **sel_meta,
            )
            ev(chosen_u, info)
            # Update R4-online ONLY from executed valid edits within this campaign
            if r4_sel is not None and ev.valid[-1]:
                cmg = record.margins.get(ev.n)
                if cmg is not None:
                    r4_sel.add_observation(raw_phi, float(cmg["p0"]) - parent_p0, float(cmg["p1"]) - parent_p1)
    except M1.Falsified:
        outcome = "falsified"
    except M1.BudgetExhausted:
        pass
    return outcome, ev


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--tasks", required=True, help="comma list seed:arm, e.g. 11:U,11:A,11:R4-online")
    ap.add_argument("--r4-priors", required=True, help="path to r4_offline_results.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)

    if a.spec not in DE.ALLOWED_SPECS:
        raise SystemExit(f"refusing spec {a.spec}: only {DE.ALLOWED_SPECS}")
    AQ.conditions(a.spec)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")

    priors = json.loads(Path(a.r4_priors).read_text(encoding="utf-8"))["r4_online_priors"]
    tasks = [(int(s), arm) for s, arm in (t.split(":", 1) for t in a.tasks.split(","))]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t_eng = time.time()
    sut = DE.TraceSUT(a.spec)
    eng_s = time.time() - t_eng

    for seed, arm in tasks:
        assert arm in ARMS, arm
        assert 11 <= seed <= 20, f"Stage 3 uses seeds 11-20 only, got {seed}"
        stem = f"{a.spec}_{arm}_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        sut.traces = []
        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
            rec = DE.Recorder(f, dict(property=a.spec, arm=arm, seed=seed))
            outcome, ev = run_stage3_campaign(a.spec, seed, arm, sut, rec, priors=priors, budget=DE.BUDGET)
        wall = time.time() - t0
        rows_rec = rec.rows
        camp = dict(
            property=a.spec,
            arm=arm,
            seed=seed,
            budget=DE.BUDGET,
            outcome=outcome,
            ttff=ev.n if outcome == "falsified" else None,
            ttff_censored101=ev.n if outcome == "falsified" else 101,
            attempted=ev.n,
            best_rho=float(np.nanmin([r["robustness"] for r in rows_rec if r["robustness"] is not None])),
            n_invalid=sum(r["status"] != "valid" for r in rows_rec),
            sim_s=round(sum(float(r.get("sim_s") or 0.0) for r in rows_rec), 2),
            wall_s=round(wall, 2),
            engine_start_s=round(eng_s, 2) if eng_s else 0.0,
        )
        eng_s = 0.0
        with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome, encoding="utf-8")
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
