"""v17 part B2: GP-rho, GP-J (human, 01c80fe51acd), GP-LJ (Laya o3+gear), GP-RJ (pre-committed draws).

AT51 seeds 11-50 (primary, 4절 사양), AT54 seeds 11-30 (auxiliary, 4절 사양).
AT6b/AT6c are not run here (Laya Q1 = o1, so GP-LJ = GP-rho).

  python -u -m experiments.laya_v17.b2_run --spec AT51 --seeds 11-20 --arm GP-rho \
      --out results/laya_v17/B/b2 --i-am-launching
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from experiments.laya_v15b import b_sut as B
from experiments.laya_v15b.b_run import ObjEvaluator, BUDGET
from experiments.laya_v17 import refuse_spec, SECTION4_SPECS
from experiments.laya_v17.j_laya import laya_j
from experiments.sf import arch
from experiments.sf import methods as M1
from experiments.sf import methods_v2 as M2

ALLOWED = ("AT51", "AT54")
ARMS = ("GP-rho", "GP-J", "GP-LJ", "GP-RJ")
HUMAN_COMMIT = "01c80fe51acd"
LAYA_CHOICE = {"AT51": dict(q1="o3", q2="gear"), "AT54": dict(q1="o3", q2="gear")}
J_FROZEN = Path("experiments/laya_v15b/j_frozen.json")


def _parse_seeds(s: str) -> list[int]:
    if "-" in s and "," not in s:
        a, b = s.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in s.split(",") if x]


def load_frozen():
    b = J_FROZEN.read_bytes()
    P = json.loads(b.decode("utf-8"))
    assert P.get("frozen") is True
    return P, hashlib.sha256(b).hexdigest()


class Sim:
    def __init__(self, spec, eng, arm, P, rj=None):
        self.sut = B.ArchSUTTraj(spec, eng=eng)
        self.P, self.arm, self.spec, self.rj = P, arm, spec, rj

    def __call__(self, u):
        r = self.sut.simulate(u, return_traj=True)
        traj = r.pop("traj", None)
        feat = r.get("feat")
        t = y = U = None
        if traj is not None:
            t, y, U = traj["t"], traj["y"], traj["U"]
        r["d_min"] = None if feat is None else feat.get("d_min")
        r["J_human"] = B.J(feat, self.P) if (self.P is not None and feat is not None and r["status"] == "valid") else None
        lj = None
        if r["status"] == "valid" and feat is not None and t is not None:
            ch = LAYA_CHOICE[self.spec]
            lj = laya_j(self.spec, ch["q1"], ch["q2"], r.get("robustness"), feat, t, y, U)
            r["J_laya"] = lj["J"]
            if self.arm == "GP-RJ" and self.rj is not None:
                rjv = laya_j(self.spec, self.rj["q1"], self.rj.get("q2"), r.get("robustness"), feat, t, y, U)
                r["J_rj"] = rjv["J"]
                r["rj_choice"] = dict(q1=self.rj["q1"], q2=self.rj.get("q2"))
            else:
                r["J_rj"] = None
        else:
            r["J_laya"] = None
            r["J_rj"] = None
        if self.arm == "GP-rho":
            r["J"] = r.get("robustness")
        elif self.arm == "GP-J":
            r["J"] = r["J_human"]
        elif self.arm == "GP-LJ":
            r["J"] = r["J_laya"]
        elif self.arm == "GP-RJ":
            r["J"] = r["J_rj"]
        else:
            raise ValueError(self.arm)
        r["section4_label"] = "4절 사양"
        return r


def run_one(spec, seed, arm, sim, out, P_sha, rj=None):
    stem = f"{spec}_{arm}_s{seed}"
    done = out / f"{stem}.done"
    if done.exists():
        return dict(property=spec, arm=arm, seed=seed, skipped=True)
    t0 = time.time()
    from experiments.laya_v6 import direct_edit as DE
    with (out / f"{stem}.jsonl").open("w", encoding="utf-8") as f:
        rec = DE.Recorder(f, dict(property=spec, arm=arm, seed=seed, protocol="laya_v17_B2",
                                  section4_label="4절 사양", j_freeze_commit=HUMAN_COMMIT, j_frozen_sha256=P_sha,
                                  laya_choice=LAYA_CHOICE[spec], rj=rj))
        ev = ObjEvaluator(sim, BUDGET, rec, "J" if arm != "GP-rho" else "robustness")
        d = arch.dims(spec)
        outcome = "budget"
        try:
            M2.run_v2(ev, d, seed, "gp", lambda X: np.asarray(X, float), None)
        except M1.Falsified:
            outcome = "falsified"
        except M1.BudgetExhausted:
            pass
    rows = rec.rows
    rhos = [r["robustness"] for r in rows if r.get("robustness") is not None]
    dmins = [r.get("d_min") for r in rows if r.get("d_min") is not None]
    camp = dict(
        property=spec, arm=arm, seed=seed, budget=BUDGET, protocol="laya_v17_B2",
        section4_label="4절 사양",
        outcome=outcome,
        ttff=ev.n if outcome == "falsified" else None,
        ttff_censored101=ev.n if outcome == "falsified" else 101,
        attempted=ev.n,
        best_rho=float(np.nanmin(rhos)) if rhos else None,
        shortest_dwell=float(min(dmins)) if dmins else None,
        n_invalid=sum(r.get("status") != "valid" for r in rows),
        sim_s=round(sum(float(r.get("sim_s") or 0.0) for r in rows), 2),
        wall_s=round(time.time() - t0, 2),
        laya_choice=LAYA_CHOICE[spec],
        rj=rj,
    )
    with (out / "campaigns.jsonl").open("a", encoding="utf-8") as fc:
        fc.write(json.dumps(camp) + "\n")
    done.write_text(outcome, encoding="utf-8")
    print(json.dumps(camp, default=float), flush=True)
    return camp


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--arm", required=True, choices=ARMS)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rj-draws", default="results/laya_v17/B/b2/rj_draws.json")
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    refuse_spec(a.spec)
    if a.spec not in ALLOWED:
        raise SystemExit(f"B2 allows only {ALLOWED} (4절 사양); AT6 skipped because Laya Q1=o1")
    seeds = _parse_seeds(a.seeds)
    lo, hi = (11, 50) if a.spec == "AT51" else (11, 30)
    if any(s < lo or s > hi for s in seeds):
        raise SystemExit(f"{a.spec} seeds must be in {lo}-{hi}")
    P, P_sha = load_frozen()
    rj_all = None
    if a.arm == "GP-RJ":
        rj_all = { (d["spec"], d["seed"]): d for d in json.loads(Path(a.rj_draws).read_text(encoding="utf-8"))["draws"] }
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sim = Sim(a.spec, eng=None, arm=a.arm, P=P, rj=None)
    for seed in seeds:
        rj = None
        if a.arm == "GP-RJ":
            rj = rj_all[(a.spec, seed)]
            sim.rj = rj
        run_one(a.spec, seed, a.arm, sim, out, P_sha, rj=rj)


if __name__ == "__main__":
    main()
