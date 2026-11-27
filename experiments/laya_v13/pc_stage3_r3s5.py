"""Exploratory Stage 3 arm "R3-s5" (v13 results Appendix A.1). Runs in .venv-bench with MATLAB.

Reuses pc_stage3_run.run_stage3_campaign(arm="R") unchanged (same Sobol-12 CRN init, v6 parent rotation, v7 candidates,
delta/fallback streams, budget, censoring); the R selector asks r3_score_server (.venv-laya-gpu) for R3's rank-1 edit.
Records are labelled arm="R3-s5". Output: <out>/<spec>_R3-s5_s<seed>.jsonl/.done + campaigns.jsonl.
"""
from __future__ import annotations

import argparse
import json
import socket
import time
from pathlib import Path

import numpy as np

from experiments.laya_v5 import arch_questions as AQ
from experiments.laya_v6 import direct_edit as DE
from experiments.laya_v13.pc_stage3_run import run_stage3_campaign

ARM_LABEL = "R3-s5"
AT_VMAX_TV = {"AT6b": (8, 50.0), "AT6c": (20, 65.0)}


# Identical to experiments.laya_v11.part_a_prep.format_parent_line / format_edit_option and
# experiments.laya_v13.data_v13.format_parent_result_line (copied: .venv-bench import chain; equality unit-tested on box).
def format_parent_line(parent_u, delta: float) -> str:
    thr = [round(float(x) * 100.0, 1) for x in parent_u[:7]]
    brk = [round(float(x) * 325.0, 1) for x in parent_u[7:10]]
    return f"\nPARENT (delta={delta:.3f}): T {' '.join(f'{v:.1f}' for v in thr)}; B {' '.join(f'{b:.1f}' for b in brk)}"


def format_edit_option(c: dict, delta: float) -> str:
    verb = "increase" if int(c["direction"]) > 0 else "decrease"
    a, b = c["window"]
    return f"{verb} {c['signal']} {c['statistic']} over [{a:g},{b:g}]s (delta={delta:.3f})"


def format_parent_result_line(spec: str, rho: float, p0: float, p1: float) -> str:
    _, vmax = AT_VMAX_TV[spec]
    return (f"\nPARENT RESULT: rho={float(rho):.0f}; RPM p0={float(p0):+.0f} max={3000.0 - float(p0):.0f}; "
            f"speed p1={float(p1):+.0f} max={float(vmax) - float(p1):.0f}")


class R3Client:
    def __init__(self, port: int):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=600)
        self.f = self.s.makefile("rwb")

    def call(self, req: dict) -> dict:
        self.f.write((json.dumps(req) + "\n").encode("utf-8")); self.f.flush()
        line = self.f.readline()
        if not line:
            raise RuntimeError("r3 server closed connection")
        return json.loads(line.decode("utf-8"))


def make_selector(client: R3Client, states: dict, instruction: str):
    def sel(spec, seed, step, parent_u, parent_rho, p0, p1, delta, c_dicts):
        state = states[spec] + format_parent_line(list(np.asarray(parent_u, float)), delta) + format_parent_result_line(spec, parent_rho, p0, p1)
        opts = [format_edit_option(c, delta) for c in c_dicts]
        t0 = time.time()
        r = client.call(dict(cmd="score", state=state, instruction=instruction, options=opts, tie_id=f"{spec}_s{seed}_st{step}"))
        if r.get("error"):
            raise RuntimeError(f"R3 scoring failed at {spec} s{seed} step {step}: {r}")
        ch = int(r["order_local"][0])
        return ch, dict(r3_order_local=r["order_local"][:5], r3_top1_score=round(float(r["scores"][ch]), 6),
                        r3_n_pairs=r["n_pairs"], r3_max_seq=r["audit"]["max_seq"], r3_score_s=round(time.time() - t0, 2))
    return sel


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--seeds", default="11-20")
    ap.add_argument("--states", default="results/laya_v13/r2_inputs.json")
    ap.add_argument("--port", type=int, default=50613)
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if a.spec not in DE.ALLOWED_SPECS:
        raise SystemExit(f"refusing spec {a.spec}: only {DE.ALLOWED_SPECS}")
    AQ.conditions(a.spec)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    lo, hi = (int(x) for x in a.seeds.split("-"))
    seeds = list(range(lo, hi + 1))
    assert all(11 <= s <= 20 for s in seeds)
    inp = json.loads(Path(a.states).read_text(encoding="utf-8"))
    states, instruction = inp["states"], inp["instruction"]
    assert "If RPM stays below 3000" in states[a.spec], "expected R2-format (English spec) states"
    client = R3Client(a.port)
    sel = make_selector(client, states, instruction)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    t_eng = time.time(); sut = DE.TraceSUT(a.spec); eng_s = time.time() - t_eng
    for seed in seeds:
        stem = f"{a.spec}_{ARM_LABEL}_s{seed}"
        if (out / f"{stem}.done").exists():
            continue
        sut.traces = []
        t0 = time.time()
        with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
            rec = DE.Recorder(f, dict(property=a.spec, arm=ARM_LABEL, seed=seed))
            outcome, ev = run_stage3_campaign(a.spec, seed, "R", sut, rec, priors=None, budget=DE.BUDGET, r_selector=sel)
        rows = rec.rows
        camp = dict(property=a.spec, arm=ARM_LABEL, seed=seed, budget=DE.BUDGET, outcome=outcome,
                    ttff=ev.n if outcome == "falsified" else None, ttff_censored101=ev.n if outcome == "falsified" else 101,
                    attempted=ev.n, best_rho=float(np.nanmin([r["robustness"] for r in rows if r["robustness"] is not None])),
                    n_invalid=sum(r["status"] != "valid" for r in rows), sim_s=round(sum(float(r.get("sim_s") or 0.0) for r in rows), 2),
                    wall_s=round(time.time() - t0, 2), engine_start_s=round(eng_s, 2) if eng_s else 0.0)
        eng_s = 0.0
        with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
            fc.write(json.dumps(camp) + "\n")
        (out / f"{stem}.done").write_text(outcome, encoding="utf-8")
        print(json.dumps(camp), flush=True)


if __name__ == "__main__":
    main()
