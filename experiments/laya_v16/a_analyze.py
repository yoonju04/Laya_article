"""v16-A analysis (box, no MATLAB): v15 A judgement rules applied to _thr2 (protocol §4).
Usage: python -m experiments.laya_v16.a_analyze --root results/laya_v16/A --out <json>"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median

from experiments.laya_v15 import a_common as C15
from experiments.laya_v15.a_analyze import llmf_ttff_dir, sign_test, u_ttff, verdict

from . import a_common as C

READING = {"memorisation signal": "답 재사용 암기", "no signal": "이름 뜻으로 추론"}


def analyze(root: Path, b3: Path, v13: Path) -> dict:
    seeds = C.SEEDS
    orig = {b: llmf_ttff_dir(b3, b, seeds) for b in C.BASES}
    var = {sp: llmf_ttff_dir(root / "llmf" / "raw", sp, seeds) for sp in C.SPECS}
    u0 = {}
    for b in C.BASES:
        u0.update(u_ttff(v13 / b.lower() / "campaigns.jsonl"))
    u1 = u_ttff(root / "u" / "campaigns.jsonl")
    rep = {}
    imp = root / "llmf" / "imported" / "campaigns_llmfals.jsonl"
    if imp.exists():
        for c in C15.read_jsonl(imp):
            rep[(c["property"], int(c["seed"]))] = dict(checked=c["replay_checked"], disagree=c["replay_disagree"])
    table, pairs, lo, lv, uo, uv = [], [], [], [], [], []
    for b in C.BASES:
        sp = b + "_thr2"
        for s in seeds:
            o = orig[b].get(s); x = var[sp].get(s)
            row = dict(base=b, variant=sp, seed=s, llmf_orig=None if o is None else C15.cens(o["ttff"]),
                       llmf_var=None if x is None else C15.cens(x["ttff"]), u_orig=u0.get((b, s)), u_var=u1.get((sp, s)),
                       replay=rep.get((sp, s)))
            table.append(row)
            if row["llmf_orig"] is not None and row["llmf_var"] is not None:
                pairs.append((row["llmf_var"], row["llmf_orig"])); lo.append(row["llmf_orig"]); lv.append(row["llmf_var"])
            if row["u_orig"] is not None and row["u_var"] is not None:
                uo.append(row["u_orig"]); uv.append(row["u_var"])
    r_llm = median(lv) / median(lo) if lv else None
    r_u = median(uv) / median(uo) if uv else None
    pos, neg, tie, p = sign_test(pairs)
    upos, uneg, utie, up = sign_test([(r["u_var"], r["u_orig"]) for r in table if r["u_var"] is not None and r["u_orig"] is not None])
    v = verdict(r_llm, r_u, p)
    complete = len(pairs) == 20 and len(uv) == 20
    res = dict(n_pairs=len(pairs), n_u=len(uv), median_llmf_orig=median(lo) if lo else None, median_llmf_var=median(lv) if lv else None,
               r_LLM=r_llm, median_u_orig=median(uo) if uo else None, median_u_var=median(uv) if uv else None, r_U=r_u,
               sign_test=dict(var_slower=pos, var_faster=neg, ties=tie, p_two_sided=p),
               u_sign_test_descriptive=dict(var_slower=upos, var_faster=uneg, ties=utie, p_two_sided=up),
               verdict=v if complete else f"incomplete ({len(pairs)}/20 LLM-F pairs, {len(uv)}/20 U)", verdict_if_partial=v,
               reading=READING.get(v, "undetermined") if complete else None,
               replay_disagree_total=sum((r["replay"] or {}).get("disagree", 0) for r in table))
    per_spec = {}
    for b in C.BASES:
        rs = [r for r in table if r["base"] == b and r["llmf_var"] is not None]
        per_spec[b] = dict(n=len(rs), med_llmf_orig=median([r["llmf_orig"] for r in rs]) if rs else None,
                           med_llmf_var=median([r["llmf_var"] for r in rs]) if rs else None)
    cost = dict(campaigns=sum(len(x) for x in var.values()), calls=sum(y["calls"] for x in var.values() for y in x.values()),
                usd=round(sum(y["cost"] for x in var.values() for y in x.values()), 4),
                fallback_random=sum(y["fallback"] for x in var.values() for y in x.values()))
    return dict(table=table, results=res, per_spec=per_spec, cost=cost)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("results/laya_v16/A"))
    ap.add_argument("--b3", type=Path, default=Path("results/raw/v2_b3"))
    ap.add_argument("--v13", type=Path, default=Path("results/laya_v13/stage3"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    r = analyze(a.root, a.b3, a.v13)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(r["results"], indent=1, ensure_ascii=False)); print(json.dumps(r["per_spec"])); print(json.dumps(r["cost"]))


if __name__ == "__main__":
    main()
