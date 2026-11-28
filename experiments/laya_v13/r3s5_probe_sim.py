"""Part b of the R3-s5 diagnosis: simulate every regenerated candidate of the sampled steps (PC, .venv-bench, 1 MATLAB engine).
Resumable: appends one row per sim to --out (jsonl); skips (spec, seed, round, cand) already present. Not charged to Stage 3."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from experiments.laya_v6 import direct_edit as DE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args()
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    inp = json.loads(Path(a.inputs).read_text(encoding="utf-8"))
    out = Path(a.out)
    done = set()
    if out.exists():
        for l in out.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                done.add((r["spec"], r["seed"], r["round"], r["cand"]))
    suts: dict[str, DE.TraceSUT] = {}
    n_new = 0
    t0 = time.time()
    with out.open("a", encoding="utf-8") as f:
        for s in inp["steps"]:
            for c in s["cands"]:
                key = (s["spec"], s["seed"], s["round"], c["cand"])
                if key in done:
                    continue
                if s["spec"] not in suts:
                    suts[s["spec"]] = DE.TraceSUT(s["spec"]) if not suts else DE.TraceSUT(s["spec"], eng=next(iter(suts.values())).eng)
                sut = suts[s["spec"]]
                sut.traces = []
                r = sut(np.asarray(c["u"], float))
                row = dict(spec=s["spec"], seed=s["seed"], round=s["round"], sample_pos=s["sample_pos"], cand=c["cand"],
                           is_chosen=bool(c["cand"] == s["chosen_cand"]), robustness=r["robustness"], status=r["status"],
                           margins=r["margins"], sim_s=round(float(r["sim_s"]), 3), error=r["error"])
                f.write(json.dumps(row) + "\n"); f.flush()
                n_new += 1
                if n_new % 25 == 0:
                    print(f"{n_new} sims, {time.time() - t0:.0f}s", flush=True)
    print(f"done: {n_new} new sims in {time.time() - t0:.0f}s", flush=True)
    for s in suts.values():
        try:
            s.eng.quit()
        except Exception:  # noqa: BLE001
            pass
        break


if __name__ == "__main__":
    main()
