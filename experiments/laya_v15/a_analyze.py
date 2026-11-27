"""v15 part A analysis (box, no MATLAB). Reads the PC outputs copied under results/laya_v15/A and applies the
protocol's fixed rules. Usage: python -m experiments.laya_v15.a_analyze --root results/laya_v15/A --out <json>"""
from __future__ import annotations

import argparse
import json
import re
from math import comb
from pathlib import Path
from statistics import median

from . import a_common as C


def sign_test(pairs):
    """two-sided exact sign test on (variant, original); ties dropped. Returns (n_pos, n_neg, n_tie, p)."""
    pos = sum(v > o for v, o in pairs); neg = sum(v < o for v, o in pairs); tie = len(pairs) - pos - neg
    n = pos + neg
    if n == 0:
        return pos, neg, tie, 1.0
    k = min(pos, neg)
    p = min(1.0, 2 * sum(comb(n, i) for i in range(0, k + 1)) / 2 ** n)
    return pos, neg, tie, p


def verdict(r_llm, r_u, p):
    if r_llm is None or r_u is None:
        return "undetermined (missing)"
    if r_llm >= 2 * r_u and p < 0.05:
        return "memorisation signal"
    if r_llm <= 1.5 * r_u and p >= 0.05:
        return "no signal"
    return "undetermined"


def llmf_ttff_dir(d: Path, spec: str, seeds, require_done=True):
    out = {}
    for s in seeds:
        p = d / f"{spec}_B4_llmfals_s{s}.evals.jsonl"
        if not p.exists() or (require_done and not p.with_name(p.name.replace(".evals.jsonl", ".done")).exists()):
            continue
        rows = C.read_jsonl(p)
        out[s] = dict(ttff=C.ttff(rows), n=len(rows), cost=C.cost_of_rows(rows), calls=len(rows),
                      fallback=sum(bool(r.get("llm_fallback_random")) for r in rows),
                      call_s=sum(r.get("call_s") or 0 for r in rows))
    return out


def u_ttff(campaigns: Path, spec_key="property"):
    out = {}
    if campaigns.exists():
        for c in C.read_jsonl(campaigns):
            if c.get("arm") == "U":
                out[(c[spec_key], int(c["seed"]))] = int(c["ttff_censored101"])
    return out


def analyze(root: Path, b3: Path, v13: Path) -> dict:
    seeds = C.A_SEEDS
    orig = {b: llmf_ttff_dir(b3, b, seeds) for b in C.BASES}
    var = {sp: llmf_ttff_dir(root / "a1" / "raw", sp, seeds) for sp in C.A_SPECS}
    u0 = {}
    for b in C.BASES:
        u0.update(u_ttff(v13 / b.lower() / "campaigns.jsonl"))
    u1 = u_ttff(root / "a2" / "campaigns.jsonl")
    table, res = [], {}
    for v in C.VARIANTS:
        pairs, lo, lv, uo, uv = [], [], [], [], []
        for b in C.BASES:
            sp = C.variant(b, v)
            for s in seeds:
                o = orig[b].get(s); x = var[sp].get(s)
                row = dict(base=b, variant=sp, seed=s, llmf_orig=None if o is None else C.cens(o["ttff"]),
                           llmf_var=None if x is None else C.cens(x["ttff"]), u_orig=u0.get((b, s)),
                           u_var=u0.get((b, s)) if v == "ren" else u1.get((sp, s)))
                table.append(row)
                if row["llmf_orig"] is not None and row["llmf_var"] is not None:
                    pairs.append((row["llmf_var"], row["llmf_orig"])); lo.append(row["llmf_orig"]); lv.append(row["llmf_var"])
                if row["u_orig"] is not None and row["u_var"] is not None:
                    uo.append(row["u_orig"]); uv.append(row["u_var"])
        r_llm = median(lv) / median(lo) if lv else None
        r_u = 1.0 if v == "ren" else (median(uv) / median(uo) if uv else None)
        pos, neg, tie, p = sign_test(pairs)
        res[v] = dict(n_pairs=len(pairs), median_llmf_orig=median(lo) if lo else None, median_llmf_var=median(lv) if lv else None,
                      r_LLM=r_llm, n_u=len(uv), median_u_orig=median(uo) if uo else None, median_u_var=median(uv) if uv else None,
                      r_U=r_u, sign_test=dict(var_slower=pos, var_faster=neg, ties=tie, p_two_sided=p),
                      verdict=verdict(r_llm, r_u, p) if len(pairs) == 20 else f"incomplete ({len(pairs)}/20 pairs)",
                      verdict_if_partial=verdict(r_llm, r_u, p))
    cost = dict(campaigns=sum(len(v) for v in var.values()), calls=sum(x["calls"] for v in var.values() for x in v.values()),
                usd=round(sum(x["cost"] for v in var.values() for x in v.values()), 4),
                fallback_random=sum(x["fallback"] for v in var.values() for x in v.values()),
                api_wait_s=round(sum(x["call_s"] for v in var.values() for x in v.values()), 1))
    a0 = root / "a0" / "a0_summary.json"
    return dict(table=table, results=res, cost=cost, a0=json.loads(a0.read_text(encoding="utf-8")) if a0.exists() else None)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("results/laya_v15/A"))
    ap.add_argument("--b3", type=Path, default=Path("results/raw/v2_b3"))
    ap.add_argument("--v13", type=Path, default=Path("results/laya_v13/stage3"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    r = analyze(a.root, a.b3, a.v13)
    a.out.write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(json.dumps(r["results"], indent=1)); print(json.dumps(r["cost"]))


if __name__ == "__main__":
    main()
