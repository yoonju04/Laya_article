"""Offline Bayesian Ridge router R4 (Stage 2) and Online Thompson-Sampling R4-online (Stage 3)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import BayesianRidge

from experiments.laya_v13.data_v13 import AT_VMAX_TV
from experiments.laya_v13.metrics_v13 import score_step_ranking, summarize_router

FEATURE_NAMES = [
    "is_throttle",
    "is_brake",
    "scale",
    "t_start",
    "t_end",
    "is_stat_mean",
    "is_stat_slope",
    "direction",
    "delta",
    "parent_rho",
    "parent_p0",
    "parent_p1",
    "parent_max_speed",
    "parent_max_rpm",
    "thr_x_rho",
    "thr_x_p0",
    "thr_x_p1",
    "brk_x_rho",
    "brk_x_p0",
    "brk_x_p1",
]


def _tie_keys(tag: str, n: int) -> list[float]:
    h = hashlib.sha256(tag.encode("utf-8")).digest()
    rng = np.random.default_rng(int.from_bytes(h[:8], "little"))
    return [float(x) for x in rng.random(n)]


def featurize_candidates(
    spec: str,
    parent_rho: float,
    parent_p0: float,
    parent_p1: float,
    delta: float,
    cands: list[dict],
) -> np.ndarray:
    """Build (len(cands), 20) raw feature matrix matching protocol section 3.2."""
    _, vmax = AT_VMAX_TV[spec]
    max_rpm = 3000.0 - float(parent_p0)
    max_spd = float(vmax) - float(parent_p1)
    rho = float(parent_rho)
    p0 = float(parent_p0)
    p1 = float(parent_p1)
    dlt = float(delta)

    rows = []
    for c in cands:
        is_thr = 1.0 if c["signal"] == "throttle" else 0.0
        is_brk = 1.0 if c["signal"] == "brake" else 0.0
        sc = float(c["scale"])
        a, b = float(c["window"][0]), float(c["window"][1])
        is_mean = 1.0 if c["statistic"] == "mean" else 0.0
        is_slope = 1.0 if c["statistic"] == "slope" else 0.0
        dr = float(c["direction"])
        rows.append(
            [
                is_thr,
                is_brk,
                sc,
                a,
                b,
                is_mean,
                is_slope,
                dr,
                dlt,
                rho,
                p0,
                p1,
                max_spd,
                max_rpm,
                is_thr * rho,
                is_thr * p0,
                is_thr * p1,
                is_brk * rho,
                is_brk * p0,
                is_brk * p1,
            ]
        )
    return np.asarray(rows, dtype=float)


def fit_scaler(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    return mu, sd


def apply_scaler(X: np.ndarray, mu: np.ndarray, sd: np.ndarray) -> np.ndarray:
    return (X - mu) / sd


def fit_and_eval_r4(train_steps: list[dict], eval_steps: list[dict], split_name: str) -> dict:
    X_tr_list, dp0_list, dp1_list = [], [], []
    for st in train_steps:
        cands = st["valid_cands"]
        X_s = featurize_candidates(st["spec"], st["parent_rho"], st["parent_p0"], st["parent_p1"], st["delta"], cands)
        X_tr_list.append(X_s)
        dp0_list.extend(float(c["p0"]) - float(st["parent_p0"]) for c in cands)
        dp1_list.extend(float(c["p1"]) - float(st["parent_p1"]) for c in cands)
    X_tr_raw = np.vstack(X_tr_list)
    y_dp0 = np.asarray(dp0_list, dtype=float)
    y_dp1 = np.asarray(dp1_list, dtype=float)

    mu, sd = fit_scaler(X_tr_raw)
    X_tr = apply_scaler(X_tr_raw, mu, sd)

    m_p0 = BayesianRidge(fit_intercept=True).fit(X_tr, y_dp0)
    m_p1 = BayesianRidge(fit_intercept=True).fit(X_tr, y_dp1)

    per_step = []
    for st in eval_steps:
        cands = st["valid_cands"]
        X_ev = apply_scaler(
            featurize_candidates(st["spec"], st["parent_rho"], st["parent_p0"], st["parent_p1"], st["delta"], cands),
            mu,
            sd,
        )
        dp0_hat = m_p0.predict(X_ev)
        dp1_hat = m_p1.predict(X_ev)
        rho_hat = np.maximum(-(float(st["parent_p0"]) + dp0_hat), float(st["parent_p1"]) + dp1_hat)

        tk = _tie_keys(f"v13_r4|{split_name}|{st['step_id']}", len(cands))
        order_local = sorted(range(len(cands)), key=lambda i: (float(rho_hat[i]), tk[i]))
        order_cids = [int(cands[i]["cand"]) for i in order_local]
        scored = score_step_ranking(st, order_cids)
        scored["pred_top1_rho_hat"] = float(rho_hat[order_local[0]])
        per_step.append(scored)

    # Also compute R2 on eval split for dp0 and dp1 diagnostics
    X_ev_all = apply_scaler(
        np.vstack([
            featurize_candidates(st["spec"], st["parent_rho"], st["parent_p0"], st["parent_p1"], st["delta"], st["valid_cands"])
            for st in eval_steps
        ]),
        mu,
        sd,
    )
    true_dp0 = np.asarray([float(c["p0"]) - float(st["parent_p0"]) for st in eval_steps for c in st["valid_cands"]], dtype=float)
    true_dp1 = np.asarray([float(c["p1"]) - float(st["parent_p1"]) for st in eval_steps for c in st["valid_cands"]], dtype=float)
    pred_dp0 = m_p0.predict(X_ev_all)
    pred_dp1 = m_p1.predict(X_ev_all)

    def _r2(yt, yp):
        ss_res = float(np.sum((yt - yp) ** 2))
        ss_tot = float(np.sum((yt - np.mean(yt)) ** 2))
        return round(1.0 - ss_res / ss_tot, 4) if ss_tot > 0 else 0.0

    return dict(
        split=split_name,
        n_train_steps=len(train_steps),
        n_train_cands=int(len(X_tr_raw)),
        n_eval_steps=len(eval_steps),
        n_eval_cands=int(len(X_ev_all)),
        m_p0_params=dict(
            lambda_=float(m_p0.lambda_),
            alpha_=float(m_p0.alpha_),
            prior_var=float(1.0 / m_p0.lambda_),
            noise_var=float(1.0 / m_p0.alpha_),
            intercept=float(m_p0.intercept_),
            eval_r2=_r2(true_dp0, pred_dp0),
            eval_rmse=round(float(np.sqrt(np.mean((true_dp0 - pred_dp0) ** 2))), 2),
        ),
        m_p1_params=dict(
            lambda_=float(m_p1.lambda_),
            alpha_=float(m_p1.alpha_),
            prior_var=float(1.0 / m_p1.lambda_),
            noise_var=float(1.0 / m_p1.alpha_),
            intercept=float(m_p1.intercept_),
            eval_r2=_r2(true_dp1, pred_dp1),
            eval_rmse=round(float(np.sqrt(np.mean((true_dp1 - pred_dp1) ** 2))), 2),
        ),
        summary=summarize_router(per_step, f"R4 ({split_name})", check_pass=True),
        per_step=per_step,
    )


def run_r4_offline(
    dataset_path: str | Path = "results/laya_v13/v9_oracle_dataset.json",
    out_path: str | Path = "results/laya_v13/r4_offline_results.json",
) -> dict:
    ds = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
    steps = ds["steps"]

    main_res = fit_and_eval_r4(
        [s for s in steps if 1 <= int(s["seed"]) <= 5],
        [s for s in steps if 6 <= int(s["seed"]) <= 10],
        "seed_1_5_to_6_10",
    )
    cross_b2c = fit_and_eval_r4(
        [s for s in steps if s["spec"] == "AT6b"],
        [s for s in steps if s["spec"] == "AT6c"],
        "cross_AT6b_to_AT6c",
    )
    cross_c2b = fit_and_eval_r4(
        [s for s in steps if s["spec"] == "AT6c"],
        [s for s in steps if s["spec"] == "AT6b"],
        "cross_AT6c_to_AT6b",
    )

    out_obj = dict(
        protocol="laya_v13_r4_offline",
        feature_names=FEATURE_NAMES,
        main_s1_5_to_s6_10=main_res,
        cross_AT6b_to_AT6c=cross_b2c,
        cross_AT6c_to_AT6b=cross_c2b,
        r4_online_priors=dict(
            source="main_s1_5_to_s6_10",
            lambda_0=main_res["m_p0_params"]["lambda_"],
            alpha_0=main_res["m_p0_params"]["alpha_"],
            lambda_1=main_res["m_p1_params"]["lambda_"],
            alpha_1=main_res["m_p1_params"]["alpha_"],
        ),
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_obj, indent=2), encoding="utf-8")
    return out_obj


class R4OnlineSelector:
    """In-campaign Thompson-sampling Bayesian linear router for dp0 and dp1 (prior mean 0, fixed prior var)."""

    def __init__(self, lambda_0: float, alpha_0: float, lambda_1: float, alpha_1: float):
        self.lambda_0 = float(lambda_0)
        self.alpha_0 = float(alpha_0)
        self.lambda_1 = float(lambda_1)
        self.alpha_1 = float(alpha_1)
        self.raw_obs: list[np.ndarray] = []
        self.dp0_obs: list[float] = []
        self.dp1_obs: list[float] = []

    def add_observation(self, raw_phi: np.ndarray, dp0: float, dp1: float) -> None:
        self.raw_obs.append(np.asarray(raw_phi, dtype=float))
        self.dp0_obs.append(float(dp0))
        self.dp1_obs.append(float(dp1))

    @staticmethod
    def _posterior_sample(
        X: np.ndarray | None,
        y: np.ndarray | None,
        dim: int,
        lam: float,
        alp: float,
        rng: np.random.Generator,
    ) -> tuple[np.ndarray, np.ndarray]:
        if X is None or len(X) == 0:
            cov = (1.0 / lam) * np.eye(dim)
            mu = np.zeros(dim, dtype=float)
        else:
            prec = lam * np.eye(dim) + alp * (X.T @ X)
            cov = np.linalg.inv(prec)
            cov = 0.5 * (cov + cov.T)
            mu = alp * (cov @ (X.T @ y))
        w = rng.multivariate_normal(mu, cov)
        return w, mu

    def select(
        self,
        spec: str,
        parent_rho: float,
        parent_p0: float,
        parent_p1: float,
        delta: float,
        cands: list[dict],
        rng: np.random.Generator,
    ) -> tuple[int, dict]:
        X_cand_raw = featurize_candidates(spec, parent_rho, parent_p0, parent_p1, delta, cands)
        if self.raw_obs:
            X_obs_raw = np.vstack(self.raw_obs)
            X_all = np.vstack([X_obs_raw, X_cand_raw])
        else:
            X_obs_raw = None
            X_all = X_cand_raw

        mu_sc, sd_sc = fit_scaler(X_all)
        X_cand = np.hstack([apply_scaler(X_cand_raw, mu_sc, sd_sc), np.ones((len(X_cand_raw), 1))])
        X_obs = (
            np.hstack([apply_scaler(X_obs_raw, mu_sc, sd_sc), np.ones((len(X_obs_raw), 1))])
            if X_obs_raw is not None
            else None
        )
        y0 = np.asarray(self.dp0_obs, dtype=float) if self.dp0_obs else None
        y1 = np.asarray(self.dp1_obs, dtype=float) if self.dp1_obs else None

        dim = X_cand.shape[1]
        w0, mu0 = self._posterior_sample(X_obs, y0, dim, self.lambda_0, self.alpha_0, rng)
        w1, mu1 = self._posterior_sample(X_obs, y1, dim, self.lambda_1, self.alpha_1, rng)

        dp0_hat = X_cand @ w0
        dp1_hat = X_cand @ w1
        rho_hat = np.maximum(-(float(parent_p0) + dp0_hat), float(parent_p1) + dp1_hat)
        best_i = int(np.argmin(rho_hat))
        meta = dict(
            n_obs=len(self.raw_obs),
            pred_dp0=float(dp0_hat[best_i]),
            pred_dp1=float(dp1_hat[best_i]),
            pred_rho_hat=float(rho_hat[best_i]),
            mu0_norm=float(np.linalg.norm(mu0)),
            mu1_norm=float(np.linalg.norm(mu1)),
        )
        return best_i, meta


if __name__ == "__main__":
    r = run_r4_offline()
    print("R4 main (seed 6-10):", json.dumps(r["main_s1_5_to_s6_10"]["summary"], indent=2))
    print("R4 cross AT6b->AT6c:", json.dumps(r["cross_AT6b_to_AT6c"]["summary"]["pooled"], indent=2))
    print("R4 cross AT6c->AT6b:", json.dumps(r["cross_AT6c_to_AT6b"]["summary"]["pooled"], indent=2))
    print("R4-online priors:", json.dumps(r["r4_online_priors"], indent=2))
