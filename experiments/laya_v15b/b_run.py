"""v15 part B runner (PC, .venv-bench + MATLAB). Protocol: research/laya_v15_B_protocol.md.

  b0   : 5 fixed AT54 inputs, arch.ArchSUT.simulate vs ArchSUTTraj.simulate(return_traj=True) on one engine -> bit-identical rho
  b1   : AT54 Sobol (scrambled, seed 900, random_base2(11)[:2000]); --lane k --nlanes n splits indices i % n == k
  camp : campaigns --spec --tasks seed:arm,...  arms R0, U-rho, U-J, GP-rho, GP-J (budget 100, stop at first rho < 0)
         dev seeds 901-905 (AT54 only); B3 seeds 1-10 (AT51 and AT54) need --j-frozen and --j-freeze-commit
  gate : CMA-ES minimising frozen J on AT54, 1,000 evals, seed 906, x0 from --x0-json
AT51 is refused unless --j-frozen and --j-freeze-commit are given. AT52/AT53/AT6a/AT6abc/CC* are always refused.
Every run is resumable (.done markers / existing jsonl rows are skipped). No LLM, no GPU.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from ..laya_v5.router_arch import apply_edit, check_edit
from ..laya_v6 import direct_edit as DE
from ..laya_v7 import exp2_candidates as E2
from ..sf import arch
from ..sf import methods as M1
from ..sf import methods_v2 as M2
from . import b_sut as B

ARMS = ("R0", "U-rho", "U-J", "GP-rho", "GP-J")
S_IDX = {"AT51": 2, "AT54": 3}          # stream index (v13 used 0/1 for AT6b/AT6c)
STREAM_DELTA, STREAM_U_DRAW, STREAM_FB = 13200, 13300, 13400   # same stream ids as v13 Stage 3 U, new s_idx
SOBOL_SEED, N_B1 = 900, 2000
DEV_SEEDS = tuple(range(901, 906))
B3_SEEDS = tuple(range(1, 11))
GATE_SEED, GATE_EVALS = 906, 1000
BUDGET = 100


def jdump(o) -> str:
    return json.dumps(o, default=lambda v: v.tolist() if hasattr(v, "tolist") else float(v))


def load_j(path):
    if not path:
        return None, None
    b = Path(path).read_bytes()
    P = json.loads(b.decode("utf-8"))
    assert P.get("frozen") is True, "J params file is not marked frozen"
    return P, hashlib.sha256(b).hexdigest()


class Sim:
    """ArchSUTTraj wrapper -> Evaluator-compatible dict, with J attached when params are known."""

    def __init__(self, spec, eng=None, P=None):
        self.sut = B.ArchSUTTraj(spec, eng=eng)
        self.P = P

    def __call__(self, u):
        r = self.sut.simulate(u, return_traj=True)
        r.pop("traj", None)
        r["J"] = B.J(r["feat"], self.P) if (self.P is not None and r["status"] == "valid") else None
        return r


class ObjEvaluator(M1.Evaluator):
    """M1.Evaluator with the surrogate / parent-ranking objective = 'robustness' (rho) or 'J'.
    Falsification is ALWAYS official rho < 0 (res['violation']); budget and duplicate rules unchanged."""

    def __init__(self, sut_fn, budget, record_fn, obj):
        super().__init__(sut_fn, budget, record_fn)
        self.obj = obj

    def __call__(self, u, info=None):
        if self.n >= self.budget:
            raise M1.BudgetExhausted
        u = np.clip(np.asarray(u, float), 0.0, 1.0)
        key = np.round(u, 12).tobytes()
        dup = key in self.cache
        res = dict(self.cache[key]) if dup else self.sut_fn(u)
        if not dup:
            self.cache[key] = res
        self.n += 1
        self.record(dict(eval_idx=self.n, x=u.tolist(), duplicate=dup, **res, **(info or {})))
        self.X.append(u)
        self.y.append(res[self.obj] if res["status"] == "valid" else None)
        self.valid.append(res["status"] == "valid")
        if res["violation"]:
            raise M1.Falsified
        return res[self.obj]


class Fallback:
    def __init__(self, d, seed):
        self.P = qmc.Sobol(d, scramble=True, seed=STREAM_FB + seed).random(1024)
        self.i = 0

    def next(self, taken):
        while True:
            u = self.P[self.i]
            self.i += 1
            if np.round(u, 12).tobytes() not in taken:
                return u, self.i - 1


def run_campaign(spec, seed, arm, sim, rec, budget=BUDGET):
    obj = "J" if arm.endswith("-J") else "robustness"
    ev = ObjEvaluator(sim, budget, rec, obj)
    d = arch.dims(spec)
    try:
        if arm == "R0":
            M2.run_v2(ev, d, seed, "random", lambda X: np.asarray(X, float), None)
        elif arm.startswith("GP"):
            M2.run_v2(ev, d, seed, "gp", lambda X: np.asarray(X, float), None)
        else:
            s_idx = S_IDX[spec]
            fb = Fallback(d, seed)
            for u in M2.init_design(d, seed):
                ev(u, dict(round=0, cand_source="init"))
            templates = E2.candidates(spec)
            step = 0
            while True:
                step += 1
                valid_ids = [k + 1 for k, ok in enumerate(ev.valid) if ok]
                Xtr, ytr = ev.train()
                order = np.argsort(ytr, kind="stable")[:DE.N_BASES]
                pick = (step - 1) % len(order)
                ti = int(order[pick])
                parent_u = Xtr[ti]
                delta = float(DE._rng(STREAM_DELTA, s_idx, seed, step).uniform(*DE.DELTA))
                taken = set(ev.cache)
                cands = []
                for c_idx, c in enumerate(templates):
                    u1 = apply_edit(spec, parent_u, c, delta)
                    if not check_edit(spec, parent_u, u1, c)["effective"]:
                        continue
                    key = np.round(np.clip(u1, 0, 1), 12).tobytes()
                    if key in taken:
                        continue
                    taken.add(key)
                    cands.append((np.clip(u1, 0, 1), dict(c, cand=c_idx)))
                if not cands:
                    u_fb, fi = fb.next(set(ev.cache))
                    ev(u_fb, dict(round=step, cand_source="fallback_sobol", fallback_index=fi,
                                  parent_eval_idx=valid_ids[ti]))
                    continue
                ch = int(DE._rng(STREAM_U_DRAW, s_idx, seed, step).integers(len(cands)))
                ev(cands[ch][0], dict(round=step, cand_source=arm, parent_eval_idx=valid_ids[ti], parent_rank=pick,
                                      parent_obj=float(ytr[ti]), delta=delta, edit=cands[ch][1],
                                      n_valid_cands=len(cands)))
    except M1.Falsified:
        return "falsified", ev
    except M1.BudgetExhausted:
        pass
    return "budget", ev


class Rec:
    def __init__(self, f, extra):
        self.f, self.extra, self.rows, self.t0 = f, extra, [], time.time()

    def __call__(self, r):
        r.update(self.extra, t_wall=round(time.time() - self.t0, 3))
        self.rows.append(r)
        self.f.write(jdump(r) + "\n")
        self.f.flush()


def start_engine():
    import matlab.engine
    eng = matlab.engine.start_matlab("-nodesktop -nosplash")
    eng.cd(str(arch.MODELS), nargout=0)
    eng.addpath(str(arch.MATLAB_DIR), nargout=0)
    eng.warning("off", "all", nargout=0)
    return eng


def b0_inputs():
    P = qmc.Sobol(10, scramble=True, seed=899).random(4)
    return [np.full(10, 0.5), np.zeros(10), P[1], P[2], P[3]]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("b0", "b1", "camp", "gate"))
    ap.add_argument("--spec", default="AT54")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--lane", type=int, default=0)
    ap.add_argument("--nlanes", type=int, default=1)
    ap.add_argument("--j-frozen", default="")
    ap.add_argument("--j-freeze-commit", default="")
    ap.add_argument("--x0-json", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    B.assert_b_spec(a.spec)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    P, p_sha = load_j(a.j_frozen)
    if a.spec == "AT51" and (P is None or len(a.j_freeze_commit) < 7):
        raise SystemExit("refusing AT51: J must be frozen and committed first (--j-frozen, --j-freeze-commit)")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = dict(mode=a.mode, spec=a.spec, lane=a.lane, nlanes=a.nlanes, j_sha256=p_sha, j_freeze_commit=a.j_freeze_commit)
    t_e = time.time()
    eng = start_engine()
    eng_s = round(time.time() - t_e, 2)
    print(jdump(dict(engine_start_s=eng_s, **meta)), flush=True)

    if a.mode == "b0":
        assert a.spec == "AT54"
        ref, new = arch.ArchSUT("AT54", eng=eng), B.ArchSUTTraj("AT54", eng=eng)
        rows = []
        for k, u in enumerate(b0_inputs()):
            r0 = ref.simulate(u)
            r1 = new.simulate(u, return_traj=True)
            r2 = new.simulate(u)
            rows.append(dict(k=k, rho_ref=r0["robustness"], rho_traj=r1["robustness"], rho_default=r2["robustness"],
                             identical=bool(r0["robustness"] == r1["robustness"] == r2["robustness"]),
                             pred_match=bool(r1["feat"]["stl_violation_pred"] == (r1["robustness"] < 0)),
                             n_t=int(r1["traj"]["t"].size), d_min=r1["feat"]["d_min"], gmax=r1["feat"]["gmax_win"]))
            if k == 0:
                np.savez_compressed(out / "b0_traj_k0.npz", **r1["traj"])
        (out / "b0.json").write_text(jdump(dict(rows=rows, all_identical=all(r["identical"] for r in rows),
                                               engine_start_s=eng_s)), encoding="utf-8")
        print(jdump(rows), flush=True)
        return

    sim = Sim(a.spec, eng=eng, P=P)
    if a.mode == "b1":
        assert a.spec == "AT54"
        X = qmc.Sobol(10, scramble=True, seed=SOBOL_SEED).random_base2(11)[:N_B1]
        f = out / f"b1_lane{a.lane}.jsonl"
        done = set()
        if f.exists():
            done = {json.loads(l)["idx"] for l in f.read_text(encoding="utf-8").splitlines() if l.strip()}
        with f.open("a", encoding="utf-8") as fh:
            for i in range(N_B1):
                if i % a.nlanes != a.lane or i in done:
                    continue
                r = sim(X[i])
                fh.write(jdump(dict(idx=i, x=X[i].tolist(), **r)) + "\n")
                fh.flush()
        (out / f"b1_lane{a.lane}.done").write_text("ok", encoding="utf-8")
        return

    if a.mode == "gate":
        assert a.spec == "AT54" and P is not None
        import cma
        x0 = np.asarray(json.loads(Path(a.x0_json).read_text(encoding="utf-8"))["x0"], float)
        f = out / "gate_cma.jsonl"
        if (out / "gate_cma.done").exists():
            return
        es = cma.CMAEvolutionStrategy(x0, 0.2, dict(bounds=[0, 1], seed=GATE_SEED, maxfevals=GATE_EVALS, verbose=-9))
        n = 0
        with f.open("w", encoding="utf-8") as fh:
            while n < GATE_EVALS:
                Xs = es.ask()
                Xs = Xs[:GATE_EVALS - n]
                vals = []
                for x in Xs:
                    n += 1
                    r = sim(np.clip(x, 0, 1))
                    fh.write(jdump(dict(eval_idx=n, x=np.clip(x, 0, 1).tolist(), cma_iter=es.countiter, **r)) + "\n")
                    fh.flush()
                    vals.append(r["J"] if r["J"] is not None else 3.0)
                if len(Xs) < es.popsize:
                    break
                es.tell(Xs, vals)
        (out / "gate_cma.done").write_text(str(n), encoding="utf-8")
        return

    # camp
    tasks = [(int(s), arm) for s, arm in (t.split(":", 1) for t in a.tasks.split(",") if t)]
    for seed, arm in tasks:
        assert arm in ARMS, arm
        if seed in DEV_SEEDS:
            assert a.spec == "AT54" and arm in ("U-J", "GP-J"), "dev seeds: AT54 J arms only"
            assert P is not None
        else:
            assert seed in B3_SEEDS, seed
            assert P is not None and len(a.j_freeze_commit) >= 7, "B3 needs the frozen J"
        stem = f"{a.spec}_{arm}_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as fh:
            rec = Rec(fh, dict(property=a.spec, arm=arm, seed=seed))
            outcome, ev = run_campaign(a.spec, seed, arm, sim, rec)
        rows = rec.rows
        vr = [r for r in rows if r["status"] == "valid"]
        dm = [r["feat"]["d_min"] for r in vr if r["feat"]["d_min"] is not None]
        camp = dict(property=a.spec, arm=arm, seed=seed, budget=BUDGET, outcome=outcome,
                    ttff=ev.n if outcome == "falsified" else None,
                    ttff_censored101=ev.n if outcome == "falsified" else 101, attempted=ev.n,
                    best_rho=min((r["robustness"] for r in vr), default=None),
                    best_d_min=min(dm, default=None), n_invalid=len(rows) - len(vr),
                    sim_s=round(sum(float(r.get("sim_s") or 0) for r in rows), 2), wall_s=round(time.time() - t0, 2),
                    j_sha256=p_sha, j_freeze_commit=a.j_freeze_commit)
        with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
            fc.write(jdump(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome, encoding="utf-8")
        print(jdump(camp), flush=True)


if __name__ == "__main__":
    main()
