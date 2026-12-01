"""Laya first-shot zero-shot (exploratory, user t603u): read-only inventory of Pool A (campaign initial Sobol-12 pools).

Scans every committed campaign log (results/**/*.jsonl, excluding smoke/test folders) for evaluations 1..12 that are
initial-design points (cand_source "init", or round 0 with no parent). A pool = (spec, the 12 inputs in order); arms /
versions with the same (spec, 12 inputs) are merged (identical points). A pool is usable only if all 12 points have a
valid recorded rho in at least one log; otherwise it is excluded (counted, with reason). Edited points never enter.
Also checks each pool against methods_v2.init_design(d, seed) (Sobol 9100+seed). Forbidden specs are skipped.
Writes results/laya_fs/pool_a_inventory.json.

  python -m experiments.laya_fs.inventory
"""
from __future__ import annotations

import collections
import glob
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(".")
OUT = ROOT / "results" / "laya_fs"
SKIP_DIRS = ("R2_smoke", "A3_smoke", "smoke", "/test", "results/laya_ft/")   # laya_ft = S1 synthetic (virtual-model) labels, never pooled (t604u)
RANDOM_ARMS = ("B0_random",)   # pure uniform-random baseline arm (runner_v2: uniform [0,1]^d after the shared init)
CHUNK = 12


def forbidden(spec):
    sys.path.insert(0, str(ROOT))
    from experiments.laya_v17 import refuse_spec
    try:
        refuse_spec(spec); return False
    except ValueError:
        return True


def is_init(r):
    if r.get("cand_source") == "init":
        return True
    return r.get("round") == 0 and r.get("parent_eval_idx") is None and r.get("cand_source") in (None, "init", "sobol_init")


def random_pools():
    """Pool A-R: parentless points of pure uniform-random baseline runs (arm B0_random), evaluations 13..96 cut into 7
    consecutive chunks of 12 (13-24, ..., 85-96; 97-100 dropped). A chunk is usable only if all 12 points are recorded
    with a valid rho (runs stop at the first rho<0, so the chunk holding a CE is usually truncated -> excluded). Runs
    with identical inputs (v2_pilot repeats v2_main for seeds 1-3) are merged by input hash and counted once."""
    seen = {}
    for f in sorted(glob.glob("results/raw/**/*.jsonl", recursive=True)):
        if any(s in f for s in SKIP_DIRS):
            continue
        with open(f, encoding="utf-8") as fh:
            first = fh.readline()
        if not first.strip():
            continue
        r0 = json.loads(first)
        if r0.get("method") not in RANDOM_ARMS or "eval_idx" not in r0 or "x" not in r0:
            continue
        spec = r0.get("property")
        if spec is None or forbidden(spec):
            continue
        rows = [json.loads(l) for l in open(f, encoding="utf-8")]
        for c in range(7):
            lo = 12 + CHUNK * c + 1
            ch = [r for r in rows if lo <= int(r["eval_idx"]) < lo + CHUNK]
            if not ch:          # run already stopped before this chunk: no pool exists here
                break
            assert all(r.get("selected_by") == "random" for r in ch), f
            xs = [np.round(np.asarray(r["x"], float), 12).tolist() for r in ch]
            rho = [r.get("robustness") if r.get("status") == "valid" else None for r in ch]
            key = (spec, hashlib.sha256(json.dumps(xs).encode()).hexdigest()[:16])
            usable = len(ch) == CHUNK and all(v is not None for v in rho)
            if key in seen:
                seen[key]["logs"].append(f)
                continue
            seen[key] = dict(spec=spec, seed=int(r0["seed"]), chunk=c, evals=[lo, lo + CHUNK - 1], usable=usable,
                             excluded_reason=None if usable else "run stopped inside chunk (%d of 12 recorded)" % len(ch),
                             n_ce=sum(v is not None and v < 0 for v in rho), x=xs if usable else None,
                             rho=rho if usable else None, logs=[f])
    return sorted(seen.values(), key=lambda r: (r["spec"], r["seed"], r["chunk"]))


def main():
    from scipy.stats import qmc
    pools = {}
    excluded = collections.Counter()
    n_logs = 0
    for f in sorted(glob.glob("results/**/*.jsonl", recursive=True)):
        if any(s in f for s in SKIP_DIRS):
            continue
        rows = []
        try:
            with open(f, encoding="utf-8") as fh:
                for i, line in enumerate(fh):
                    if i >= 14:
                        break
                    rows.append(json.loads(line))
        except Exception:  # noqa: BLE001
            continue
        if not rows or "eval_idx" not in rows[0] or "x" not in rows[0]:
            continue
        spec = rows[0].get("property") or rows[0].get("spec")
        seed = rows[0].get("seed")
        if spec is None or seed is None:
            continue
        init = [r for r in rows if is_init(r) and 1 <= int(r["eval_idx"]) <= 12]
        if not init:
            continue
        n_logs += 1
        if forbidden(spec):
            excluded["forbidden spec (skipped)"] += 1
            continue
        init.sort(key=lambda r: int(r["eval_idx"]))
        xs = [np.round(np.asarray(r["x"], float), 12).tolist() for r in init]
        k = (spec, int(seed))
        arm = rows[0].get("arm") or rows[0].get("cond") or Path(f).parent.name
        p = pools.setdefault(k, dict(spec=spec, seed=int(seed), logs=[], arms=set(), x=None, rho=None, complete=False,
                                     x_mismatch=False))
        p["logs"].append(f); p["arms"].add(str(arm))
        rho = [r.get("robustness") if r.get("status") == "valid" else None for r in init]
        if p["rho"] is not None and p["x"] is not None and xs[:min(len(xs), len(p["x"]))] == p["x"][:min(len(xs), len(p["x"]))]:
            for a_, b_ in zip(rho, p["rho"]):
                if a_ is not None and b_ is not None:
                    p.setdefault("max_drho", 0.0)
                    p["max_drho"] = max(p["max_drho"], abs(a_ - b_))
        complete = len(init) == 12 and all(v is not None for v in rho)
        if p["x"] is None or (complete and not p["complete"]):
            if p["x"] is not None and xs[:len(p["x"])] != p["x"][:len(xs)]:
                p["x_mismatch"] = True
            p["x"], p["rho"], p["complete"] = xs, rho, complete
        elif xs[:min(len(xs), len(p["x"]))] != p["x"][:min(len(xs), len(p["x"]))]:
            p["x_mismatch"] = True
    out = []
    for (spec, seed), p in sorted(pools.items()):
        d = len(p["x"][0])
        sob = np.round(qmc.Sobol(d, scramble=True, seed=9100 + seed).random(16)[:12], 12).tolist()
        reason = None
        if p["x_mismatch"]:
            reason = "different initial inputs for the same (spec, seed)"
        elif not p["complete"]:
            n = len(p["rho"])
            reason = "falsified or stopped inside init (only %d of 12 recorded)" % n if n < 12 else "invalid rho in init"
        ce_in_init = any(v is not None and v < 0 for v in (p["rho"] or []))
        out.append(dict(spec=spec, seed=seed, d=d, usable=reason is None, excluded_reason=reason, n_logs=len(p["logs"]),
                        arms=sorted(p["arms"]), matches_sobol_9100=(p["x"] == sob[:len(p["x"])]),
                        n_recorded=len(p["rho"]), any_rho_negative=ce_in_init, max_abs_drho_across_logs=p.get("max_drho"),
                        n_ce=sum(v is not None and v < 0 for v in (p["rho"] or [])),
                        x=p["x"] if reason is None else None, rho=p["rho"] if reason is None else None,
                        logs=p["logs"]))
    rand = random_pools()
    OUT.mkdir(parents=True, exist_ok=True)
    summ = collections.defaultdict(lambda: collections.Counter())
    for r in out:
        summ[r["spec"]]["usable" if r["usable"] else "excluded"] += 1
        if r["usable"] and r["n_ce"]:
            summ[r["spec"]]["usable_with_ce"] += 1
        if not r["usable"]:
            summ[r["spec"]]["excl: " + r["excluded_reason"].split(" (")[0]] += 1
        if not r["matches_sobol_9100"]:
            summ[r["spec"]]["not_sobol9100"] += 1
    rsum = collections.defaultdict(lambda: collections.Counter())
    for r in rand:
        rsum[r["spec"]]["usable" if r["usable"] else "excluded"] += 1
        if r["usable"] and r["n_ce"]:
            rsum[r["spec"]]["usable_with_ce"] += 1
    raw = json.dumps(dict(n_logs_with_init=n_logs, random_pools_per_spec={k: dict(v) for k, v in rsum.items()},
                          random_pools=rand, skipped=dict(excluded), per_spec={k: dict(v) for k, v in summ.items()},
                          pools=out), indent=0).encode("utf-8")
    (OUT / "pool_a_inventory.json").write_bytes(raw)
    print(json.dumps(dict(random_pools_per_spec={k: dict(v) for k, v in rsum.items()}), indent=1))
    print(json.dumps(dict(n_logs_with_init=n_logs, skipped=dict(excluded), per_spec={k: dict(v) for k, v in summ.items()},
                          sha256=hashlib.sha256(raw).hexdigest()), indent=1))


if __name__ == "__main__":
    main()
