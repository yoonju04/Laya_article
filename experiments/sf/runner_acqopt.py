"""v3-acqopt campaign runner (one process = one spec, one MATLAB engine). Same record schema as runner_v2.

  python -m experiments.sf.runner_acqopt --spec AT6b --methods all --seeds 1,2 --out results/v3_acqopt/raw
  python -m experiments.sf.runner_acqopt --spec AT6b --mock ...   # SYNTHETIC SUT, plumbing tests only
Only AT6b / AT6c are accepted (AT6a / AT6abc are confirmation specs and are never run)."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import acqopt as A
from . import acqopt_config as C
from . import arch, methods_v2 as M
from .runner import source_commit, synthetic_sut

ROOT = Path(__file__).resolve().parents[2]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--methods", default="all")
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--budget", type=int, default=C.BUDGET)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--mock", action="store_true")
    a = ap.parse_args(argv)
    if a.spec not in C.DEV_SPECS:
        raise SystemExit(f"refusing spec {a.spec}: v3-acqopt runs only {C.DEV_SPECS}")
    ms = list(C.ARMS) if a.methods == "all" else a.methods.split(",")
    seeds = [int(s) for s in a.seeds.split(",")]
    commit = source_commit()
    d = arch.dims(a.spec)
    ref = np.load(ROOT / "results" / "pools" / "AT_d10_n1024.npy")
    if a.mock:
        sut, benchmark = synthetic_sut(a.spec), "SYNTHETIC"
    else:
        sut, benchmark = arch.ArchSUT(a.spec).simulate, "ARCH-COMP-FALS-Instance1"
    outdir = a.out / a.spec
    outdir.mkdir(parents=True, exist_ok=True)
    for seed in seeds:
        for m in ms:
            path = outdir / f"{m}_s{seed}.jsonl"
            if path.with_suffix(".done").exists():
                continue
            if path.exists() and time.time() - path.stat().st_mtime < 300:
                continue  # in progress in another lane
            t_start = time.time()
            cfg = dict(protocol="v3-acqopt", method=m, kind="cont", features=C.ARMS[m], init_n=M.INIT_N, batch=M.BATCH,
                       beta=M.BETA, budget=a.budget, n_sobol=M.N_SOBOL, n_extreme=M.N_EXTREME, n_local=M.N_LOCAL,
                       tr_len=M.TR_LEN, n_sobol_start=C.N_SOBOL_START, n_refine=C.N_REFINE, lbfgs_maxiter=C.LBFGS_MAXITER,
                       dedup=C.DEDUP_DIST, gradients=C.GRADIENTS,
                       hint=(C.O3_FEATURES, C.O3SHUF_FEATURES, C.O1_FEATURES)[("o3", "o3shuf", "o1").index(C.ARMS[m])][a.spec]
                       if C.ARMS[m] in ("o3", "o3shuf", "o1") else C.ARMS[m])
            rows = []
            f = path.open("w")

            def rec(r, _f=f, _m=m, _seed=seed, _cfg=cfg):
                r.update(benchmark=benchmark, property=a.spec, method=_m, seed=_seed, source_commit=commit,
                         config=_cfg if not rows else None, t_wall=round(time.time() - t_start, 3))
                if not a.mock:
                    r["x_phys"] = [{"name": c["name"], "values": np.round(c["values"], 6).tolist()}
                                   for c in arch.control_points(a.spec, r["x"])]
                rows.append(r)
                _f.write(json.dumps(r, default=float) + "\n"); _f.flush()
            ev = M.Evaluator(sut, a.budget, rec)
            outcome = "budget"
            try:
                A.run_cont(ev, d, seed, a.spec, m, ref)
            except M.Falsified:
                outcome = "falsified"
            except M.BudgetExhausted:
                outcome = "budget"
            f.close()
            rhos = [r["robustness"] for r in rows if r["status"] == "valid"]
            sel = [r for r in rows if r.get("origin")]
            camp = dict(benchmark=benchmark, protocol="v3-acqopt", property=a.spec, method=m, seed=seed, budget=a.budget,
                        outcome=outcome, ttff=(rows[-1]["eval_idx"] if outcome == "falsified" else None),
                        best_rho=(min(rhos) if rhos else None), attempted=len(rows),
                        valid=sum(r["status"] == "valid" for r in rows), invalid=sum(r["status"] != "valid" for r in rows),
                        duplicates=sum(bool(r.get("duplicate")) for r in rows),
                        sim_s=round(sum(r.get("sim_s") or 0 for r in rows), 2),
                        acq_s=round(sum(r.get("acq_opt_s") or 0 for r in sel), 2),
                        fallbacks=sum(bool(r.get("fallback")) for r in sel),
                        improved_over_pool=sum(bool(r.get("improved_over_pool")) for r in sel), n_picks=len(sel),
                        wall_s=round(time.time() - t_start, 2), llm_calls=0, llm_tokens=0, source_commit=commit, config=cfg)
            with (a.out / "campaigns.jsonl").open("a") as cf:
                cf.write(json.dumps(camp, default=float) + "\n")
            path.with_suffix(".done").write_text("ok")
            print(json.dumps({k: camp[k] for k in ("property", "method", "seed", "outcome", "ttff", "best_rho", "attempted",
                                                     "acq_s", "wall_s")}), flush=True)


if __name__ == "__main__":
    main()
