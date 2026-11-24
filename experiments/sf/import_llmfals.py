"""Convert B4 (LLM-Falsifier) per-evaluation logs into our campaign / per-eval schema, optionally replaying inputs
through OUR SUT (experiments.sf.arch, needs MATLAB) to check that the verdict holds in the common harness.

  python -m experiments.sf.import_llmfals --dir results/raw/pilot_llmfals --budget 48 --out results/raw/pilot \
         [--replay falsifying|all]

Budget accounting: every LLM-Falsifier iteration = one simulation (its loop evaluates exactly one sample per LLM
call; an LLM failure falls back to one uniform-random sample, flagged llm_fallback_random). Duplicates (same sample
at its 4-decimal precision) are simulated again by LLM-Falsifier and are counted against the budget, flagged.
A campaign is 'falsified' iff its own (RTAMT dense) robustness < 0; with --replay the replayed robustness from our
SUT is stored next to it (replay_robustness) and disagreements are counted."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np

from . import arch


def to_unit(spec, sample):
    lo = []; hi = []
    for name, l, h, n in arch.MODELS_I1[arch.SPECS[spec]["model"]]["signals"]:
        lo += [l] * n; hi += [h] * n
    lo, hi = np.array(lo), np.array(hi)
    return ((np.asarray(sample, float) - lo) / (hi - lo)).clip(0, 1)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--budget", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--replay", choices=["none", "falsifying", "all"], default="none")
    a = ap.parse_args(argv)
    suts = {}
    camps = []
    for p in sorted(a.dir.glob("*_B4_llmfals_s*.evals.jsonl")):
        m = re.match(r"(.+)_B4_llmfals_s(\d+)\.evals", p.stem)
        spec, seed = m.group(1), int(m.group(2))
        done = p.with_name(p.name.replace(".evals.jsonl", ".done"))
        if not done.exists():
            continue
        wall = float(done.read_text().split("=")[1].replace(",", "").strip())
        rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
        out_rows = []
        for r in rows:
            u = to_unit(spec, r["sample"])
            rr = dict(eval_idx=r["eval_idx"], x=u.tolist(), x_phys_flat=r["sample"], robustness=r["robustness"],
                      violation=r["robustness"] < 0, status="valid", duplicate=r.get("duplicate", False),
                      llm_fallback_random=r.get("llm_fallback_random"), input_tokens=r.get("input_tokens"),
                      output_tokens=r.get("output_tokens"), reasoning_tokens=r.get("reasoning_tokens"), call_s=r.get("call_s"),
                      benchmark="ARCH-COMP-FALS-Instance1", property=spec, method="B4_llmfals", seed=seed)
            if a.replay == "all" or (a.replay == "falsifying" and rr["violation"]):
                if spec not in suts:
                    suts[spec] = arch.ArchSUT(spec, eng=next(iter(suts.values())).eng if suts else None)
                rep = suts[spec].simulate(u)
                rr["replay_robustness"] = rep["robustness"]; rr["replay_violation"] = rep["violation"]
            out_rows.append(rr)
        od = a.out / spec
        od.mkdir(parents=True, exist_ok=True)
        with (od / f"B4_llmfals_s{seed}.jsonl").open("w") as f:
            for rr in out_rows:
                f.write(json.dumps(rr, default=float) + "\n")
        fals = [r for r in out_rows if r["violation"]]
        ttff = fals[0]["eval_idx"] if fals else None
        tok_in = sum(r["input_tokens"] or 0 for r in out_rows); tok_out = sum(r["output_tokens"] or 0 for r in out_rows)
        camps.append(dict(benchmark="ARCH-COMP-FALS-Instance1", property=spec, method="B4_llmfals", seed=seed, budget=a.budget,
                          outcome="falsified" if fals else "budget", ttff=ttff, best_rho=min(r["robustness"] for r in out_rows),
                          attempted=len(out_rows), valid=len(out_rows), invalid=0, duplicates=sum(bool(r["duplicate"]) for r in out_rows),
                          llm_fallback_random=sum(bool(r["llm_fallback_random"]) for r in out_rows),
                          sim_s=None, acq_s=round(sum(r["call_s"] or 0 for r in out_rows), 1), wall_s=wall,
                          llm_calls=len(out_rows), llm_tokens=tok_in + tok_out, llm_input_tokens=tok_in, llm_output_tokens=tok_out,
                          llm_cost_usd_est=round(tok_in / 1e6 * 0.25 + tok_out / 1e6 * 2.0, 4),
                          replay_checked=sum("replay_robustness" in r for r in out_rows),
                          replay_disagree=sum(("replay_violation" in r) and (r["replay_violation"] != r["violation"]) for r in out_rows),
                          replay_max_abs_diff=max([abs(r["replay_robustness"] - r["robustness"]) for r in out_rows if r.get("replay_robustness") is not None] or [None], key=lambda v: -1 if v is None else v),
                          config=dict(model="gpt-5-mini", reasoning="high", optimizer="LLMGB (MP4)", llm_history=10,
                                      output_time_selection="6 (AT) / 9 (CC)", critical_time=True, code="llm-falsifier@8a8ba19 + experiments/llmfals_sf.patch")))
    with (a.out / "campaigns_llmfals.jsonl").open("w") as f:
        for c in camps:
            f.write(json.dumps(c, default=float) + "\n")
    for c in camps:
        print(c["property"], c["seed"], c["outcome"], c["ttff"], round(c["best_rho"], 4), c["attempted"], c["llm_tokens"], c["replay_checked"], c["replay_disagree"])


if __name__ == "__main__":
    main()
