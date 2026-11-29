"""v16-A U difficulty control on AT6b_thr2 / AT6c_thr2, seeds 11-20, budget 100 (MATLAB, 1 engine, no API).
The v15 A2 wrapper unchanged (v13 Stage-3 U loop, BASE spec name for init/templates/RNG; SUT scores the eval spec);
only the _thr2 atoms (tv, V, W) from results/laya_v16/A/select/chosen.json are added to its THR_ATOM table.
Pre-flight: the v15 A2 CRN check is rerun (protocol §3). Output <out>/<spec>_U_s<seed>.jsonl/.done + campaigns.jsonl."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v15 import a2_u_thr as A2
from experiments.sf import arch

from . import a_common as C


def register(chosen: dict) -> None:
    for b in C.BASES:
        sp = b + "_thr2"
        tv, W, V = C.TV[b], float(chosen[b]["W"]), float(chosen[b]["V"])
        A2.THR_ATOM[sp] = (tv, V, W)
        assert sp in arch.SPECS, f"{sp} not registered in arch.SPECS"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("results/laya_v16/A/u"))
    ap.add_argument("--chosen", type=Path, default=Path("results/laya_v16/A/select/chosen.json"))
    ap.add_argument("--v13-stage3", type=Path, default=Path("results/laya_v13/stage3"))
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    register(json.loads(a.chosen.read_text(encoding="utf-8")))
    a.out.mkdir(parents=True, exist_ok=True)
    import matlab.engine
    t_eng = time.time()
    eng = matlab.engine.start_matlab("-nodesktop -nosplash")
    eng.cd(str(arch.MODELS), nargout=0); eng.addpath(str(arch.MATLAB_DIR), nargout=0); eng.warning("off", "all", nargout=0)
    eng_s = time.time() - t_eng
    cp = a.out / "crn_check.json"
    if not cp.exists():
        chk = A2.crn_check(eng, a.v13_stage3)
        cp.write_text(json.dumps(chk, indent=1), encoding="utf-8")
        print("CRN_CHECK", json.dumps(chk), flush=True)
        if not chk["passed"]:
            raise SystemExit("CRN check failed: U not run")
    elif not json.loads(cp.read_text(encoding="utf-8"))["passed"]:
        raise SystemExit("CRN check failed earlier: U not run")
    for spec, seed in C.job_order():
        C.assert_allowed(spec)
        base = spec.replace("_thr2", "")
        stem = f"{spec}_U_s{seed}"
        if (a.out / f"{stem}.done").exists():
            continue
        sut = A2.EvalSpecTraceSUT(spec, eng=eng)
        t0 = time.time()
        with (a.out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
            outcome, ev, rec = A2.run_one(base, spec, seed, sut, f)
        rows = rec.rows
        camp = dict(property=spec, base_spec=base, arm="U", seed=seed, budget=DE.BUDGET, outcome=outcome,
                    ttff=ev.n if outcome == "falsified" else None, ttff_censored101=ev.n if outcome == "falsified" else 101,
                    attempted=ev.n, best_rho=float(np.nanmin([r["robustness"] for r in rows if r["robustness"] is not None])),
                    n_invalid=sum(r["status"] != "valid" for r in rows), wall_s=round(time.time() - t0, 2), engine_start_s=round(eng_s, 2))
        eng_s = 0.0
        with (a.out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
            fc.write(json.dumps(camp) + "\n")
        (a.out / f"{stem}.done").write_text(outcome, encoding="utf-8")
        print(json.dumps(camp), flush=True)
    (a.out / "U_DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    eng.quit()


if __name__ == "__main__":
    main()
