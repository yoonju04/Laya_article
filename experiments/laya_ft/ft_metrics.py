"""Plan B metrics: base vs fine-tuned on by-model held-out synthetic rows.
python -m experiments.laya_ft.ft_metrics SPLIT_DIR PRED_BASE PRED_FT OUT_JSON
Per question type: top-1 agreement with gold argmax, mean gold weight of the predicted option, cross-entropy
-sum g log p. Brake-state focus: predicates whose braking and post-release gold answers differ; a pair counts as
right when both answers match gold."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def main(sd, pb, pf, outp):
    sd = Path(sd)
    meta, gold = load(sd / "val_meta.jsonl"), load(sd / "val.jsonl")
    P = {"base": load(pb), "ft": load(pf)}
    res = {}
    for name, pr in P.items():
        agg = defaultdict(lambda: dict(n=0, top1=0, gw=0.0, ce=0.0, trunc=0))
        ans = {}
        for m, g, p in zip(meta, gold, pr):
            k = list(g["gold"])[0]; assert p["qid"] == k
            gp = g["gold"][k]["probabilities"]; pp = p["probabilities"]
            ga = max(gp, key=lambda o: gp[o]); pa = max(pp, key=lambda o: pp[o])
            for key in (m["qtype"], "ALL"):
                a = agg[key]; a["n"] += 1; a["top1"] += pa == ga; a["gw"] += gp[pa]
                a["ce"] += -sum(w * math.log(max(pp.get(o, 0.0), 1e-9)) for o, w in gp.items()); a["trunc"] += p["truncated"]
            ans[(m["system"], m["spec"], m["predicate"], m["qtype"])] = (pa, ga)
        out = {q: dict(n=a["n"], top1=round(a["top1"] / a["n"], 3), gold_weight_of_pred=round(a["gw"] / a["n"], 3),
                       ce=round(a["ce"] / a["n"], 3), truncated=a["trunc"]) for q, a in sorted(agg.items())}
        diff = [k for k in ans if k[3] == "state_post_release" and k[:3] + ("state_braking",) in ans
                and ans[k][1] != ans[k[:3] + ("state_braking",)][1]]
        both = sum(1 for k in diff if ans[k][0] == ans[k][1] and ans[k[:3] + ("state_braking",)][0] == ans[k[:3] + ("state_braking",)][1])
        distinct = sum(1 for k in diff if ans[k][0] != ans[k[:3] + ("state_braking",)][0])
        out["brake_state_differ"] = dict(pairs=len(diff), both_right=both, model_answers_differ=distinct)
        res[name] = out
    Path(outp).write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
