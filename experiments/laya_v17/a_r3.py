"""v17 part A arms R3 and R3-D (MATLAB .venv-bench + R3 score server in .venv-laya-gpu).

R3  : same as exploratory R3-s5 (top-1, no device D), seeds 21-30.
R3-D: device D; R3 ranks effective candidates, drop taboo, uniform among remaining top 3
      with SeedSequence([17100, spec_index, seed, step]). Seeds 21-40.

A4 bit-identical check must already be committed (results/laya_v17/A/a4_bitid.json).

  python -u -m experiments.laya_v17.a_r3 --spec AT6b --seeds 21-40 --arm R3-D \
      --port 50613 --states results/laya_v13/r2_inputs.json \
      --out results/laya_v17/A --i-am-launching
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from experiments.laya_v5.router_arch import apply_edit, check_edit
from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v13.pc_stage3_r3s5 import R3Client, format_parent_line, format_parent_result_line, format_edit_option
from experiments.laya_v13.pc_stage3_run import (
    STREAM_DELTA,
    generate_step_candidates,
    run_stage3_campaign,
)
from experiments.laya_v17 import refuse_spec
from experiments.laya_v17.a_run import (
    ALLOWED,
    BUDGET,
    EXHAUST_STREAK,
    N_PARENTS,
    N_SOBOL,
    _key,
    _parse_seeds,
    _rho_of,
    _u_of,
    refill_pool,
    run_one as run_one_ud,  # not used for R3
    sobol_stream,
)
from experiments.sf import arch
from experiments.sf import methods as M1
from experiments.sf import methods_v2 as M2

STREAM_R3D = 17100
ARMS = ("R3", "R3-D")


def _require_a4(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"refusing: A4 result {path} is missing; commit the bit-identical check first")
    d = json.loads(path.read_text(encoding="utf-8"))
    # Failed bit-identity => campaigns must use the existing unbatched server (--chunk 1).
    if not d.get("bit_identical"):
        print(json.dumps(dict(warning="A4_not_bit_identical", use="r3_score_server --chunk 1")), flush=True)
    return d


def make_r3_top1(client: R3Client, states: dict, instruction: str):
    def sel(spec, seed, step, parent_u, parent_rho, p0, p1, delta, c_dicts):
        state = states[spec] + format_parent_line(list(np.asarray(parent_u, float)), delta) + format_parent_result_line(spec, parent_rho, p0, p1)
        opts = [format_edit_option(c, delta) for c in c_dicts]
        t0 = time.time()
        r = client.call(dict(cmd="score", state=state, instruction=instruction, options=opts,
                             tie_id=f"{spec}_s{seed}_st{step}"))
        if r.get("error"):
            raise RuntimeError(f"R3 scoring failed at {spec} s{seed} step {step}: {r}")
        ch = int(r["order_local"][0])
        return ch, dict(r3_order_local=r["order_local"][:5], r3_top1_score=round(float(r["scores"][ch]), 6),
                        r3_n_pairs=r["n_pairs"], r3_max_seq=r["audit"]["max_seq"],
                        r3_score_s=round(time.time() - t0, 2))
    return sel


def run_r3d_campaign(spec, seed, sut, record, client, states, instruction, budget=BUDGET):
    d = arch.dims(spec)
    s_idx = 0 if spec == "AT6b" else 1
    ev = M1.Evaluator(sut, budget, record)
    points = sobol_stream(d, seed, N_SOBOL)
    next_sobol = M2.INIT_N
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

    try:
        for i, u in enumerate(points[:M2.INIT_N]):
            ev(u, dict(round=0, cand_source="init", sobol_index=i))
        pool = refill_pool(record, removed)
        step = 0
        while True:
            step += 1
            pool = [p for p in pool if p not in removed] or refill_pool(record, removed)
            if not pool:
                n_exhausted += 1
                do_fresh(step, None, "pool_empty")
                pool = refill_pool(record, removed)
                if not pool:
                    break
                continue
            parent_idx = pool[(step - 1) % len(pool)]
            parent_u = _u_of(record, parent_idx)
            parent_rho = _rho_of(record, parent_idx)
            parent_mg = record.margins.get(parent_idx) or {"p0": 0.0, "p1": 0.0}
            parent_p0 = float(parent_mg.get("p0") or 0.0)
            parent_p1 = float(parent_mg.get("p1") or 0.0)
            taken = set(ev.cache)
            delta, cands = generate_step_candidates(spec, seed, step, parent_u, taken)
            remain = [(u, c) for u, c in cands if (parent_idx, int(c["cand"])) not in taboo]
            if not remain:
                n_exhausted += 1
                removed.add(parent_idx)
                do_fresh(step, parent_idx, "no_remaining_edits")
                pool = refill_pool(record, removed)
                continue
            # Rank all effective candidates (including taboo), then drop taboo, then top-3 of remainder.
            u_list = [u for u, _ in cands]
            c_dicts = [c for _, c in cands]
            state = (states[spec] + format_parent_line(list(np.asarray(parent_u, float)), delta)
                     + format_parent_result_line(spec, parent_rho, parent_p0, parent_p1))
            opts = [format_edit_option(c, delta) for c in c_dicts]
            t0 = time.time()
            r = client.call(dict(cmd="score", state=state, instruction=instruction, options=opts,
                                 tie_id=f"{spec}_s{seed}_st{step}"))
            if r.get("error"):
                raise RuntimeError(f"R3-D scoring failed at {spec} s{seed} step {step}: {r}")
            order = [int(i) for i in r["order_local"]]
            remain_idx = [i for i in order if (parent_idx, int(c_dicts[i]["cand"])) not in taboo]
            topk = remain_idx[:3] if len(remain_idx) >= 3 else remain_idx
            if not topk:
                n_exhausted += 1
                removed.add(parent_idx)
                do_fresh(step, parent_idx, "no_remaining_edits")
                pool = refill_pool(record, removed)
                continue
            rng = np.random.default_rng(np.random.SeedSequence([STREAM_R3D, s_idx, int(seed), int(step)]))
            ch_i = int(topk[int(rng.integers(len(topk)))])
            chosen_u, chosen_c = u_list[ch_i], c_dicts[ch_i]
            cand_id = int(chosen_c["cand"])
            ev(chosen_u, dict(
                round=step, cand_source="R3-D", parent_eval_idx=parent_idx,
                parent_rank=(step - 1) % len(pool), parent_rho=parent_rho, delta=delta,
                edit=chosen_c, n_valid_cands=len(cands), n_remain_nontaboo=len(remain_idx),
                n_taboo=len(taboo), n_exhausted=n_exhausted, n_fresh=n_fresh, pool=list(pool),
                r3_order_local=order[:5], r3_pick_pool=topk, r3_top1_score=round(float(r["scores"][order[0]]), 6),
                r3_n_pairs=r["n_pairs"], r3_max_seq=r["audit"]["max_seq"], r3_score_s=round(time.time() - t0, 2),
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


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--arm", required=True, choices=ARMS)
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=50613)
    ap.add_argument("--states", default="results/laya_v13/r2_inputs.json")
    ap.add_argument("--a4", default="results/laya_v17/A/a4_bitid.json")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    refuse_spec(a.spec)
    if a.spec not in ALLOWED:
        raise SystemExit(f"part A allows only {ALLOWED}")
    seeds = _parse_seeds(a.seeds)
    if a.arm == "R3":
        bad = [s for s in seeds if not (21 <= s <= 30)]
        if bad:
            raise SystemExit(f"R3 arm is seeds 21-30 only, got {bad}")
    a4 = _require_a4(Path(a.a4))
    inp = json.loads(Path(a.states).read_text(encoding="utf-8"))
    states, instruction = inp["states"], inp["instruction"]
    if "If RPM stays below 3000" not in states[a.spec]:
        raise SystemExit("expected R2-format (English spec) states")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    client = R3Client(a.port)
    t_eng = time.time()
    sut = DE.TraceSUT(a.spec)
    eng_s = time.time() - t_eng
    first = True
    for seed in seeds:
        stem = f"{a.spec}_{a.arm}_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        sut.traces = []
        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
            rec = DE.Recorder(f, dict(property=a.spec, arm=a.arm, seed=seed, protocol="laya_v17_A",
                                      a4_bit_identical=True, a4=str(a.a4)))
            if a.arm == "R3":
                sel = make_r3_top1(client, states, instruction)
                outcome, ev = run_stage3_campaign(a.spec, seed, "R", sut, rec, priors=None,
                                                  budget=BUDGET, r_selector=sel)
            else:
                outcome, ev = run_r3d_campaign(a.spec, seed, sut, rec, client, states, instruction, budget=BUDGET)
        rows = rec.rows
        rhos = [r["robustness"] for r in rows if r["robustness"] is not None]
        camp = dict(
            property=a.spec, arm=a.arm, seed=seed, budget=BUDGET, protocol="laya_v17_A",
            outcome=outcome,
            ttff=ev.n if outcome == "falsified" else None,
            ttff_censored101=ev.n if outcome == "falsified" else 101,
            attempted=ev.n,
            best_rho=float(np.nanmin(rhos)) if rhos else None,
            n_invalid=sum(r["status"] != "valid" for r in rows),
            sim_s=round(sum(float(r.get("sim_s") or 0.0) for r in rows), 2),
            wall_s=round(time.time() - t0, 2),
            n_fresh=sum(r.get("cand_source") == "fresh_sobol" for r in rows),
            n_exhausted_events=sum(1 for r in rows if r.get("exhaust_reason")),
        )
        if first:
            camp["engine_start_s"] = round(eng_s, 2)
            camp["a4_bit_identical"] = bool(a4.get("bit_identical"))
            first = False
        with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome, encoding="utf-8")
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
