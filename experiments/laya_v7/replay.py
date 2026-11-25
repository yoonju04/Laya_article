"""Replay a logged campaign with a simulator stub returning the LOGGED result per input (no MATLAB).
Used to check (a) v7 with f1_mode='s1', adapt=False reproduces v6 L1 exactly, (b) v7 campaigns are deterministic."""
from __future__ import annotations

import json

import numpy as np

from ..laya_v6 import direct_edit as DE
from ..laya_v6 import tables as TB
from . import router_v7 as R

KEYS = ("eval_idx", "x", "cand_source", "parent_eval_idx", "delta", "edit", "fallback_index")


def replay(camp_path, s1_table_path, f1_mode, adapt):
    rows = [json.loads(l) for l in open(camp_path)]
    spec, seed = rows[0]["property"], rows[0]["seed"]
    by = {np.round(np.clip(r["x"], 0, 1), 12).tobytes(): r for r in rows}
    trows, src = TB.load(s1_table_path)
    assert src == "S1"

    def stub(u):
        r = by.get(np.round(np.clip(u, 0, 1), 12).tobytes())
        if r is None:
            raise AssertionError("replay proposed an input that was never simulated")
        return dict(robustness=r["robustness"], violation=r["violation"], status=r["status"], sim_s=0.0,
                    error=r.get("error"), margins=r.get("margins"), metadata=r.get("metadata", {}))
    rec = DE.Recorder(None, {})
    router = R.V7Router(spec, DE.Table(trows, src), f1_mode, adapt)
    R.run_campaign(spec, seed, router, stub, rec, budget=100)
    a = [{k: r.get(k) for k in KEYS} for r in rows]
    b = [{k: json.loads(json.dumps(r.get(k), default=float)) for k in KEYS} for r in rec.rows]
    return dict(campaign=str(camp_path), n_logged=len(rows), n_replayed=len(rec.rows), identical=a == b)
