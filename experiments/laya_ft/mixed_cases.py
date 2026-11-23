"""Mixed-case small fine-tune (user t461u, 2026-11-23). Existing 50 batch-1 models, existing labels, existing split
(6 holdout models). PRE-REGISTERED here, before any training:

SELECTION (training split only; unit = complete pair = same model+spec+predicate, braking row + after-release row):
  R1 every differing pair (gold top-1 differs; 19 clear + 13 tie-only, tie-only flagged).
  R2 cross-car contrast, minority side of each cruise cell, all pairs:
       cruise=yes & after-release top-1 'large effect';  cruise=no & after-release top-1 'no effect'.
  R3 cross-car contrast, majority side, <=1 pair per model (distinct models over questions), pair chosen by
       crc32("mixed|system|spec|predicate") smallest:  cruise=yes & after-release 'no effect';
       cruise=no & after-release 'large effect'.
  The 284 model combinations are only a selection device: the training set is the SET of selected pairs (each row
  once). Order in the file: pairs sorted by crc32 key, rows braking then after-release (pair-adjacent).
  Model input = existing rows (structure / spec / state phrase) unchanged; no sim measurement or label in the input.
TRAINING (match diag bd02b56): base multilingual ckpt, package default LR/loss/seed, micro_batch 4 (2 pairs),
  grad_accum 1, pair-block shuffle, calib_frac 0, total optimizer updates as close as possible to the diag's 640
  (16 updates x 40 epochs): epochs = round(640 / ceil(rows/4)).
BASELINES on the 25 holdout pairs (tie in a majority count -> larger effect, same rule as gold):
  A  state-phrase majority from the 32 diag pairs (braking 'no effect', after-release 'small effect').
  B  state-phrase majority from all plan-B train state rows ('no effect' / 'no effect').
  C  majority per (state x cruise yes/no) cell from the mixed training set; empty cell -> that state's majority in the
     same set; both empty -> 'no effect'.  C_full = same rule on all plan-B train state rows (sensitivity).
PASS (development stage, both must hold, holdout 6 models / 25 pairs):
  P1 differing 18 pairs: both-right > A (6) and > C and > C_full.
  P2 same-answer 7 pairs: answered-differently <= 1 (both-right always reported).
Reported also: after-release-only top-1, 14 clear-difference pairs, model-weighted mean of per-model both-right rate.
Old diag numbers reuse its saved predictions (no retrain). Holdout results never change selection or criteria.
usage: python -m experiments.laya_ft.mixed_cases prepare OUTDIR
"""
import json, sys, zlib
from collections import Counter, defaultdict
from pathlib import Path
from .ft_metrics import gold_answer
from .state_baseline import load, pair_index, pclass, gv, majority, QB, QP, OPT

DIAG_UPDATES = 640


def key_hash(k):
    return zlib.crc32(("mixed|%s|%s|%s" % k).encode())


def stl_of(r):
    ins = list(r["questions"].values())[0]["instructions"]
    return ins.split("Condition ", 1)[1].split(" of the SPEC")[0]


def select():
    rows, meta = load("train"); P = pair_index(meta)
    info = {}
    for k, v in P.items():
        gb, gp = gv(rows[v[QB]]), gv(rows[v[QP]])
        info[k] = dict(cls=pclass(gb, gp), b=gold_answer(QB, gb), p=gold_answer(QP, gp), cruise=meta[v[QP]]["cruise"],
                       interlock=meta[v[QP]]["interlock"], pi=meta[v[QP]]["pi_variant"], stl=stl_of(rows[v[QP]]))
    why = defaultdict(list)
    for k, x in info.items():
        if "diff" in x["cls"]:
            why[k].append("R1 differing" + (" (tie-only)" if x["cls"] == "tie-only diff" else ""))
        if (x["cruise"] and x["p"] == "large effect") or (not x["cruise"] and x["p"] == "no effect"):
            why[k].append("R2 contrast minority (%s)" % ("cruise+large" if x["cruise"] else "no-cruise+none"))
    for cell in ((True, "no effect"), (False, "large effect")):
        by_model = defaultdict(list)
        for k, x in info.items():
            if (x["cruise"], x["p"]) == cell:
                by_model[k[0]].append(k)
        for m, ks in by_model.items():
            why[min(ks, key=key_hash)].append("R3 contrast majority (%s)" % ("cruise+none" if cell[0] else "no-cruise+large"))
    sel = sorted(why, key=key_hash)
    return rows, meta, P, info, sel, why


def baseline_answers(rows, meta, sel_keys=None, P=None):
    """majority per state, and per (state, cruise) with fallback."""
    if sel_keys is not None:
        items = [(q, meta[P[k][q]]["cruise"], gold_answer(q, gv(rows[P[k][q]]))) for k in sel_keys for q in (QB, QP)]
    else:
        items = [(m["qtype"], m["cruise"], gold_answer(m["qtype"], gv(r))) for r, m in zip(rows, meta) if m["qtype"] in (QB, QP)]
    st = {q: majority([a for qq, c, a in items if qq == q]) for q in (QB, QP)}
    cell, counts = {}, {}
    for q in (QB, QP):
        for c in (True, False):
            A = [a for qq, cc, a in items if qq == q and cc == c]
            counts["%s|cruise=%s" % (q, c)] = dict(Counter(A))
            cell["%s|cruise=%s" % (q, c)] = majority(A) if A else (st[q] if st[q] else "no effect")
    return st, cell, counts


def reserved_models():
    s = json.load(open("results/laya_ft/labels_batch1_v2_1/splits.json"))["split"]
    batch1 = {json.loads(l)["system"] for l in open("/workspace/laya-ft-shared/ft_b1_v2/train_meta.jsonl")} | \
             {json.loads(l)["system"] for l in open("/workspace/laya-ft-shared/ft_b1_v2/val_meta.jsonl")}
    return sorted(m for m, v in s.items() if v == "heldout" and m not in batch1), len(batch1)


def prepare(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    rows, meta, P, info, sel, why = select()
    with open(out / "train.jsonl", "w") as f, open(out / "train_meta.jsonl", "w") as fm:
        for k in sel:
            for q in (QB, QP):
                r = rows[P[k][q]]
                f.write(json.dumps(dict(state=r["state"], questions=r["questions"], gold=r["gold"]), ensure_ascii=False) + "\n")
                fm.write(json.dumps(dict(meta[P[k][q]], selection=why[k], pair_class=info[k]["cls"])) + "\n")
    n_rows = 2 * len(sel); upe = -(-n_rows // 4); epochs = round(DIAG_UPDATES / upe)
    st, cell, counts = baseline_answers(rows, meta, sel, P)
    st_full, cell_full, counts_full = baseline_answers(rows, meta)
    res, nb1 = reserved_models()
    # contrast-model records: spec form / output signal per cell
    contrast = defaultdict(list)
    for k in sel:
        x = info[k]
        if any(w.startswith(("R2", "R3")) for w in why[k]):
            contrast["cruise=%s|after=%s" % (x["cruise"], x["p"])].append(dict(pair="%s %s %s" % k, stl=x["stl"], braking=x["b"],
                                                                         interlock=x["interlock"], pi=x["pi"], cls=x["cls"]))
    cls = Counter(info[k]["cls"] for k in sel)
    rep = dict(
        selection=dict(unique_pairs=len(sel), unique_models=len({k[0] for k in sel}), rows=n_rows, pair_classes=dict(cls),
                       answer_combos={"%s/%s" % c: n for c, n in Counter((info[k]["b"], info[k]["p"]) for k in sel).items()},
                       by_rule={r: sum(any(w.startswith(r) for w in why[k]) for k in sel) for r in ("R1", "R2", "R3")},
                       rule_overlap=sum(len({w[:2] for w in why[k]}) > 1 for k in sel),
                       cruise_models=len({k[0] for k in sel if info[k]["cruise"]}), interlock_models=len({k[0] for k in sel if info[k]["interlock"]}),
                       interlock_pairs=sum(info[k]["interlock"] for k in sel), pi_models=dict(Counter(info[k]["pi"] for k in {kk[0]: kk for kk in sel}.values())),
                       train_split_pool=dict(pairs=len(P), models=len({k[0] for k in P}))),
        diag_reference=dict(pairs=32, rows=64, models=12, updates=DIAG_UPDATES, epochs=40),
        training=dict(rows=n_rows, updates_per_epoch=upe, epochs=epochs, total_updates=upe * epochs),
        baselines=dict(A={QB: "no effect", QP: "small effect"}, B=st_full, C_cells=cell, C_counts=counts,
                       C_full_cells=cell_full, C_full_counts=counts_full, C_state_fallback=st),
        contrast_cases=contrast,
        reserved_final_confirmation=dict(rule="labels_batch1_v2_1/splits.json 'heldout' models (382-model corpus) not among the 50 batch-1 models; never evaluated in this stage",
                                         models=res, n=len(res)))
    (out / "selection.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("selection", "training", "baselines")}, indent=1))
    print("reserved", len(res), "contrast cells", {k: len(v) for k, v in contrast.items()})
    return rep


if __name__ == "__main__":
    prepare(sys.argv[2])
