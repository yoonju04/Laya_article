"""Laya v21 step 2: soft family labels from E2 candidate results (training states only; no simulation, no GPU).

python -m experiments.laya_v21.family_labels [--write-train]
  -> results/laya_v21/labels/label_dist.json, label_dist.md   (always)
  -> results/laya_v21/labels/family_train.jsonl               (--write-train; laya.train rows {state, questions, gold})

Label rule (fixed before the distribution was computed, 2026-11-30 22:5x PST):
- Only E2 states with split == "train" (179 v9 oracle seeds 1-5 + 200 direct-search). Validation/A3 are never read for
  their rho1 here (validation states are skipped before any value is touched).
- Per state: normalised rank r_i in [0,1] of each candidate's rho1 (average ranks for ties; 0 = lowest rho1).
- Per question q: the candidates that q speaks about (Q1 all; Q2.<sig>/Q6.<sig>: that signal; Q3/Q4.<sig>.<sc>: that
  signal and scale; Q7 cell: its increase/decrease pair, increase -> "lower", decrease -> "higher") are grouped by their
  option value. best(v) = min r_i in the group. A label exists only if >= 2 values are present and their min rho1 differ
  by >= 1e-3 (E2.3 tie rule). Target p(v) = exp(-best(v)/TAU_LAB) normalised over present values; absent options 0.
- TAU_LAB = 0.1 (rank units; best vs median differ by e^5).
- Rebalancing (t611u): if one value is the argmax of > 80% of a question type's labels, rows are re-weighted by
  1 / (n_present_values * share(argmax value)), implemented as integer replication (round, cap REPL_CAP).
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import families as F

ROOT = Path(__file__).resolve().parents[2]
LABELS = ROOT / "results/laya_v19/E2/labels.json"
STATES5C = ROOT / "results/laya_v19/E1/states_5C.json"
OUT = ROOT / "results/laya_v21/labels"
TAU_LAB = 0.1
TIE = 1e-3
DOMINANT = 0.80
REPL_CAP = 10


def qtype(qid: str) -> str:
    return {"Q1": "F1 signal (Q1)", "Q2": "F2 size (Q2)", "Q3": "F3 position, halves (Q3)",
            "Q4": "F3 position, quarters (Q4)", "Q6": "F4 statistic (Q6)", "Q7": "F5 direction (Q7)"}[qid.split(".")[0]]


def norm_ranks(rho: np.ndarray) -> np.ndarray:
    K = len(rho)
    order = rho.argsort(kind="stable")
    rk = np.empty(K)
    i = 0
    while i < K:
        j = i
        while j + 1 < K and rho[order[j + 1]] == rho[order[i]]:
            j += 1
        rk[order[i:j + 1]] = 0.5 * (i + j)
        i = j + 1
    return rk / max(K - 1, 1)


def state_labels(cand_ids: list[int], rho1: list[float]) -> dict:
    """qid -> {"probabilities": {...}, "argmax": v, "present": [...]} for one training state."""
    rho = np.array([np.inf if r is None else float(r) for r in rho1])
    ok = np.isfinite(rho)
    cids = [c for c, k in zip(cand_ids, ok) if k]
    rho = rho[ok]
    if len(cids) < 2:
        return {}
    r = norm_ranks(rho)
    groups = defaultdict(lambda: defaultdict(list))        # qid -> value -> [(rank, rho)]
    for c, ri, rh in zip(cids, r, rho):
        for fam, vk in F.value_keys(F.TEMPLATES[c]).items():
            if vk is not None:
                groups[vk[0]][vk[1]].append((ri, rh))
    out = {}
    qs = F.questions()
    for qid, byv in groups.items():
        if len(byv) < 2:
            continue
        best_r = {v: min(x[0] for x in xs) for v, xs in byv.items()}
        best_rho = sorted(min(x[1] for x in xs) for xs in byv.values())
        if best_rho[1] - best_rho[0] < TIE:
            continue
        z = {v: np.exp(-b / TAU_LAB) for v, b in best_r.items()}
        tot = sum(z.values())
        probs = {o: round(float(z.get(o, 0.0) / tot), 6) for o in qs[qid]["criteria"]}
        out[qid] = dict(probabilities=probs, argmax=max(best_r, key=lambda v: -best_r[v]), present=sorted(byv))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--write-train", action="store_true"); a = ap.parse_args(argv)
    d = json.loads(LABELS.read_text(encoding="utf-8"))
    summ = json.loads(STATES5C.read_text(encoding="utf-8"))["states"]
    per_state = []
    for s in d["states"]:
        if s["split"] != "train":
            continue                                       # validation rho1 never touched
        per_state.append((s, state_labels(s["cand_ids"], s["rho1"])))
    # distribution
    arg = defaultdict(Counter); mass = defaultdict(lambda: defaultdict(float)); n = Counter()
    arg_sig = defaultdict(Counter); arg_spec = defaultdict(Counter)
    for s, labs in per_state:
        for qid, L in labs.items():
            t = qtype(qid); n[t] += 1; arg[t][L["argmax"]] += 1
            for o, p in L["probabilities"].items():
                mass[t][o] += p
            if qid.split(".")[0] != "Q1":
                arg_sig[f"{t} | {qid.split('.')[1]}"][L["argmax"]] += 1
            arg_spec[f"{t} | {s['spec']}"][L["argmax"]] += 1
    dist = {}
    for t in sorted(n):
        share = {v: c / n[t] for v, c in arg[t].most_common()}
        top_v, top_s = next(iter(share.items()))
        dist[t] = dict(n_labels=n[t], argmax_share=share, mean_soft_mass={o: m / n[t] for o, m in mass[t].items()},
                       dominant=top_s > DOMINANT, dominant_value=top_v if top_s > DOMINANT else None)
    res = dict(rule=dict(tau_lab=TAU_LAB, tie=TIE, dominant=DOMINANT, states="E2 split=train only"),
               n_states=len(per_state), n_states_by_source=dict(Counter(s["source"] for s, _ in per_state)),
               labels_per_state_mean=float(np.mean([len(l) for _, l in per_state])),
               by_type=dist,
               by_type_signal={k: dict(n=sum(c.values()), share={v: x / sum(c.values()) for v, x in c.most_common()})
                               for k, c in sorted(arg_sig.items())},
               by_type_spec={k: dict(n=sum(c.values()), share={v: x / sum(c.values()) for v, x in c.most_common()})
                             for k, c in sorted(arg_spec.items())})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "label_dist.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    md = ["# v21 step 2 — family label distribution (E2 training states only)", "",
          f"States: {res['n_states']} ({res['n_states_by_source']}); labels per state (mean): "
          f"{res['labels_per_state_mean']:.2f}. Rule: rank-softmax, tau_lab {TAU_LAB}, tie {TIE}. "
          "'Argmax share' = share of labelled states whose best value is v; '> 80%' triggers re-weighting.", "",
          "| Question type | Labels | Argmax share | Mean soft mass | > 80%? |", "|---|---|---|---|---|"]
    for t, v in dist.items():
        md.append(f"| {t} | {v['n_labels']} | " + ", ".join(f"{k} {x:.1%}" for k, x in v["argmax_share"].items())
                  + " | " + ", ".join(f"{k} {x:.2f}" for k, x in v["mean_soft_mass"].items() if x > 0)
                  + f" | {'**yes: ' + v['dominant_value'] + '**' if v['dominant'] else 'no'} |")
    md += ["", "## By signal (argmax share)", "", "| Type / signal | n | share |", "|---|---|---|"]
    md += [f"| {k} | {v['n']} | " + ", ".join(f"{a} {x:.1%}" for a, x in v["share"].items()) + " |"
           for k, v in res["by_type_signal"].items()]
    md += ["", "## By spec (argmax share)", "", "| Type / spec | n | share |", "|---|---|---|"]
    md += [f"| {k} | {v['n']} | " + ", ".join(f"{a} {x:.1%}" for a, x in v["share"].items()) + " |"
           for k, v in res["by_type_spec"].items()]
    (OUT / "label_dist.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    if a.write_train:
        qs = F.questions(); rows = []
        for s, labs in per_state:
            st = F.state_text(summ[s["spec"]], s["parent_line"], block=True)
            for qid, L in labs.items():
                t = dist[qtype(qid)]
                k = 1
                if t["dominant"]:
                    wgt = 1.0 / (len(L["present"]) * t["argmax_share"][L["argmax"]])
                    wmin = 1.0 / (len(L["present"]) * max(t["argmax_share"].values()))
                    k = int(min(REPL_CAP, round(wgt / wmin)))
                rows += [dict(state=st, questions={qid: qs[qid]}, gold={qid: {"probabilities": L["probabilities"]}},
                              meta=dict(sid=s["sid"], qid=qid, copy=j)) for j in range(k)]
        with open(OUT / "family_train.jsonl", "w", encoding="utf-8") as fo:
            for r in rows:
                fo.write(json.dumps(r) + "\n")
        print("TRAIN ROWS", len(rows))


if __name__ == "__main__":
    main()
