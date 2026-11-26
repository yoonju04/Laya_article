"""v6 GP-free direct-edit campaign: U (uniform) vs L0 (base Laya) vs L1 (S1) on AT6b / AT6c.
Pre-registration: research/laya_v6_direct_edit_prereg.md. Only the probability table differs between conditions.

Campaign (per spec, seed, condition):
  init   : the same 12 scrambled-Sobol points as v2/v5 (methods_v2.init_design, scramble seed 9100 + seed)
  rounds : 12 simulations per round. At round start, bases = the 4 lowest-robustness VALID points so far
           (np.argsort(y)[:4], identical to v5 methods_s1.s1_pool); the 4 bases are put in a random order
           (parent stream) and assigned to slots 0..11 round-robin (each base 3 slots, as v5).
           Slot: router draw (table) -> delta ~ U(0.1, 0.3) (magnitude stream) -> v5 apply_edit (one signal block,
           clip to [0,1]) -> v5 check_edit (PCHIP input table, >= 1 % of range in the intended direction) -> reject
           duplicates of evaluated points and of this round's earlier slots; at most 5 attempts. If all 5 fail, the
           slot gets the next unused point of a per-seed scrambled-Sobol fallback stream (logged as fallback).
           All 12 candidates are built before the round's simulations; then simulated in slot order.
  stop   : first rho < 0 (falsified) or 100 simulations incl. init (methods.Evaluator: invalid runs count,
           duplicates count but are never proposed by construction).
RNG (common random numbers, identical across U / L0 / L1): independent streams keyed by
  numpy SeedSequence([STREAM, seed, round, slot, attempt]):
  COND 9610: 6 uniforms per attempt -> condition, signal, scale, location, statistic, direction (inverse CDF over the
             table's options in the fixed criteria order; location/direction uniforms are drawn even when unused)
  MAG  9620: delta;   PAR 9630 ([PAR, seed, round]): base order;   FB 9640 + seed: Sobol fallback stream;
  init: methods_v2.init_design (9100 + seed).
Robustness drives ONLY base (parent) selection; it never enters a table, a Laya input, or the router.
Per simulation the AT atom margins are logged (p0 = min over [0,30] of 3000 - rpm; p1 = min over [0,tv] of
vmax - speed; rho = max(-p0, p1) is asserted) plus a 0.1 s trace (speed, rpm, gear) per campaign (.traces.npz).

  python -m experiments.laya_v6.direct_edit --spec AT6b --tasks 1:U,1:L0,1:L1 --tables U=..,L0=..,L1=.. \
      --expect-sha U=..,L0=..,L1=.. --out DIR --i-am-launching
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from ..laya_ft import questions as QR
from ..laya_v5 import arch_questions as AQ
from ..laya_v5.router_arch import LOC_Q, apply_edit, check_edit
from ..sf import arch
from ..sf import methods as M1
from ..sf import methods_v2 as M2
from ..sf import stl_arch as S
from . import tables as TB

ALLOWED_SPECS = ("AT6b", "AT6c")          # dev specs only; AT6a / AT6abc are refused (also by AQ.conditions)
BUDGET = 100
ROUND = 12                                # = v5 GP batch
N_BASES = 4
DELTA = (0.1, 0.3)
MAX_TRIES = 5
STREAM = dict(COND=9610, MAG=9620, PAR=9630, FB=9640)
COND_TABLE = {"U": "UNIFORM", "L0": "BASE", "L1": "S1"}
AT_ATOM = {"AT6b": (8.0, 50.0), "AT6c": (20.0, 65.0)}   # (tv, vmax); wmax 3000 on [0,30]


def _rng(*key):
    return np.random.default_rng(np.random.SeedSequence([int(k) for k in key]))


class Table:
    def __init__(self, rows, source):
        self.source = source
        self.p = {}
        for r in rows:
            k = (r["spec"], r["predicate"], r["qid"])
            assert k not in self.p, k
            opts = list(r["probabilities"])
            w = np.array([float(r["probabilities"][o]) for o in opts])
            assert w.sum() > 0 and (w >= 0).all(), k
            self.p[k] = (opts, w / w.sum())

    def get(self, spec, pred, qid):
        return self.p[(spec, pred, qid)]


def _icdf(opts, w, u):
    c = np.cumsum(w)
    i = int(np.searchsorted(c, u * c[-1], side="right"))
    return min(i, len(opts) - 1)


class DirectRouter:
    """Same decision chain as v5 router_arch.Router.sample (condition uniform -> Q1 -> Q2 -> Q3/4/5 -> Q6 -> Q7 with
    the role mapping), but every draw is an inverse CDF of one pre-drawn uniform, so U / L0 / L1 share draws."""

    def __init__(self, spec, table: Table):
        self.spec, self.t = spec, table
        self.model = arch.SPECS[spec]["model"]
        self.conds = AQ.conditions(spec)
        self.sigs = AQ.PORTS[self.model]["inputs"]
        self.T = arch.MODELS_I1[self.model]["T"]

    def q7_qid(self, pred, sig, scale, loc, stat):
        return QR.q_key(pred, "Q7", dict(signal=sig, scale=scale, location=loc, statistic=stat))

    def sample(self, u6):
        uc, us, usc, ul, ust, ud = u6
        c = self.conds[min(int(uc * len(self.conds)), len(self.conds) - 1)]
        p = c["predicate"]
        probs = {}

        def pick(qid, u):
            opts, w = self.t.get(self.spec, p, qid)
            i = _icdf(opts, w, u)
            probs[qid] = dict(choice=opts[i], p=float(w[i]), dist={o: round(float(x), 6) for o, x in zip(opts, w)})
            return opts[i]
        sig = pick(f"{p}.Q1", us)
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


# ------------------------------------------------------------------ simulator wrapper with atom margins
def _grid(spec, t, y):
    """Identical resampling to arch.robustness_from_trace."""
    T = arch.MODELS_I1[arch.SPECS[spec]["model"]]["T"]
    tg = np.round(np.arange(0.0, T + S.DT / 2, S.DT), 6)
    t = np.asarray(t, float).ravel()
    y = np.asarray(y, float)
    _, keep = np.unique(t[::-1], return_index=True)
    keep = len(t) - 1 - keep
    t, y = t[keep], y[keep]
    lin = np.column_stack([np.interp(tg, t, y[:, k]) for k in range(y.shape[1])])
    zoh = y[np.clip(np.searchsorted(t, tg, side="right") - 1, 0, len(t) - 1)]
    return tg, lin, zoh


def at_margins(spec, t, y):
    tv, vmax = AT_ATOM[spec]
    tg, lin, zoh = _grid(spec, t, y)
    v, w = lin[:, 0], lin[:, 1]
    p0 = float(S.G(3000.0 - w, 0, 30)[0])
    p1 = float(S.G(vmax - v, 0, tv)[0])
    return dict(p0=p0, p1=p1), tg, lin, zoh


class TraceSUT:
    def __init__(self, spec, eng=None, sim_fn=None):
        """sim_fn(U) -> (t, y) replaces MATLAB (tests only)."""
        assert spec in ALLOWED_SPECS, spec
        self.spec = spec
        self.m = arch.MODELS_I1["AT"]
        self.sim_fn = sim_fn
        self.eng = eng
        if sim_fn is None and eng is None:
            import matlab.engine
            self.eng = matlab.engine.start_matlab("-nodesktop -nosplash")
            self.eng.cd(str(arch.MODELS), nargout=0)
            self.eng.addpath(str(arch.MATLAB_DIR), nargout=0)
            self.eng.warning("off", "all", nargout=0)
        self.traces = []

    def __call__(self, u) -> dict:
        U = arch.input_table(self.spec, u)
        t0 = time.time()
        try:
            if self.sim_fn is not None:
                t, y = self.sim_fn(U)
            else:
                import matlab
                t, y = self.eng.arch_sim_i1(self.m["mdl"], float(self.m["T"]), matlab.double(U.tolist()), nargout=2)
            sim_s = time.time() - t0
            rho = arch.robustness_from_trace(self.spec, t, y)
            if not math.isfinite(rho):
                raise ValueError(f"non-finite robustness {rho}")
            mg, tg, lin, zoh = at_margins(self.spec, t, y)
            assert abs(max(-mg["p0"], mg["p1"]) - rho) <= 1e-9 * max(1.0, abs(rho)), (mg, rho)
            sel = np.arange(0, len(tg), 10)                      # 0.1 s
            self.traces.append(np.column_stack([lin[sel, 0], lin[sel, 1], zoh[sel, 2]]).astype(np.float32))
            return dict(robustness=rho, violation=bool(rho < 0), status="valid", sim_s=sim_s, error=None,
                        margins=mg, metadata={"n_samples": int(np.asarray(t).size)})
        except Exception as e:  # noqa: BLE001 (recorded, never a falsification)
            self.traces.append(None)
            return dict(robustness=None, violation=False, status="invalid", sim_s=time.time() - t0,
                        error=f"{type(e).__name__}: {e}"[:300], margins=None, metadata={})


# ------------------------------------------------------------------ campaign
class FallbackStream:
    def __init__(self, d, seed):
        self.P = qmc.Sobol(d, scramble=True, seed=STREAM["FB"] + seed).random(1024)
        self.i = 0

    def next(self, taken):
        while True:
            u = self.P[self.i]; self.i += 1
            k = np.round(u, 12).tobytes()
            if k not in taken:
                return u, self.i - 1


def build_round(spec, router, seed, rnd, Xb, base_ids, taken, fb, elog):
    """-> list of 12 (u, info). Xb = base inputs (sorted by robustness), base_ids = their eval_idx."""
    nb = len(Xb)
    perm = _rng(STREAM["PAR"], seed, rnd).permutation(nb)
    out, round_keys = [], set()
    for slot in range(ROUND):
        bi = int(perm[slot % nb])
        base = Xb[bi]
        got = None
        for att in range(MAX_TRIES):
            u6 = _rng(STREAM["COND"], seed, rnd, slot, att).random(6)
            delta = float(_rng(STREAM["MAG"], seed, rnd, slot, att).uniform(*DELTA))
            c = router.sample(u6)
            u1 = apply_edit(spec, base, c, delta)
            chk = check_edit(spec, base, u1, c)
            key = np.round(np.clip(u1, 0, 1), 12).tobytes()
            reason = None if chk["effective"] else "no_effective_change"
            if reason is None and (key in taken or key in round_keys):
                reason = "duplicate"
            elog.append(dict(round=rnd, slot=slot, attempt=att, parent_eval_idx=base_ids[bi], delta=delta,
                             reason=reason, **{k: c[k] for k in ("predicate", "role", "signal", "scale", "location",
                                                                  "statistic", "direction", "p_increase")}, **chk))
            if reason is None:
                round_keys.add(key)
                got = (u1, dict(cand_source="edit", parent_eval_idx=base_ids[bi], parent_rank=bi, attempts=att + 1,
                                delta=delta, edit={k: c[k] for k in ("predicate", "role", "signal", "scale",
                                                                     "location", "window", "statistic", "direction",
                                                                     "p_increase", "p_condition", "probs")},
                                stat_before=chk["stat_before"], stat_after=chk["stat_after"], moved=chk["moved"],
                                eps=chk["eps"]))
                break
        if got is None:
            u, idx = fb.next(taken | round_keys)
            round_keys.add(np.round(u, 12).tobytes())
            got = (u, dict(cand_source="fallback_sobol", fallback_index=idx, attempts=MAX_TRIES))
        out.append(got)
    return out


def run_campaign(spec, seed, router, sut, record, budget=BUDGET):
    """-> (outcome, evaluator, search_s). Raises nothing: Falsified / BudgetExhausted are caught here."""
    d = arch.dims(spec)
    ev = M1.Evaluator(sut, budget, record)
    fb = FallbackStream(d, seed)
    elog, search_s, outcome = [], 0.0, "budget"
    margins_by_idx = {}
    try:
        for u in M2.init_design(d, seed):
            ev(u, dict(round=0, slot=None, cand_source="init"))
        rnd = 0
        while True:
            rnd += 1
            t0 = time.time()
            valid_ids = [i + 1 for i, ok in enumerate(ev.valid) if ok]
            Xtr, ytr = ev.train()
            order = np.argsort(ytr)[:N_BASES]                       # identical to v5 s1_pool
            Xb = [Xtr[i] for i in order]
            base_ids = [valid_ids[i] for i in order]
            taken = set(ev.cache)
            cands = build_round(spec, router, seed, rnd, Xb, base_ids, taken, fb, elog)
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


class Recorder:
    def __init__(self, f, extra):
        self.f, self.extra, self.rows, self.margins = f, extra, [], {}
        self.t0 = time.time()

    def __call__(self, r):
        r.update(self.extra, t_wall=round(time.time() - self.t0, 3))
        self.margins[r["eval_idx"]] = r.get("margins")
        self.rows.append(r)
        if self.f is not None:
            self.f.write(json.dumps(r, default=float) + "\n"); self.f.flush()


def parse_kv(s):
    return dict(x.split("=", 1) for x in s.split(",")) if s else {}


def load_tables(paths, expect):
    out = {}
    for cond, p in paths.items():
        rows, src = TB.load(p)
        assert src == COND_TABLE[cond], (cond, src)
        sha = TB.sha256_file(p)
        assert sha == expect[cond], (cond, sha, expect[cond])
        if cond == "L1":
            assert sha == TB.EXPECTED_S1_SHA
        out[cond] = (Table(rows, src), sha)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--tasks", required=True, help="comma list of seed:cond, run in this order")
    ap.add_argument("--tables", required=True)
    ap.add_argument("--expect-sha", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget", type=int, default=BUDGET)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if a.spec not in ALLOWED_SPECS:
        raise SystemExit(f"refusing spec {a.spec}: only {ALLOWED_SPECS} (AT6a / AT6abc are never run)")
    AQ.conditions(a.spec)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    tasks = [(int(s), c) for s, c in (t.split(":") for t in a.tasks.split(","))]
    tabs = load_tables(parse_kv(a.tables), parse_kv(a.expect_sha))
    assert {c for _s, c in tasks} <= set(tabs)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                cwd=Path(__file__).resolve().parent).stdout.strip()
    except OSError:
        commit = ""
    if not commit:
        try:   # PC copy has no .git: the deploy step writes the box commit here
            commit = (Path(__file__).resolve().parent / "source_commit.txt").read_text().strip()
        except OSError:
            commit = "unknown"
    sut = None
    for seed, cond in tasks:
        stem = f"{a.spec}_{cond}_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        if sut is None:
            t_eng = time.time()
            sut = TraceSUT(a.spec)
            eng_s = time.time() - t_eng
        else:
            eng_s = 0.0
        sut.traces = []
        table, sha = tabs[cond]
        router = DirectRouter(a.spec, table)
        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w") as f:
            rec = Recorder(f, dict(property=a.spec, cond=cond, seed=seed, table_source=table.source, table_sha=sha,
                                   source_commit=commit))
            outcome, ev, search_s, elog = run_campaign(a.spec, seed, router, sut, rec, a.budget)
        wall = time.time() - t0
        with (out / f"{stem}.edits.jsonl").open("w") as fe:
            for e in elog:
                fe.write(json.dumps(e, default=float) + "\n")
        tr = [x if x is not None else np.full((501, 3), np.nan, np.float32) for x in sut.traces]
        np.savez_compressed(out / f"{stem}.traces.npz", traces=np.stack(tr) if tr else np.zeros((0, 501, 3)),
                            columns=np.array(["speed", "rpm", "gear"]), dt=0.1)
        rows = rec.rows
        camp = dict(property=a.spec, cond=cond, seed=seed, budget=a.budget, outcome=outcome,
                    ttff=ev.n if outcome == "falsified" else None, attempted=ev.n,
                    init_falsified=bool(outcome == "falsified" and ev.n <= M1.INIT_N),
                    best_rho=float(np.nanmin([r["robustness"] for r in rows if r["robustness"] is not None])),
                    n_invalid=sum(r["status"] != "valid" for r in rows),
                    n_edit=sum(r.get("cand_source") == "edit" for r in rows),
                    n_fallback=sum(r.get("cand_source") == "fallback_sobol" for r in rows),
                    edit_attempts=len(elog), edit_rejects=sum(e["reason"] is not None for e in elog),
                    wall_s=round(wall, 2), sim_s=round(sum(r["sim_s"] or 0 for r in rows if not r["duplicate"]), 2),
                    search_s=round(search_s, 3), engine_start_s=round(eng_s, 2),
                    table_source=table.source, table_sha=sha, source_commit=commit)
        with (out / "campaigns.jsonl").open("a") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome)
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
