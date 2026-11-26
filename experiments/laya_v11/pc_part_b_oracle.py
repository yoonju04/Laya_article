"""Part B Upper-Bound Oracle runner: menu lowest-rho start (budget 1) + v9 OR-BEST editing.

Dev specs only: AT6b, AT6c. Budget cap = 100 total (start counts 1; start falsifying = 1).
Real menu cost = 16 sims per seed reported separately.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from experiments.laya_v5 import arch_questions as AQ
from experiments.laya_v5.router_arch import apply_edit, check_edit
from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v7 import exp2_candidates as E2
from experiments.laya_v9 import oracle_v9 as O9
from experiments.sf import arch
from experiments.sf import methods as M1

ORACLE_CAP_V11 = 2000


def build_menu_lookup(menus_data: dict, v10_res: dict, m610_res: dict) -> dict[str, dict]:
    """Map menu_id -> dict(menu=..., results_by_cid=..., results_list=...)."""
    res_by_id = {}
    for m in v10_res["menus"]:
        res_by_id[m["menu_id"]] = m
    for m in m610_res["menus"]:
        res_by_id[m["menu_id"]] = m

    out = {}
    for menu in menus_data["menus"]:
        mid = menu["menu_id"]
        rm = res_by_id[mid]
        c_by_cid = {c["cid"]: c for c in menu["candidates"]}
        r_by_cid = {r["cid"]: r for r in rm["candidates"]}
        merged = []
        for c in menu["candidates"]:
            r = r_by_cid[c["cid"]]
            merged.append((c, r))
        out[mid] = dict(menu=menu, merged=merged, c_by_cid=c_by_cid, r_by_cid=r_by_cid)
    return out


def pick_oracle_start(spec: str, seed: int, merged: list[tuple[dict, dict]]) -> tuple[dict, dict]:
    valid = [(c, r) for (c, r) in merged if r["status"] == "valid" and r["robustness"] is not None]
    assert valid, f"No valid menu candidate for {spec} seed {seed}"
    min_rho = min(float(r["robustness"]) for (_c, r) in valid)
    tied = [(c, r) for (c, r) in valid if float(r["robustness"]) == min_rho]
    if len(tied) == 1:
        return tied[0]
    s_idx = 0 if spec == "AT6b" else 1
    rng = np.random.default_rng(np.random.SeedSequence([11200, s_idx, seed]))
    return tied[int(rng.integers(len(tied)))]


def run_part_b_campaign(
    spec: str,
    seed: int,
    menu_bundle: dict,
    sut,
    record,
    budget: int = DE.BUDGET,
    oracle_cap: int = ORACLE_CAP_V11,
) -> dict:
    assert spec in DE.ALLOWED_SPECS, spec
    d = arch.dims(spec)
    pending: dict[bytes, tuple[dict, object]] = {}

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

    start_cand, start_res = pick_oracle_start(spec, seed, menu_bundle["merged"])
    u_start = np.array(start_cand["u"], dtype=float)
    start_key = np.round(np.clip(u_start, 0, 1), 12).tobytes()
    start_eval_res = dict(
        robustness=float(start_res["robustness"]),
        violation=bool(start_res["violation"]),
        status="valid",
        sim_s=float(start_res.get("sim_s") or 0.0),
        error=None,
        margins=start_res.get("margins"),
        metadata={"reused_menu_eval": True, "menu_id": menu_bundle["menu"]["menu_id"], "cid": start_cand["cid"]},
    )
    pending[start_key] = (start_eval_res, None)

    try:
        ev(
            u_start,
            dict(
                round=0,
                slot=None,
                cand_source="menu_oracle_start",
                menu_id=menu_bundle["menu"]["menu_id"],
                menu_cid=start_cand["cid"],
                menu_idx=start_cand["idx"],
            ),
        )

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
                        cand=idx,
                        signal=c["signal"],
                        scale=c["scale"],
                        location=c["location"],
                        window=c["window"],
                        statistic=c["statistic"],
                        direction=c["direction"],
                        stat_before=chk["stat_before"],
                        stat_after=chk["stat_after"],
                        moved=chk["moved"],
                        eps=chk["eps"],
                        effective=chk["effective"],
                        u=u1,
                        key=key,
                    )
                    if not chk["effective"]:
                        rec_c["status"] = "uneditable"
                    elif key in taken:
                        rec_c["status"] = "duplicate_cached"
                    elif key in seen:
                        rec_c["status"] = "duplicate"
                        rec_c["duplicate_of"] = seen[key]
                    else:
                        rec_c["status"] = "to_sim"
                        seen[key] = idx
                    menu.append(rec_c)
                search_s += time.time() - t1

                valid_sim = []
                for rec_c in menu:
                    if rec_c["status"] != "to_sim":
                        continue
                    if oracle_sims >= oracle_cap:
                        raise O9.OracleCapExceeded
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
                    eval_idx=ev.n + 1,
                    round=rnd,
                    slot=slot,
                    parent_eval_idx=parent_id,
                    parent_rho=parent_rho,
                    delta=delta,
                    n_to_sim=sum(1 for r in menu if r["status"] in ("valid", "invalid")),
                    n_valid=len(valid_sim),
                    n_uneditable=sum(1 for r in menu if r["status"] == "uneditable"),
                    n_duplicate=sum(1 for r in menu if r["status"] in ("duplicate", "duplicate_cached")),
                    n_invalid=sum(1 for r in menu if r["status"] == "invalid"),
                    oracle_sims_cum=oracle_sims,
                    candidates=[
                        {
                            k: r.get(k)
                            for k in (
                                "cand",
                                "signal",
                                "scale",
                                "location",
                                "window",
                                "statistic",
                                "direction",
                                "status",
                                "robustness",
                                "violation",
                                "margins",
                                "sim_s",
                                "duplicate_of",
                            )
                        }
                        for r in menu
                    ],
                )

                if valid_sim:
                    min_rho = min(r["robustness"] for r in valid_sim)
                    tied = [r for r in valid_sim if r["robustness"] == min_rho]
                    if len(tied) == 1:
                        best = tied[0]
                    else:
                        ti = int(DE._rng(O9.STREAM_TIE, seed, rnd, slot).integers(len(tied)))
                        best = tied[ti]
                    step_log["chosen_cand"] = best["cand"]
                    step_log["chosen_signal"] = best["signal"]
                    step_log["chosen_rho"] = best["robustness"]
                    step_log["n_tied_min"] = len(tied)
                    oracle_steps.append(step_log)

                    pending[best["key"]] = (best["_res"], best["_tr"])
                    info = dict(
                        round=rnd,
                        slot=slot,
                        cand_source="oracle_edit",
                        parent_eval_idx=parent_id,
                        parent_rank=bi,
                        delta=delta,
                        parent_robustness=parent_rho,
                        parent_margins=parent_margins,
                        edit=dict(
                            predicate="overall_rho",
                            role="min_overall_rho",
                            signal=best["signal"],
                            signal_index=0 if best["signal"] == "throttle" else 1,
                            scale=best["scale"],
                            location=best["location"],
                            window=best["window"],
                            statistic=best["statistic"],
                            direction=best["direction"],
                            oracle_cand=best["cand"],
                            n_valid_menu=len(valid_sim),
                            n_tied=len(tied),
                        ),
                        stat_before=best["stat_before"],
                        stat_after=best["stat_after"],
                        moved=best["moved"],
                        eps=best["eps"],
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
    except O9.OracleCapExceeded:
        outcome = "cap_exceeded"

    return dict(
        outcome=outcome,
        ev=ev,
        search_s=search_s,
        oracle_sims=oracle_sims,
        oracle_sim_s=oracle_sim_s,
        oracle_steps=oracle_steps,
        start_cid=start_cand["cid"],
        start_rho=float(start_res["robustness"]),
    )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--menus", required=True)
    ap.add_argument("--v10-res", required=True)
    ap.add_argument("--m610-res", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if a.spec not in DE.ALLOWED_SPECS:
        raise SystemExit(f"refusing spec {a.spec}: only {DE.ALLOWED_SPECS}")
    AQ.conditions(a.spec)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")

    menus_data = json.loads(Path(a.menus).read_text(encoding="utf-8"))
    v10_res = json.loads(Path(a.v10_res).read_text(encoding="utf-8"))
    m610_res = json.loads(Path(a.m610_res).read_text(encoding="utf-8"))
    lookup = build_menu_lookup(menus_data, v10_res, m610_res)

    seeds = [int(s) for s in a.seeds.split(",")]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sut = None

    for seed in seeds:
        stem = f"{a.spec}_PARTB_ORBEST_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        mid = f"{a.spec}_m{seed}"
        bundle = lookup[mid]
        _sc, sr = pick_oracle_start(a.spec, seed, bundle["merged"])
        needs_matlab = float(sr["robustness"]) >= 0.0

        eng_s = 0.0
        if needs_matlab and sut is None:
            t_e = time.time()
            sut = DE.TraceSUT(a.spec)
            eng_s = time.time() - t_e
        if sut is not None:
            sut.traces = []
        active_sut = sut if sut is not None else DE.TraceSUT(a.spec, sim_fn=lambda U: (np.array([0.0]), np.array([[0.0, 0.0, 1.0]])))

        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
            rec = DE.Recorder(f, dict(property=a.spec, cond="PARTB_ORBEST", seed=seed, menu_id=mid))
            res = run_part_b_campaign(a.spec, seed, bundle, active_sut, rec)
        wall = time.time() - t0
        with (out / f"{stem}.oracle.jsonl").open("w", encoding="utf-8") as fo:
            for st in res["oracle_steps"]:
                fo.write(json.dumps(st, default=float) + "\n")

        rows = rec.rows
        ev = res["ev"]
        outcome = res["outcome"]
        fb_sims = sum(1 for r in rows if r.get("cand_source") == "fallback_sobol" and not r.get("duplicate"))
        camp = dict(
            property=a.spec,
            cond="PARTB_ORBEST",
            seed=seed,
            menu_id=mid,
            start_cid=res["start_cid"],
            start_rho=res["start_rho"],
            outcome=outcome,
            ttff=ev.n if outcome == "falsified" else None,
            ttff_censored101=ev.n if outcome == "falsified" else 101,
            attempted=ev.n,
            start_falsified=bool(outcome == "falsified" and ev.n == 1),
            n_edit=sum(r.get("cand_source") == "oracle_edit" for r in rows),
            n_fallback=sum(r.get("cand_source") == "fallback_sobol" for r in rows),
            real_menu_sims=16,
            post_start_oracle_sims=res["oracle_sims"],
            fb_sims=fb_sims,
            total_matlab_sims_incl_menu=16 + res["oracle_sims"] + fb_sims,
            oracle_sim_s=round(res["oracle_sim_s"], 2),
            wall_s=round(wall, 2),
            search_s=round(res["search_s"], 3),
            engine_start_s=round(eng_s, 2),
        )
        with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome, encoding="utf-8")
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
