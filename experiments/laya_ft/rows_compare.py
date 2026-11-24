"""Before (rows v1) / after (rows v2) table: generated vs entering training, by size bucket, question type, state
question, train/holdout (holdout = the 6 fixed plan-B validation models). python -m experiments.laya_ft.rows_compare V1 V2 SPLIT CORPUS OUT_MD"""
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from .build_rows import bucket

QT = ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "state_braking", "state_post_release", "state_rank_braking"]
QN = {"state_braking": "while braking", "state_post_release": "after release", "state_rank_braking": "brake-only ranking (while braking)"}


def main(v1, v2, split, corpus, outp):
    v1, v2 = Path(v1), Path(v2)
    nb = {r["model"]: r["n_blocks"] for r in map(json.loads, open(Path(corpus) / "scores.jsonl"))}
    val = set(json.loads(Path(split).read_text())["val_models"])
    old_kept = [json.loads(l)["meta"] for l in gzip.open(v1 / "rows.jsonl.gz", "rt")]
    old_rej = [json.loads(l) for l in gzip.open(v1 / "rejected.jsonl.gz", "rt")]
    gen = [json.loads(l) for l in gzip.open(v2 / "gen.jsonl.gz", "rt")]
    B = {}
    for tag, gen_l, kept_l in (("before", old_kept + old_rej, old_kept),
                               ("after", gen, [g for g in gen if g["status"] in ("fit", "chunk_full")])):
        def key_sets(l):
            c = Counter()
            for m in l:
                b = bucket(nb[m["system"]]); q = m["qtype"]; sp = "holdout" if m["system"] in val else "train"
                for k in (("bucket", b), ("qtype", q), ("split", sp), ("all", "all")):
                    c[k] += 1
                if tag == "after" and m.get("status") == "chunk_full":
                    for k in (("bucket", b), ("qtype", q), ("split", sp), ("all", "all")):
                        c[("chunk",) + k] += 1
            return c
        B[tag] = (key_sets(gen_l), key_sets(kept_l))
    models = {}
    for tag, l in (("before", old_kept), ("after", [g for g in gen if g["status"] in ("fit", "chunk_full")])):
        models[tag] = Counter(bucket(nb[s]) for s in {m["system"] for m in l})
    allm = Counter(bucket(nb[s]) for s in {g["system"] for g in gen})
    L = ["| group | generated | before (v1 Goal, no chunk) | after Goal only (fit) | + full-path chunks | after total |", "|---|---|---|---|---|---|"]
    def row(k, label):
        g = B["after"][0][k]; a = B["before"][1][k]; b = B["after"][1][k]; c = B["after"][1][("chunk",) + k]
        L.append(f"| {label} | {g} | {a} ({a / g:.0%}) | {b - c} ({(b - c) / g:.0%}) | {c} | {b} ({b / g:.0%}) |")
    row(("all", "all"), "**all**")
    for lo in ("S <=55 blocks", "M 56-65", "L 66-75", "XL >=76"):
        row(("bucket", lo), f"size {lo} (models kept before→after: {models['before'][lo]}→{models['after'][lo]} of {allm[lo]})")
    for q in QT:
        row(("qtype", q), QN.get(q, q))
    for s in ("train", "holdout"):
        row(("split", s), f"{s} models")
    chunk_ct = Counter(g["status"] for g in gen if g["status"].startswith("chunk"))
    L += ["", "Chunk path visibility (questions whose state did not fit even at L5): " + ", ".join(f"{k} {v}" for k, v in sorted(chunk_ct.items()))]
    cq = Counter((g["qtype"], g["status"]) for g in gen if g["status"].startswith("chunk"))
    L += ["", "| question | chunked | full (kept) | partial (excluded) | none | no_path |", "|---|---|---|---|---|---|"]
    for q in QT:
        n = sum(v for (qq, _), v in cq.items() if qq == q)
        if n:
            L.append(f"| {QN.get(q, q)} | {n} | {cq[(q, 'chunk_full')]} | {cq[(q, 'chunk_partial')]} | {cq[(q, 'chunk_none')]} | {cq[(q, 'chunk_no_path')]} |")
    Path(outp).write_text("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main(*sys.argv[1:6])
