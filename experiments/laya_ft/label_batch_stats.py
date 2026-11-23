"""Summary statistics of a label batch (labels.jsonl.gz) -> stats.json."""
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def main(d: Path):
    labs = [json.loads(l) for l in gzip.open(d / "labels.jsonl.gz", "rt", encoding="utf-8")]
    man = json.loads((d / "leakage" / "manifest.json").read_text())
    recs = [json.loads((d / "leakage" / f"{s['system_id']}.json").read_text()) for s in man["systems"]]
    qc = Counter(q["question"] for x in labs for q in x["questions"])
    tot = sum(qc.values())
    q7 = [q for x in labs for q in x["questions"] if q["question"] == "Q7"]
    lower = sum(q["probabilities"][0] == 1.0 for q in q7); higher = sum(q["probabilities"][1] == 1.0 for q in q7)
    allz = [x for x in labs if x["all_zero"]]
    n_cells = lambda x: sum(q["question"] == "Q7" for q in x["questions"])          # Q7 rows asked (after any cap)
    n_cand = lambda x: int(np.sum(np.array(x["scores"]) > 0))                          # cells with weight > 0

    def group(key):
        g = defaultdict(list)
        for x in labs:
            for k in key(x):
                g[k].append(x)
        return {k: dict(n_pred=len(v), all_zero=round(sum(y["all_zero"] for y in v) / len(v), 3),
                        q7_per_pred=round(float(np.mean([n_cells(y) for y in v])), 1),
                        q7_higher_share=round(sum(q["probabilities"][1] == 1.0 for y in v for q in y["questions"]
                                                  if q["question"] == "Q7") / max(1, sum(n_cells(y) for y in v)), 3))
                for k, v in sorted(g.items())}

    def dom_signal(x):
        q1 = next(q for q in x["questions"] if q["question"] == "Q1")
        return [q1["options"][int(np.argmax(q1["probabilities"]))] if not x["all_zero"] else "(all zero)"]

    st = dict(models=len(recs), specs=sum(len(r["specs"]) for r in recs), predicates=len(labs),
              specs_per_template=dict(Counter(s["template"] for r in recs for s in r["specs"])),
              specs_blocked_at_form=sum(r["n_specs_blocked_at_form"] for r in recs),
              questions_total=tot, questions_by_type=dict(sorted(qc.items())),
              q7_share=round(qc["Q7"] / tot, 4), q7_lower=lower, q7_higher=higher,
              all_zero_predicates=len(allz), all_zero_fraction=round(len(allz) / len(labs), 4),
              q7_candidates_per_predicate=dict(zip(("min", "median", "mean", "max"), (int(min(map(n_cand, labs))),
                  float(np.median(list(map(n_cand, labs)))), round(float(np.mean(list(map(n_cand, labs)))), 1),
                  int(max(map(n_cand, labs)))))),
              predicates_hitting_cap=sum(n_cand(x) > n_cells(x) for x in labs),
              q7_per_predicate=dict(zip(("min", "median", "mean", "max"), (int(min(map(n_cells, labs))),
                  float(np.median(list(map(n_cells, labs)))), round(float(np.mean(list(map(n_cells, labs)))), 1),
                  int(max(map(n_cells, labs)))))),
              by_role=group(lambda x: [x["role"]]), by_output=group(lambda x: [x["output_role"]]),
              by_template=group(lambda x: [x["template"]]), by_atom=group(lambda x: [f"{x['op']}{x['rel']}"]),
              by_family=group(lambda x: x["families"]),
              by_input_slot=group(lambda x: [x["slots"]["input"]]),
              by_brake_slot=group(lambda x: [x["slots"]["brake"]]),
              q1_top_signal_position=dict(Counter(
                  ("input1" if dom_signal(x)[0] == x["questions"][0]["options"][0] else
                   "(all zero)" if x["all_zero"] else "input2") for x in labs)),
              violation_rate=dict(zip(("min", "median", "max"), np.quantile(
                  [s for s in {(x["system"], x["spec"]): x["violation_rate"] for x in labs}.values()], [0, .5, 1]).round(3).tolist())))
    (d / "stats.json").write_text(json.dumps(st, indent=1))
    print(json.dumps({k: v for k, v in st.items() if not k.startswith("by_family")}, indent=1))
    print(json.dumps(st["by_family"], indent=0))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
