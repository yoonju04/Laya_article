"""R3-s5 diagnosis: regenerate the 16 step candidates of logged R3-s5 Stage 3 campaigns (no simulation).

State at step k of a Stage 3 campaign = (parent_u = logged x of parent_eval_idx, delta = logged, taken = rounded keys of
every eval before the step). generate_step_candidates is deterministic given those, so the candidate set equals the one
the R3 selector saw. Verified by (a) chosen edit's cand id in the regenerated list and (b) applied u == logged x of the
step's own eval (exact float equality).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from experiments.laya_v13.pc_stage3_run import generate_step_candidates

SPECS = ("AT6b", "AT6c")


def load_campaign(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def step_rows(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r.get("cand_source") == "R"]


def pick_positions(n_steps: int, k: int = 5) -> list[int]:
    """1-based evenly spaced step numbers: unique(round(linspace(1, n, k)))."""
    if n_steps <= 0:
        return []
    return sorted({int(round(v)) for v in np.linspace(1, n_steps, k)})


def regenerate(rows: list[dict], row: dict):
    """Return (delta, cands[(u, edit_dict)]) for the step recorded in `row`."""
    by_idx = {r["eval_idx"]: r for r in rows}
    parent_u = np.asarray(by_idx[row["parent_eval_idx"]]["x"], float)
    taken = {np.round(np.asarray(r["x"], float), 12).tobytes() for r in rows if r["eval_idx"] < row["eval_idx"]}
    delta, cands = generate_step_candidates(row["property"], row["seed"], row["round"], parent_u, taken)
    return delta, cands


def verify_step(rows: list[dict], row: dict) -> dict:
    delta, cands = regenerate(rows, row)
    ids = [c["cand"] for _, c in cands]
    ch = row["edit"]["cand"]
    ok_delta = abs(delta - row["delta"]) == 0.0
    ok_n = len(cands) == row["n_valid_cands"]
    ok_chosen = ch in ids
    ok_u = False
    if ok_chosen:
        u = cands[ids.index(ch)][0]
        ok_u = bool(np.array_equal(np.asarray(u, float), np.asarray(row["x"], float)))
    local = row.get("r3_order_local", [None])[0]
    ok_local = ok_chosen and local == ids.index(ch)
    return dict(ok_delta=ok_delta, ok_n=ok_n, ok_chosen=ok_chosen, ok_u=ok_u, ok_local=ok_local)
