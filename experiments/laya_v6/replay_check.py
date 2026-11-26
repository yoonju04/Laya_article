"""Determinism replay (no MATLAB): re-run the search of a logged campaign with a simulator stub that returns the
LOGGED result for each proposed input; the proposals, edit choices and stop point must be identical.

  python -m experiments.laya_v6.replay_check CAMPAIGN.jsonl TABLE.jsonl
"""
from __future__ import annotations

import json
import sys

import numpy as np

from . import direct_edit as DE
from . import tables as TB


def replay(camp_path, table_path):
    rows = [json.loads(l) for l in open(camp_path)]
    spec, seed = rows[0]["property"], rows[0]["seed"]
    by = {np.round(np.clip(r["x"], 0, 1), 12).tobytes(): r for r in rows}
    trows, src = TB.load(table_path)
    assert src == rows[0]["table_source"]
    assert TB.sha256_file(table_path) == rows[0]["table_sha"]

    def stub(u):
        r = by.get(np.round(np.clip(u, 0, 1), 12).tobytes())
        if r is None:
            raise AssertionError("replay proposed an input that was never simulated")
        return dict(robustness=r["robustness"], violation=r["violation"], status=r["status"], sim_s=0.0,
                    error=r.get("error"), margins=r.get("margins"), metadata=r.get("metadata", {}))
    rec = DE.Recorder(None, {})
    out, ev, _s, _e = DE.run_campaign(spec, seed, DE.DirectRouter(spec, DE.Table(trows, src)), stub, rec,
                                      budget=100)
    keys = ("eval_idx", "x", "cand_source", "parent_eval_idx", "delta", "edit", "fallback_index")
    a = [{k: r.get(k) for k in keys} for r in rows]
    b = [{k: json.loads(json.dumps(r.get(k), default=float)) for k in keys} for r in rec.rows]
    same = a == b
    return dict(campaign=str(camp_path), n_logged=len(rows), n_replayed=len(rec.rows), identical=same)


if __name__ == "__main__":
    print(json.dumps(replay(sys.argv[1], sys.argv[2])))
