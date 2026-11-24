"""Merge the 6 per-family prediction files (each in its family's val order) into one file in val.jsonl order.
usage: python -m experiments.laya_v5.s1_merge S1_DIR OUT.jsonl"""
import json, sys
from pathlib import Path
from experiments.laya_v5.s1_prepare import FAMILIES

d, out = Path(sys.argv[1]), sys.argv[2]
n = sum(len(json.loads((d / f / "val_index.json").read_text())) for f in FAMILIES)
merged = [None] * n
for f in FAMILIES:
    idx = json.loads((d / f / "val_index.json").read_text())
    P = [json.loads(l) for l in open(d / f"pred_{f}.jsonl", encoding="utf-8")]
    assert len(P) == len(idx), f
    for i, p in zip(idx, P):
        merged[i] = dict(p, family=f)
assert all(m is not None for m in merged)
open(out, "w").write("".join(json.dumps(m) + "\n" for m in merged))
print("merged", n)
