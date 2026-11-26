"""Runner for Laya v12 Arms B, C, D on PC MATLAB (dev specs AT6b, AT6c only).

Arm B: JOINT-3 start (budget 3) -> M2 GP (Sobol192 + Extreme64 + TR256)
Arm C: RAND-3  start (budget 3) -> M2 GP (Sobol192 + Extreme64 + TR256)
Arm D: JOINT-3 start (budget 3) -> M2 GP (base pool + up to 64 uniform v7-exp2 edit_menu candidates)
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
from experiments.sf import arch
from experiments.sf import methods as M1
from experiments.sf import methods_v2 as M2

ARMS = ("B", "C", "D")
N_PARENTS_D = 4
STREAM_D_DELTA = 12200


def build_edit_menu_candidates(
    spec: str,
    seed: int,
    rnd: int,
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    seen: set[bytes],
    base_C: np.ndarray,
) -> tuple[np.ndarray, list[str], list[dict]]:
    """Build up to 64 uniform v7-exp2 edit_menu candidates from the <=4 lowest-rho parents."""
    s_idx = 0 if spec == "AT6b" else 1
    seen_c = set(seen)
    for row in base_C:
        seen_c.add(np.round(np.clip(row, 0, 1), 12).tobytes())

    order = np.argsort(y_tr)[:N_PARENTS_D]
    edit_cands = []
    edit_src = []
    edit_meta = []
    edit_templates = E2.candidates(spec)

    for p_rank, tr_idx in enumerate(order):
        base = X_tr[int(tr_idx)]
        delta = float(DE._rng(STREAM_D_DELTA, s_idx, seed, rnd, p_rank).uniform(*DE.DELTA))
        for c_idx, c in enumerate(edit_templates):
            u1 = apply_edit(spec, base, c, delta)
            chk = check_edit(spec, base, u1, c)
            if not chk["effective"]:
                continue
            key = np.round(np.clip(u1, 0, 1), 12).tobytes()
            if key in seen_c:
                continue
            seen_c.add(key)
            edit_cands.append(np.clip(u1, 0, 1))
            edit_src.append("edit_menu")
            edit_meta.append(
                dict(
                    parent_rank=p_rank,
                    parent_tr_idx=int(tr_idx),
                    parent_rho=float(y_tr[int(tr_idx)]),
                    delta=delta,
                    edit_cand_idx=c_idx,
                    signal=c["signal"],
                    scale=c["scale"],
                    location=c["location"],
                    window=list(c["window"]),
                    statistic=c["statistic"],
                    direction=c["direction"],
                )
            )
    if not edit_cands:
        return np.zeros((0, X_tr.shape[1]), dtype=float), [], []
    return np.vstack(edit_cands), edit_src, edit_meta


def run_v12_campaign(
    spec: str,
    seed: int,
    arm: str,
    menu: dict,
    menu_res_by_cid: dict[str, dict],
    start_idxs: list[int],
    sut,
    record,
    budget: int = DE.BUDGET,
) -> tuple[str, M1.Evaluator, float]:
    assert spec in DE.ALLOWED_SPECS, spec
    assert arm in ARMS, arm
    assert len(start_idxs) == 3, start_idxs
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
            metadata={"reused_menu_eval": True, "menu_id": menu["menu_id"], "cid": c["cid"], "start_pos": pos + 1},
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
    seen: set[bytes] = set()
    acq_total_s = 0.0
    outcome = "budget"
    start_src = "rand_start" if arm == "C" else "joint_start"

    def evaluate(u, info):
        seen.add(np.round(np.clip(u, 0, 1), 12).tobytes())
        ev(u, info)

    try:
        for pos, c, u in start_cands:
            evaluate(
                u,
                dict(
                    round=0,
                    selected_by=start_src,
                    cand_source=start_src,
                    menu_id=menu["menu_id"],
                    menu_cid=c["cid"],
                    menu_idx=c["idx"],
                    start_pos=pos + 1,
                ),
            )

        rnd = 0
        while True:
            rnd += 1
            Xtr, ytr = ev.train()
            t0 = time.time()
            C_base, src_base = M2.candidates(d, seed, rnd, Xtr, ytr, seen)
            edit_metas: list[dict] = []
            if arm == "D":
                C_edit, src_edit, edit_metas = build_edit_menu_candidates(spec, seed, rnd, Xtr, ytr, seen, C_base)
                if len(C_edit) > 0:
                    C_all = np.vstack([C_base, C_edit])
                    src_all = src_base + src_edit
                else:
                    C_all = C_base
                    src_all = src_base
            else:
                C_all = C_base
                src_all = src_base

            ch, sc, pr, desc = M2.select_gp(Xtr, ytr, C_all, seed, prior_mu=None)
            acq_s = time.time() - t0
            acq_total_s += acq_s

            n_base = len(C_base)
            for i, s, p in zip(ch, sc, pr):
                info = dict(
                    round=rnd,
                    selected_by="gp",
                    cand_source=src_all[i],
                    score=s,
                    pred_mu=p[0],
                    pred_sd=p[1],
                    surrogate=desc,
                    acq_s=round(acq_s, 3),
                    n_candidates=len(C_all),
                    n_base_candidates=n_base,
                    n_edit_candidates=len(C_all) - n_base,
                )
                if i >= n_base:
                    info["edit_meta"] = edit_metas[i - n_base]
                evaluate(C_all[i], info)
    except M1.Falsified:
        outcome = "falsified"
    except M1.BudgetExhausted:
        pass

    return outcome, ev, acq_total_s


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--tasks", required=True, help="comma list of seed:arm, e.g. 1:B,1:C,1:D")
    ap.add_argument("--menus", required=True)
    ap.add_argument("--pre-joint", required=True)
    ap.add_argument("--pre-rand3", required=True)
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
    pre_joint = json.loads(Path(a.pre_joint).read_text(encoding="utf-8"))
    pre_rand3 = json.loads(Path(a.pre_rand3).read_text(encoding="utf-8"))
    v10_res = json.loads(Path(a.v10_res).read_text(encoding="utf-8"))
    m610_res = json.loads(Path(a.m610_res).read_text(encoding="utf-8"))

    menu_by_id = {m["menu_id"]: m for m in menus_data["menus"]}
    joint_by_id = {m["menu_id"]: m for m in pre_joint["menus"]}
    rand3_by_id = {m["menu_id"]: m for m in pre_rand3["menus"]}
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
        r_by_cid = res_by_id[mid]
        start_idxs = (
            [int(x) for x in rand3_by_id[mid]["rand3_idx"]]
            if arm == "C"
            else [int(x) for x in joint_by_id[mid]["joint_top3_idx"]]
        )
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
        active_sut = (
            sut
            if sut is not None
            else DE.TraceSUT(a.spec, sim_fn=lambda U: (np.array([0.0]), np.array([[0.0, 0.0, 1.0]])))
        )

        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
            rec = DE.Recorder(f, dict(property=a.spec, arm=arm, seed=seed, menu_id=mid))
            outcome, ev, acq_total_s = run_v12_campaign(
                a.spec, seed, arm, menu, r_by_cid, start_idxs, active_sut, rec, DE.BUDGET
            )
        wall = time.time() - t0

        rows_rec = rec.rows
        new_sims = sum(
            1 for r in rows_rec if not r.get("duplicate") and not str(r.get("cand_source", "")).endswith("_start")
        )
        src_counts: dict[str, int] = {}
        for r in rows_rec:
            cs = str(r.get("cand_source"))
            src_counts[cs] = src_counts.get(cs, 0) + 1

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
            ce_round=rows_rec[-1]["round"] if outcome == "falsified" else None,
            ce_source=rows_rec[-1]["cand_source"] if outcome == "falsified" else None,
            best_rho=float(np.nanmin([r["robustness"] for r in rows_rec if r["robustness"] is not None])),
            n_invalid=sum(r["status"] != "valid" for r in rows_rec),
            source_counts=src_counts,
            new_matlab_sims=new_sims,
            sim_s=round(sum(float(r.get("sim_s") or 0.0) for r in rows_rec if not str(r.get("cand_source", "")).endswith("_start")), 2),
            acq_s=round(acq_total_s, 3),
            wall_s=round(wall, 2),
            engine_start_s=round(eng_s, 2),
        )
        with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome, encoding="utf-8")
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
