"""Campaign runner: one process = one spec, one MATLAB engine, methods x seeds sequentially.

  python -m experiments.sf.runner --spec AT51 --methods all --seeds 1,2,3 --budget 48 --out results/raw/pilot
  python -m experiments.sf.runner --spec SYN --mock ...      # SYNTHETIC test SUT (no simulator), tests only

Writes <out>/<spec>/<method>_s<seed>.jsonl (one row per attempted evaluation) and appends one campaign row to
<out>/campaigns.jsonl. Existing complete campaigns are skipped (resume)."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np

from . import arch, code_features, methods as M

ROOT = Path(__file__).resolve().parents[2]
TURBO_REF = os.environ.get("TURBO_REF", str(ROOT.parent / "turbo-ref"))

METHODS = {
    # id: (kind, model, feature blocks)
    "B0_random": ("pool", "random", []),
    "B1_gp": ("pool", "gp", ["x"]),                       # = A0
    "B2_ridge": ("pool", "ridge", ["x"]),                 # = A4
    "B3a_turbo1": ("turbo", None, []),
    "B3b_cmaes": ("cmaes", None, []),
    "O1_ridge_laya": ("pool", "ridge", ["x", "h"]),       # = A5
    "O2_gp_laya": ("pool", "gp", ["x", "h"]),
    "A1_gp_df": ("pool", "gp", ["x", "df"]),
    "A2_gp_df_laya": ("pool", "gp", ["x", "df", "h"]),
    "A3_gp_df_laya_perm": ("pool", "gp", ["x", "df", "hperm"]),
}
ALIASES = {"A0": "B1_gp", "A4": "B2_ridge", "A5": "O1_ridge_laya"}


def source_commit() -> str:
    if os.environ.get("SF_SOURCE_COMMIT"):        # PC copies are not git checkouts: the lane script passes the box commit
        return os.environ["SF_SOURCE_COMMIT"]
    try:
        c = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "experiments"], capture_output=True, text=True, timeout=10).stdout.strip()
        return c + ("+dirty" if dirty else "")
    except Exception:  # noqa: BLE001
        return os.environ.get("SF_SOURCE_COMMIT", "unknown")


def zscore(F_pool):
    mu, sd = F_pool.mean(0), F_pool.std(0)
    sd[sd == 0] = 1.0
    return (F_pool - mu) / sd


def build_features(blocks, pool, H, DF, seed):
    cols = []
    for b in blocks:
        if b == "x":
            cols.append(pool)
        elif b == "df":
            cols.append(DF)
        elif b == "h":
            cols.append(H)
        elif b == "hperm":
            cols.append(H[np.random.default_rng(777000 + seed).permutation(len(H))])
    F = np.hstack([c for c in cols if c.size]) if cols else None
    return zscore(F) if F is not None else None


def synthetic_sut(spec):
    """SYNTHETIC test function (not a simulator): rho = 0.8 - 1.5*||u[:3] - 0.85|| ... violation region near a corner."""
    def f(u):
        u = np.asarray(u)
        rho = float(np.linalg.norm(u[:3] - 0.85) - 0.12 + 0.05 * np.sin(7 * u[3:]).sum())
        return dict(robustness=rho, violation=rho < 0, status="valid", sim_s=0.0, error=None, metadata={"synthetic": True})
    return f


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--methods", default="all")
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--budget", type=int, default=48)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pool", type=Path, default=None)
    ap.add_argument("--hints", type=Path, default=None, help="Laya hint .npy aligned with the pool")
    ap.add_argument("--mock", action="store_true", help="SYNTHETIC SUT (tests only)")
    ap.add_argument("--mock-d", type=int, default=10)
    a = ap.parse_args(argv)
    ms = list(METHODS) if a.methods == "all" else [ALIASES.get(m, m) for m in a.methods.split(",")]
    seeds = [int(s) for s in a.seeds.split(",")]
    commit = source_commit()
    if a.mock:
        d = a.mock_d
        sut = synthetic_sut(a.spec)
        pool = np.load(a.pool) if a.pool else __import__("experiments.sf.pool", fromlist=["x"]).make_pool(d, 1024)
        DF = np.zeros((len(pool), 0))
        benchmark = "SYNTHETIC"
    else:
        d = arch.dims(a.spec)
        pool = np.load(a.pool)
        DF = code_features.pool_features(a.spec, pool)
        benchmark = "ARCH-COMP-FALS-Instance1"
        sut_obj = arch.ArchSUT(a.spec)
        sut = sut_obj.simulate
    assert pool.shape[1] == d, (pool.shape, d)
    H = np.load(a.hints) if a.hints else None
    hint_meta = json.loads(a.hints.with_suffix(".meta.json").read_text()) if a.hints and a.hints.with_suffix(".meta.json").exists() else None
    if H is not None:
        assert len(H) == len(pool)
    outdir = a.out / a.spec
    outdir.mkdir(parents=True, exist_ok=True)
    for m in ms:
        kind, model, blocks = METHODS[m]
        if ("h" in blocks or "hperm" in blocks) and H is None:
            print(f"skip {m}: no hints"); continue
        for seed in seeds:
            path = outdir / f"{m}_s{seed}.jsonl"
            done_p = path.with_suffix(".done")
            if done_p.exists():
                continue
            cfg = dict(method=m, kind=kind, model=model, features=blocks, init_n=M.INIT_N, batch=M.BATCH, beta=M.BETA,
                       budget=a.budget, pool=str(a.pool), pool_n=len(pool), hints=str(a.hints) if a.hints else None)
            rows = []
            f = path.open("w")
            t_start = time.time()

            def rec(r, _f=f, _m=m, _seed=seed, _cfg=cfg):
                r.update(benchmark=benchmark, property=a.spec, method=_m, seed=_seed, source_commit=commit,
                         config=_cfg, t_wall=round(time.time() - t_start, 3))
                if not a.mock:
                    r["x_phys"] = [{"name": c["name"], "values": np.round(c["values"], 6).tolist()}
                                   for c in arch.control_points(a.spec, r["x"])]
                rows.append(r)
                _f.write(json.dumps(r, default=float) + "\n"); _f.flush()
            ev = M.Evaluator(sut, a.budget, rec)
            outcome = "budget"
            try:
                if kind == "pool":
                    Fp = build_features(blocks, pool, H, DF, seed) if model != "random" else None
                    Hrow = H if ("h" in blocks or "hperm" in blocks) else None
                    if "hperm" in blocks:
                        Hrow = H[np.random.default_rng(777000 + seed).permutation(len(H))]
                    M.run_pool_method(ev, pool, Fp, model, seed, H_pool=Hrow)
                elif kind == "turbo":
                    M.run_turbo(ev, pool[M.init_indices(len(pool), seed)], d, seed, a.budget, TURBO_REF)
                elif kind == "cmaes":
                    M.run_cmaes(ev, pool[M.init_indices(len(pool), seed)], d, seed)
            except M.Falsified:
                outcome = "falsified"
            except M.BudgetExhausted:
                outcome = "budget"
            f.close()
            rhos = [r["robustness"] for r in rows if r["status"] == "valid"]
            camp = dict(benchmark=benchmark, property=a.spec, method=m, seed=seed, budget=a.budget, outcome=outcome,
                        ttff=(rows[-1]["eval_idx"] if outcome == "falsified" else None),
                        best_rho=(min(rhos) if rhos else None), attempted=len(rows),
                        valid=sum(r["status"] == "valid" for r in rows), invalid=sum(r["status"] != "valid" for r in rows),
                        duplicates=sum(bool(r.get("duplicate")) for r in rows),
                        sim_s=round(sum(r.get("sim_s") or 0 for r in rows), 2),
                        acq_s=round(sum(r.get("acq_s") or 0 for r in rows if r.get("acq_s")) / max(1, M.BATCH), 2),
                        wall_s=round(time.time() - t_start, 2), llm_calls=0, llm_tokens=0,
                        laya_one_time=({k: hint_meta.get(k) for k in ("calls", "input_tokens", "wall_s", "model_id", "laya_version")}
                                       if hint_meta and ("h" in blocks or "hperm" in blocks) else None),
                        source_commit=commit, config=cfg)
            with (a.out / "campaigns.jsonl").open("a") as cf:
                cf.write(json.dumps(camp, default=float) + "\n")
            done_p.write_text("ok")
            print(json.dumps({k: camp[k] for k in ("property", "method", "seed", "outcome", "ttff", "best_rho", "attempted", "wall_s")}))


if __name__ == "__main__":
    main()
