"""T-6 Phase A log analysis (no simulation, no training, no inference).

(1) Window expressivity: throttle max over [0,30] s vs [0,25] s on the v2 Gate inputs (AT6b, AT6c; 200 each).
(2) Edit funnel on the v5 main run, arm B: every executed (simulated) S1 edit is linked to its parent by
    reconstructing the round-start top-4 bases from the campaign log; then
      step1 = input statistic moved in the intended direction (recomputed with router_arch.check_edit),
      step2 = targeted atom margin moved in the target direction (only where identifiable from logged robustness),
      step3 = full-spec robustness decreased vs parent.
    Unselected candidates are never imputed.

  /workspace/.venv-sil/bin/python -m experiments.laya_v6.log_analysis
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import pearsonr, spearmanr

from experiments.sf import arch, hint_lib as H
from experiments.laya_v5 import arch_questions as AQ
from experiments.laya_v5.router_arch import _block, check_edit
from experiments.laya_ft import questions as QR

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "laya_v6" / "log_analysis"
MAIN = ROOT / "results" / "laya_v5" / "arch_ab" / "main"
SPECS = ["AT6b", "AT6c", "CC4", "CC5"]
VMAX = {"AT6b": 50.0, "AT6c": 65.0}      # consequent G(vmax - v) at t=0 is <= vmax because v(0)=0
N_BASES = 4                               # methods_s1: top-4 lowest-robustness valid points
ORIG = {"AT6b": 0.8555, "AT6c": 0.8547}


def window_expressivity():
    out = {}
    for spec in ["AT6b", "AT6c"]:
        recs = [json.loads(l) for l in (ROOT / "results" / "gate" / f"{spec}.jsonl").open()]
        recs = [r for r in recs if r["status"] == "valid"]
        U = np.array([r["x"] for r in recs]); y = np.array([r["robustness"] for r in recs])
        f30 = np.array([H.t_max(H.signals(spec, u), "throttle", (0.0, 30.0)) for u in U])
        f25 = np.array([H.t_max(H.signals(spec, u), "throttle", (0.0, 25.0)) for u in U])
        tpl = [f for f in H.filled_templates(spec) if f["name"] == "tpl_max_value_throttle_0_30"][0]
        ftpl = H.feature_matrix([tpl], spec, U)[:, 0]
        diff = np.abs(f30 - f25) > 1e-9
        r30 = float(spearmanr(f30, y).statistic)
        out[spec] = dict(
            n_valid=int(len(y)), n_falsifying=int((y < 0).sum()), min_rho=round(float(y.min()), 4),
            template_matches_recompute=bool(np.allclose(ftpl, f30)),
            n_runs_where_max30_ne_max25=int(diff.sum()),
            mean_gap=round(float(np.mean(f30 - f25)), 4), max_gap=round(float(np.max(f30 - f25)), 4),
            spearman_max30_max25=round(float(spearmanr(f30, f25).statistic), 4),
            pearson_max30_max25=round(float(pearsonr(f30, f25).statistic), 4),
            spearman_max30_rho=round(r30, 4), spearman_max25_rho=round(float(spearmanr(f25, y).statistic), 4),
            pearson_max30_rho=round(float(pearsonr(f30, y).statistic), 4),
            pearson_max25_rho=round(float(pearsonr(f25, y).statistic), 4),
            original_reported_spearman=ORIG[spec], reproduces_original=bool(abs(round(r30, 4) - ORIG[spec]) < 1e-4),
            subset_where_differ=dict(
                n=int(diff.sum()),
                spearman_max30_rho=round(float(spearmanr(f30[diff], y[diff]).statistic), 4),
                spearman_max25_rho=round(float(spearmanr(f25[diff], y[diff]).statistic), 4)),
        )
    return out


def _atom(spec, s1, rho_p, rho_c):
    if spec == "CC4":
        return True, rho_c < rho_p, "CC4: single atom = whole formula, margin = full robustness (role violate)"
    if spec in VMAX:
        if s1["predicate"] == "p0":
            if rho_p > VMAX[spec] and rho_c > VMAX[spec]:
                return True, (-rho_c) > (-rho_p), "AT p0: rho > vmax => rho = -a (antecedent margin identified)"
            return False, None, "AT p0: rho <= vmax on parent or child; antecedent margin not identifiable"
        return False, None, "AT p1: consequent (speed) margin not identifiable without traces"
    return False, None, "CC5: atoms nested inside G/F/IMP; not identifiable from full robustness"


def edit_funnel():
    edits, fail = [], Counter()
    for spec in SPECS:
        model = arch.SPECS[spec]["model"]
        T = arch.MODELS_I1[model]["T"]
        sigs = AQ.PORTS[model]["inputs"]
        for seed in range(1, 31):
            rows = [json.loads(l) for l in (MAIN / spec / f"{spec}_B_s{seed}.jsonl").open()]
            for r in rows:
                if r.get("cand_source") != "s1_edit":
                    continue
                s1, rnd = r["s1"], r["round"]
                prior = [x for x in rows if x["round"] < rnd and x["status"] == "valid"]
                X = np.array([x["x"] for x in prior]); y = np.array([x["robustness"] for x in prior])
                order = [int(b) for b in np.argsort(y, kind="stable")[:N_BASES]]
                j = sigs.index(s1["signal"]); k0, k, *_ = _block(spec, j)
                child = np.array(r["x"]); mask = np.ones(len(child), bool); mask[k0:k0 + k] = False
                a, b_ = QR.window(T, s1["scale"], s1["location"])
                c = dict(signal_index=j, window=(a, b_), statistic=s1["statistic"], direction=s1["direction"])
                match = []
                for b in order:
                    if not np.array_equal(X[b][mask], child[mask]):
                        continue
                    chk = check_edit(spec, X[b], child, c)
                    if abs(chk["stat_before"] - s1["stat_before"]) <= 1e-6 * max(1.0, abs(s1["stat_before"])):
                        match.append((b, chk))
                base = dict(spec=spec, seed=seed, eval_idx=r["eval_idx"], round=rnd,
                            **{q: s1[q] for q in ("predicate", "role", "signal", "scale", "location", "statistic",
                                                  "direction", "delta")},
                            window=[a, b_], rho_child=float(r["robustness"]), falsified=bool(r["robustness"] < 0))
                rhos = {round(float(y[b]), 9) for b, _ in match}
                if not match or len(rhos) > 1:
                    reason = "no_match_in_round_start_top4" if not match else "ambiguous_parent_different_rho"
                    fail[reason] += 1
                    edits.append(dict(base, linked=False, link_reason=reason, n_match=len(match)))
                    continue
                b, chk = match[0]
                rho_p, rho_c = float(y[b]), float(r["robustness"])
                ident, s2, note = _atom(spec, s1, rho_p, rho_c)
                edits.append(dict(
                    base, linked=True, link_reason="unique" if len(match) == 1 else "multiple_parents_same_rho",
                    parent_eval_idx=prior[b]["eval_idx"], parent_rank=order.index(b),
                    stat_parent=chk["stat_before"], stat_child=chk["stat_after"],
                    step1=bool(chk["effective"]), step1_moved=chk["moved"], step1_eps=chk["eps"],
                    rho_parent=rho_p, d_rho=rho_c - rho_p,
                    step3=bool(rho_c < rho_p), rho_tie=bool(rho_c == rho_p),
                    atom_identifiable=ident, step2=s2, atom_note=note))
    return edits, fail


def summarize(rows):
    L = [e for e in rows if e["linked"]]
    nl = len(L)
    s1 = [e for e in L if e["step1"]]
    ident = [e for e in L if e["atom_identifiable"]]
    i1 = [e for e in ident if e["step1"]]
    i2 = [e for e in i1 if e["step2"]]
    d = np.array([e["d_rho"] for e in L]) if L else np.array([])
    frac = lambda a, b: f"{a}/{b}" + (f" ({a / b:.1%})" if b else "")
    by = lambda key, vals: {v: frac(sum(e["step3"] for e in L if e[key] == v), sum(1 for e in L if e[key] == v))
                            for v in vals if any(e[key] == v for e in L)}
    return dict(
        executed_s1_edits=len(rows), linked=nl, unlinked=len(rows) - nl,
        unlinked_falsified=sum(e["falsified"] for e in rows if not e["linked"]),
        step1=frac(len(s1), nl),
        step3_rho_down=frac(sum(e["step3"] for e in L), nl),
        rho_tie=frac(int((d == 0).sum()), nl), rho_up=frac(int((d > 0).sum()), nl),
        step3_given_step1=frac(sum(e["step3"] for e in s1), len(s1)),
        atom_identifiable=frac(len(ident), nl),
        step2_given_step1_identifiable=frac(len(i2), len(i1)),
        step3_given_step2_identifiable=frac(sum(e["step3"] for e in i2), len(i2)),
        falsified_linked=frac(sum(e["falsified"] for e in L), nl),
        median_d_rho=round(float(np.median(d)), 4) if nl else None,
        rho_down_by_role=by("role", ["violate", "preserve"]),
        rho_down_by_statistic=by("statistic", ["max", "min", "mean", "slope"]),
        rho_down_by_signal=by("signal", sorted({e["signal"] for e in L})),
        rho_down_by_scale=by("scale", [1, 2, 4, 8]),
        atom_notes=dict(Counter(e["atom_note"] for e in L)),
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    we = window_expressivity()
    (OUT / "window_expressivity.json").write_text(json.dumps(we, indent=1))
    edits, fail = edit_funnel()
    with (OUT / "edit_funnel_rows.jsonl").open("w") as f:
        for e in edits:
            f.write(json.dumps(e, default=float) + "\n")
    summ = {s: summarize([e for e in edits if e["spec"] == s]) for s in SPECS}
    summ["ALL"] = summarize(edits)
    summ["link_failures"] = dict(fail)
    (OUT / "edit_funnel_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(we, indent=1)); print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
