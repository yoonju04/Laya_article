"""Laya v21 step 1/2: P-fixed development evaluator, the selection rule and R7a temperature matching. NOT RUN on real
scores yet (needs pc_family_score outputs after E4 and A3).

python -m experiments.laya_v21.dev_eval --off <off.jsonl> --on <on.jsonl> --fam <fam.jsonl> [--r7a <r7a.json>]
python -m experiments.laya_v21.dev_eval --mock            (synthetic states and scores only; no real data read)

Per version (P-fixed form: w_f = 1, sum 5, T = 1, floor 0.1/K, 5% random floor; families.py):
  - mean true rank of the top-1 (average ranks for ties, 1 = best rho1);
  - normalised improvement capture of the top-1: max(0, rho_p - rho_i) / (rho_p - min rho), states with an improving
    candidate only (v20 [21] definition);
  - top-1 improvement rate (states with >= 1 candidate with rho1 < rho_p; others counted separately);
  - expected improvement rate under sampling: sum_i pi(i) 1[rho1_i < rho_p], same eligible states (selection metric).
Selection (user t611u): the version with the highest expected improvement rate (pooled over all dev states, E2
validation + A3); if a simpler version is within < 1 percentage point of the best, take the simplest such, in the order
off -> on -> fam. Development data only; the final judgment comes only from new v21 campaigns.
R7a temperature (t611u): tau such that R7a's mean selection entropy on the dev states equals the selected P-fixed's
(bisection on log tau; uses model outputs only, no rho). Frozen into the protocol afterwards.
Auxiliary (reference only): per-family shift block on vs off (mean total variation of each question's answer);
share of states whose position-family top window (Q4, per signal) contains the binding atom's closest-to-violation time.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path

import numpy as np

from . import families as F

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("off", "on", "fam")
MARGIN_PP = 0.01


def avg_rank(rho: np.ndarray, i: int) -> float:
    return 1.0 + float((rho < rho[i]).sum()) + 0.5 * float((rho == rho[i]).sum() - 1)


def state_metrics(pi: np.ndarray, rho: np.ndarray, rho_p: float) -> dict:
    i = int(np.argmax(pi))
    imp = rho < rho_p
    m = dict(rank=avg_rank(rho, i), eligible=bool(imp.any()))
    if imp.any():
        m["capture"] = max(0.0, rho_p - rho[i]) / (rho_p - rho.min())
        m["top1_imp"] = float(imp[i])
        m["exp_imp"] = float((pi * imp).sum())
    return m


def summarize(ms: list[dict]) -> dict:
    el = [m for m in ms if m["eligible"]]
    return dict(n=len(ms), n_no_improving=len(ms) - len(el), mean_rank=float(np.mean([m["rank"] for m in ms])),
                capture=float(np.mean([m["capture"] for m in el])) if el else None,
                top1_imp=float(np.mean([m["top1_imp"] for m in el])) if el else None,
                exp_imp=float(np.mean([m["exp_imp"] for m in el])) if el else None)


def select(summ: dict) -> str:
    best = max(summ[v]["exp_imp"] for v in ORDER if v in summ)
    for v in ORDER:
        if v in summ and summ[v]["exp_imp"] > best - MARGIN_PP:
            return v
    raise AssertionError


def match_tau(r7_scores: list[np.ndarray], target_H: float, lo=1e-4, hi=1e4, it=200) -> float:
    def H(tau):
        return float(np.mean([F.entropy(F.r7a_policy(s, tau)) for s in r7_scores]))
    a, b = np.log(lo), np.log(hi)                 # H increases with tau
    for _ in range(it):
        m = 0.5 * (a + b)
        if H(np.exp(m)) < target_H:
            a = m
        else:
            b = m
    return float(np.exp(0.5 * (a + b)))


def tv(p: dict, q: dict) -> float:
    return 0.5 * sum(abs(float(p[k]) - float(q[k])) for k in p)


def binding_tstar(parent_line: str, rho_p: float) -> float | None:
    ms = re.findall(r"closest at (\d+(?:\.\d+)?)s, margin ([+-]\d+(?:\.\d+)?)", parent_line)
    if not ms:
        return None
    return float(min(ms, key=lambda x: abs(float(x[1]) - rho_p))[0])


def load_scores(p: str) -> dict:
    return {r["sid"]: r for r in map(json.loads, Path(p).read_text(encoding="utf-8").splitlines()) if r}


def load_truth(sids: set) -> dict:
    """rho1 / parent_rho of the dev states (E2 validation from labels.json; A3 from results/laya_v19/A3/states)."""
    out = {}
    for s in json.loads((ROOT / "results/laya_v19/E2/labels.json").read_text(encoding="utf-8"))["states"]:
        if s["split"] == "val" and s["sid"] in sids:
            out[s["sid"]] = dict(rho=s["rho1"], rho_p=s["parent_rho"], line=s["parent_line"], cands=s["cand_ids"])
    a3 = ROOT / "results/laya_v19/A3"
    if (a3 / "A3_DONE").exists():
        for st in json.loads((a3 / "a3_states.json").read_text(encoding="utf-8"))["states"]:
            if st["sid"] in sids:
                res = json.loads((a3 / "states" / f"{int(st['idx']):04d}.json").read_text(encoding="utf-8"))
                cs = res["cands"] if isinstance(res["cands"], list) else ast.literal_eval(res["cands"])
                out[st["sid"]] = dict(rho=[c["rho1"] for c in cs], rho_p=float(st["parent_rho"]), line=None,
                                      cands=[int(c["cand"]) for c in cs])
    return out


def evaluate(versions: dict, truth: dict, r7a: dict | None) -> dict:
    res = {"versions": {}, "per_set": {}}
    H = {}
    for v, sc in versions.items():
        ms, Hs, per_set = [], [], {}
        for sid, t in truth.items():
            r = sc[sid]
            assert r["cand_ids"] == t["cands"], sid
            rho = np.array([np.inf if x is None else float(x) for x in t["rho"]])
            pi = F.policy(F.family_A(r["probs"], r["cand_ids"]), F.w0())
            m = state_metrics(pi, rho, float(t["rho_p"])); ms.append(m); Hs.append(F.entropy(pi))
            per_set.setdefault(r["set"], []).append(m)
        res["versions"][v] = summarize(ms) | dict(mean_entropy=float(np.mean(Hs)),
                                                  t_s_per_state=float(np.mean([sc[s]["t_s"] for s in truth])))
        res["per_set"][v] = {k: summarize(x) for k, x in per_set.items()}
        H[v] = float(np.mean(Hs))
    sel = select(res["versions"]); res["selected"] = sel
    if r7a is not None:
        scores = [np.asarray(r7a[s], float) for s in truth]
        tau = match_tau(scores, H[sel]); res["r7a_tau"] = tau
        ms = [state_metrics(F.r7a_policy(np.asarray(r7a[s], float), tau),
                            np.array([np.inf if x is None else float(x) for x in t["rho"]]), float(t["rho_p"]))
              for s, t in truth.items()]
        res["r7a_sampled"] = summarize(ms)
    if "off" in versions and "on" in versions:
        shift = {}
        for sid in truth:
            a, b = versions["on"][sid]["probs"], versions["off"][sid]["probs"]
            for q in a:
                shift.setdefault(q.split(".")[0], []).append(tv(a[q], b[q]))
        res["aux_block_shift_TV"] = {k: float(np.mean(x)) for k, x in shift.items()}
    hits = {}
    for v, sc in versions.items():
        h = []
        for sid, t in truth.items():
            ts = binding_tstar(t["line"] or "", float(t["rho_p"])) if t["line"] else None
            if ts is None:
                continue
            for s in F.SIGNALS:
                p = sc[sid]["probs"][f"Q4.{s}.4"]; lo = int(max(p, key=lambda k: float(p[k])))
                a_, b_ = (lo - 1) * F.T_HOR / 4, lo * F.T_HOR / 4
                h.append(float(a_ <= ts <= b_))
        hits[v] = float(np.mean(h)) if h else None
    res["aux_position_hits_tstar_reference_only"] = hits
    return res


def mock():
    rng = np.random.default_rng(0)
    qs = F.questions(); truth, vers = {}, {v: {} for v in ORDER}
    for k in range(40):
        K = int(rng.integers(10, 17)); c = sorted(rng.choice(16, K, replace=False).tolist())
        sid = f"mock{k}"; truth[sid] = dict(rho=rng.normal(5, 3, K).tolist(), rho_p=5.0,
                                            line="Check 1 closest at 12.0s, margin +3.0.", cands=c)
        for v in ORDER:
            vers[v][sid] = dict(set="mock", cand_ids=c, t_s=0.1,
                                probs={q: dict(zip(d["criteria"], rng.dirichlet(np.ones(len(d["criteria"])))))
                                       for q, d in qs.items()})
    r7 = {s: rng.normal(0, 1, len(t["cands"])) for s, t in truth.items()}
    out = evaluate(vers, truth, r7)
    w = F.w0(); A = F.family_A(vers["off"]["mock0"]["probs"], truth["mock0"]["cands"]); pi = F.policy(A, w)
    w2 = F.update(w, A, pi, int(np.argmax(pi)), -1, 0.1)
    assert abs(w2.sum() - F.W_SUM) < 1e-9 and A.min() >= F.FLOOR_REL / A.shape[1] - 1e-12
    out["mock_update_check"] = dict(w_after=w2.round(4).tolist())
    print(json.dumps(out, indent=1, default=float)[:3000])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--off"); ap.add_argument("--on"); ap.add_argument("--fam"); ap.add_argument("--r7a")
    ap.add_argument("--out", default=str(ROOT / "results/laya_v21/dev/dev_eval.json")); ap.add_argument("--mock",
                                                                                                  action="store_true")
    a = ap.parse_args(argv)
    if a.mock:
        return mock()
    vers = {v: load_scores(p) for v, p in (("off", a.off), ("on", a.on), ("fam", a.fam)) if p}
    sids = set.intersection(*(set(x) for x in vers.values()))
    truth = load_truth(sids)
    lines = {x["sid"]: x["parent_line"] for x in json.loads((ROOT / "results/laya_v21/dev/dev_prompts.json")
             .read_text(encoding="utf-8"))["states"]}
    for sid, t in truth.items():
        t["line"] = lines.get(sid, t["line"])
    r7a = json.loads(Path(a.r7a).read_text(encoding="utf-8")) if a.r7a else None
    res = evaluate(vers, truth, r7a)
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
