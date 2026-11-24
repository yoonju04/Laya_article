"""S1 data split (user t463u/t464u/t465u): 6 per-family Laya fine-tunes on the EXISTING plan-B rows v2 split
(/workspace/laya-ft-shared/ft_b1_v2: train 3,216 rows, val 703 rows = 6 holdout models). Rows are not changed.
Families: F1 = Q1, F2 = Q2, F3 = Q3/Q4/Q5, F4 = Q6, F5 = Q7, F6 = state (state_braking, state_post_release,
state_rank_braking). Every train row goes to exactly one family.
Order: F1-F5 keep the plan-B file order (the package shuffles per epoch as in S0). F6 is written in blocks of 2:
complete (braking, post-release) pairs of the same model+spec+predicate first-class blocks; remaining single rows
(unpaired braking / post rows and all pedal-ranking rows) paired two-by-two in file order (a trailing single at the end);
the PC trainer replaces the per-epoch item shuffle by a shuffle of these blocks (pair-preserving, as diag bd02b56).
usage: python -m experiments.laya_v5.s1_prepare SRC_DIR OUT_DIR"""
import json, sys
from pathlib import Path

FAMILIES = {"F1_Q1": ("Q1",), "F2_Q2": ("Q2",), "F3_Q345": ("Q3", "Q4", "Q5"), "F4_Q6": ("Q6",), "F5_Q7": ("Q7",),
            "F6_state": ("state_braking", "state_post_release", "state_rank_braking")}
FAM_OF = {q: f for f, qs in FAMILIES.items() for q in qs}


def rd(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def state_blocks(idx, meta):
    key = lambda i: (meta[i]["system"], meta[i]["spec"], meta[i]["predicate"])
    b = {key(i): i for i in idx if meta[i]["qtype"] == "state_braking"}
    p = {key(i): i for i in idx if meta[i]["qtype"] == "state_post_release"}
    pairs = [[b[k], p[k]] for k in b if k in p]
    used = {i for pr in pairs for i in pr}
    singles = [i for i in idx if i not in used]
    blocks = pairs + [singles[j:j + 2] for j in range(0, len(singles), 2)]
    return [i for blk in blocks for i in blk], len(pairs), len(singles)


def main(src, out):
    src, out = Path(src), Path(out)
    tr, trm, va, vam = rd(src / "train.jsonl"), rd(src / "train_meta.jsonl"), rd(src / "val.jsonl"), rd(src / "val_meta.jsonl")
    rep = {}
    for f, qs in FAMILIES.items():
        d = out / f; d.mkdir(parents=True, exist_ok=True)
        ti = [i for i, m in enumerate(trm) if m["qtype"] in qs]
        info = {}
        if f == "F6_state":
            ti, npairs, nsing = state_blocks(ti, trm); info = dict(complete_pairs=npairs, single_rows=nsing)
        vi = [i for i, m in enumerate(vam) if m["qtype"] in qs]
        for name, rows, idx in (("train", tr, ti), ("val", va, vi)):
            (d / f"{name}.jsonl").write_text("".join(json.dumps(rows[i], ensure_ascii=False) + "\n" for i in idx), encoding="utf-8")
        (d / "val_index.json").write_text(json.dumps(vi))
        rep[f] = dict(train_rows=len(ti), val_rows=len(vi), **info)
    assert sum(r["train_rows"] for r in rep.values()) == len(tr) and sum(r["val_rows"] for r in rep.values()) == len(va)
    (out / "families.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
