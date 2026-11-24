"""Batch statistics for the brake-state labels. python -m experiments.laya_ft.state_labels_stats STATE_DIR LABEL_DIR"""
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def main(sd: Path, ld: Path):
    comps = [json.loads(l) for l in gzip.open(sd / "comparisons.jsonl.gz", "rt")]
    rows = [json.loads(l) for l in gzip.open(sd / "state_rows.jsonl.gz", "rt")]
    un = [json.loads(l) for l in gzip.open(sd / "unmeasurable.jsonl.gz", "rt")]
    M = json.loads((sd / "models.json").read_text())["models"]
    full = {(x["system"], x["spec"], x["predicate"]): x for x in map(json.loads, gzip.open(ld / "labels.jsonl.gz", "rt"))}
    st = {}
    st["per_state"] = {}
    for s in ("braking", "post_release", "braking_brake"):
        c = [x for x in comps if x["state"] == s]
        v = [x for x in c if x["valid"]]
        st["per_state"][s] = dict(comparisons=len(c), valid=len(v), valid_models=len({x["system"] for x in v}),
                                  invalid_reasons=dict(Counter(x["why"] for x in c if not x["valid"])),
                                  clipped_valid=sum(x["clipped"] for x in v))
    st["rows"] = dict(Counter(r["question_type"] for r in rows))
    st["rows_models"] = {q: len({r["system"] for r in rows if r["question_type"] == q}) for q in st["rows"]}
    st["unmeasurable"] = dict(Counter(u["question_type"] for u in un))
    st["answers"] = {q: dict(Counter(r["answer"] for r in rows if r["question_type"] == q)) for q in st["rows"]}

    def grp(name):
        m = M[name]; s = m["slots"]
        return f"interlock={'yes' if s['input'] == 'throttle_brake_interlock' else 'no'}|cruise={s['controller'] if s['controller'] != 'none' else 'none'}" + (f"({m['pi_variant']})" if m.get("pi_variant") else "")
    G = defaultdict(lambda: defaultdict(list))
    for x in comps:
        if x["valid"] and x["state"] != "braking_brake":
            G[grp(x["system"])][x["state"]].append(x)
    st["by_group"] = {}
    for gname, d in sorted(G.items()):
        st["by_group"][gname] = {s: dict(models=len({x["system"] for x in v}), n=len(v),
                                         reached_engine=round(float(np.mean([x["reached_engine"] for x in v])), 3),
                                         affected=round(float(np.mean([x["affected_requirement"] for x in v])), 3),
                                         median_effect=round(float(np.median([x["effect"] for x in v])), 4))
                                 for s, v in d.items()}
    # full-sample vs state disagreement
    R = {(r["system"], r["spec"], r["predicate"], r["question_type"]): r for r in rows}
    diffs = []
    for (sy, sp, pr, q), r in R.items():
        if q != "state_post_release":
            continue
        b = R.get((sy, sp, pr, "state_braking"))
        f = full.get((sy, sp, pr))
        q1 = next(z for z in f["questions"] if z["question"] == "Q1")
        pthr = dict(zip(q1["options"], q1["probabilities"]))
        thr_name = q1["options"][0]
        diffs.append(dict(system=sy, spec=sp, predicate=pr, stl=f["stl"], predicate_text=f["predicate_text"],
                          full_Q1_P_throttle=pthr[thr_name], throttle_signal=thr_name,
                          braking=b and b["answer"], braking_w=b and b["weights"], post=r["answer"], post_w=r["weights"],
                          slots=M[sy]["slots"], pi_variant=M[sy].get("pi_variant")))
    st["brake_vs_post_differ"] = sum(1 for d in diffs if d["braking"] and d["braking"] != d["post"])
    st["brake_vs_post_both"] = sum(1 for d in diffs if d["braking"])
    st["full_low_state_large"] = sum(1 for d in diffs if d["full_Q1_P_throttle"] < 0.05 and d["post"] == "large effect")
    (sd / "stats.json").write_text(json.dumps(st, indent=1))
    (sd / "full_vs_state.jsonl").write_text("\n".join(json.dumps(d) for d in diffs) + "\n")
    print(json.dumps(st, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
