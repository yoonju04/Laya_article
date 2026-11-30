"""v19 E3: build the R7a / R7b training JSONLs from labels.json (pure JSON, runs anywhere).
Rows = R3 format (state, one choice question, expected, meta); each kept pair gives two consecutive rows
(both option orders), states in plan order; train split only (oracle seeds 1-5 + direct states).

  python -u -m experiments.laya_v19.pc_e3_build results/laya_v19/E2/labels.json results/laya_v19/E1/states_5C.json results/laya_v19/E3
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def main(labels, states5c, out):
    L = json.loads(Path(labels).read_text(encoding="utf-8"))
    S = json.loads(Path(states5c).read_text(encoding="utf-8"))
    assert L["level"] == "5C" and S["level"] == "5C" and L["question"] == S["question"]
    q = L["question"]
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    res = {}
    for model, key in (("r7a", "pairs_R7a"), ("r7b", "pairs_R7b")):
        p = out / f"{model}_train.jsonl"
        n_rows = n_states = 0
        h = hashlib.sha256()
        with p.open("w", encoding="utf-8", newline="\n") as f:
            for st in L["states"]:
                if st["split"] != "train":
                    continue
                n_states += 1
                text = S["states"][st["spec"]] + st["parent_line"]
                opt = dict(zip(st["cand_ids"], st["options"]))
                for a, b, ans in st[key]:
                    for (x, y, e) in ((a, b, ans), (b, a, "B" if ans == "A" else "A")):
                        row = dict(state=text, questions={"q": {"type": "choice", "instructions": q,
                                   "criteria": {"A": opt[x], "B": opt[y]}}}, expected={"q": e},
                                   meta=dict(sid=st["sid"], source=st["source"], cand_a=x, cand_b=y, label=model))
                        line = json.dumps(row) + "\n"
                        f.write(line); h.update(line.encode("utf-8")); n_rows += 1
        res[model] = dict(file=str(p), rows=n_rows, pairs=n_rows // 2, states=n_states, sha256=h.hexdigest())
    (out / "train_build.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res))


if __name__ == "__main__":
    main(*sys.argv[1:4])
