"""Part C Start-Point Experiment runner: RAND-1, JOINT-1, JOINT-3 on AT6b / AT6c seeds 1..10.

Identical editing in all arms: v6 GP-free direct-edit editor with uniform router (U),
N_BASES=4, ROUND=12, DELTA=(0.1,0.3), MAX_TRIES=5, BUDGET=100, stop at first rho < 0,
censor at 101, CRN per seed (COND=9610, MAG=9620, PAR=9630, FB=9640).
SOBOL-12 arm is reused directly from v6 U logs after verifying config identity.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from experiments.laya_v5 import arch_questions as AQ
from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v6 import tables as TB
from experiments.sf import arch
from experiments.sf import methods as M1

UNIFORM_SHA = "1338df2218637cda199ce4484feab8c66816da83b5a0993eaf434b238d140368"
ARMS = ("RAND-1", "JOINT-1", "JOINT-3")


def start_indices_for_arm(arm: str, pre_menu: dict) -> list[int]:
    if arm == "RAND-1":
        return [int(pre_menu["rand1_idx"])]
    if arm == "JOINT-1":
        return [int(pre_menu["joint_top1_idx"])]
    if arm == "JOINT-3":
        return [int(x) for x in pre_menu["joint_top3_idx"]]
    raise ValueError(f"Unknown arm: {arm}")


def run_part_c_campaign(
    spec: str,
    seed: int,
    arm: str,
    menu: dict,
    menu_res_by_cid: dict[str, dict],
    start_idxs: list[int],
    router: DE.DirectRouter,
    sut,
    record,
    budget: int = DE.BUDGET,
) -> tuple[str, M1.Evaluator, float, list[dict]]:
    assert spec in DE.ALLOWED_SPECS, spec
    assert arm in ARMS, arm
    d = arch.dims(spec)

    pending: dict[bytes, tuple[dict, object]] = {}
    start_cands = []
    for pos, idx in enumerate(start_idxs):
        c = menu["candidates"][idx]
        r = menu_res_by_cid[c["cid"]]
        u = np.array(c["u"], dtype=float)
        key = np.round(np.clip(u, 0, 1), 12).tobytes()
        eval_res = dict(
            robustness=float(r["robustness"]),
            violation=bool(r["violation"]),
            status=r["status"],
            sim_s=float(r.get("sim_s") or 0.0),
            error=r.get("error"),
            margins=r.get("margins"),
            metadata={"reused_menu_eval": True, "menu_id": menu["menu_id"], "cid": c["cid"], "start_rank": pos + 1},
        )
        pending[key] = (eval_res, None)
        start_cands.append((pos, c, u))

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
    elog, search_s, outcome = [], 0.0, "budget"

    try:
        for pos, c, u in start_cands:
            ev(
                u,
                dict(
                    round=0,
                    slot=None,
                    cand_source=f"start_{arm}",
                    menu_id=menu["menu_id"],
                    menu_cid=c["cid"],
                    menu_idx=c["idx"],
                    start_pos=pos + 1,
                ),
            )
        rnd = 0
        while True:
            rnd += 1
            t0 = time.time()
            valid_ids = [i + 1 for i, ok in enumerate(ev.valid) if ok]
            Xtr, ytr = ev.train()
            order = np.argsort(ytr)[: DE.N_BASES]
            Xb = [Xtr[i] for i in order]
            base_ids = [valid_ids[i] for i in order]
            taken = set(ev.cache)
            cands = DE.build_round(spec, router, seed, rnd, Xb, base_ids, taken, fb, elog)
            dt = time.time() - t0
            search_s += dt
            for slot, (u, info) in enumerate(cands):
                info = dict(info, round=rnd, slot=slot, search_s_round=round(dt, 4))
                if info["cand_source"] == "edit":
                    pidx = info["parent_eval_idx"]
                    info["parent_robustness"] = ev.y[pidx - 1]
                    info["parent_margins"] = record.margins.get(pidx)
                ev(u, info)
    except M1.Falsified:
        outcome = "falsified"
    except M1.BudgetExhausted:
        pass
    return outcome, ev, search_s, elog


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--tasks", required=True, help="comma list of seed:arm, e.g. 1:RAND-1,1:JOINT-1,1:JOINT-3")
    ap.add_argument("--menus", required=True)
    ap.add_argument("--pre-matlab", required=True)
    ap.add_argument("--v10-res", required=True)
    ap.add_argument("--m610-res", required=True)
    ap.add_argument("--uniform-table", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)

    if a.spec not in DE.ALLOWED_SPECS:
        raise SystemExit(f"refusing spec {a.spec}: only {DE.ALLOWED_SPECS}")
    AQ.conditions(a.spec)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")

    rows, src = TB.load(a.uniform_table)
    assert src == "UNIFORM"
    sha = TB.sha256_file(a.uniform_table)
    assert sha == UNIFORM_SHA, (sha, UNIFORM_SHA)
    table = DE.Table(rows, src)
    router = DE.DirectRouter(a.spec, table)

    menus_data = json.loads(Path(a.menus).read_text(encoding="utf-8"))
    pre_data = json.loads(Path(a.pre_matlab).read_text(encoding="utf-8"))
    v10_res = json.loads(Path(a.v10_res).read_text(encoding="utf-8"))
    m610_res = json.loads(Path(a.m610_res).read_text(encoding="utf-8"))

    menu_by_id = {m["menu_id"]: m for m in menus_data["menus"]}
    pre_by_id = {m["menu_id"]: m for m in pre_data["menus"]}
    res_by_id = {}
    for m in v10_res["menus"]:
        res_by_id[m["menu_id"]] = {c["cid"]: c for c in m["candidates"]}
    for m in m610_res["menus"]:
        res_by_id[m["menu_id"]] = {c["cid"]: c for c in m["candidates"]}

    tasks = [(int(s), arm) for s, arm in (t.split(":", 1) for t in a.tasks.split(","))]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sut = None

    for seed, arm in tasks:
        assert arm in ARMS, arm
        stem = f"{a.spec}_{arm}_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        mid = f"{a.spec}_m{seed}"
        menu = menu_by_id[mid]
        pre_menu = pre_by_id[mid]
        r_by_cid = res_by_id[mid]
        start_idxs = start_indices_for_arm(arm, pre_menu)
        start_falsifies = any(
            float(r_by_cid[menu["candidates"][idx]["cid"]]["robustness"]) < 0.0 for idx in start_idxs
        )

        eng_s = 0.0
        if not start_falsifies and sut is None:
            t_e = time.time()
            sut = DE.TraceSUT(a.spec)
            eng_s = time.time() - t_e
        if sut is not None:
            sut.traces = []
        active_sut = sut if sut is not None else DE.TraceSUT(a.spec, sim_fn=lambda U: (np.array([0.0]), np.array([[0.0, 0.0, 1.0]])))

        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
            rec = DE.Recorder(
                f,
                dict(property=a.spec, arm=arm, seed=seed, menu_id=mid, table_source="UNIFORM", table_sha=sha),
            )
            outcome, ev, search_s, elog = run_part_c_campaign(
                a.spec, seed, arm, menu, r_by_cid, start_idxs, router, active_sut, rec, DE.BUDGET
            )
        wall = time.time() - t0
        with (out / f"{stem}.edits.jsonl").open("w", encoding="utf-8") as fe:
            for e in elog:
                fe.write(json.dumps(e, default=float) + "\n")

        rows_rec = rec.rows
        new_sims = sum(
            1 for r in rows_rec if not r.get("duplicate") and not str(r.get("cand_source", "")).startswith("start_")
        )
        camp = dict(
            property=a.spec,
            arm=arm,
            seed=seed,
            menu_id=mid,
            budget=DE.BUDGET,
            outcome=outcome,
            ttff=ev.n if outcome == "falsified" else None,
            ttff_censored101=ev.n if outcome == "falsified" else 101,
            attempted=ev.n,
            start_n=len(start_idxs),
            start_cids=[menu["candidates"][i]["cid"] for i in start_idxs],
            start_falsified=bool(outcome == "falsified" and ev.n <= len(start_idxs)),
            best_rho=float(np.nanmin([r["robustness"] for r in rows_rec if r["robustness"] is not None])),
            n_invalid=sum(r["status"] != "valid" for r in rows_rec),
            n_edit=sum(r.get("cand_source") == "edit" for r in rows_rec),
            n_fallback=sum(r.get("cand_source") == "fallback_sobol" for r in rows_rec),
            edit_attempts=len(elog),
            edit_rejects=sum(e["reason"] is not None for e in elog),
            new_matlab_sims=new_sims,
            wall_s=round(wall, 2),
            sim_s=round(sum(r["sim_s"] or 0 for r in rows_rec if not r["duplicate"]), 2),
            search_s=round(search_s, 3),
            engine_start_s=round(eng_s, 2),
            table_source="UNIFORM",
            table_sha=sha,
        )
        with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome, encoding="utf-8")
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
