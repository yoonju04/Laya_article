"""Runner for the pre-registered S1 A/B first-counterexample comparison (research/laya_v5_arch_ab_prereg.md).
NOT LAUNCHED by this commit (user t473u: stop before the ARCH A/B campaign).

  A = B1_gp           : methods_v2.run_v2(model='gp', identity features, no prior)  (unchanged v2-final code path)
  B = B1_gp_s1edit    : methods_s1.run_s1arm (same GP; MIX of the pool replaced by S1 F1-F5 edit candidates; F6 off)

  python -m experiments.laya_v5.runner_ab --spec AT6b --seeds 1-30 --arms A,B --table TABLE.jsonl --out DIR --i-am-launching
Refuses AT6a / AT6abc; refuses arm B unless the table source is S1 (a non-S1 table needs --dev and writes to a
directory named dev_*, never counted as a result).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np

from ..sf import arch
from ..sf import methods_s1 as MS
from ..sf import methods_v2 as M
from . import arch_questions as AQ
from .router_arch import ProbTable, Router


def load_table(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    srcs = {r["source"] for r in rows}
    assert len(srcs) == 1, srcs
    return ProbTable(rows, srcs.pop())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--seeds", default="1-30")
    ap.add_argument("--arms", default="A,B")
    ap.add_argument("--budget", type=int, default=100)
    ap.add_argument("--table")
    ap.add_argument("--out", required=True)
    ap.add_argument("--dev", action="store_true")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    AQ.conditions(a.spec)                                  # raises for AT6a / AT6abc
    if not a.i_am_launching:
        raise SystemExit("refusing: the A/B campaign is not launched without --i-am-launching (user approval)")
    lo, hi = map(int, a.seeds.split("-"))
    arms = a.arms.split(",")
    table = load_table(a.table) if "B" in arms else None
    out = Path(a.out)
    if table is not None and table.source != "S1":
        assert a.dev and out.name.startswith("dev_"), "non-S1 tables only with --dev into dev_* directories"
    out.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    d = arch.dims(a.spec)
    sut = arch.ArchSUT(a.spec).simulate
    for seed in range(lo, hi + 1):
        for arm in arms:
            path = out / f"{a.spec}_{arm}_s{seed}.jsonl"
            if (out / f"{a.spec}_{arm}_s{seed}.done").exists():
                continue
            rows, elog, t0 = [], [], time.time()
            f = path.open("w")

            def rec(r, _f=f):
                r.update(property=a.spec, arm=arm, seed=seed, source_commit=commit, t_wall=round(time.time() - t0, 3))
                rows.append(r); _f.write(json.dumps(r, default=float) + "\n"); _f.flush()
            ev = M.Evaluator(sut, a.budget, rec)
            outcome = "budget"
            try:
                if arm == "A":
                    M.run_v2(ev, d, seed, "gp", lambda U: np.asarray(U), None)
                else:
                    MS.run_s1arm(ev, d, seed, a.spec, Router(a.spec, table), MS.MIX, elog)
            except M.Falsified:
                outcome = "falsified"
            except M.BudgetExhausted:
                pass
            f.close()
            camp = dict(property=a.spec, arm=arm, seed=seed, budget=a.budget, outcome=outcome,
                        ttff=ev.n if outcome == "falsified" else None, attempted=ev.n,
                        best_rho=float(np.min(ev.y)) if ev.y else None, wall_s=round(time.time() - t0, 2),
                        table_source=None if table is None or arm == "A" else table.source,
                        edit_attempts=len(elog), edit_failures=sum(e["reason"] is not None for e in elog))
            with open(out / "campaigns.jsonl", "a") as fc:
                fc.write(json.dumps(camp) + "\n")
            if elog:
                with open(out / f"{a.spec}_{arm}_s{seed}.edits.jsonl", "w") as fe:
                    for e in elog:
                        fe.write(json.dumps(e, default=float) + "\n")
            (out / f"{a.spec}_{arm}_s{seed}.done").write_text(outcome)


if __name__ == "__main__":
    main()
