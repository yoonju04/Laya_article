"""S1 vs S0 PER-FAMILY evaluation (pre-registered in research/laya_v5_s1_prereg.md before any S1 result; routing is
deliberately NOT evaluated, user t465u). Holdout = the 6 plan-B holdout models (val.jsonl, 703 rows).
Per question type and per family (pooled):
  top-1 = predicted argmax == gold answer (ft_metrics.gold_answer: state effect questions tie -> larger effect,
          others tie -> first option); reported on ALL items and on CLEAR items (gold top-2 weights not equal).
  closeness: mean TV(pred, gold) and mean KL(gold || pred) (nats, pred floored at 1e-9).
  per-model equal weighting: mean over the 6 models of the per-model top-1 (clear items) -- PRIMARY per family.
  most-common baseline per type, fixed from the TRAIN rows (gold answers): option key for Q2-Q7 and state types;
     Q1 (options = model-specific signal names) by role: brake input / throttle input / other (the most common role's
     signal; if the model lacks it, the first option). Ties in the majority count -> first in sorted key order.
State family additionally: baselines A/B/C on the 25 complete holdout pairs, exactly as mixed_cases_score.py (8d5f4ff).
usage: python -m experiments.laya_v5.family_eval PRED_JSONL[,LABEL] ... --out OUT.json"""
import json, math, sys
from collections import Counter, defaultdict
from experiments.laya_ft.ft_metrics import gold_answer
from experiments.laya_v5.s1_prepare import FAMILIES, FAM_OF

D = "/workspace/laya-ft-shared/ft_b1_v2"


def rd(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def gp(r):
    return list(r["gold"].values())[0]["probabilities"]


def clear(g):
    v = sorted(g.values()); return abs(v[-1] - v[-2]) > 1e-9


def role(m, opt):
    return "brake" if opt == m["brake_name"] else "throttle" if opt == m["throttle_name"] else "other"


def baselines():
    tr, tm = rd(f"{D}/train.jsonl"), rd(f"{D}/train_meta.jsonl")
    c = defaultdict(Counter)
    for r, m in zip(tr, tm):
        a = gold_answer(m["qtype"], gp(r))
        c[m["qtype"]][role(m, a) if m["qtype"] == "Q1" else a] += 1
    return {q: max(sorted(v), key=lambda k: v[k]) for q, v in c.items()}, {q: dict(v) for q, v in c.items()}


def base_answer(B, m, g):
    b = B[m["qtype"]]
    if m["qtype"] == "Q1":
        for o in g:
            if role(m, o) == b:
                return o
        return list(g)[0]
    return b if b in g else list(g)[0]


def score(pred_fn, va, vm):
    acc = defaultdict(lambda: dict(n=0, top1=0, nc=0, top1c=0, tv=0.0, kl=0.0, pm=defaultdict(lambda: [0, 0])))
    for i, (r, m) in enumerate(zip(va, vm)):
        g = gp(r); p = pred_fn(i, m, g); ga = gold_answer(m["qtype"], g); pa = max(p, key=p.get)
        for key in (m["qtype"], "family:" + FAM_OF[m["qtype"]]):
            a = acc[key]; ok = pa == ga
            a["n"] += 1; a["top1"] += ok
            a["tv"] += 0.5 * sum(abs(p.get(o, 0) - g[o]) for o in g)
            a["kl"] += sum(g[o] * math.log(g[o] / max(p.get(o, 0), 1e-9)) for o in g if g[o] > 0)
            if clear(g):
                a["nc"] += 1; a["top1c"] += ok; a["pm"][m["system"]][0] += 1; a["pm"][m["system"]][1] += ok
    out = {}
    for k, a in sorted(acc.items()):
        out[k] = dict(n=a["n"], top1=round(a["top1"] / a["n"], 3), n_clear=a["nc"],
                      top1_clear=round(a["top1c"] / a["nc"], 3) if a["nc"] else None,
                      model_mean_top1_clear=round(sum(y / x for x, y in a["pm"].values()) / len(a["pm"]), 3) if a["pm"] else None,
                      models=len(a["pm"]), mean_TV=round(a["tv"] / a["n"], 3), mean_KL=round(a["kl"] / a["n"], 3))
    return out


def state_pairs(pred_fn_by_row):
    """A/B/C protocol on the 25 complete holdout pairs (state_baseline.score_set, c649622; C cells from 8d5f4ff)."""
    from experiments.laya_ft.state_baseline import load, pair_index, pclass, gv, score_set, QB, QP, OPT
    sel = json.load(open("results/laya_ft/mixed_cases/selection.json"))["baselines"]
    vrows, vmeta = load("val"); VP = pair_index(vmeta)
    hold = [(k, vmeta[v[QB]], gv(vrows[v[QB]]), gv(vrows[v[QP]]), pclass(gv(vrows[v[QB]]), gv(vrows[v[QP]]))) for k, v in VP.items()]
    cr = {k: vmeta[v[QP]]["cruise"] for k, v in VP.items()}
    oh = lambda a: {o: float(o == a) for o in OPT}
    fns = {"A": lambda k, q: oh(sel["A"][q]), "B": lambda k, q: oh(sel["B"][q]),
           "C": lambda k, q: oh(sel["C_cells"]["%s|cruise=%s" % (q, cr[k])])}
    for lab, P in pred_fn_by_row.items():
        fns[lab] = (lambda P: lambda k, q: P[VP[k][q]]["probabilities"])(P)
    out = {}
    for lab, f in fns.items():
        s_ = score_set("holdout", hold, f)
        post = sum(max(f(k, QP), key=f(k, QP).get) == max(reversed(OPT), key=lambda o: gp_[o]) for k, m, gb, gp_, c in hold)
        out[lab] = {"differing 18 both right": s_["differing"]["both_right"], "same 7 answer changed": s_["same"]["answered_differently"],
                    "same 7 both right": s_["same"]["both_right"], "clear-diff 14 both right": s_["clear diff"]["both_right"],
                    "after-release top-1 (25)": post, "model-weighted both-right differing": s_["differing"]["model_mean_both_right"]}
    return out


def main(args):
    outp = args[args.index("--out") + 1]; preds = [a for a in args[:args.index("--out")]]
    va, vm = rd(f"{D}/val.jsonl"), rd(f"{D}/val_meta.jsonl")
    B, Bc = baselines()
    R = dict(most_common=B, most_common_counts=Bc,
             families={f: list(q) for f, q in FAMILIES.items()}, scores={})
    R["scores"]["most-common baseline"] = score(lambda i, m, g: {o: float(o == base_answer(B, m, g)) for o in g}, va, vm)
    for spec in preds:
        path, label = spec.split(",") if "," in spec else (spec, spec)
        P = rd(path); assert len(P) == len(va)
        for p, m in zip(P, vm):
            assert p["qid"] == m["qid"], (p["qid"], m["qid"])
        R["scores"][label] = score(lambda i, m, g: P[i]["probabilities"], va, vm)
    R["state_pairs"] = state_pairs({lab: rd(path) for path, lab in (sp.split(",") if "," in sp else (sp, sp) for sp in preds)})
    json.dump(R, open(outp, "w"), indent=1)
    for lab, v in R["state_pairs"].items():
        print("state pairs", lab, v)
    keys = sorted({k for s in R["scores"].values() for k in s})
    for k in keys:
        print(k, " | ".join("%s: top1c=%s pm=%s TV=%s" % (lab[:14], s[k]["top1_clear"], s[k]["model_mean_top1_clear"], s[k]["mean_TV"]) for lab, s in R["scores"].items() if k in s))


if __name__ == "__main__":
    main(sys.argv[1:])
