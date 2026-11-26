"""Traced success/failure per research/laya_v7_protocol.md (selection rule fixed there)."""
from __future__ import annotations

import json
import sys

from ..laya_v6.score_direct_edit import load_rows
from .score_v7 import find_logs

ORDER = ["MIXF1", "ADAPTU", "ADAPTS1", "FIXU1"]


def step(rows, r):
    by = {x["eval_idx"]: x for x in rows}
    p = by.get(r.get("parent_eval_idx"))
    e = r.get("edit") or {}
    return dict(eval_idx=r["eval_idx"], source=r.get("cand_source"), parent_eval_idx=r.get("parent_eval_idx"),
                parent_rho=r.get("parent_robustness"), parent_margins=r.get("parent_margins"),
                edit={k: e.get(k) for k in ("predicate", "role", "signal", "scale", "location", "window", "statistic",
                                            "direction")}, delta=r.get("delta"),
                stat_before=r.get("stat_before"), stat_after=r.get("stat_after"),
                child_margins=r.get("margins"), child_rho=r.get("robustness"),
                parent_source=p.get("cand_source") if p else None)


def lineage(rows, r):
    by = {x["eval_idx"]: x for x in rows}
    out = []
    while r is not None and r.get("cand_source") == "edit":
        out.append(step(rows, r)); r = by.get(r["parent_eval_idx"])
    if r is not None:
        out.append(dict(eval_idx=r["eval_idx"], source=r.get("cand_source"), rho=r.get("robustness"), margins=r.get("margins")))
    return out[::-1]


def main(dirs):
    logs = find_logs(dirs)
    cands = []
    for (spec, cond, seed), p in logs.items():
        if cond not in ORDER:
            continue
        rows = load_rows(p)
        if rows[-1]["robustness"] is not None and rows[-1]["robustness"] < 0 and len(rows) > 12:
            cands.append((len(rows), spec, seed, ORDER.index(cond), cond, rows))
    cands.sort(key=lambda x: x[:4])
    n, spec, seed, _i, cond, rows = cands[0]
    succ = dict(spec=spec, cond=cond, seed=seed, ttff=n, lineage=lineage(rows, rows[-1]))
    fail = None
    for s in range(1, 11):
        p = logs.get((spec, cond, s))
        if p is None:
            continue
        fr = load_rows(p)
        if not (fr[-1]["robustness"] is not None and fr[-1]["robustness"] < 0):
            E = [r for r in fr if r.get("cand_source") == "edit" and r["robustness"] is not None]
            best = max(E, key=lambda r: r["parent_robustness"] - r["robustness"])
            fail = dict(spec=spec, cond=cond, seed=s, best_rho=min(r["robustness"] for r in fr if r["robustness"] is not None),
                        largest_improvement_edit=step(fr, best), lineage=lineage(fr, best))
            break
    print(json.dumps(dict(success=succ, failure=fail), indent=1, default=float))


if __name__ == "__main__":
    main(sys.argv[1:])
