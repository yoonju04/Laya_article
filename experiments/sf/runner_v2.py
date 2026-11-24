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
# id: (kind, surrogate, feature set, prior)   -- protocol v2-final §7
METHODS = {
    "B0_random": ("v2", "random", None, None),          # uniform random in [0,1]^d after the shared initial design
    "B0g_gen_random": ("v2", "b0g", None, None),        # random choice among the generated candidates
    "B1_gp": ("v2", "gp", "x", None),
    "B2_ridge": ("v2", "ridge", "x", None),
    "P1_gp_human": ("v2", "gp", "human", None),         # positive control: H-human
    "O1_gp_hcode": ("v2", "gp", "hcode", None),         # CAAFE-style generative features (gpt-5-mini, code+spec)
    "O2_ridge_hcode": ("v2", "ridge", "hcode", None),
    "O3_gp_laya": ("v2", "gp", "tpl", "laya"),          # PROPOSED: Laya fill-in templates + Laya importance ARD prior
    "O4_gp_hcode_laya": ("v2", "gp", "menu", "laya"),   # H-code + Laya templates, Laya importance prior
    # ablations (§8)
    "AB_O3_ridge": ("v2", "pridge", "tpl", "laya"),     # O3 with Bayesian ridge (prior variances)
    "AB_fillonly_gp": ("v2", "gp", "tpl", None),        # Laya fill-in only, no importance prior
    "AB_imponly_gp": ("v2", "gp", "tpl_rand", "laya_rand"),  # random option values in blanks + Laya importance prior
    "AB_hspec_gp": ("v2", "gp", "hspec", None),         # H-spec: gpt-5-mini spec + signal names only
    "AB_hshuffle_gp": ("v2", "gp", "menu", "perm"),     # H-shuffle: Laya importances permuted over the menu
    "AB_hrandom_gp": ("v2", "gp", "hrandom", None),     # H-random: random features, same dims as O3
    "AB_menu_flat_gp": ("v2", "gp", "menu", None),      # menu without Laya prior
}
MAIN_ARMS = ["B0_random", "B0g_gen_random", "B1_gp", "B2_ridge", "P1_gp_human", "O1_gp_hcode", "O2_ridge_hcode",
             "O3_gp_laya", "O4_gp_hcode_laya"]
PILOT_ARMS = ["B0_random", "B0g_gen_random", "B1_gp", "P1_gp_human", "O1_gp_hcode", "O3_gp_laya"]


def ref_set(spec):
    m = arch.SPECS[spec]["model"]
    return np.load(ROOT / "results" / "pools" / f"{m}_d{10 if m == 'AT' else 20}_n1024.npy")


def norm_importance(imp):
    v = np.asarray(imp, float)
    v = v / v.mean() if v.mean() > 0 else np.ones_like(v)
    return np.clip(v, 0.05, 20.0)


def _z(Fr):
    mu, sd = Fr.mean(0), Fr.std(0)
    sd[sd == 0] = 1
    return mu, sd


def build_arm(spec, fset, prior, seed, d):
    """-> featurize(U), prior strength vector v over hint dims (or None), info."""
    from . import human_features
    ref = ref_set(spec)
    info, imp = {}, None
    if fset == "x":
        return (lambda U: np.asarray(U)), None, dict(n_hint=0)
    if fset == "human":
        mu, sd = _z(human_features.features(spec, ref))
        return (lambda U: np.hstack([U, (human_features.features(spec, U) - mu) / sd])), None, dict(n_hint=len(mu))
    if fset == "hrandom":
        k = len(H.filled_templates(spec))
        r = np.random.default_rng(555000 + seed)
        W, b = r.normal(0, 2.0, (d, k)), r.uniform(-1, 1, k)
        f = lambda U: np.tanh(np.asarray(U) @ W + b)  # noqa: E731
        mu, sd = _z(f(ref))
        return (lambda U: np.hstack([U, (f(U) - mu) / sd])), None, dict(n_hint=k)
    if fset == "hcode":
        feats = H.generated(spec, "code")
    elif fset == "hspec":
        feats = H.generated(spec, "spec")
    elif fset == "tpl":
        feats = H.filled_templates(spec)
    elif fset == "tpl_rand":
        feats = H.filled_templates(spec, kind="fill_random")
    elif fset == "menu":
        feats = H.menu(spec)
    else:
        raise KeyError(fset)
    if prior in ("laya", "perm"):
        rows = {r["name"]: r for r in H.menu_importance(spec)["features"]}
        imp = np.array([rows[f["name"]]["importance"] for f in feats])
    elif prior == "laya_rand":
        rows = {r["name"]: r for r in H.menu_importance(spec, kind="importance_randfill")["features"]}
        imp = np.array([rows[f["name"]]["importance"] for f in feats])
    info.update(n_hint=len(feats), hint_names=[f["name"] for f in feats])
    if not feats:
        return (lambda U: np.asarray(U)), None, info
    mu, sd = _z(H.feature_matrix(feats, spec, ref))

    def featurize(U):
        return np.hstack([U, (H.feature_matrix(feats, spec, U) - mu) / sd])
    pv = None
    if imp is not None:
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
    ap.add_argument("--budget", type=int, default=100)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--mock", action="store_true", help="SYNTHETIC SUT (plumbing tests only)")
    a = ap.parse_args(argv)
    ms = {"all": list(METHODS), "main": MAIN_ARMS, "pilot": PILOT_ARMS}.get(a.methods) or a.methods.split(",")
    seeds = [int(s) for s in a.seeds.split(",")]
    commit = source_commit()
    d = arch.dims(a.spec)
    if a.mock:
        sut, benchmark = synthetic_sut(a.spec), "SYNTHETIC"
    else:
        sut, benchmark = arch.ArchSUT(a.spec).simulate, "ARCH-COMP-FALS-Instance1"
    outdir = a.out / a.spec
    outdir.mkdir(parents=True, exist_ok=True)
    # seed-major order: every seed runs all requested arms before the next seed (partial results stay seed-matched)
    for seed in seeds:
        for m in ms:
            kind, model, fset, prior = METHODS[m]
            path = outdir / f"{m}_s{seed}.jsonl"
            done_p = path.with_suffix(".done")
            if done_p.exists():
                continue
            t_start = time.time()
            arm_info = {}
            featurize, prior_arg = None, None
            if kind == "v2" and model not in ("random", "b0g"):
                featurize, pv, arm_info = build_arm(a.spec, fset, prior, seed, d)
                if model == "gp":
                    D = d + arm_info.get("n_hint", 0)
                    mu = np.full(D, np.nan)
                    if pv is not None:
                        mu[d:] = np.log(1.0 / np.sqrt(pv))
                    prior_arg = mu if pv is not None else None
                elif model == "pridge":
                    prior_arg = np.concatenate([np.ones(d), pv if pv is not None else np.ones(arm_info.get("n_hint", 0))])
                else:
                    prior_arg = None
            cfg = dict(protocol="v2-final", method=m, kind=kind, model=model, features=fset, prior=prior, init_n=M.INIT_N,
                       batch=M.BATCH, beta=M.BETA, budget=a.budget, n_sobol=M.N_SOBOL, n_extreme=M.N_EXTREME,
                       n_local=M.N_LOCAL, tr_len=M.TR_LEN, prior_sd=M.PRIOR_SD,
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
                    M.run_v2(ev, d, seed, model, featurize, prior_arg)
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
            camp = dict(benchmark=benchmark, protocol="v2-final", property=a.spec, method=m, seed=seed, budget=a.budget,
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
