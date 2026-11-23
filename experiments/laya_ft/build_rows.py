"""Batch 1 -> Laya training rows (one row per question; numbers in the encoding rounded to NUMBER_SIG significant digits) (research/laya_ft_rows.md). Run in /workspace/.venv-laya:
  python -m experiments.laya_ft.build_rows LABEL_DIR STATE_DIR CORPUS_DIR OUT_DIR
Row = {state, questions, gold, meta}: state = compact spec header + compressed model encoding (encode.py, lowest drop
level that fits); questions = Q1-Q7 (questions.render) + brake-state questions (state_rows; unmeasurable excluded);
gold = per-option weights. Margins / robustness / simulation results appear only in gold.
Every question is checked with the REAL Laya multilingual tokenizer and the package's own build_head / build_sequence /
make_item: instruction not cut by the head budget, no option capped, options distinct, state not truncated
(state_tokens_dropped == 0), state phrase present in the decoded head. A row with any failing question is rejected
(rejected.jsonl.gz with reasons), never truncated."""
from __future__ import annotations

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from laya.common import _encode_question_text, build_head, build_sequence, render_options
from laya.router import Router
from laya.train import encode_state, items_from_rows, make_item

from . import encode as E
from . import questions as QR
from .generator import INPUT_RANGES, N_CP
from .state_labels import Q_BRAKING, Q_POST, Q_RANK

NUMBER_SIG = 4
PHRASE = {"state_braking": "while braking", "state_post_release": "after brake release", "state_rank_braking": "while braking"}
CRIT = {"no effect": "no effect: changing the throttle does not change the margin",
        "small effect": "small effect: the margin changes a little",
        "large effect": "large effect: the margin changes a lot",
        "throttle": "the driver throttle moves the margin more", "brake": "the brake pedal moves the margin more",
        "neither": "neither pedal change moves the margin"}


def state_question(r, stl, pred_text, role):
    g = QR.goal(stl, pred_text, role)
    t = {"state_braking": Q_BRAKING, "state_post_release": Q_POST, "state_rank_braking": Q_RANK}[r["question_type"]]
    return dict(type="choice", instructions=f"{g} {t.format(p=pred_text)}", criteria={o: CRIT[o] for o in r["options"]})


def head_intact(tok, q, ids, st):
    """True iff build_head kept the whole instruction and every option untouched."""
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
    rows, rejected, stats, why_c = [], [], Counter(), Counter()
    for lab in labs:
        sysn, spec, pred = lab["system"], lab["spec"], lab["predicate"]
        M = models[sysn]
        qs, gold = QR.render(lab, lab["stl"], lab["predicate_text"], lab["T"])
        qtype = {k: k.split(".")[1] for k in qs}
        for r in srows.get((sysn, spec, pred), []):
            k = f"{pred}.{r['question_type']}"
            qs[k] = state_question(r, lab["stl"], lab["predicate_text"], lab["role"])
            gold[k] = {"probabilities": {o: float(w) for o, w in zip(r["options"], r["weights"])}}
            qtype[k] = r["question_type"]
        ins_names = [M["nodes"]["throttle_in"], M["nodes"]["brake_in"]]
        hdr = E.compact_header(lab["stl"], (0, lab["T"]), lab["output"],
                               [(n, lo, hi, k) for n, (lo, hi), k in zip(ins_names, INPUT_RANGES, N_CP)], lab["T"])
        mdl = str(corpus / "accepted" / f"{sysn}.mdl")
        for k, qd in qs.items():                      # one Laya row per question: its own state room
            q = ag._to_internal(qd)
            ids, markers, st = build_head(tok, q, HM)
            room = ML - len(ids) - 1
            enc = E.encode(mdl, targets=None, rename="keep", header=hdr, count_tokens=count, budget=room,
                           number_sig=NUMBER_SIG)
            state = hdr + enc.text
            sids = encode_state(tok, state, ML)
            why = []
            if not head_intact(tok, q, ids, st):
                why.append("head cut (instruction or option shortened)")
            if qtype[k] in PHRASE and PHRASE[qtype[k]] not in tok.decode(ids).lower():
                why.append("state phrase missing from head")
            _, _, tr = build_sequence(tok, state, q, ML, HM, state_ids=sids, return_truncation_stats=True)
            if tr["truncated"] or len(sids) < count(state):
                why.append("state truncated (does not fit at drop level 5)")
            item, reason = make_item(tok, q, list(gold[k]["probabilities"].values()), sids, HM, ML)
            if item is None:
                why.append(reason)
            meta = dict(system=sysn, spec=spec, predicate=pred, qid=k, qtype=qtype[k], split=M["split"],
                        parity=M["parity"], slots=lab["slots"], pi_variant=M.get("pi_variant"),
                        interlock=M["interlock"] is not None, enc_level=enc.level, state_tokens=len(sids), room=room,
                        head_tokens=len(ids))
            stats[f"total:{qtype[k]}"] += 1
            if why:
                rejected.append(dict(meta, reasons=why)); why_c.update(f"{qtype[k]}:{w}" for w in why)
                continue
            rows.append(dict(state=state, questions={k: qd}, gold={k: gold[k]}, meta=meta))
            stats[f"kept:{qtype[k]}"] += 1
    with gzip.open(out / "rows.jsonl.gz", "wt", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / "rejected.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rejected))
    items, skipped = items_from_rows(tok, [dict(state=r["state"], questions=r["questions"], gold=r["gold"]) for r in rows], ML, HM)
    stats = dict(stats)
    stats.update(reject_reasons=dict(why_c), laya_items=len(items), laya_skipped=dict(skipped),
                 state_tokens_max=max((r["meta"]["state_tokens"] for r in rows), default=None),
                 enc_levels=dict(Counter(r["meta"]["enc_level"] for r in rows)), max_len=ML, head_max_len=HM)
    (out / "stats.json").write_text(json.dumps(stats, indent=1, default=str))
    print(json.dumps(stats, indent=1, default=str))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:5]))
