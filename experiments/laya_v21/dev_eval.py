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
eta for P (user t614u, 2026-12-01 08:58 PST; pre-freeze decision): AFTER the selection above, replay P with the
selected version's scores along the dev-state trajectories (E2 validation: one trajectory per (spec, seed), states in
eval order; A3: one per (source, spec, seed), in eval order; each trajectory starts from w_f = 1, sum 5) for each
eta in ETA_GRID = {0.02, 0.05, 0.1, 0.2}. At every state: pi from the current w (families.policy, floor 0.1/K and 5%
random floor both applied); record sum_i pi(i) 1[rho1_i < rho_p] on eligible states; draw i ~ pi by inverse CDF of one
uniform u (common random numbers across eta: u from SeedSequence([21240, traj_idx, rep]), R_REP = 200 replicates);
r = +1 if rho1_i < rho_p else -1; invalid child (rho1 missing) -> no update; families.update. Off-policy: the parents
are the logged ones, not P's own. Choice: eta with the highest pooled expected improvement rate; if max - min over the
grid < 1 percentage point, eta = 0.1. eta = 0 (= P-fixed) is reported as a reference row, not selectable. Results are
DEVELOPMENT ONLY (dev_only = true in the output); the number is frozen into the protocol, never tuned on v21 seeds.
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
ETA_GRID = (0.02, 0.05, 0.1, 0.2)
ETA_DEFAULT = 0.1          # used when the grid spread is < 1 pp (t614u)
ETA_STREAM = 21240         # dev replay only (unused before 2026-12-01 09:10 PST); not a campaign stream
R_REP = 200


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


def trajectories(sids) -> list[list[str]]:
    """Group dev states into trajectories (sid without the trailing _e<idx>), each ordered by eval index."""
    g = {}
    for sid in sids:
        m = re.fullmatch(r"(.+)_e(\d+)", sid)
        assert m, sid
        g.setdefault(m.group(1), []).append((int(m.group(2)), sid))
    return [[sid for _, sid in sorted(v)] for _, v in sorted(g.items())]


def eta_replay(sc: dict, truth: dict, grid=ETA_GRID, reps: int = R_REP, stream: int = ETA_STREAM) -> dict:
    """Replay P (selected version's scores) with each eta; returns per-eta expected improvement rate and the choice."""
    trajs = trajectories(truth.keys())
    pre = {}
    for sid, t in truth.items():
        r = sc[sid]
        assert r["cand_ids"] == t["cands"], sid
        rho = np.array([np.nan if x is None else float(x) for x in t["rho"]])
        pre[sid] = (F.family_A(r["probs"], r["cand_ids"]), rho, float(t["rho_p"]), r.get("set", "?"))
    us = {(k, rep): np.random.default_rng(np.random.SeedSequence([stream, k, rep])).random(len(tr))
          for k, tr in enumerate(trajs) for rep in range(reps)}
    out = {}
    for eta in (0.0,) + tuple(grid):
        vals, per_set, wf = [], {}, []
        for rep in range(reps):
            for k, tr in enumerate(trajs):
                w = F.w0()
                for j, sid in enumerate(tr):
                    A, rho, rho_p, st = pre[sid]
                    pi = F.policy(A, w)
                    imp = np.nan_to_num(rho, nan=np.inf) < rho_p
                    if imp.any():
                        e = float((pi * imp).sum()); vals.append(e); per_set.setdefault(st, []).append(e)
                    i = min(int(np.searchsorted(np.cumsum(pi), us[(k, rep)][j], side="right")), len(pi) - 1)
                    if eta > 0 and np.isfinite(rho[i]):
                        w = F.update(w, A, pi, i, 1 if rho[i] < rho_p else -1, eta)
                wf.append(w)
        out[str(eta)] = dict(exp_imp=float(np.mean(vals)), n_eligible_state_visits=len(vals),
                             per_set={k: float(np.mean(v)) for k, v in per_set.items()},
                             mean_final_w=np.mean(wf, axis=0).round(4).tolist())
    g = {e: out[str(e)]["exp_imp"] for e in grid}
    spread = max(g.values()) - min(g.values())
    if spread < MARGIN_PP:
        eta, why = ETA_DEFAULT, f"spread {spread:.4f} < 1 pp -> fixed {ETA_DEFAULT}"
    else:
        best = max(g.values())
        eta = min((e for e in grid if g[e] == best), key=lambda e: (abs(e - ETA_DEFAULT), e))
        why = f"spread {spread:.4f} >= 1 pp -> highest expected improvement rate"
    return dict(dev_only=True, note="DEVELOPMENT ONLY (t614u); off-policy replay along logged dev trajectories",
                grid=list(grid), stream=stream, reps=reps, n_trajectories=len(trajs), n_states=len(truth),
                by_eta=out, reference_eta0_is_P_fixed=True, spread_pp=100 * spread, eta=eta, rule=why)


def mock():
    rng = np.random.default_rng(0)
    qs = F.questions(); truth, vers = {}, {v: {} for v in ORDER}
    for k in range(40):
        K = int(rng.integers(10, 17)); c = sorted(rng.choice(16, K, replace=False).tolist())
        sid = f"mock_s{k // 8}_e{13 + k % 8}"; truth[sid] = dict(rho=rng.normal(5, 3, K).tolist(), rho_p=5.0,
                                            line="Check 1 closest at 12.0s, margin +3.0.", cands=c)
        for v in ORDER:
            vers[v][sid] = dict(set="mock", cand_ids=c, t_s=0.1,
                                probs={q: dict(zip(d["criteria"], rng.dirichlet(np.ones(len(d["criteria"])))))
                                       for q, d in qs.items()})
    r7 = {s: rng.normal(0, 1, len(t["cands"])) for s, t in truth.items()}
    out = evaluate(vers, truth, r7)
    w = F.w0(); A = F.family_A(vers["off"]["mock_s0_e13"]["probs"], truth["mock_s0_e13"]["cands"]); pi = F.policy(A, w)
    w2 = F.update(w, A, pi, int(np.argmax(pi)), -1, 0.1)
    assert abs(w2.sum() - F.W_SUM) < 1e-9 and A.min() >= F.FLOOR_REL / A.shape[1] - 1e-12
    out["mock_update_check"] = dict(w_after=w2.round(4).tolist())
    er = eta_replay(vers[out["selected"]], truth, reps=20)
    assert abs(er["by_eta"]["0.0"]["exp_imp"] - out["versions"][out["selected"]]["exp_imp"]) < 1e-9
    out["mock_eta_replay"] = er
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
    # eta for P (t614u): only after the version is selected, replay with that version's scores (dev only)
    res["eta_replay"] = eta_replay(vers[res["selected"]], truth)
    Path(a.out).with_name("eta_replay.json").write_text(json.dumps(res["eta_replay"], indent=1), encoding="utf-8")
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
