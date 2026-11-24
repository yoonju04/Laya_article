"""Laya fill-in accuracy vs ground truth (protocol v2-final §6.3), per spec and slot, with chance level.
Writes results/laya_v2/fill_accuracy.csv (per question) and fill_accuracy_summary.csv."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from . import hint_lib as H


def main():
    rows, summ = [], []
    for p in sorted(H.LAYA_DIR.glob("*.fill.json")):
        d = json.loads(p.read_text())
        for a in d["accuracy"]:
            rows.append(dict(spec=d["spec"], template=a["template"], slot=a["slot"], picked=a["picked"],
                             gt=json.dumps(a["gt"]), correct=a["correct"], chance=a["chance"], n_options=a["n_options"]))
        for slot in ("X", "theta", "W"):
            r = [a for a in d["accuracy"] if a["slot"] == slot and a["correct"] is not None]
            na = sum(1 for a in d["accuracy"] if a["slot"] == slot and a["correct"] is None)
            if r or na:
                summ.append(dict(spec=d["spec"], slot=slot, n_scored=len(r), n_na=na,
                                 accuracy=round(np.mean([a["correct"] for a in r]), 3) if r else "",
                                 chance=round(np.mean([a["chance"] for a in r]), 3) if r else "",
                                 truncated_calls=0, sections_XW=d.get("sections_XW"), calls=d.get("calls")))
    for slot in ("X", "theta", "W"):
        r = [x for x in rows if x["slot"] == slot and x["correct"] is not None]
        if r:
            summ.append(dict(spec="ALL", slot=slot, n_scored=len(r), n_na=sum(1 for x in rows if x["slot"] == slot and x["correct"] is None),
                             accuracy=round(np.mean([x["correct"] for x in r]), 3),
                             chance=round(np.mean([x["chance"] for x in r]), 3), truncated_calls="", sections_XW="", calls=""))
    for name, rr in (("fill_accuracy.csv", rows), ("fill_accuracy_summary.csv", summ)):
        with (H.LAYA_DIR / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rr[0])); w.writeheader(); w.writerows(rr)
    for s in summ:
        print(s)
    # truncation audit over every logged call
    tr = 0; n = 0
    for p in H.LAYA_DIR.glob("*.calls.jsonl"):
        for l in p.open():
            c = json.loads(l)
            if c.get("section"):
                n += 1; tr += bool(c["usage"].get("truncated"))
    print("scored calls", n, "truncated", tr)


if __name__ == "__main__":
    main()
