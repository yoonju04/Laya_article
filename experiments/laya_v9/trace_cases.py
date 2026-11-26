"""Extract one traced success and one traced failure for OR-BEST."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ..laya_v6.score_direct_edit import load_rows
from .score_v9 import find_logs


def _step(rows, r, or_by):
    e = r.get("edit") or {}
    st = or_by.get(r["eval_idx"], {})
    return dict(
        eval_idx=r["eval_idx"], source=r.get("cand_source"),
        parent_eval_idx=r.get("parent_eval_idx"), parent_rho=r.get("parent_robustness"),
        parent_margins=r.get("parent_margins"),
        edit={k: e.get(k) for k in ("signal", "scale", "location", "window", "statistic", "direction", "oracle_cand", "n_valid_menu")},
        delta=r.get("delta"),
        child_margins=r.get("margins"), child_rho=r.get("robustness"),
        n_valid_menu=st.get("n_valid"), n_uneditable=st.get("n_uneditable"), n_duplicate=st.get("n_duplicate"),
        menu_worst_rho=max((c["robustness"] for c in st.get("candidates", []) if c.get("robustness") is not None), default=None),
        menu_throttle_best=min((c["robustness"] for c in st.get("candidates", []) if c.get("robustness") is not None and c["signal"] == "throttle"), default=None),
        menu_brake_best=min((c["robustness"] for c in st.get("candidates", []) if c.get("robustness") is not None and c["signal"] == "brake"), default=None),
    )


def _lineage(rows, r, or_by):
    by = {x["eval_idx"]: x for x in rows}
    out = []
    while r is not None and r.get("cand_source") == "oracle_edit":
        out.append(_step(rows, r, or_by))
        r = by.get(r["parent_eval_idx"])
    if r is not None:
        out.append(dict(eval_idx=r["eval_idx"], source=r.get("cand_source"), rho=r.get("robustness"), margins=r.get("margins")))
    return out[::-1]


def main(v9_dir):
    logs = find_logs([v9_dir])
    succ_cands, fail_cands = [], []
    for (spec, cond, seed), p in sorted(logs.items()):
        if cond != "ORBEST":
            continue
        rows = load_rows(p)
        or_rows = load_rows(p.with_name(f"{spec}_{cond}_s{seed}.oracle.jsonl"))
        or_by = {r["eval_idx"]: r for r in or_rows}
        if rows[-1]["robustness"] is not None and rows[-1]["robustness"] < 0 and len(rows) > 12:
            succ_cands.append((len(rows), spec, seed, rows, or_by))
        elif not (rows[-1]["robustness"] is not None and rows[-1]["robustness"] < 0):
            fail_cands.append((spec, seed, rows, or_by))

    succ = None
    if succ_cands:
        succ_cands.sort(key=lambda x: x[:3])
        n, spec, seed, rows, or_by = succ_cands[0]
        succ = dict(spec=spec, seed=seed, ttff=n, lineage=_lineage(rows, rows[-1], or_by))

    fail = None
    if fail_cands:
        fail_cands.sort(key=lambda x: x[:2])
        spec, seed, rows, or_by = fail_cands[0]
        E = [r for r in rows if r.get("cand_source") == "oracle_edit" and r["robustness"] is not None]
        best_step = max(E, key=lambda r: r["parent_robustness"] - r["robustness"]) if E else rows[-1]
        min_row = min((r for r in rows if r["robustness"] is not None), key=lambda r: r["robustness"])
        fail = dict(
            spec=spec, seed=seed,
            best_rho=min_row["robustness"], best_eval_idx=min_row["eval_idx"],
            largest_improvement_step=_step(rows, best_step, or_by),
            lineage_to_min_rho=_lineage(rows, min_row, or_by),
        )
    print(json.dumps(dict(success=succ, failure=fail), indent=1, default=float))


if __name__ == "__main__":
    main(sys.argv[1])
