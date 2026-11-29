"""v16-A selection sims (PC, MATLAB, 1 engine per process, no API). Protocol §2.
--part cx     : the 48 v2_b3 first counterexamples (AT6b/AT6c seeds 1-24) -> R, S8, S20 per trace.
--part sobol --shard k --nshards n : Sobol points i with i % n == k.
Every trace is also checked: formula rho == arch.robustness_from_trace for AT6b, AT6c, AT6b_thr, AT6c_thr (|diff| <= 1e-9).
Output: <out>/cx.jsonl or <out>/sobol_<k>of<n>.jsonl (+ .done)."""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import numpy as np

from experiments.sf import arch
from experiments.sf import stl_arch as S
from experiments.sf.import_llmfals import to_unit
from experiments.laya_v15 import a_common as C15

from . import a_common as C

CHECK = {"AT6b": (8.0, 3000.0, 50.0), "AT6c": (20.0, 3000.0, 65.0), "AT6b_thr": (8.0, 2900.0, 48.0), "AT6c_thr": (20.0, 2900.0, 62.0)}


def features(t, y):
    T = arch.MODELS_I1["AT"]["T"]
    tg = np.round(np.arange(0.0, T + S.DT / 2, S.DT), 6)
    t = np.asarray(t, float).ravel(); y = np.asarray(y, float)
    _, keep = np.unique(t[::-1], return_index=True)
    keep = len(t) - 1 - keep
    t, y = t[keep], y[keep]
    lin = np.column_stack([np.interp(tg, t, y[:, k]) for k in range(y.shape[1])])
    v, w = lin[:, 0], lin[:, 1]
    f = dict(R=float(-S.G(-w, 0, 30)[0]), S8=float(-S.G(-v, 0, 8)[0]), S20=float(-S.G(-v, 0, 20)[0]))
    chk = {}
    for sp, (tv, W, V) in CHECK.items():
        ref = float(arch.robustness_from_trace(sp, np.asarray(t), np.asarray(y)))
        mine = C.rho(f["R"], f["S8"] if tv == 8.0 else f["S20"], W, V)
        chk[sp] = abs(ref - mine)
        if not abs(ref - mine) <= 1e-9 * max(1.0, abs(ref)):
            raise SystemExit(f"formula mismatch {sp}: ref {ref} vs {mine}")
    f["max_check_diff"] = max(chk.values())
    return f


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=["cx", "sobol"], required=True)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--b3", type=Path, default=Path("results/raw/v2_b3"))
    ap.add_argument("--out", type=Path, default=Path("results/laya_v16/A/select"))
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    a.out.mkdir(parents=True, exist_ok=True)
    from experiments.laya_v15.a0_transfer import start_engine, make_sim
    eng = start_engine(); sim = make_sim(eng)
    t0 = time.time()
    if a.part == "cx":
        outp = a.out / "cx.jsonl"
        with outp.open("w", encoding="utf-8") as f:
            for base in C.BASES:
                for seed in range(1, 25):
                    rows = C15.read_jsonl(a.b3 / f"{base}_B4_llmfals_s{seed}.evals.jsonl")
                    first = next((r for r in rows if r["robustness"] < 0), None)
                    if first is None:
                        f.write(json.dumps(dict(base=base, seed=seed, missing=True)) + "\n"); continue
                    u = to_unit(base, first["sample"])
                    t, y = sim(base, u)
                    ft = features(t, y)
                    rho_o = float(arch.robustness_from_trace(base, t, y))
                    f.write(json.dumps(dict(base=base, seed=seed, eval_idx=int(first["eval_idx"]), llmf_rho=float(first["robustness"]),
                                            rho_orig=rho_o, **ft)) + "\n"); f.flush()
    else:
        U = C.sobol_points()
        outp = a.out / f"sobol_{a.shard}of{a.nshards}.jsonl"
        done_idx = set()
        if outp.exists():
            done_idx = {json.loads(l)["i"] for l in outp.read_text(encoding="utf-8").splitlines() if l.strip()}
        with outp.open("a", encoding="utf-8") as f:
            for i in range(a.shard, len(U), a.nshards):
                if i in done_idx:
                    continue
                t, y = sim("AT6b", U[i])
                f.write(json.dumps(dict(i=i, **features(t, y))) + "\n"); f.flush()
    outp.with_suffix(".done").write_text(f"wall_s={time.time() - t0:.1f}", encoding="utf-8")
    eng.quit()


if __name__ == "__main__":
    main()
