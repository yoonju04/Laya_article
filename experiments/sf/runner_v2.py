"""Protocol v2 campaign runner (research/experiment_protocol_v2.md). One process = one spec, one MATLAB engine.

  python -m experiments.sf.runner_v2 --spec AT1 --methods all --seeds 1,2,3 --budget 48 --out results/raw/pilot_v2
  python -m experiments.sf.runner_v2 --spec AT1 --mock ...    # SYNTHETIC SUT, plumbing tests only

Writes <out>/<spec>/<method>_s<seed>.jsonl + .done, appends <out>/campaigns.jsonl (same schema as v1 + protocol)."""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

from . import arch, code_features, hint_lib as H, methods as M1, methods_v2 as M
from .runner import TURBO_REF, source_commit, synthetic_sut

ROOT = Path(__file__).resolve().parents[2]
# id: (kind, surrogate, feature set, prior)
METHODS = {
    "B0_random": ("v2", "random", None, None),
    "B1_gp": ("v2", "gp", "x", None),
    "B2_ridge": ("v2", "ridge", "x", None),
    "B3a_turbo1": ("turbo", None, None, None),
    "B3b_cmaes": ("cmaes", None, None, None),
    "A1_gp_hand": ("v2", "gp", "hand", None),               # AT only (CC has no hand features -> identical to B1)
    "O3c_gp_gen_code": ("v2", "gp", "gen_code", None),      # CAAFE-style, generative LLM features, code-reading, unweighted
    "O3s_gp_gen_spec": ("v2", "gp", "gen_spec", None),      # CAAFE-style, spec-only, unweighted
    "O2_gp_laya": ("v2", "gp", "menu", "laya"),             # ours: Laya fill-in + selection -> ARD prior
    "O1_ridge_laya": ("v2", "pridge", "menu", "laya"),      # ours (ridge): Laya -> per-feature prior variances
    "A3_gp_laya_perm": ("v2", "gp", "menu", "perm"),        # control: Laya importances permuted across the menu
    "A6_gp_menu_random": ("v2", "gp", "menu_rand", None),   # control: random subset of the menu, unweighted
    "A7_gp_menu_flat": ("v2", "gp", "menu", None),          # control: whole menu, no Laya prior
}


def ref_set(spec):
    m = arch.SPECS[spec]["model"]
    return np.load(ROOT / "results" / "pools" / f"{m}_d{10 if m == 'AT' else 20}_n1024.npy")


def norm_importance(imp):
    v = np.asarray(imp, float)
    v = v / v.mean() if v.mean() > 0 else np.ones_like(v)
    return np.clip(v, 0.05, 20.0)


def build_arm(spec, fset, prior, seed, d):
    """-> featurize(U), prior vector (or None), description dict."""
    feats, imp, info = [], None, {}
    if fset in ("gen_code", "gen_spec"):
        feats = H.generated(spec, fset.split("_")[1])
    elif fset in ("menu", "menu_rand"):
        feats = H.menu(spec)
        rows = H.menu_importance(spec)["features"]
        assert [r["name"] for r in rows] == [f["name"] for f in feats], "menu / importance order mismatch"
        imp = np.array([r["importance"] for r in rows])
        if fset == "menu_rand":
            k = int(np.ceil(len(feats) / 2))
            sel = np.sort(np.random.default_rng(888000 + seed).choice(len(feats), k, replace=False))
            feats = [feats[i] for i in sel]; info["random_subset"] = sel.tolist(); imp = None
    ref = ref_set(spec)
    if fset == "hand":
        DFr = code_features.pool_features(spec, ref)
        mu, sd = DFr.mean(0), DFr.std(0); sd[sd == 0] = 1

        def featurize(U):
            return np.hstack([U, (code_features.pool_features(spec, U) - mu) / sd])
        info["n_hint"] = DFr.shape[1]
        return featurize, None, info
    if feats:
        Fr = H.feature_matrix(feats, spec, ref)
        mu, sd = Fr.mean(0), Fr.std(0); sd[sd == 0] = 1

        def featurize(U):
            return np.hstack([U, (H.feature_matrix(feats, spec, U) - mu) / sd])
    else:
        def featurize(U):
            return np.asarray(U)
    info.update(n_hint=len(feats), hint_names=[f["name"] for f in feats])
    pv = None
    if prior in ("laya", "perm"):
        v = norm_importance(imp)
        if prior == "perm":
            v = v[np.random.default_rng(777000 + seed).permutation(len(v))]
        info["prior_v"] = np.round(v, 4).tolist()
        pv = v
    return featurize, pv, info


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--methods", default="all")
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--budget", type=int, default=48)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--mock", action="store_true", help="SYNTHETIC SUT (plumbing tests only)")
    a = ap.parse_args(argv)
    ms = list(METHODS) if a.methods == "all" else a.methods.split(",")
    seeds = [int(s) for s in a.seeds.split(",")]
    commit = source_commit()
    d = arch.dims(a.spec)
    if a.mock:
        sut, benchmark = synthetic_sut(a.spec), "SYNTHETIC"
    else:
        sut, benchmark = arch.ArchSUT(a.spec).simulate, "ARCH-COMP-FALS-Instance1"
    outdir = a.out / a.spec
    outdir.mkdir(parents=True, exist_ok=True)
    for m in ms:
        kind, model, fset, prior = METHODS[m]
        if fset == "hand" and arch.SPECS[a.spec]["model"] != "AT":
            print(f"skip {m}: no hand features for {a.spec} (identical to B1_gp)"); continue
        for seed in seeds:
            path = outdir / f"{m}_s{seed}.jsonl"
            done_p = path.with_suffix(".done")
            if done_p.exists():
                continue
            t_start = time.time()
            arm_info = {}
            if kind == "v2" and model != "random":
                featurize, pv, arm_info = build_arm(a.spec, fset, prior, seed, d)
                if model == "gp":
                    D = d + arm_info.get("n_hint", 0)
                    mu = np.full(D, np.nan)
                    if pv is not None:
                        mu[d:] = np.log(1.0 / np.sqrt(pv))
                    prior_arg = mu if pv is not None else None
                elif model == "pridge":
                    prior_arg = np.concatenate([np.ones(d), pv])
                else:
                    prior_arg = None
            cfg = dict(protocol="v2", method=m, kind=kind, model=model, features=fset, prior=prior, init_n=M.INIT_N,
                       batch=M.BATCH, beta=M.BETA, budget=a.budget, n_sobol=M.N_SOBOL, n_local=M.N_LOCAL,
                       local_sd=M.LOCAL_SD, prior_sd=M.PRIOR_SD,
                       arm={k: v for k, v in arm_info.items() if k != "hint_names"},
                       hint_names=arm_info.get("hint_names"))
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
                if kind == "v2":
                    M.run_v2(ev, d, seed, model, featurize if model != "random" else None, prior_arg if model != "random" else None)
                elif kind == "turbo":
                    M1.run_turbo(ev, M.init_design(d, seed), d, seed, a.budget, TURBO_REF)
                elif kind == "cmaes":
                    M1.run_cmaes(ev, M.init_design(d, seed), d, seed)
            except M.Falsified:
                outcome = "falsified"
            except M.BudgetExhausted:
                outcome = "budget"
            f.close()
            rhos = [r["robustness"] for r in rows if r["status"] == "valid"]
            camp = dict(benchmark=benchmark, protocol="v2", property=a.spec, method=m, seed=seed, budget=a.budget,
                        outcome=outcome, ttff=(rows[-1]["eval_idx"] if outcome == "falsified" else None),
                        best_rho=(min(rhos) if rhos else None), attempted=len(rows),
                        valid=sum(r["status"] == "valid" for r in rows), invalid=sum(r["status"] != "valid" for r in rows),
                        duplicates=sum(bool(r.get("duplicate")) for r in rows),
                        sim_s=round(sum(r.get("sim_s") or 0 for r in rows), 2),
                        acq_s=round(sum(r.get("acq_s") or 0 for r in rows if r.get("acq_s")) / max(1, M.BATCH), 2),
                        wall_s=round(time.time() - t_start, 2), llm_calls=0, llm_tokens=0,
                        source_commit=commit, config=cfg)
            with (a.out / "campaigns.jsonl").open("a") as cf:
                cf.write(json.dumps(camp, default=float) + "\n")
            done_p.write_text("ok")
            print(json.dumps({k: camp[k] for k in ("property", "method", "seed", "outcome", "ttff", "best_rho", "attempted", "wall_s")}))


if __name__ == "__main__":
    main()
