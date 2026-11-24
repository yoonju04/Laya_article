"""Score baselines A/B/C, old diag Laya (saved predictions, bd02b56) and new mixed Laya on the 25 holdout pairs.
Metrics as pre-registered in mixed_cases.py / state_baseline.py (c649622). usage: python -m ... SELECTION.json OUT.json [NEW_PRED_DIR]"""
import json, sys
from collections import defaultdict
from pathlib import Path
from .ft_metrics import gold_answer
from .state_baseline import load, pair_index, pclass, gv, score_set, QB, QP, OPT, DP, DO

sel = json.load(open(sys.argv[1])); outp = sys.argv[2]; newdir = sys.argv[3] if len(sys.argv) > 3 else None
vrows, vmeta = load("val"); VP = pair_index(vmeta)
hold = [(k, vmeta[v[QB]], gv(vrows[v[QB]]), gv(vrows[v[QP]]), pclass(gv(vrows[v[QB]]), gv(vrows[v[QP]]))) for k, v in VP.items()]
cruise = {k: vmeta[v[QP]]["cruise"] for k, v in VP.items()}
onehot = lambda a: {o: float(o == a) for o in OPT}
B = sel["baselines"]


def preds_from(files):
    d = {}
    for rf, pf in files:
        for m, p in zip([json.loads(l) for l in open(f"{DP}/{rf}_meta.jsonl")], [json.loads(l) for l in open(pf)]):
            d[(m["system"], m["spec"], m["predicate"], m["qtype"])] = p["probabilities"]
    return d


models = {
    "A (phrase, diag32)": lambda k, q: onehot(B["A"][q]),
    "B (phrase, all train)": lambda k, q: onehot(B["B"][q]),
    "C (phrase x cruise, mixed set)": lambda k, q: onehot(B["C_cells"]["%s|cruise=%s" % (q, cruise[k])]),
    "C_full (phrase x cruise, all train)": lambda k, q: onehot(B["C_full_cells"]["%s|cruise=%s" % (q, cruise[k])]),
}
od = preds_from((("pairs_holdout", f"{DO}/pred_diag_holdout.jsonl"), ("pairs_holdout_same", f"{DO}/pred_diag_holdout_same.jsonl")))
models["old diag Laya (32 pairs)"] = lambda k, q: od[k + (q,)]
if newdir:
    nd = preds_from((("pairs_holdout", f"{newdir}/pred_mixed_holdout.jsonl"), ("pairs_holdout_same", f"{newdir}/pred_mixed_holdout_same.jsonl")))
    models["new mixed Laya"] = lambda k, q: nd[k + (q,)]
R = {"table": {}, "detail": {}, "cases": []}
for t, f in models.items():
    s = score_set("holdout", hold, f); R["detail"][t] = s
    post_ok = sum(max(f(k, QP), key=f(k, QP).get) == gold_answer(QP, gp) for k, m, gb, gp, c in hold)
    # per-model both-right on all 25
    pm = defaultdict(lambda: [0, 0])
    for k, m, gb, gp, c in hold:
        pb, pp = f(k, QB), f(k, QP)
        pm[k[0]][0] += 1; pm[k[0]][1] += max(pb, key=pb.get) == gold_answer(QB, gb) and max(pp, key=pp.get) == gold_answer(QP, gp)
    R["table"][t] = {
        "differing 18: both right": s["differing"]["both_right"],
        "same 7: answer changed": s["same"]["answered_differently"],
        "same 7: both right": s["same"]["both_right"],
        "clear-difference 14: both right": s["clear diff"]["both_right"],
        "tie-only 4: both right": s["tie-only diff"]["both_right"],
        "after-release top-1 (25)": "%d/25" % post_ok,
        "model-weighted both-right, differing": s["differing"]["model_mean_both_right"],
        "model-weighted both-right, all 25": round(sum(b / a for a, b in pm.values()) / len(pm), 3),
        "contrast err differing / same": "%s / %s" % (s["differing"]["contrast_err"], s["same"]["contrast_err"]),
        "mean TV all": s["all"]["mean_TV"]}
    if t.startswith("new"):
        A, C = R["table"]["A (phrase, diag32)"], R["table"]["C (phrase x cruise, mixed set)"]; Cf = R["table"]["C_full (phrase x cruise, all train)"]
        n = R["table"][t]
        R["pass"] = dict(P1=n["differing 18: both right"] > max(A["differing 18: both right"], C["differing 18: both right"], Cf["differing 18: both right"]),
                         P2=n["same 7: answer changed"] <= 1)
        R["pass"]["PASS"] = R["pass"]["P1"] and R["pass"]["P2"]
# real-case comparison: holdout after-release rows, same cruise presence, different measured answer
by = defaultdict(list)
for k, m, gb, gp, c in hold:
    by[(cruise[k], gold_answer(QP, gp))].append(k)
for cr in (True, False):
    ans = {a: by[(cr, a)] for a in OPT if by[(cr, a)]}
    R["cases"].append(dict(cruise=cr, answers={a: ["%s %s %s" % k for k in v] for a, v in ans.items()}))
R["case_rows"] = {}
for k, m, gb, gp, c in hold:
    ins = list(vrows[VP[k][QP]]["questions"].values())[0]["instructions"]
    R["case_rows"]["%s %s %s" % k] = dict(cruise=cruise[k], interlock=vmeta[VP[k][QP]]["interlock"], pi=vmeta[VP[k][QP]]["pi_variant"],
        stl=ins.split("Condition ", 1)[1].split(" of the SPEC")[0], gold_post={o: round(gp[o], 3) for o in OPT}, gold_post_top1=gold_answer(QP, gp),
        gold_braking_top1=gold_answer(QB, gb), C=B["C_cells"]["%s|cruise=%s" % (QP, cruise[k])],
        **{t: max(f(k, QP), key=f(k, QP).get) for t, f in models.items() if "Laya" in t},
        **{t + " probs": {o: round(f(k, QP)[o], 2) for o in OPT} for t, f in models.items() if t.startswith("new")})
json.dump(R, open(outp, "w"), indent=1)
for t, v in R["table"].items():
    print(t, v)
print("pass", R.get("pass")); print(json.dumps(R["cases"]))
