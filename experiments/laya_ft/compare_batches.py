"""Compare two label batches (e.g. labels_batch1_cap8 vs labels_batch1_v2) -> compare.json in the second dir."""
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def load(d):
    labs = [json.loads(l) for l in gzip.open(d / "labels.jsonl.gz", "rt", encoding="utf-8")]
    recs = {p.stem: json.loads(p.read_text()) for p in (d / "leakage").glob("syn_*.json")}
    return labs, recs


def ctrl(x, recs):
    c = x["slots"]["controller"]
    if c == "cruise_pi_controller":
        return f"pi_{recs[x['system']].get('pi_variant') or 'masked(v1)'}"
    return c


def summary(labs, recs):
    thr_zero = lambda x: float(np.array(x["scores"])[0].sum()) == 0.0
    top = lambda x: "(all zero)" if x["all_zero"] else ("throttle" if int(np.argmax(x["questions"][0]["probabilities"])) == 0 else "brake")
    q = Counter(r["question"] for x in labs for r in x["questions"]); tot = sum(q.values())
    q7 = [r for x in labs for r in x["questions"] if r["question"] == "Q7"]
    q7sig = Counter(("throttle" if r["context"]["signal"] == x["questions"][0]["options"][0] else "brake")
                    for x in labs for r in x["questions"] if r["question"] == "Q7")
    vr = list({(x["system"], x["spec"]): x["violation_rate"] for x in labs}.values())

    def grp(key):
        g = defaultdict(list)
        for x in labs:
            for k in key(x):
                g[k].append(x)
        return {k: dict(n_pred=len(v), throttle_top=sum(top(y) == "throttle" for y in v),
                        throttle_zero=sum(thr_zero(y) for y in v), all_zero=sum(y["all_zero"] for y in v),
                        q7=sum(r["question"] == "Q7" for y in v for r in y["questions"]),
                        q7_higher=sum(r["question"] == "Q7" and r["probabilities"][1] == 1.0 for y in v for r in y["questions"]))
                for k, v in sorted(g.items())}
    return dict(models=len(recs), specs=len(vr), predicates=len(labs), q1_top=dict(Counter(map(top, labs))),
                throttle_zero=sum(map(thr_zero, labs)), all_zero=sum(x["all_zero"] for x in labs),
                all_zero_share=round(sum(x["all_zero"] for x in labs) / len(labs), 4),
                questions=tot, q7=q["Q7"], q7_share=round(q["Q7"] / tot, 4),
                q7_lower=sum(r["probabilities"][0] == 1.0 for r in q7), q7_higher=sum(r["probabilities"][1] == 1.0 for r in q7),
                q7_by_signal=dict(q7sig),
                violation_rate=dict(zip(("min", "p10", "p25", "median", "p75", "p90", "max"),
                                        np.quantile(vr, [0, .1, .25, .5, .75, .9, 1]).round(3).tolist())),
                violation_hist_5pct_bins=np.histogram(vr, bins=np.arange(0.05, 0.5501, 0.05))[0].tolist(),
                specs_per_template=dict(Counter({(x["system"], x["spec"]): x["template"] for x in labs}.values())),
                by_controller=grp(lambda x: [ctrl(x, recs)]), by_input_slot=grp(lambda x: [x["slots"]["input"]]),
                by_family=grp(lambda x: x["families"]))


if __name__ == "__main__":
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    out = dict(before=str(a), after=str(b), before_summary=summary(*load(a)), after_summary=summary(*load(b)))
    (b / "compare.json").write_text(json.dumps(out, indent=1))
    for k in ("q1_top", "throttle_zero", "all_zero", "all_zero_share", "questions", "q7", "q7_share", "q7_lower",
              "q7_higher", "q7_by_signal", "violation_rate", "violation_hist_5pct_bins", "specs_per_template"):
        print(k, out["before_summary"][k], "->", out["after_summary"][k])
    for g in ("by_controller", "by_input_slot"):
        for k in out["after_summary"][g]:
            print(g, k, out["before_summary"][g].get(k), "->", out["after_summary"][g][k])
