"""EXP2: same-parent candidate diagnostic (NOT an upper bound, NOT an answer table). Protocol: research/laya_v7_protocol.md.

Parent (fixed rule): per spec and seed, among the 12 common initial points (methods_v2.init_design, seed 9100+seed)
the valid, non-falsified (rho >= 0) point with the lowest overall rho; ties -> earliest index. Initial-point results are
reused from the v6 U logs; initial points a v6 campaign never simulated (it stopped early) are simulated here first and
counted as EXP2 cost.
Candidate set (fixed, 16 per parent) = 2 signals {throttle, brake} x 2 directions {+1 raise, -1 lower} x 4 cells:
  C1 scale 2 loc 1 [0,25]  mean | C2 scale 4 loc 1 [0,12.5] mean | C3 scale 4 loc 2 [12.5,25] mean | C4 scale 1 [0,50] slope
  One delta per parent (rng SeedSequence([9720, seed]), U(0.1,0.3)), the same for all 16; v5/v6 apply_edit + check_edit.
  uneditable : check_edit not effective (includes saturation at an input bound) -> not simulated, no replacement
  duplicate  : same input as an earlier candidate in the set -> not simulated, merged into the earlier one (weights add)
  short set  : fewer than 16 distinct valid candidates -> no refill
S1 weight of a candidate e = sum over atoms a of 0.5 * P_a(sig) * P_a(scale|sig) * P_a(loc|sig,scale) * P_a(stat|sig)
  * P_a(dir) (dir mapping by role, as v5/v6), renormalised over the distinct valid candidates. One S1 draw from those
  weights (rng SeedSequence([9730, spec_idx, seed])) and the weights are written BEFORE any candidate is simulated.
Uniform expectation = plain mean over the distinct valid candidates. Results never feed EXP3.

  python -m experiments.laya_v7.exp2_candidates --spec AT6b --init-rows INIT.json --s1-table T --out DIR --i-am-launching
  python -m experiments.laya_v7.exp2_candidates --make-init-rows V6_DIR OUT.json      (box; from v6 U logs)
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from ..laya_ft import questions as QR
from ..laya_v5 import arch_questions as AQ
from ..laya_v5.router_arch import LOC_Q, apply_edit, check_edit
from ..laya_v6 import direct_edit as DE
from ..laya_v6 import tables as TB
from ..sf import arch
from ..sf import methods_v2 as M2

CELLS = [(2, 1, "mean"), (4, 1, "mean"), (4, 2, "mean"), (1, 1, "slope")]
SIGNALS = ["throttle", "brake"]
DIRS = [1, -1]
SPEC_IDX = {"AT6b": 0, "AT6c": 1}
STREAM_DELTA, STREAM_DRAW = 9720, 9730


def make_init_rows(v6_dir, out):
    res = {}
    for spec in ("AT6b", "AT6c"):
        for seed in range(1, 11):
            p = next(Path(v6_dir).rglob(f"{spec}_U_s{seed}.jsonl"))
            rows = [json.loads(l) for l in open(p)]
            res[f"{spec}|{seed}"] = [dict(k=r["eval_idx"] - 1, x=r["x"], robustness=r["robustness"], status=r["status"],
                                         margins=r.get("margins")) for r in rows if r.get("cand_source") == "init"]
    Path(out).write_text(json.dumps(res))
    return res


def candidates(spec):
    T = arch.MODELS_I1["AT"]["T"]
    out = []
    for sig in SIGNALS:
        for (scale, loc, stat) in CELLS:
            for d in DIRS:
                a, b = QR.window(T, scale, loc)
                out.append(dict(signal=sig, signal_index=SIGNALS.index(sig), scale=scale, location=loc, window=(a, b),
                                statistic=stat, direction=d))
    return out


def s1_weight(spec, table: DE.Table, c):
    w_tot, per_atom = 0.0, {}
    for cond in AQ.conditions(spec):
        p, role = cond["predicate"], cond["role"]
        g = lambda qid: dict(zip(*table.get(spec, p, qid)))
        w = 0.5 * g(f"{p}.Q1")[c["signal"]] * g(f"{p}.Q2.{c['signal']}")[str(c["scale"])]
        if c["scale"] != 1:
            w *= g(f"{p}.{LOC_Q[c['scale']]}.{c['signal']}.{c['scale']}")[str(c["location"])]
        w *= g(f"{p}.Q6.{c['signal']}")[c["statistic"]]
        q7 = g(QR.q_key(p, "Q7", dict(signal=c["signal"], scale=c["scale"], location=c["location"],
                                      statistic=c["statistic"])))
        p_up = q7["lower"] if role == "violate" else q7["higher"]
        w *= p_up if c["direction"] > 0 else 1 - p_up
        per_atom[p] = dict(role=role, weight=w)
        w_tot += w
    return w_tot, per_atom


def off_window(spec, u0, u1, c):
    ts = arch.input_table(spec, u0)[:, 0]
    j = c["signal_index"] + 1
    dx = np.abs(arch.input_table(spec, u1)[:, j] - arch.input_table(spec, u0)[:, j])
    a, b = c["window"]
    m = (ts >= a - 1e-9) & (ts <= b + 1e-9)
    return dict(max_abs_in=float(dx[m].max()), max_abs_out=float(dx[~m].max()) if (~m).any() else 0.0,
                mean_abs_out=float(dx[~m].mean()) if (~m).any() else 0.0,
                frac_out_changed=float((dx[~m] > 1e-9).mean()) if (~m).any() else 0.0)


def plan_parent(spec, seed, table, parent):
    u0 = np.array(parent["x"])
    delta = float(DE._rng(STREAM_DELTA, seed).uniform(*DE.DELTA))
    cands, seen = [], {}
    for i, c in enumerate(candidates(spec)):
        u1 = apply_edit(spec, u0, c, delta)
        chk = check_edit(spec, u0, u1, c)
        w, per_atom = s1_weight(spec, table, c)
        rec = dict(cand=i, **{k: c[k] for k in ("signal", "scale", "location", "window", "statistic", "direction")},
                   s1_weight_raw=w, s1_per_atom=per_atom, stat_before=chk["stat_before"], stat_after=chk["stat_after"],
                   effective=chk["effective"], x=u1.tolist())
        key = np.round(np.clip(u1, 0, 1), 12).tobytes()
        if not chk["effective"]:
            rec["status"] = "uneditable"
        elif key in seen:
            rec["status"] = "duplicate"; rec["duplicate_of"] = seen[key]
        else:
            rec["status"] = "valid"; seen[key] = i
            rec["off_window"] = off_window(spec, u0, u1, c)
        cands.append(rec)
    valid = [c for c in cands if c["status"] == "valid"]
    wsum = {c["cand"]: c["s1_weight_raw"] for c in valid}
    for c in cands:
        if c["status"] == "duplicate":
            wsum[c["duplicate_of"]] += c["s1_weight_raw"]
    tot = sum(wsum.values())
    for c in valid:
        c["s1_weight"] = wsum[c["cand"]] / tot if tot > 0 else 1.0 / len(valid)
    ids = [c["cand"] for c in valid]
    draw = int(ids[DE._rng(STREAM_DRAW, SPEC_IDX[spec], seed).choice(len(ids), p=[c["s1_weight"] for c in valid])]) if ids else None
    return dict(spec=spec, seed=seed, parent_k=parent["k"], parent_x=parent["x"], parent_rho=parent["robustness"],
                parent_margins=parent["margins"], delta=delta, n_valid=len(valid),
                n_uneditable=sum(c["status"] == "uneditable" for c in cands),
                n_duplicate=sum(c["status"] == "duplicate" for c in cands), s1_draw=draw, candidates=cands)


def select_parent(init_rows):
    ok = [r for r in init_rows if r["status"] == "valid" and r["robustness"] >= 0]
    return min(ok, key=lambda r: (r["robustness"], r["k"]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--make-init-rows", nargs=2)
    ap.add_argument("--spec")
    ap.add_argument("--seeds", default="1-10")
    ap.add_argument("--init-rows")
    ap.add_argument("--s1-table")
    ap.add_argument("--out")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if a.make_init_rows:
        make_init_rows(*a.make_init_rows); return
    if a.spec not in DE.ALLOWED_SPECS:
        raise SystemExit(f"refusing spec {a.spec}")
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    rows_t, src = TB.load(a.s1_table)
    assert src == "S1" and TB.sha256_file(a.s1_table) == TB.EXPECTED_S1_SHA
    table = DE.Table(rows_t, src)
    init = json.loads(Path(a.init_rows).read_text())
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    lo, hi = map(int, a.seeds.split("-"))
    sut = DE.TraceSUT(a.spec)
    d = arch.dims(a.spec)
    for seed in range(lo, hi + 1):
        stem = f"{a.spec}_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        t0 = time.time()
        rows = list(init[f"{a.spec}|{seed}"])
        have = {r["k"] for r in rows}
        X0 = M2.init_design(d, seed)
        extra = []
        for k in range(12):
            if k not in have:
                r = sut(np.clip(X0[k], 0, 1))
                rr = dict(k=k, x=np.clip(X0[k], 0, 1).tolist(), robustness=r["robustness"], status=r["status"],
                          margins=r.get("margins"), sim_s=r["sim_s"], simulated_in_exp2=True)
                rows.append(rr); extra.append(rr)
        parent = select_parent(rows)
        plan = plan_parent(a.spec, seed, table, parent)
        plan["extra_init_simulated"] = extra
        with (out / f"{stem}.plan.json").open("w") as f:          # written BEFORE candidate simulation
            json.dump(plan, f, default=float)
        res = []
        for c in plan["candidates"]:
            if c["status"] != "valid":
                continue
            r = sut(np.array(c["x"]))
            imp = plan["parent_rho"] - r["robustness"] if r["robustness"] is not None else None
            res.append(dict(cand=c["cand"], robustness=r["robustness"], status=r["status"], margins=r.get("margins"),
                            improvement=imp, falsified=bool(r["violation"]), sim_s=r["sim_s"]))
        with (out / f"{stem}.results.jsonl").open("w") as f:
            for r in res:
                f.write(json.dumps(r, default=float) + "\n")
        n_sims = len(res) + len(extra)
        (out / f"{stem}.done").write_text(json.dumps(dict(n_sims=n_sims, n_candidate_sims=len(res),
                                                          n_extra_init=len(extra), wall_s=round(time.time() - t0, 2))))
        print(stem, n_sims, flush=True)


if __name__ == "__main__":
    main()
