"""Batch 1 -> Laya training rows, v2 (research/laya_ft_rows.md). Run in /workspace/.venv-laya:
  python -m experiments.laya_ft.build_rows LABEL_DIR STATE_DIR CORPUS_DIR OUT_DIR
One Laya row per question. State = compact spec header + compressed model encoding (encode.py; lowest drop level that
fits the question's own room; numbers rounded to NUMBER_SIG significant digits). Question text = questions.py (ONE
renderer for training and evaluation; v2 short Goal prefix, the STL is only in the state header).
If even L5 does not fit: io-repeat chunks + input-path visibility rule (chunk_path.py); only the first chunk with the
full path becomes a row. Every candidate state is checked with the REAL Laya tokenizer / build_head / build_sequence /
make_item (instruction and options intact, state phrase present, state not truncated); failures are rejected, never
truncated. gen.jsonl.gz records every generated question with its status."""
from __future__ import annotations

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from laya.common import _encode_question_text, build_head, build_sequence, render_options
from laya.router import Router
from laya.train import encode_state, items_from_rows, make_item

from . import chunk_path as CP
from . import encode as E
from . import questions as QR
from .generator import INPUT_RANGES, N_CP

NUMBER_SIG = 4
SIZE_BUCKETS = ((0, 55, "S <=55 blocks"), (56, 65, "M 56-65"), (66, 75, "L 66-75"), (76, 10**9, "XL >=76"))


def bucket(n):
    return next(b for lo, hi, b in SIZE_BUCKETS if lo <= n <= hi)


def head_intact(tok, q, ids, st):
    ins = len(_encode_question_text(tok, "%s question: %s" % (q["t"], str(q["ins"]).replace(tok.mask_token, " ")),
                                    add_special_tokens=False))
    opts = [len(_encode_question_text(tok, " " + o.replace(tok.mask_token, " "), add_special_tokens=False))
            for o in render_options(q)]
    return st["tokens_per_option"] is None and max(opts) <= 48 and len(ids) == 1 + ins + 1 + sum(o + 1 for o in opts) + 1


def main(ld: Path, sd: Path, corpus: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    ag = Router().load("multilingual"); tok, cfg = ag.tok, ag.cfg
    ML, HM = cfg["max_len"], cfg["head_max_len"]
    count = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
    labs = [json.loads(l) for l in gzip.open(ld / "labels.jsonl.gz", "rt")]
    srows = defaultdict(list)
    for r in map(json.loads, gzip.open(sd / "state_rows.jsonl.gz", "rt")):
        srows[(r["system"], r["spec"], r["predicate"])].append(r)
    models = json.loads((sd / "models.json").read_text())["models"]
    nblk = {r["model"]: r["n_blocks"] for r in map(json.loads, open(corpus / "scores.jsonl"))}
    rows, gen = [], []
    encs = {}
    for lab in labs:
        sysn, spec, pred = lab["system"], lab["spec"], lab["predicate"]
        M = models[sysn]
        mdl = str(corpus / "accepted" / f"{sysn}.mdl")
        if sysn not in encs:
            encs[sysn] = dict(l0=E.encode(mdl, level=0).text,
                              l5=E.encode(mdl, level=5, number_sig=NUMBER_SIG).text)
            encs[sysn]["l5_tokens"] = count(encs[sysn]["l5"])
        qs, gold = QR.render(lab, lab["stl"], lab["predicate_text"], lab["T"])
        qtype = {k: k.split(".")[1] for k in qs}
        for r in srows.get((sysn, spec, pred), []):
            k = f"{pred}.{r['question_type']}"
            qs[k] = QR.render_state_question(r["question_type"], r["options"], lab["stl"], lab["predicate_text"], lab["role"])
            gold[k] = {"probabilities": {o: float(w) for o, w in zip(r["options"], r["weights"])}}
            qtype[k] = r["question_type"]
        ins_names = [M["nodes"]["throttle_in"], M["nodes"]["brake_in"]]
        hdr = E.compact_header(lab["stl"], (0, lab["T"]), lab["output"],
                               [(n, lo, hi, k) for n, (lo, hi), k in zip(ins_names, INPUT_RANGES, N_CP)], lab["T"])
        extra = ([M["interlock"]["relop"], M["nodes"]["driver"]] if M["interlock"] else []) + \
                ([M["nodes"]["engine_in"], M["nodes"]["cmd"]] if M["nodes"]["cmd"] else [])
        for k, qd in qs.items():
            q = ag._to_internal(qd)
            ids, markers, st = build_head(tok, q, HM)
            room = ML - len(ids) - 1
            meta = dict(system=sysn, spec=spec, predicate=pred, qid=k, qtype=qtype[k], split=M["split"],
                        parity=M["parity"], slots=lab["slots"], pi_variant=M.get("pi_variant"),
                        interlock=M["interlock"] is not None, cruise=M["nodes"]["cmd"] is not None,
                        throttle_name=ins_names[0], brake_name=ins_names[1], n_blocks=nblk[sysn],
                        size_bucket=bucket(nblk[sysn]), l5_tokens=encs[sysn]["l5_tokens"], head_tokens=len(ids),
                        room=room, goal_style=QR.GOAL_STYLE)
            target = list(gold[k]["probabilities"].values())

            def check(state):
                why = []
                if not head_intact(tok, q, ids, st):
                    why.append("head cut (instruction or option shortened)")
                if qtype[k] in QR.STATE_PHRASE and QR.STATE_PHRASE[qtype[k]] not in tok.decode(ids).lower():
                    why.append("state phrase missing from head")
                sids = encode_state(tok, state, ML)
                _, _, tr = build_sequence(tok, state, q, ML, HM, state_ids=sids, return_truncation_stats=True)
                if tr["truncated"] or len(sids) < count(state):
                    why.append("state truncated")
                item, reason = make_item(tok, q, target, sids, HM, ML)
                if item is None:
                    why.append(reason)
                return why, len(sids)

            enc = E.encode(mdl, rename="keep", header=hdr, count_tokens=count, budget=room, number_sig=NUMBER_SIG)
            state = hdr + enc.text
            why, ntok = check(state)
            if not why:
                rows.append(dict(state=state, questions={k: qd}, gold={k: gold[k]}, meta=dict(meta, enc_level=enc.level,
                            state_tokens=ntok, chunked=False)))
                gen.append(dict(meta, status="fit", enc_level=enc.level)); continue
            if why != ["state truncated"]:
                gen.append(dict(meta, status="rejected", reasons=why)); continue
            # chunking fallback with the path-visibility rule
            sig = k.split(".")[2] if qtype[k] in ("Q2", "Q3", "Q4", "Q5", "Q6", "Q7") else None
            R, info = CP.required(encs[sysn]["l0"], qtype[k], sig, lab["output"], ins_names, extra)
            chunks = CP.io_chunks(encs[sysn]["l5"], count, room, hdr)
            if R is None:
                gen.append(dict(meta, status="chunk_no_path", n_chunks=len(chunks))); continue
            vis = [CP.visibility(c, R) for c in chunks]
            best = "full" if "full" in vis else "partial" if "partial" in vis else "none"
            rec = dict(meta, n_chunks=len(chunks), chunk_vis=vis, n_required=len(R))
            if best != "full":
                gen.append(dict(rec, status=f"chunk_{best}")); continue
            j = vis.index("full"); cstate = hdr + chunks[j]
            why, ntok = check(cstate)
            if why:
                gen.append(dict(rec, status="chunk_full_rejected", reasons=why)); continue
            rows.append(dict(state=cstate, questions={k: qd}, gold={k: gold[k]},
                             meta=dict(meta, enc_level=5, state_tokens=ntok, chunked=True, chunk_index=j,
                                       n_chunks=len(chunks), required_ids=sorted(R))))
            gen.append(dict(rec, status="chunk_full", chunk_index=j))
    with gzip.open(out / "rows.jsonl.gz", "wt", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with gzip.open(out / "gen.jsonl.gz", "wt", encoding="utf-8") as fh:
        for g in gen:
            fh.write(json.dumps(g) + "\n")
    items, skipped = items_from_rows(tok, [dict(state=r["state"], questions=r["questions"], gold=r["gold"]) for r in rows], ML, HM)
    s = dict(rows=len(rows), generated=len(gen), status=dict(Counter(g["status"] for g in gen)), laya_items=len(items),
             laya_skipped=dict(skipped), max_len=ML, head_max_len=HM, goal_style=QR.GOAL_STYLE)
    (out / "build.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:5]))
