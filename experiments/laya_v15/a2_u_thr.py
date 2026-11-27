"""v15 A2: difficulty control U on AT6b_thr / AT6c_thr, seeds 11-20, budget 100 (MATLAB, 1 engine, no API).

Uses the v13 Stage-3 U loop UNCHANGED (experiments.laya_v13.pc_stage3_run.run_stage3_campaign, arm "U", commit
8d4818f) with the BASE spec name (AT6b / AT6c) for everything the loop derives from the spec (Sobol-12 init, edit
templates, RNG streams 13200/13300/13400 with the base spec index) so the random streams are common with the v13 U
runs; only the SUT robustness is the _thr requirement (and its atom margins p0 = min(2900 - rpm), p1 = min(vmax - speed)).
Pre-flight (--crn-check, run first): the same wrapper with eval spec = base must reproduce the v13 U input sequence
and rho of AT6b s18 and AT6c s14 exactly. Output: <out>/<spec>_U_s<seed>.jsonl/.done + campaigns.jsonl."""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v13.pc_stage3_run import run_stage3_campaign
from experiments.sf import arch
from experiments.sf import stl_arch as S

from . import a_common as C

THR_ATOM = {"AT6b": (8.0, 50.0, 3000.0), "AT6c": (20.0, 65.0, 3000.0),
            "AT6b_thr": (8.0, 48.0, 2900.0), "AT6c_thr": (20.0, 62.0, 2900.0)}   # (tv, vmax, wmax)


class EvalSpecTraceSUT:
    """Same as laya_v6.direct_edit.TraceSUT, but robustness/margins are those of eval_spec (base or _thr)."""

    def __init__(self, eval_spec, eng=None, sim_fn=None):
        assert eval_spec in THR_ATOM, eval_spec
        self.spec = eval_spec
        self.m = arch.MODELS_I1["AT"]
        self.sim_fn, self.eng, self.traces = sim_fn, eng, []
        if sim_fn is None and eng is None:
            import matlab.engine
            self.eng = matlab.engine.start_matlab("-nodesktop -nosplash")
            self.eng.cd(str(arch.MODELS), nargout=0)
            self.eng.addpath(str(arch.MATLAB_DIR), nargout=0)
            self.eng.warning("off", "all", nargout=0)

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
            tv, vmax, wmax = THR_ATOM[self.spec]
            tg, lin, zoh = DE._grid(self.spec, t, y)
            mg = dict(p0=float(S.G(wmax - lin[:, 1], 0, 30)[0]), p1=float(S.G(vmax - lin[:, 0], 0, tv)[0]))
            assert abs(max(-mg["p0"], mg["p1"]) - rho) <= 1e-9 * max(1.0, abs(rho)), (mg, rho)
            return dict(robustness=rho, violation=bool(rho < 0), status="valid", sim_s=sim_s, error=None,
                        margins=mg, metadata={"n_samples": int(np.asarray(t).size)})
        except Exception as e:  # noqa: BLE001 (recorded, never a falsification)
            return dict(robustness=None, violation=False, status="invalid", sim_s=time.time() - t0,
                        error=f"{type(e).__name__}: {e}"[:300], margins=None, metadata={})


def run_one(base, eval_spec, seed, sut, f=None):
    rec = DE.Recorder(f, dict(property=eval_spec, base_spec=base, arm="U", seed=seed))
    outcome, ev = run_stage3_campaign(base, seed, "U", sut, rec, priors=None, budget=DE.BUDGET)
    return outcome, ev, rec


def crn_check(eng, v13_dir: Path) -> dict:
    out = {}
    for base, seed in (("AT6b", 18), ("AT6c", 14)):
        ref = C.read_jsonl(v13_dir / base.lower() / f"{base}_U_s{seed}.jsonl")
        sut = EvalSpecTraceSUT(base, eng=eng)
        outcome, ev, rec = run_one(base, base, seed, sut)
        same_x = len(ref) == len(rec.rows) and all(np.array_equal(np.asarray(a["x"]), np.asarray(b["x"])) for a, b in zip(ref, rec.rows))
        same_rho = all(a["robustness"] == b["robustness"] for a, b in zip(ref, rec.rows))
        out[f"{base}_s{seed}"] = dict(n_ref=len(ref), n_new=len(rec.rows), same_x=bool(same_x), same_rho=bool(same_rho),
                                      max_abs_rho_diff=max(abs(a["robustness"] - b["robustness"]) for a, b in zip(ref, rec.rows)))
    out["passed"] = all(v["same_x"] and v["n_ref"] == v["n_new"] for k, v in out.items() if isinstance(v, dict))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--v13-stage3", type=Path, default=Path("results/laya_v13/stage3"))
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    a.out.mkdir(parents=True, exist_ok=True)
    import matlab.engine
    t_eng = time.time()
    eng = matlab.engine.start_matlab("-nodesktop -nosplash")
    eng.cd(str(arch.MODELS), nargout=0)
    eng.addpath(str(arch.MATLAB_DIR), nargout=0)
    eng.warning("off", "all", nargout=0)
    eng_s = time.time() - t_eng
    cp = a.out / "crn_check.json"
    if not cp.exists():
        chk = crn_check(eng, a.v13_stage3)
        cp.write_text(json.dumps(chk, indent=1), encoding="utf-8")
        print("CRN_CHECK", json.dumps(chk), flush=True)
        if not chk["passed"]:
            raise SystemExit("CRN check failed: A2 not run")
    elif not json.loads(cp.read_text(encoding="utf-8"))["passed"]:
        raise SystemExit("CRN check failed earlier: A2 not run")
    for seed in C.A_SEEDS:
        for base in C.BASES:
            spec = base + "_thr"
            stem = f"{spec}_U_s{seed}"
            if (a.out / f"{stem}.done").exists():
                continue
            sut = EvalSpecTraceSUT(spec, eng=eng)
            t0 = time.time()
            with (a.out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
                outcome, ev, rec = run_one(base, spec, seed, sut, f)
            rows = rec.rows
            camp = dict(property=spec, base_spec=base, arm="U", seed=seed, budget=DE.BUDGET, outcome=outcome,
                        ttff=ev.n if outcome == "falsified" else None, ttff_censored101=ev.n if outcome == "falsified" else 101,
                        attempted=ev.n, best_rho=float(np.nanmin([r["robustness"] for r in rows if r["robustness"] is not None])),
                        n_invalid=sum(r["status"] != "valid" for r in rows), wall_s=round(time.time() - t0, 2),
                        engine_start_s=round(eng_s, 2))
            eng_s = 0.0
            with (a.out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
                fc.write(json.dumps(camp) + "\n")
            (a.out / f"{stem}.done").write_text(outcome, encoding="utf-8")
            print(json.dumps(camp), flush=True)
    (a.out / "A2_DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    eng.quit()


if __name__ == "__main__":
    main()
