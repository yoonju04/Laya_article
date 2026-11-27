"""v15 A0 transfer check + A1/A2 pre-flight identities (MATLAB, 1 engine, no API calls).

1. Replays every logged LLM-Falsifier input of results/raw/v2_b3 on AT6b / AT6c (218 inputs, seeds 1-24) through our
   SUT once and evaluates the SAME trace under the original spec, its _thr variant and its _ren variant
   (arch.robustness_from_trace; one simulation per input).
   - T(spec)            = share of seeds whose original first falsifying input is also falsifying (rho_thr < 0) on _thr.
   - replay TTFF (seed) = first position in the original input order with rho_thr < 0; None = not within the logged
                          sequence (the original campaign stopped at its first counterexample, so the replay is
                          censored at the original length n; reported as '>n').
   - identities checked on all 218: our rho(orig) vs LLM-F's own RTAMT rho (verdict + |diff|), rho(_ren) == rho(orig).
2. Pre-flight for A1 (protocol A1): 3 inputs per variant spec from results/raw/v2_contam_b3 (same LLM-F script and
   commit, run with that variant spec) -> LLM-F's own rho vs our SUT rho for the variant spec.
Outputs: <out>/a0_rows.jsonl, <out>/a0_preflight.jsonl, <out>/a0_summary.json."""
from __future__ import annotations

import argparse
import json
import math
import re
import time
from pathlib import Path

import numpy as np

from experiments.sf import arch
from experiments.sf.import_llmfals import to_unit

from . import a_common as C


def start_engine():
    import matlab.engine
    eng = matlab.engine.start_matlab("-nodesktop -nosplash")
    eng.cd(str(arch.MODELS), nargout=0)
    eng.addpath(str(arch.MATLAB_DIR), nargout=0)
    eng.warning("off", "all", nargout=0)
    return eng


def make_sim(eng):
    import matlab
    m = arch.MODELS_I1["AT"]

    def sim(spec_for_table, u):
        U = arch.input_table(spec_for_table, u)
        t, y = eng.arch_sim_i1(m["mdl"], float(m["T"]), matlab.double(U.tolist()), nargout=2)
        return t, y
    return sim


def rhos(t, y, specs):
    return {sp: float(arch.robustness_from_trace(sp, t, y)) for sp in specs}


def summarize(rows: list[dict]) -> dict:
    per_seed = {}
    for r in rows:
        per_seed.setdefault((r["base"], r["seed"]), []).append(r)
    seeds_out, T = [], {}
    for base in C.BASES:
        hits = n = 0
        for (b, s), rs in sorted(per_seed.items()):
            if b != base:
                continue
            rs = sorted(rs, key=lambda r: r["eval_idx"])
            orig_ttff = C.ttff(rs, "llmf_rho")
            ours_orig_ttff = C.ttff(rs, "rho_orig")
            rep = C.ttff(rs, "rho_thr")
            first = next((r for r in rs if r["eval_idx"] == orig_ttff), None)
            first_on_thr = None if first is None else bool(first["rho_thr"] < 0)
            if first is not None:
                n += 1
                hits += int(first_on_thr)
            seeds_out.append(dict(base=base, seed=s, n_logged=len(rs), orig_ttff=orig_ttff, ours_orig_ttff=ours_orig_ttff,
                                  replay_ttff_thr=rep, replay_censored_at=None if rep is not None else len(rs),
                                  first_cx_falsifies_thr=first_on_thr,
                                  first_cx_rho_thr=None if first is None else first["rho_thr"],
                                  in_A_seeds=s in C.A_SEEDS))
        T[base + "_thr"] = dict(hits=hits, n=n, T=(hits / n) if n else None)
    ident = dict(
        n=len(rows),
        verdict_disagree_orig=sum((r["llmf_rho"] < 0) != (r["rho_orig"] < 0) for r in rows),
        max_abs_diff_orig=max(abs(r["llmf_rho"] - r["rho_orig"]) for r in rows),
        ren_equal_orig=all(r["rho_ren"] == r["rho_orig"] for r in rows),
    )

    def band(t):
        if t is None:
            return None
        return "T>=0.7 (thr = difficulty reference only; memorisation judged on _ren)" if t >= 0.7 else (
            "T<=0.3 (thr can discriminate memorisation)" if t <= 0.3 else "0.3<T<0.7 (thr discriminates only partly)")
    pooled_h = sum(v["hits"] for v in T.values()); pooled_n = sum(v["n"] for v in T.values())
    return dict(T=T, T_pooled=dict(hits=pooled_h, n=pooled_n, T=pooled_h / pooled_n if pooled_n else None),
                interpretation={k: band(v["T"]) for k, v in T.items()}, per_seed=seeds_out, identities=ident)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--b3", type=Path, default=Path("results/raw/v2_b3"))
    ap.add_argument("--contam", type=Path, default=Path("results/raw/v2_contam_b3"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    a.out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    eng = start_engine()
    sim = make_sim(eng)
    rows = []
    with (a.out / "a0_rows.jsonl").open("w", encoding="utf-8") as f:
        for base in C.BASES:
            files = sorted(a.b3.glob(f"{base}_B4_llmfals_s*.evals.jsonl"), key=lambda p: int(re.search(r"_s(\d+)\.", p.name).group(1)))
            for p in files:
                seed = int(re.search(r"_s(\d+)\.", p.name).group(1))
                for r in C.read_jsonl(p):
                    u = to_unit(base, r["sample"])
                    t, y = sim(base, u)
                    rr = rhos(t, y, [base, base + "_thr", base + "_ren"])
                    row = dict(base=base, seed=seed, eval_idx=int(r["eval_idx"]), sample=r["sample"], llmf_rho=float(r["robustness"]),
                               rho_orig=rr[base], rho_thr=rr[base + "_thr"], rho_ren=rr[base + "_ren"])
                    assert all(math.isfinite(v) for v in rr.values()), row
                    rows.append(row)
                    f.write(json.dumps(row) + "\n"); f.flush()
    pre = []
    with (a.out / "a0_preflight.jsonl").open("w", encoding="utf-8") as f:
        for spec in C.A_SPECS:
            got = []
            for p in sorted(a.contam.glob(f"{spec}_B4_llmfals_s*.evals.jsonl"), key=lambda p: int(re.search(r"_s(\d+)\.", p.name).group(1))):
                for r in C.read_jsonl(p):
                    got.append((int(re.search(r"_s(\d+)\.", p.name).group(1)), r))
                    if len(got) == 3:
                        break
                if len(got) == 3:
                    break
            for seed, r in got:
                u = to_unit(spec, r["sample"])
                t, y = sim(spec, u)
                ours = float(arch.robustness_from_trace(spec, t, y))
                row = dict(spec=spec, src_seed=seed, eval_idx=int(r["eval_idx"]), llmf_rho=float(r["robustness"]), our_rho=ours,
                           abs_diff=abs(ours - float(r["robustness"])), verdict_equal=(ours < 0) == (float(r["robustness"]) < 0))
                pre.append(row)
                f.write(json.dumps(row) + "\n"); f.flush()
    summ = summarize(rows)
    summ["preflight"] = dict(n=len(pre), all_verdicts_equal=all(r["verdict_equal"] for r in pre),
                             max_abs_diff=max(r["abs_diff"] for r in pre) if pre else None,
                             pass_rule="verdict equal and |diff| < 1e-3 for all 12",
                             passed=bool(pre) and len(pre) == 12 and all(r["verdict_equal"] and r["abs_diff"] < 1e-3 for r in pre))
    summ["wall_s"] = round(time.time() - t0, 1)
    (a.out / "a0_summary.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print(json.dumps(dict(T=summ["T"], T_pooled=summ["T_pooled"], identities=summ["identities"], preflight=summ["preflight"])), flush=True)
    eng.quit()


if __name__ == "__main__":
    main()
