"""Stage-2 gate (protocol v2-final §9.2), fixed before running.

Gate set per spec = NEW candidates never used by any pilot/main campaign: 150 scrambled-Sobol points (scramble seed
7000) + 50 extreme samples (methods_v2.extremes, rng 7001) = 200 simulations per spec.
For each hint family (H-human, H-code, H-laya = Laya-filled templates) the statistic is the max over its features of
|Spearman(h_k, robustness)|; p-value by permutation of the robustness vector (2000 permutations, rng 7002), recomputing
the same max (family-wise correct). PASS iff max|rho| >= 0.3 AND p < 0.05. The Laya-weighted score
s = sum_k importance_k*direction_k*z_k over the menu is reported as well (single score, same test).
Spec is FLAT if the gate robustness has < 10 distinct values or every value equals the median (then: counterexample
reporting only, no correlation claims). Specs where H-human fails -> 'test lacks discriminative power' -> excluded from
hint-method ranking.

  python -m experiments.sf.gate_v2 --simulate --spec AT6b        (PC, MATLAB)
  python -m experiments.sf.gate_v2 --analyze --specs AT6b,AT6c,CC5,CC4
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import qmc, rankdata

from . import arch, hint_lib as H, human_features, methods_v2 as M

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "gate"


def gate_set(spec):
    d = arch.dims(spec)
    S = qmc.Sobol(d, scramble=True, seed=7000).random(256)[:150]
    E = M.extremes(d, 50, np.random.default_rng(7001))
    return np.vstack([S, E])


def simulate(spec):
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f"{spec}.jsonl"
    done = set()
    if p.exists():
        done = {json.loads(l)["i"] for l in p.open()}
    U = gate_set(spec)
    sut = arch.ArchSUT(spec)
    with p.open("a") as f:
        for i, u in enumerate(U):
            if i in done:
                continue
            r = sut.simulate(u)
            f.write(json.dumps(dict(i=i, x=u.tolist(), robustness=r["robustness"], status=r["status"],
                                    sim_s=r.get("sim_s")), default=float) + "\n"); f.flush()


def _maxabs(Fr, yr):
    # Fr: ranks of features (n,k), yr: ranks of y (n,) -> max |spearman|
    Fc = Fr - Fr.mean(0); yc = yr - yr.mean()
    den = np.sqrt((Fc ** 2).sum(0) * (yc ** 2).sum())
    r = np.where(den > 0, (Fc * yc[:, None]).sum(0) / np.where(den > 0, den, 1), 0.0)
    return np.abs(r), r


def test(F, y, n_perm=2000, seed=7002):
    keep = np.nanstd(F, 0) > 1e-12
    F = F[:, keep]
    if F.shape[1] == 0:
        return dict(stat=float("nan"), p=float("nan"), best=None, k=0)
    Fr = np.column_stack([rankdata(F[:, j]) for j in range(F.shape[1])])
    yr = rankdata(y)
    a, r = _maxabs(Fr, yr)
    stat = a.max()
    rng = np.random.default_rng(seed)
    cnt = sum(_maxabs(Fr, rng.permutation(yr))[0].max() >= stat for _ in range(n_perm))
    return dict(stat=float(stat), p=float((cnt + 1) / (n_perm + 1)), best=int(np.argmax(a)), k=int(F.shape[1]),
                signed=float(r[np.argmax(a)]), keep=np.nonzero(keep)[0].tolist())


def analyze(specs):
    rows = []
    for spec in specs:
        recs = [json.loads(l) for l in (OUT / f"{spec}.jsonl").open()]
        recs = [r for r in recs if r["status"] == "valid"]
        U = np.array([r["x"] for r in recs]); y = np.array([r["robustness"] for r in recs])
        nuniq = len(np.unique(np.round(y, 9)))
        flat = nuniq < 10 or np.all(y == np.median(y))
        fams = {"H-human": (human_features.features(spec, U), human_features.NAMES[arch.SPECS[spec]["model"]])}
        g = H.generated(spec, "code")
        fams["H-code"] = (H.feature_matrix(g, spec, U), [f["name"] for f in g])
        t = H.filled_templates(spec)
        fams["H-laya"] = (H.feature_matrix(t, spec, U), [f["name"] for f in t])
        menu = H.menu(spec)
        Fm = H.feature_matrix(menu, spec, U)
        Fref = H.feature_matrix(menu, spec, np.load(ROOT / "results" / "pools" /
                                                   f"{'AT_d10' if arch.SPECS[spec]['model'] == 'AT' else 'CC_d20'}_n1024.npy"))
        sd = Fref.std(0); sd[sd == 0] = 1
        Z = (Fm - Fref.mean(0)) / sd
        imp = {r["name"]: r for r in H.menu_importance(spec)["features"]}
        w = np.array([imp[f["name"]]["importance"] * imp[f["name"]]["direction"] for f in menu])
        fams["H-laya-score"] = ((Z @ w)[:, None], ["s_laya"])
        for fam, (F, names) in fams.items():
            res = test(F, y) if len(names) else dict(stat=float("nan"), p=float("nan"), best=None, k=0)
            best_name = names[res["keep"][res["best"]]] if res.get("best") is not None else None
            passed = bool(np.isfinite(res["stat"]) and res["stat"] >= 0.3 and res["p"] < 0.05) and not flat
            rows.append(dict(spec=spec, family=fam, n_sims=len(y), rho_unique=nuniq, flat=flat, n_features=len(names),
                             n_nonconstant=res["k"], max_abs_spearman=round(res["stat"], 4) if np.isfinite(res["stat"]) else "",
                             signed=round(res.get("signed", float("nan")), 4) if res.get("signed") is not None else "",
                             best_feature=best_name, perm_p=round(res["p"], 4) if np.isfinite(res["p"]) else "",
                             gate_pass=passed, min_rho=round(float(y.min()), 4), falsifying=int((y < 0).sum())))
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "gate_table.csv").open("w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(rows[0])); w_.writeheader(); w_.writerows(rows)
    for r in rows:
        print(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--spec")
    ap.add_argument("--specs", default="AT6b,AT6c,CC5,CC4")
    a = ap.parse_args()
    if a.simulate:
        simulate(a.spec)
    if a.analyze:
        analyze(a.specs.split(","))


if __name__ == "__main__":
    main()
