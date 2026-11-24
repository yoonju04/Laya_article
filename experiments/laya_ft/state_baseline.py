"""State-phrase-only baseline + pair metrics with ties reported separately (user t459u, 2026-11-23).
METRIC DEFINITIONS (committed before any result was computed):
- Pair = (system, spec, predicate) whose state_braking AND state_post_release rows are both in the split (rows v2).
  gold top-1 = ft_metrics.gold_answer (committed rule: ties -> larger effect). Soft labels are kept unchanged.
- top tie: a gold vector whose two largest weights are equal (within 1e-9).
- Pair classes:  differing = gold top-1 differs; same = gold top-1 equal.
    clear-difference = differing and neither gold vector has a top tie;   tie-only difference = differing, some top tie.
    clear-same = same and no top tie;   tie-same = same, some top tie.
- Predicted top-1 = the model's `choice` (== argmax).  Baseline predicts a fixed answer per state.
- Metrics per (model, pair set): row top-1; pairs both right; pairs answered differently (predicted top-1 differs);
  unnecessary-change rate = on same pairs, fraction answered differently;
  soft closeness per row: TV(pred, gold) = 0.5*sum|p-g|, KL(gold||pred) = sum g*ln(g/max(p,1e-9)) (nats);
  state-contrast error per pair: |TV(pred_b, pred_p) - TV(gold_b, gold_p)| (how far the model's braking-vs-release
  difference is from the gold difference; 0 = right size of change).
  A baseline's soft prediction is one-hot (TV/KL reported for it, KL capped by the 1e-9 floor).
- Model-level view: number of distinct models, pairs per model, mean over models of the per-model pair-both-right rate
  (each model weighted equally), models with >=1 pair both right.
- Baselines: majority gold top-1 per state, fixed from (a) the 32 diagnostic train pairs, (b) all plan-B train
  state_braking / state_post_release rows; ties in the majority count -> the larger effect (same rule as gold).
usage: python -m experiments.laya_ft.state_baseline prepare | score OUT.json
"""
import json, math, sys
from collections import Counter, defaultdict
from .ft_metrics import gold_answer

FT = "/workspace/laya-ft-shared/ft_b1_v2"; DP = "/workspace/laya-ft-shared/diag_pairs"; DO = "/workspace/laya-ft-shared/diag_out"
OPT = ["no effect", "small effect", "large effect"]; QB, QP = "state_braking", "state_post_release"


def gv(r):
    return list(r["gold"].values())[0]["probabilities"]


def toptie(g):
    v = sorted(g.values()); return abs(v[-1] - v[-2]) < 1e-9


def load(split):
    rows = [json.loads(l) for l in open(f"{FT}/{split}.jsonl")]; meta = [json.loads(l) for l in open(f"{FT}/{split}_meta.jsonl")]
    return rows, meta


def pair_index(meta):
    idx = defaultdict(dict)
    for i, m in enumerate(meta):
        if m["qtype"] in (QB, QP):
            idx[(m["system"], m["spec"], m["predicate"])][m["qtype"]] = i
    return {k: v for k, v in sorted(idx.items()) if len(v) == 2}


def pclass(gb, gp):
    a, b = gold_answer(QB, gb), gold_answer(QP, gp); t = toptie(gb) or toptie(gp)
    return ("tie-only diff" if t else "clear diff") if a != b else ("tie-same" if t else "clear same")


def majority(answers):
    c = Counter(answers); top = max(c.values())
    return max((a for a in c if c[a] == top), key=OPT.index)


def prepare():
    rows, meta = load("val"); P = pair_index(meta)
    same = [(k, v) for k, v in P.items() if gold_answer(QB, gv(rows[v[QB]])) == gold_answer(QP, gv(rows[v[QP]]))]
    with open(f"{DP}/pairs_holdout_same.jsonl", "w") as f, open(f"{DP}/pairs_holdout_same_meta.jsonl", "w") as fm:
        for k, v in same:
            for q in (QB, QP):
                r = rows[v[q]]; f.write(json.dumps(dict(state=r["state"], questions=r["questions"], gold=r["gold"]), ensure_ascii=False) + "\n")
                fm.write(json.dumps(meta[v[q]]) + "\n")
    print("holdout complete pairs", len(P), "same-answer", len(same))


def score_set(name, pairs, pred):
    """pairs: list of (key, meta, gold_b, gold_p); pred(key, qtype) -> prob dict."""
    out = {}
    for cls in ("all", "clear diff", "tie-only diff", "clear same", "tie-same", "differing", "same"):
        sel = [p for p in pairs if cls == "all" or p[4] == cls or (cls == "differing" and "diff" in p[4]) or (cls == "same" and "same" in p[4])]
        if not sel:
            out[cls] = dict(pairs=0); continue
        top1 = both = differ = 0; tv = kl = ce_err = 0.0; per_model = defaultdict(lambda: [0, 0])
        for k, m, gb, gp, c in sel:
            pb, pp = pred(k, QB), pred(k, QP); cb, cp = max(pb, key=pb.get), max(pp, key=pp.get)
            ob, op = cb == gold_answer(QB, gb), cp == gold_answer(QP, gp)
            top1 += ob + op; both += ob and op; differ += cb != cp
            for p, g in ((pb, gb), (pp, gp)):
                tv += 0.5 * sum(abs(p[o] - g[o]) for o in OPT); kl += sum(g[o] * math.log(g[o] / max(p[o], 1e-9)) for o in OPT if g[o] > 0)
            ce_err += abs(0.5 * sum(abs(pb[o] - pp[o]) for o in OPT) - 0.5 * sum(abs(gb[o] - gp[o]) for o in OPT))
            per_model[k[0]][0] += 1; per_model[k[0]][1] += ob and op
        n = len(sel)
        out[cls] = dict(pairs=n, models=len(per_model), row_top1=round(top1 / (2 * n), 3), both_right=both,
                        answered_differently=differ, mean_TV=round(tv / (2 * n), 3), mean_KL=round(kl / (2 * n), 3),
                        contrast_err=round(ce_err / n, 3),
                        model_mean_both_right=round(sum(b / a for a, b in per_model.values()) / len(per_model), 3),
                        models_with_a_pair_right=sum(b > 0 for a, b in per_model.values()),
                        pairs_per_model=dict(Counter({m: a for m, (a, b) in per_model.items()})))
        if "same" in cls:
            out[cls]["unnecessary_change_rate"] = round(differ / n, 3)
    return out


def score(outp):
    R = {}
    # baselines
    trows, tmeta = load("train")
    full = {q: majority([gold_answer(q, gv(r)) for r, m in zip(trows, tmeta) if m["qtype"] == q]) for q in (QB, QP)}
    d32r = [json.loads(l) for l in open(f"{DP}/pairs_train.jsonl")]; d32m = [json.loads(l) for l in open(f"{DP}/pairs_train_meta.jsonl")]
    d32 = {q: majority([gold_answer(q, gv(r)) for r, m in zip(d32r, d32m) if m["qtype"] == q]) for q in (QB, QP)}
    R["baseline_answers"] = dict(diag32=d32, full_planB_train=full,
                                 full_counts={q: dict(Counter(gold_answer(q, gv(r)) for r, m in zip(trows, tmeta) if m["qtype"] == q)) for q in (QB, QP)})
    onehot = lambda a: {o: float(o == a) for o in OPT}
    # holdout pair set (all complete pairs) with plan-B/base predictions from the val prediction files
    vrows, vmeta = load("val"); VP = pair_index(vmeta)
    hold = [(k, vmeta[v[QB]], gv(vrows[v[QB]]), gv(vrows[v[QP]]), pclass(gv(vrows[v[QB]]), gv(vrows[v[QP]]))) for k, v in VP.items()]
    vpred = {t: [json.loads(l) for l in open(f"{FT}/{f}")] for t, f in (("planB", "pred_ft_gpu.jsonl"), ("base", "pred_base_gpu.jsonl"))}
    # diagnostic model predictions: differing pairs (pred_diag_holdout) + same pairs (pred_diag_holdout_same)
    dpred = {}
    for rf, mf, pf in (("pairs_holdout.jsonl", "pairs_holdout_meta.jsonl", f"{DO}/pred_diag_holdout.jsonl"),
                       ("pairs_holdout_same.jsonl", "pairs_holdout_same_meta.jsonl", f"{DO}/pred_diag_holdout_same.jsonl")):
        for m, p in zip([json.loads(l) for l in open(f"{DP}/{mf}")], [json.loads(l) for l in open(pf)]):
            dpred[(m["system"], m["spec"], m["predicate"], m["qtype"])] = p["probabilities"]
    models = {"baseline(diag32 majority)": lambda k, q: onehot(d32[q]), "baseline(full train majority)": lambda k, q: onehot(full[q]),
              "base": lambda k, q: vpred["base"][VP[k][q]]["probabilities"], "planB": lambda k, q: vpred["planB"][VP[k][q]]["probabilities"],
              "diagnostic": lambda k, q: dpred[k + (q,)]}
    R["holdout_pair_classes"] = dict(Counter(p[4] for p in hold))
    R["holdout"] = {t: score_set("holdout", hold, f) for t, f in models.items()}
    # train 32 (diag set): clear vs tie-only
    tr = []; preds32 = {}
    for t, f in (("base", "pred_base_train.jsonl"), ("planB", "pred_planB_train.jsonl"), ("diagnostic", "pred_diag_train.jsonl")):
        for m, p in zip(d32m, [json.loads(l) for l in open(f"{DO}/{f}")]):
            preds32[(t, m["system"], m["spec"], m["predicate"], m["qtype"])] = p["probabilities"]
    for i in range(0, len(d32r), 2):
        m = d32m[i]; k = (m["system"], m["spec"], m["predicate"]); tr.append((k, m, gv(d32r[i]), gv(d32r[i + 1]), pclass(gv(d32r[i]), gv(d32r[i + 1]))))
    R["train32_pair_classes"] = dict(Counter(p[4] for p in tr))
    m32 = {"baseline(diag32 majority)": lambda k, q: onehot(d32[q]), "baseline(full train majority)": lambda k, q: onehot(full[q])}
    for t in ("base", "planB", "diagnostic"):
        m32[t] = (lambda t: lambda k, q: preds32[(t,) + k + (q,)])(t)
    R["train32"] = {t: score_set("train32", tr, f) for t, f in m32.items()}
    # train same-answer pairs count (for context)
    TP = pair_index(tmeta)
    R["train_complete_pairs"] = dict(Counter(pclass(gv(trows[v[QB]]), gv(trows[v[QP]])) for v in TP.values()))
    json.dump(R, open(outp, "w"), indent=1)
    return R


if __name__ == "__main__":
    prepare() if sys.argv[1] == "prepare" else print(json.dumps(score(sys.argv[2]), indent=1)[:200])
