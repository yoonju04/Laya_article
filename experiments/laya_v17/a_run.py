"""v17 part A campaign runner: arms U and U-D (device D) on AT6b/AT6c.

U is the v13 Stage-3 U loop unchanged (pc_stage3_run.run_stage3_campaign arm="U").
U-D applies the pre-fixed diversity device of research/laya_v17_A_protocol.md §A0–A1.

  python -u -m experiments.laya_v17.a_run --spec AT6b --seeds 21-40 --arm U \\
      --out results/laya_v17/A --i-am-launching
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from experiments.laya_v5.router_arch import apply_edit, check_edit
from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v7 import exp2_candidates as E2
from experiments.laya_v13.pc_stage3_run import (
    STREAM_DELTA,
    STREAM_FB,
    STREAM_U_DRAW,
    StepFallbackStream,
    generate_step_candidates,
    run_stage3_campaign,
)
from experiments.laya_v17 import refuse_spec
from experiments.sf import arch
from experiments.sf import methods as M1
from experiments.sf import methods_v2 as M2

ALLOWED = ("AT6b", "AT6c")
ARMS = ("U", "U-D")
BUDGET = 100
N_SOBOL = 256
EXHAUST_STREAK = 3
N_PARENTS = 4
STREAM_R3D = 17100  # reserved for R3-D (not used here)


def _parse_seeds(s: str) -> list[int]:
    if "-" in s and "," not in s:
        a, b = s.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in s.split(",") if x]


def sobol_stream(d: int, seed: int, n: int = N_SOBOL) -> np.ndarray:
    """Same stream as methods_v2.init_design: seed 9100+seed, then take a long prefix."""
    return qmc.Sobol(d, scramble=True, seed=9100 + seed).random(n)


def _key(u) -> bytes:
    return np.round(np.clip(np.asarray(u, float), 0.0, 1.0), 12).tobytes()


def _valid_rows(record: DE.Recorder) -> list[tuple[int, float]]:
    out = []
    for r in record.rows:
        if r.get("status") == "valid" and r.get("robustness") is not None:
            out.append((int(r["eval_idx"]), float(r["robustness"])))
    return out


def refill_pool(record: DE.Recorder, removed: set[int], n: int = N_PARENTS) -> list[int]:
    items = [(i, rho) for i, rho in _valid_rows(record) if i not in removed]
    items.sort(key=lambda t: (t[1], t[0]))
    return [i for i, _ in items[:n]]


def _rho_of(record: DE.Recorder, eval_idx: int) -> float | None:
    for r in record.rows:
        if int(r["eval_idx"]) == int(eval_idx):
            return None if r.get("robustness") is None else float(r["robustness"])
    return None


def _u_of(record: DE.Recorder, eval_idx: int) -> np.ndarray:
    for r in record.rows:
        if int(r["eval_idx"]) == int(eval_idx):
            return np.asarray(r["x"], float)
    raise KeyError(eval_idx)


def run_ud_campaign(spec: str, seed: int, sut, record, budget: int = BUDGET) -> tuple[str, M1.Evaluator]:
    d = arch.dims(spec)
    ev = M1.Evaluator(sut, budget, record)
    points = sobol_stream(d, seed, N_SOBOL)
    next_sobol = M2.INIT_N  # 12
    removed: set[int] = set()
    taboo: set[tuple[int, int]] = set()
    streak: dict[int, int] = {}
    n_exhausted = 0
    n_fresh = 0
    outcome = "budget"

    def do_fresh(step: int, parent_idx: int | None, reason: str) -> None:
        nonlocal next_sobol, n_fresh
        while next_sobol < len(points):
            u = points[next_sobol]
            idx = next_sobol
            next_sobol += 1
            if _key(u) in ev.cache:
                continue
            ev(u, dict(round=step, cand_source="fresh_sobol", sobol_index=idx,
                       exhausted_parent=parent_idx, exhaust_reason=reason,
                       n_exhausted=n_exhausted, n_fresh=n_fresh + 1, n_taboo=len(taboo)))
            n_fresh += 1
            return
        # stream exhausted of unique points: no fresh start possible
        return

    try:
        for i, u in enumerate(points[:M2.INIT_N]):
            ev(u, dict(round=0, cand_source="init", sobol_index=i))
        pool = refill_pool(record, removed)
        step = 0
        while True:
            step += 1
            pool = [p for p in pool if p not in removed]
            if not pool:
                pool = refill_pool(record, removed)
            if not pool:
                # all valid points removed; take a fresh start so a parent can exist
                n_exhausted += 1
                do_fresh(step, None, "pool_empty")
                pool = refill_pool(record, removed)
                if not pool:
                    break
                continue
            parent_idx = pool[(step - 1) % len(pool)]
            parent_u = _u_of(record, parent_idx)
            parent_rho = _rho_of(record, parent_idx)
            taken = set(ev.cache)
            delta, cands = generate_step_candidates(spec, seed, step, parent_u, taken)
            # drop taboo types for this parent (cand id is the v7 template index 0-15)
            remain = [(u, c) for u, c in cands if (parent_idx, int(c["cand"])) not in taboo]
            if not remain:
                n_exhausted += 1
                removed.add(parent_idx)
                do_fresh(step, parent_idx, "no_remaining_edits")
                pool = refill_pool(record, removed)
                continue
            rng_u = DE._rng(STREAM_U_DRAW, 0 if spec == "AT6b" else 1, seed, step)
            ch_i = int(rng_u.integers(len(remain)))
            chosen_u, chosen_c = remain[ch_i]
            cand_id = int(chosen_c["cand"])
            ev(chosen_u, dict(
                round=step, cand_source="U-D", parent_eval_idx=parent_idx,
                parent_rank=(step - 1) % len(pool), parent_rho=parent_rho, delta=delta,
                edit=chosen_c, n_valid_cands=len(cands), n_remain_nontaboo=len(remain),
                n_taboo=len(taboo), n_exhausted=n_exhausted, n_fresh=n_fresh,
                pool=list(pool),
            ))
            child_rho = ev.y[-1] if ev.valid[-1] else None
            improved = child_rho is not None and parent_rho is not None and child_rho < parent_rho
            if not improved:
                taboo.add((parent_idx, cand_id))
                streak[parent_idx] = streak.get(parent_idx, 0) + 1
            else:
                streak[parent_idx] = 0
            if streak.get(parent_idx, 0) >= EXHAUST_STREAK:
                n_exhausted += 1
                removed.add(parent_idx)
                do_fresh(step, parent_idx, "streak3")
                pool = refill_pool(record, removed)
    except M1.Falsified:
        outcome = "falsified"
    except M1.BudgetExhausted:
        pass
    return outcome, ev


def run_one(spec: str, seed: int, arm: str, sut, out: Path) -> dict:
    stem = f"{spec}_{arm}_s{seed}"
    done = out / f"{stem}.done"
    if done.exists():
        return dict(property=spec, arm=arm, seed=seed, skipped=True)
    t0 = time.time()
    sut.traces = []
    with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
        rec = DE.Recorder(f, dict(property=spec, arm=arm, seed=seed, protocol="laya_v17_A"))
        if arm == "U":
            outcome, ev = run_stage3_campaign(spec, seed, "U", sut, rec, priors=None, budget=BUDGET)
        elif arm == "U-D":
            outcome, ev = run_ud_campaign(spec, seed, sut, rec, budget=BUDGET)
        else:
            raise ValueError(arm)
    wall = time.time() - t0
    rows = rec.rows
    rhos = [r["robustness"] for r in rows if r["robustness"] is not None]
    camp = dict(
        property=spec, arm=arm, seed=seed, budget=BUDGET, protocol="laya_v17_A",
        outcome=outcome,
        ttff=ev.n if outcome == "falsified" else None,
        ttff_censored101=ev.n if outcome == "falsified" else 101,
        attempted=ev.n,
        best_rho=float(np.nanmin(rhos)) if rhos else None,
        n_invalid=sum(r["status"] != "valid" for r in rows),
        sim_s=round(sum(float(r.get("sim_s") or 0.0) for r in rows), 2),
        wall_s=round(wall, 2),
        n_fresh=sum(r.get("cand_source") == "fresh_sobol" for r in rows),
        n_exhausted_events=sum(1 for r in rows if r.get("exhaust_reason")),
    )
    with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
        fc.write(json.dumps(camp) + "\n")
    done.write_text(outcome, encoding="utf-8")
    print(json.dumps(camp), flush=True)
    return camp


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--arm", required=True, choices=ARMS)
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    refuse_spec(a.spec)
    if a.spec not in ALLOWED:
        raise SystemExit(f"part A allows only {ALLOWED}, got {a.spec}")
    seeds = _parse_seeds(a.seeds)
    if a.arm == "R3":
        raise SystemExit("R3 is not launched from a_run (GPU arm)")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t_eng = time.time()
    sut = DE.TraceSUT(a.spec)
    eng_s = time.time() - t_eng
    first = True
    for seed in seeds:
        camp = run_one(a.spec, seed, a.arm, sut, out)
        if first and not camp.get("skipped"):
            camp = dict(camp, engine_start_s=round(eng_s, 2))
            first = False
        # engine_start already written without this field; acceptable


if __name__ == "__main__":
    main()
