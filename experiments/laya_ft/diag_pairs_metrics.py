"""Score diagnostic-pair predictions. Gold answer = committed rule (ft_metrics.gold_answer, ties -> larger effect);
prediction = the model's `choice` (checked == argmax of its probabilities)."""
import json, math, sys
from collections import defaultdict
from .ft_metrics import gold_answer

D = "/workspace/laya-ft-shared/diag_pairs"; P = "/workspace/laya-ft-shared/diag_out"
OPT = ["no effect", "small effect", "large effect"]


def load(name, pred):
    rows = [json.loads(l) for l in open(f"{D}/pairs_{name}.jsonl")]
    meta = [json.loads(l) for l in open(f"{D}/pairs_{name}_meta.jsonl")]
    pr = [json.loads(l) for l in open(f"{P}/{pred}")]
    return rows, meta, pr


def score(name, pred):
    rows, meta, pr = load(name, pred)
    out = dict(rows=len(rows), pairs=len(rows) // 2)
    top1 = ce = 0; argmax_mismatch = 0; both = differ = 0; tvs = []; by = defaultdict(lambda: [0, 0, 0])
    per_state = defaultdict(lambda: [0, 0]); pred_dist = defaultdict(lambda: defaultdict(int)); ex = []
    for i in range(0, len(rows), 2):
        res = []
        for j in (i, i + 1):
            g = list(rows[j]["gold"].values())[0]["probabilities"]; p = pr[j]["probabilities"]; c = pr[j]["choice"]
            if max(p, key=p.get) != c and p[c] != max(p.values()):
                argmax_mismatch += 1
            ga = gold_answer(meta[j]["qtype"], g)
            ok = c == ga; top1 += ok; per_state[meta[j]["qtype"]][0] += ok; per_state[meta[j]["qtype"]][1] += 1
            ce += -sum(g[o] * math.log(max(p[o], 1e-9)) for o in OPT); pred_dist[meta[j]["qtype"]][c] += 1
            res.append((ok, c, p, g, ga))
        b = res[0][0] and res[1][0]; d = res[0][1] != res[1][1]
        both += b; differ += d; tvs.append(0.5 * sum(abs(res[0][2][o] - res[1][2][o]) for o in OPT))
        m = meta[i]
        for key in ("interlock:%s" % m["interlock"], "cruise:%s" % m["cruise"], "pi:%s" % m["pi_variant"],
                    "size:%s" % m["size_bucket"], "chunked:%s" % m["chunked"]):
            by[key][0] += 1; by[key][1] += b; by[key][2] += d
        if len(ex) < 4:
            ex.append(dict(pair="%s %s %s" % (m["system"], m["spec"], m["predicate"]),
                           gold_braking=res[0][3], pred_braking=res[0][2], gold_post=res[1][3], pred_post=res[1][2]))
    out.update(top1=round(top1 / len(rows), 3), per_state={k: "%d/%d" % tuple(v) for k, v in per_state.items()},
               pairs_both_right=both, pairs_answered_differently=differ,
               mean_pred_TV_between_states=round(sum(tvs) / len(tvs), 4), max_pred_TV=round(max(tvs), 4),
               soft_CE=round(ce / len(rows), 3), pred_dist={k: dict(v) for k, v in pred_dist.items()},
               by_group={k: "n=%d both_right=%d differ=%d" % tuple(v) for k, v in sorted(by.items())},
               choice_not_argmax=argmax_mismatch, examples=ex)
    return out


if __name__ == "__main__":
    R = {}
    for tag, name, pred in (("diag@train32", "train", "pred_diag_train.jsonl"), ("base@train32", "train", "pred_base_train.jsonl"),
                            ("planB@train32", "train", "pred_planB_train.jsonl"), ("diag@holdout18", "holdout", "pred_diag_holdout.jsonl"),
                            ("base@holdout18", "holdout", "pred_base_holdout.jsonl")):
        R[tag] = score(name, pred)
    # gold answer distribution and always-majority baselines
    for name in ("train", "holdout"):
        rows = [json.loads(l) for l in open(f"{D}/pairs_{name}.jsonl")]; meta = [json.loads(l) for l in open(f"{D}/pairs_{name}_meta.jsonl")]
        dist = defaultdict(lambda: defaultdict(int))
        for r, m in zip(rows, meta):
            dist[m["qtype"]][gold_answer(m["qtype"], list(r["gold"].values())[0]["probabilities"])] += 1
        R["gold_dist_" + name] = {k: dict(v) for k, v in dist.items()}
    json.dump(R, open(sys.argv[1], "w"), indent=1)
    for k, v in R.items():
        if "examples" in v:
            print(k, {x: v[x] for x in ("top1", "per_state", "pairs_both_right", "pairs_answered_differently", "mean_pred_TV_between_states", "max_pred_TV", "soft_CE", "pred_dist", "choice_not_argmax")})
        else:
            print(k, v)
