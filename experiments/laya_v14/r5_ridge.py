"""v14 R5: v13-R4 structure (two BayesianRidge for dp0, dp1) with R4 features + crisis-time features + interactions."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import BayesianRidge

from experiments.laya_v13.metrics_v13 import score_step_ranking, summarize_router
from experiments.laya_v13.r4_ridge import FEATURE_NAMES as R4_NAMES, _tie_keys, apply_scaler, featurize_candidates, fit_scaler
from experiments.laya_v14.crit_features import RELS

CRIT_NAMES = []
for _c in ("p0", "p1"):
    CRIT_NAMES += [f"{_c}_min_margin", f"{_c}_t_star", f"{_c}_gear", f"{_c}_slope"]
CRIT_NAMES += ["dec_is_p0"]
for _c in ("p0", "p1"):
    CRIT_NAMES += [f"{_c}_rel_{r}" for r in RELS]
for _c in ("p0", "p1"):
    CRIT_NAMES += [f"{_c}_pre_thr", f"{_c}_pre_brk"]
CRIT_NAMES += ["thr_x_dec_p0", "thr_x_dec_p1", "brk_x_dec_p0", "brk_x_dec_p1", "p0_pre_thr_x_gear", "p1_pre_thr_x_gear"]
FEATURE_NAMES = list(R4_NAMES) + CRIT_NAMES


def featurize_r5(st: dict, feat: dict) -> np.ndarray:
    cands = st["valid_cands"]
    X4 = featurize_candidates(st["spec"], st["parent_rho"], st["parent_p0"], st["parent_p1"], st["delta"], cands)
    cr = feat["crisis"]
    fc = {c["cand"]: c for c in feat["cands"]}
    dec_p0 = 1.0 if cr["deciding"] == "p0" else 0.0
    rows = []
    for c in cands:
        f = fc[int(c["cand"])]
        thr = 1.0 if c["signal"] == "throttle" else 0.0
        brk = 1.0 - thr
        r = []
        for k in ("p0", "p1"):
            r += [cr[k]["min_margin"], cr[k]["t_star"], float(cr[k]["gear"]), cr[k]["slope"]]
        r += [dec_p0]
        for k in ("p0", "p1"):
            r += [1.0 if f[k]["relation"] == rel else 0.0 for rel in RELS]
        for k in ("p0", "p1"):
            r += [f[k]["pre_thr"], f[k]["pre_brk"]]
        r += [thr * dec_p0, thr * (1 - dec_p0), brk * dec_p0, brk * (1 - dec_p0),
              f["p0"]["pre_thr"] * cr["p0"]["gear"], f["p1"]["pre_thr"] * cr["p1"]["gear"]]
        rows.append(r)
    return np.hstack([X4, np.asarray(rows, float)])


def _r2(yt, yp):
    ss_res = float(np.sum((yt - yp) ** 2)); ss_tot = float(np.sum((yt - np.mean(yt)) ** 2))
    return round(1.0 - ss_res / ss_tot, 4) if ss_tot > 0 else 0.0


def fit_and_eval(train, evals, feats, split, use_crit=True):
    fz = (lambda s: featurize_r5(s, feats[s["step_id"]])) if use_crit else (
        lambda s: featurize_candidates(s["spec"], s["parent_rho"], s["parent_p0"], s["parent_p1"], s["delta"], s["valid_cands"]))
    Xtr = np.vstack([fz(s) for s in train])
    y0 = np.asarray([c["p0"] - s["parent_p0"] for s in train for c in s["valid_cands"]])
    y1 = np.asarray([c["p1"] - s["parent_p1"] for s in train for c in s["valid_cands"]])
    mu, sd = fit_scaler(Xtr)
    m0 = BayesianRidge(fit_intercept=True).fit(apply_scaler(Xtr, mu, sd), y0)
    m1 = BayesianRidge(fit_intercept=True).fit(apply_scaler(Xtr, mu, sd), y1)
    per, P0, P1, T0, T1 = [], [], [], [], []
    tag = "v14_r5" if use_crit else "v13_r4"
    for s in evals:
        X = apply_scaler(fz(s), mu, sd)
        d0, d1 = m0.predict(X), m1.predict(X)
        P0 += list(d0); P1 += list(d1)
        T0 += [c["p0"] - s["parent_p0"] for c in s["valid_cands"]]
        T1 += [c["p1"] - s["parent_p1"] for c in s["valid_cands"]]
        rh = np.maximum(-(s["parent_p0"] + d0), s["parent_p1"] + d1)
        tk = _tie_keys(f"{tag}|{split}|{s['step_id']}", len(rh))
        order = sorted(range(len(rh)), key=lambda i: (float(rh[i]), tk[i]))
        sc = score_step_ranking(s, [int(s["valid_cands"][i]["cand"]) for i in order])
        sc["deciding"] = feats[s["step_id"]]["crisis"]["deciding"]
        sc["order_cand_ids"] = [int(s["valid_cands"][i]["cand"]) for i in order]
        per.append(sc)
    P0, P1, T0, T1 = map(np.asarray, (P0, P1, T0, T1))
    return dict(split=split, n_features=int(Xtr.shape[1]), n_train_steps=len(train), n_eval_steps=len(evals),
                m_p0=dict(lambda_=float(m0.lambda_), alpha_=float(m0.alpha_), eval_r2=_r2(T0, P0),
                          eval_rmse=round(float(np.sqrt(np.mean((T0 - P0) ** 2))), 2)),
                m_p1=dict(lambda_=float(m1.lambda_), alpha_=float(m1.alpha_), eval_r2=_r2(T1, P1),
                          eval_rmse=round(float(np.sqrt(np.mean((T1 - P1) ** 2))), 2)),
                summary=summarize_router(per, f"R5 ({split})" if use_crit else f"R4-recomputed ({split})", check_pass=True),
                per_step=per)


def run(ds_path="results/laya_v13/v9_oracle_dataset.json", feat_path="results/laya_v14/v14_features.json",
        out_path="results/laya_v14/r5_results.json"):
    steps = json.loads(Path(ds_path).read_text(encoding="utf-8"))["steps"]
    feats = {f["step_id"]: f for f in json.loads(Path(feat_path).read_text(encoding="utf-8"))["steps"]}
    tr = [s for s in steps if 1 <= s["seed"] <= 5]; ev = [s for s in steps if 6 <= s["seed"] <= 10]
    b = [s for s in steps if s["spec"] == "AT6b"]; c = [s for s in steps if s["spec"] == "AT6c"]
    out = dict(protocol="laya_v14_r5", feature_names=FEATURE_NAMES,
               main_s1_5_to_s6_10=fit_and_eval(tr, ev, feats, "seed_1_5_to_6_10"),
               cross_AT6b_to_AT6c=fit_and_eval(b, c, feats, "cross_AT6b_to_AT6c"),
               cross_AT6c_to_AT6b=fit_and_eval(c, b, feats, "cross_AT6c_to_AT6b"),
               r4_recomputed_main=fit_and_eval(tr, ev, feats, "seed_1_5_to_6_10", use_crit=False))
    Path(out_path).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = run()
    for k in ("main_s1_5_to_s6_10", "cross_AT6b_to_AT6c", "cross_AT6c_to_AT6b", "r4_recomputed_main"):
        r = o[k]; p = r["summary"]["pooled"]
        print(k, p["mean_rank"], r["summary"]["campaign_mean_of_means"], p["top1_hit_rate"], p["top3_hit_rate"],
              r["summary"]["campaign_sign_vs_U"], r["m_p0"]["eval_r2"], r["m_p1"]["eval_r2"], r["summary"]["passed"])
