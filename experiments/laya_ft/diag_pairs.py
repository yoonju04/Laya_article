"""Diagnostic (NOT a performance claim): can Laya fit the braking-vs-release differing pairs it was trained on?
  python -m experiments.laya_ft.diag_pairs prepare ROWS_V2_DIR SPLIT_DIR OUT_DIR   (pairs + pre-checks, real tokenizer)
Pairs = (system, spec, predicate) with both state_braking and state_post_release rows kept and different gold answers
(committed answer rule, ft_metrics.gold_answer). Train pairs from the plan-B train models, holdout pairs from the 6
holdout models. Files: pairs_train.jsonl (rows in pair order: braking, post, braking, post, ...), pairs_holdout.jsonl,
*_meta.jsonl, precheck.json."""
import gzip
import json
import sys
from pathlib import Path

from .ft_metrics import gold_answer


def pairs(rows):
    R = {(r["meta"]["system"], r["meta"]["spec"], r["meta"]["predicate"], r["meta"]["qtype"]): r for r in rows}
    out = []
    for k in sorted(R):
        if k[3] != "state_braking" or k[:3] + ("state_post_release",) not in R:
            continue
        b, p = R[k], R[k[:3] + ("state_post_release",)]
        gb = gold_answer("state_braking", list(b["gold"].values())[0]["probabilities"])
        gp = gold_answer("state_post_release", list(p["gold"].values())[0]["probabilities"])
        if gb != gp:
            out.append((b, p))
    return out


def precheck(prs):
    from laya.common import build_sequence, render_options
    from laya.router import Router
    from laya.train import encode_state, items_from_rows
    ag = Router().load("multilingual"); tok, cfg = ag.tok, ag.cfg
    ML, HM = cfg["max_len"], cfg["head_max_len"]
    res = dict(n_pairs=len(prs), same_state=0, ids_differ=0, diff_only_in_head=0, phrase_ok=0, not_truncated=0,
               option_order_ok=0, target_ok=0, examples=[])
    for b, p in prs:
        ok_pair = True
        if b["state"] == p["state"]:
            res["same_state"] += 1
        seqs, items = [], []
        for r, phrase in ((b, "while braking"), (p, "after brake release")):
            k = list(r["questions"])[0]
            q = ag._to_internal(r["questions"][k])
            sids = encode_state(tok, r["state"], ML)
            ids, markers, tr = build_sequence(tok, r["state"], q, ML, HM, state_ids=sids, return_truncation_stats=True)
            seqs.append((ids, markers, len(ids) - len(sids) - 1, tok.decode(ids[:len(ids) - len(sids) - 1])))
            res["phrase_ok"] += phrase in seqs[-1][3].lower()
            res["not_truncated"] += not tr["truncated"]
            # option order: gold keys == criteria keys == internal crit keys == rendered options
            gk = list(r["gold"][k]["probabilities"]); ck = list(r["questions"][k]["criteria"]); ik = list(q["crit"])
            res["option_order_ok"] += gk == ck == ik == ["no effect", "small effect", "large effect"] and \
                all(o.startswith(c) for o, c in zip(render_options(q), ck))
            it, sk = items_from_rows(tok, [dict(state=r["state"], questions=r["questions"], gold=r["gold"])], ML, HM)
            tgt = [r["gold"][k]["probabilities"][o] for o in ck]
            res["target_ok"] += (len(it) == 1 and max(abs(a - c / sum(tgt)) for a, c in zip(it[0]["target"], tgt)) < 1e-9)
        (i1, m1, h1, t1), (i2, m2, h2, t2) = seqs
        n = min(len(i1), len(i2))
        diff = [j for j in range(n) if i1[j] != i2[j]] + ([n] if len(i1) != len(i2) else [])
        res["ids_differ"] += bool(diff)
        # after the first difference, the rest must be the head tail + identical state
        res["diff_only_in_head"] += bool(diff) and i1[h1:] == i2[h2:]
        if len(res["examples"]) < 2:
            j = diff[0]
            res["examples"].append(dict(system=b["meta"]["system"], spec=b["meta"]["spec"], predicate=b["meta"]["predicate"],
                                        first_diff_token=j, head_len=[h1, h2], seq_len=[len(i1), len(i2)],
                                        braking_tokens=tok.decode(i1[j - 3:j + 6]), post_tokens=tok.decode(i2[j - 3:j + 8]),
                                        gold_braking=b["gold"][list(b["gold"])[0]]["probabilities"],
                                        gold_post=p["gold"][list(p["gold"])[0]]["probabilities"]))
    return res


def main(rd, sd, out):
    rd, sd, out = Path(rd), Path(sd), Path(out); out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in gzip.open(rd / "rows.jsonl.gz", "rt")]
    val = set(json.loads((sd / "split.json").read_text())["val_models"])
    allp = pairs(rows)
    tr = [x for x in allp if x[0]["meta"]["system"] not in val]; ho = [x for x in allp if x[0]["meta"]["system"] in val]
    for name, prs in (("train", tr), ("holdout", ho)):
        rr = [r for pr in prs for r in pr]
        (out / f"pairs_{name}.jsonl").write_text("".join(json.dumps(dict(state=r["state"], questions=r["questions"], gold=r["gold"]),
                                                                   ensure_ascii=False) + "\n" for r in rr), encoding="utf-8")
        (out / f"pairs_{name}_meta.jsonl").write_text("".join(json.dumps(r["meta"]) + "\n" for r in rr))
    pc = dict(train=precheck(tr), holdout=precheck(ho))
    # scoring rule check: tie cases among pair golds
    ties = [list(r["gold"].values())[0]["probabilities"] for pr in tr + ho for r in pr
            if sorted(list(r["gold"].values())[0]["probabilities"].values())[-1] == sorted(list(r["gold"].values())[0]["probabilities"].values())[-2]]
    pc["gold_ties"] = dict(n=len(ties), examples=ties[:4], answers=[gold_answer("state_post_release", t) for t in ties[:4]])
    (out / "precheck.json").write_text(json.dumps(pc, indent=1))
    print(json.dumps(pc, indent=1))


if __name__ == "__main__":
    assert sys.argv[1] == "prepare"
    main(*sys.argv[2:5])
