"""v8 REL-U and REL-S1 campaigns. Protocol: research/laya_v8_protocol.md.

  python -m experiments.laya_v8.run_campaigns --spec AT6b --tasks 1:RELU,1:RELS1,... --s1-table T --out DIR --i-am-launching
Only the S1 table (sha256 496c225c...) is read. Refuses every spec except AT6b / AT6c.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np

from ..laya_v5 import arch_questions as AQ
from ..laya_v6 import direct_edit as DE
from ..laya_v6 import tables as TB
from . import router_v8 as R8

CONDS = {"RELU": ("uniform", True, "rel"), "RELS1": ("s1", True, "rel")}


def _commit():
    try:
        c = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                           cwd=Path(__file__).resolve().parent).stdout.strip()
    except OSError:
        c = ""
    if not c:
        try:
            c = (Path(__file__).resolve().parent / "source_commit.txt").read_text().strip()
        except OSError:
            c = "unknown"
    return c


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--s1-table", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if a.spec not in DE.ALLOWED_SPECS:
        raise SystemExit(f"refusing spec {a.spec}: only {DE.ALLOWED_SPECS}")
    AQ.conditions(a.spec)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    tasks = [(int(s), c) for s, c in (t.split(":") for t in a.tasks.split(","))]
    assert all(c in CONDS for _s, c in tasks), tasks
    rows_t, src = TB.load(a.s1_table)
    sha = TB.sha256_file(a.s1_table)
    assert src == "S1" and sha == TB.EXPECTED_S1_SHA, (src, sha)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    commit = _commit()
    sut = None
    for seed, cond in tasks:
        stem = f"{a.spec}_{cond}_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        eng_s = 0.0
        if sut is None:
            t_e = time.time(); sut = DE.TraceSUT(a.spec); eng_s = time.time() - t_e
        sut.traces = []
        f1_mode, adapt, rmode = CONDS[cond]
        router = R8.V8Router(a.spec, DE.Table(rows_t, src), f1_mode=f1_mode, adapt=adapt, reward_mode=rmode)
        traj = []
        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w") as f:
            rec = DE.Recorder(f, dict(property=a.spec, cond=cond, seed=seed, f1_mode=f1_mode, adapt=adapt,
                                      reward_mode=rmode, table_source=src, table_sha=sha, source_commit=commit))
            outcome, ev, search_s, elog = R8.run_campaign(a.spec, seed, router, sut, rec, traj=traj)
        wall = time.time() - t0
        with (out / f"{stem}.edits.jsonl").open("w") as fe:
            for e in elog:
                fe.write(json.dumps(e, default=float) + "\n")
        with (out / f"{stem}.f1traj.jsonl").open("w") as ft:
            for t in traj:
                ft.write(json.dumps(t, default=float) + "\n")
        tr = [x if x is not None else np.full((501, 3), np.nan, np.float32) for x in sut.traces]
        np.savez_compressed(out / f"{stem}.traces.npz", traces=np.stack(tr) if tr else np.zeros((0, 501, 3)),
                            columns=np.array(["speed", "rpm", "gear"]), dt=0.1)
        rows = rec.rows
        camp = dict(property=a.spec, cond=cond, seed=seed, outcome=outcome,
                    ttff=ev.n if outcome == "falsified" else None, attempted=ev.n,
                    init_falsified=bool(outcome == "falsified" and ev.n <= 12),
                    n_edit=sum(r.get("cand_source") == "edit" for r in rows),
                    n_fallback=sum(r.get("cand_source") == "fallback_sobol" for r in rows),
                    n_invalid=sum(r["status"] != "valid" for r in rows),
                    edit_attempts=len(elog), edit_rejects=sum(e["reason"] is not None for e in elog),
                    wall_s=round(wall, 2), sim_s=round(sum(r["sim_s"] or 0 for r in rows if not r["duplicate"]), 2),
                    search_s=round(search_s, 3), engine_start_s=round(eng_s, 2), table_sha=sha,
                    source_commit=commit, reward_mode=rmode, f1_final=router.f1_state())
        with (out / "campaigns.jsonl").open("a") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome)
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
