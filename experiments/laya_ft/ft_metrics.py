"""Plan B metrics (+ always-brake baseline for Q1 / pedal ranking, per-state block, brake-choice rate): base vs fine-tuned on by-model held-out synthetic rows.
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


STATE = ("state_braking", "state_post_release", "state_rank_braking")


def _brake_opt(m, opts):
    """Option that means 'the brake' for signal-choice (Q1) and pedal-ranking questions, else None."""
    if m["qtype"] == "Q1":
        return m["brake_name"] if m["brake_name"] in opts else None
    if m["qtype"] == "state_rank_braking":
        return "brake"
    return None


def gold_answer(qtype, gp):
    """Gold answer by the committed rule (state_labels.CRITERIA['answer']): effect questions break ties toward the
    larger effect (last option); everything else (incl. pedal ranking, np.argmax) toward the first option."""
    opts = list(gp)
    if qtype in ("state_braking", "state_post_release"):
        return max(reversed(opts), key=lambda o: gp[o])
    return max(opts, key=lambda o: gp[o])


def baseline(meta, gold):
    """Always pick the brake (Q1: the brake input; ranking: 'brake'). Not defined for other question types."""
    agg = {}
    for m, g in zip(meta, gold):
        k = list(g["gold"])[0]; gp = g["gold"][k]["probabilities"]
        b = _brake_opt(m, gp)
        if b is None:
            continue
        a = agg.setdefault(m["qtype"], dict(n=0, top1=0, gw=0.0, ce=0.0))
        ga = gold_answer(m["qtype"], gp)
        a["n"] += 1; a["top1"] += b == ga; a["gw"] += gp[b]
    return {q: dict(n=a["n"], top1=round(a["top1"] / a["n"], 3), gold_weight_of_pred=round(a["gw"] / a["n"], 3))
            for q, a in agg.items()}


def brake_rate(meta, pr):
    c = {}
    for m, p in zip(meta, pr):
        b = _brake_opt(m, p["probabilities"])
        if b is None:
            continue
        pa = max(p["probabilities"], key=lambda o: p["probabilities"][o])
        x = c.setdefault(m["qtype"], [0, 0]); x[0] += pa == b; x[1] += 1
    return {q: round(a / n, 3) for q, (a, n) in c.items()}


def main(sd, pb, pf, outp):
    sd = Path(sd)
    meta, gold = load(sd / "val_meta.jsonl"), load(sd / "val.jsonl")
    P = {"base": load(pb), "ft": load(pf)}
    res = {"always_brake_baseline": baseline(meta, gold)}
    for name, pr in P.items():
        agg = defaultdict(lambda: dict(n=0, top1=0, gw=0.0, ce=0.0, trunc=0))
        ans = {}
        for m, g, p in zip(meta, gold, pr):
            k = list(g["gold"])[0]; assert p["qid"] == k
            gp = g["gold"][k]["probabilities"]; pp = p["probabilities"]
            ga = gold_answer(m["qtype"], gp); pa = max(pp, key=lambda o: pp[o])
            for key in (m["qtype"], "ALL", "size:" + str(m.get("size_bucket")), "chunked:" + str(m.get("chunked", False)),
                        "group:" + ("state" if m["qtype"].startswith("state_") else m["qtype"])):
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
        out["state_questions"] = {q: out[q] for q in STATE if q in out}
        out["brake_choice_rate"] = brake_rate(meta, pr)
        res[name] = out
    Path(outp).write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
