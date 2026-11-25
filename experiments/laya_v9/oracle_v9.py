"""v9 Stage-1 Oracle upper-bound runner (OR-BEST). Protocol: research/laya_v9_protocol.md.

  python -m experiments.laya_v9.oracle_v9 --spec AT6b --seeds 1,2,3 --out DIR --i-am-launching
Refuses every spec except AT6b / AT6c.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np

from ..laya_v5 import arch_questions as AQ
from ..laya_v5.router_arch import apply_edit, check_edit
from ..laya_v6 import direct_edit as DE
from ..laya_v7 import exp2_candidates as E2
from ..sf import arch
from ..sf import methods as M1
from ..sf import methods_v2 as M2

STREAM_TIE = 9810
ORACLE_CAP = 1500


class OracleCapExceeded(Exception):
    pass


def _commit():
    try:
        c = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                           cwd=Path(__file__).resolve().parent).stdout.strip()
    except OSError:
        c = ""
    if not c:
        try:
            c = (Path(__file__).resolve().parent / "source_commit.txt").read_text().strip()
        except OSError:
            c = "unknown"
    return c


def run_oracle_campaign(spec, seed, sut, record, budget=DE.BUDGET, oracle_cap=ORACLE_CAP):
    """-> dict(outcome, ev, search_s, oracle_sims, oracle_sim_s, oracle_steps).
    Init 12 + Fallback Sobol use budget directly (0 oracle_sims).
    Each edit step simulates up to 16 distinct valid candidates via sut (counting oracle_sims),
    breaks exact min-rho ties via SeedSequence([STREAM_TIE, seed, rnd, slot]), and records the
    winning candidate's already-simulated result as 1 budgeted evaluation in Evaluator (no re-sim).
    """
    assert spec in DE.ALLOWED_SPECS, spec
    d = arch.dims(spec)
    pending = {}

    def sut_dispatch(u):
        k = np.round(np.clip(u, 0, 1), 12).tobytes()
        if k in pending:
            res, tr = pending.pop(k)
            if hasattr(sut, "traces"):
                sut.traces.append(tr)
            return res
        return sut(u)

    ev = M1.Evaluator(sut_dispatch, budget, record)
    fb = DE.FallbackStream(d, seed)
    oracle_steps = []
    oracle_sims = 0
    oracle_sim_s = 0.0
    search_s = 0.0
    outcome = "budget"

    try:
        for u in M2.init_design(d, seed):
            ev(u, dict(round=0, slot=None, cand_source="init"))

        rnd = 0
        while ev.n < budget:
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
                if ev.n >= budget:
                    raise M1.BudgetExhausted
                t1 = time.time()
                bi = int(perm[slot % len(Xb)])
                base = Xb[bi]
                parent_id = base_ids[bi]
                parent_rho = ev.y[parent_id - 1]
                parent_margins = record.margins.get(parent_id)
                delta = float(DE._rng(DE.STREAM["MAG"], seed, rnd, slot, 0).uniform(*DE.DELTA))

                taken = set(ev.cache)
                seen = {}
                menu = []
                for idx, c in enumerate(E2.candidates(spec)):
                    u1 = apply_edit(spec, base, c, delta)
                    chk = check_edit(spec, base, u1, c)
                    key = np.round(np.clip(u1, 0, 1), 12).tobytes()
                    rec_c = dict(
                        cand=idx, signal=c["signal"], scale=c["scale"], location=c["location"],
                        window=c["window"], statistic=c["statistic"], direction=c["direction"],
                        stat_before=chk["stat_before"], stat_after=chk["stat_after"],
                        moved=chk["moved"], eps=chk["eps"], effective=chk["effective"],
                        u=u1, key=key,
                    )
                    if not chk["effective"]:
                        rec_c["status"] = "uneditable"
                    elif key in taken:
                        rec_c["status"] = "duplicate_cached"
                    elif key in seen:
                        rec_c["status"] = "duplicate"; rec_c["duplicate_of"] = seen[key]
                    else:
                        rec_c["status"] = "to_sim"; seen[key] = idx
                    menu.append(rec_c)
                search_s += time.time() - t1

                # Simulate valid distinct candidates (oracle cost, outside budget)
                valid_sim = []
                for rec_c in menu:
                    if rec_c["status"] != "to_sim":
                        continue
                    if oracle_sims >= oracle_cap:
                        raise OracleCapExceeded
                    res = sut(rec_c["u"])
                    tr = sut.traces.pop() if hasattr(sut, "traces") else None
                    oracle_sims += 1
                    oracle_sim_s += float(res.get("sim_s") or 0.0)
                    rec_c["sim_s"] = res.get("sim_s")
                    rec_c["robustness"] = res.get("robustness")
                    rec_c["violation"] = bool(res.get("violation"))
                    rec_c["margins"] = res.get("margins")
                    if res.get("status") != "valid" or res.get("robustness") is None:
                        rec_c["status"] = "invalid"
                    else:
                        rec_c["status"] = "valid"
                        rec_c["_res"] = res
                        rec_c["_tr"] = tr
                        valid_sim.append(rec_c)

                step_log = dict(
                    eval_idx=ev.n + 1, round=rnd, slot=slot, parent_eval_idx=parent_id,
                    parent_rho=parent_rho, delta=delta,
                    n_to_sim=sum(1 for r in menu if r["status"] in ("valid", "invalid")),
                    n_valid=len(valid_sim),
                    n_uneditable=sum(1 for r in menu if r["status"] == "uneditable"),
                    n_duplicate=sum(1 for r in menu if r["status"] in ("duplicate", "duplicate_cached")),
                    n_invalid=sum(1 for r in menu if r["status"] == "invalid"),
                    oracle_sims_cum=oracle_sims,
                    candidates=[{
                        k: r.get(k) for k in ("cand", "signal", "scale", "location", "window", "statistic",
                                              "direction", "status", "robustness", "violation", "margins",
                                              "sim_s", "duplicate_of")
                    } for r in menu],
                )

                if valid_sim:
                    min_rho = min(r["robustness"] for r in valid_sim)
                    tied = [r for r in valid_sim if r["robustness"] == min_rho]
                    if len(tied) == 1:
                        best = tied[0]
                    else:
                        ti = int(DE._rng(STREAM_TIE, seed, rnd, slot).integers(len(tied)))
                        best = tied[ti]
                    step_log["chosen_cand"] = best["cand"]
                    step_log["chosen_signal"] = best["signal"]
                    step_log["chosen_rho"] = best["robustness"]
                    step_log["n_tied_min"] = len(tied)
                    oracle_steps.append(step_log)

                    pending[best["key"]] = (best["_res"], best["_tr"])
                    info = dict(
                        round=rnd, slot=slot, cand_source="oracle_edit",
                        parent_eval_idx=parent_id, parent_rank=bi, delta=delta,
                        parent_robustness=parent_rho, parent_margins=parent_margins,
                        edit=dict(
                            predicate="overall_rho", role="min_overall_rho",
                            signal=best["signal"], signal_index=0 if best["signal"] == "throttle" else 1,
                            scale=best["scale"], location=best["location"], window=best["window"],
                            statistic=best["statistic"], direction=best["direction"],
                            oracle_cand=best["cand"], n_valid_menu=len(valid_sim), n_tied=len(tied),
                        ),
                        stat_before=best["stat_before"], stat_after=best["stat_after"],
                        moved=best["moved"], eps=best["eps"],
                    )
                    ev(best["u"], info)
                else:
                    step_log["chosen_cand"] = None
                    step_log["chosen_signal"] = "fallback_sobol"
                    step_log["chosen_rho"] = None
                    step_log["n_tied_min"] = 0
                    oracle_steps.append(step_log)
                    u_fb, fb_idx = fb.next(set(ev.cache))
                    ev(u_fb, dict(round=rnd, slot=slot, cand_source="fallback_sobol", fallback_index=fb_idx))

    except M1.Falsified:
        outcome = "falsified"
    except M1.BudgetExhausted:
        outcome = "budget"
    except OracleCapExceeded:
        outcome = "cap_exceeded"

    return dict(
        outcome=outcome, ev=ev, search_s=search_s,
        oracle_sims=oracle_sims, oracle_sim_s=oracle_sim_s, oracle_steps=oracle_steps,
    )


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if a.spec not in DE.ALLOWED_SPECS:
        raise SystemExit(f"refusing spec {a.spec}: only {DE.ALLOWED_SPECS}")
    AQ.conditions(a.spec)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    seeds = [int(s) for s in a.seeds.split(",")]
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    commit = _commit()
    sut = None
    for seed in seeds:
        stem = f"{a.spec}_ORBEST_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        eng_s = 0.0
        if sut is None:
            t_e = time.time(); sut = DE.TraceSUT(a.spec); eng_s = time.time() - t_e
        sut.traces = []
        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w") as f:
            rec = DE.Recorder(f, dict(property=a.spec, cond="ORBEST", seed=seed, source_commit=commit))
            res = run_oracle_campaign(a.spec, seed, sut, rec)
        wall = time.time() - t0
        with (out / f"{stem}.oracle.jsonl").open("w") as fo:
            for st in res["oracle_steps"]:
                fo.write(json.dumps(st, default=float) + "\n")
        tr = [x if x is not None else np.full((501, 3), np.nan, np.float32) for x in sut.traces]
        np.savez_compressed(out / f"{stem}.traces.npz", traces=np.stack(tr) if tr else np.zeros((0, 501, 3)),
                            columns=np.array(["speed", "rpm", "gear"]), dt=0.1)
        rows = rec.rows
        ev = res["ev"]
        outcome = res["outcome"]
        init_sims = sum(1 for r in rows if r.get("cand_source") == "init" and not r.get("duplicate"))
        fb_sims = sum(1 for r in rows if r.get("cand_source") == "fallback_sobol" and not r.get("duplicate"))
        camp = dict(
            property=a.spec, cond="ORBEST", seed=seed, outcome=outcome,
            ttff=ev.n if outcome == "falsified" else None, attempted=ev.n,
            init_falsified=bool(outcome == "falsified" and ev.n <= 12),
            n_edit=sum(r.get("cand_source") == "oracle_edit" for r in rows),
            n_fallback=sum(r.get("cand_source") == "fallback_sobol" for r in rows),
            n_invalid_budget=sum(r["status"] != "valid" for r in rows),
            oracle_sims=res["oracle_sims"], oracle_sim_s=round(res["oracle_sim_s"], 2),
            init_sims=init_sims, fb_sims=fb_sims,
            total_matlab_sims=res["oracle_sims"] + init_sims + fb_sims,
            wall_s=round(wall, 2), search_s=round(res["search_s"], 3),
            engine_start_s=round(eng_s, 2), source_commit=commit,
        )
        with (out / "campaigns.jsonl").open("a") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome)
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
