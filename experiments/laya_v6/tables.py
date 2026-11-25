"""Probability tables for the v6 GP-free direct-edit comparison (research/laya_v6_direct_edit_prereg.md).

Three tables with the SAME keys (spec, predicate, qid) and the SAME option order (the question's criteria order from
experiments.laya_v5.arch_questions); only the probabilities differ:
  UNIFORM : every valid option of every question equally likely (Q7 lower/higher 0.5/0.5 -> direction 50/50)
  BASE    : L0 = public Laya 0.4.17 multilingual checkpoint (no fine-tune) on the same 938 ARCH question rows
  S1      : L1 = the v5 S1 table results/laya_v5/arch_ab/s1_arch_table.jsonl (sha256 496c225c...)
Tables are built from question text + model output only. No simulation result or robustness enters any table.

  python -m experiments.laya_v6.tables uniform OUT.jsonl
  python -m experiments.laya_v6.tables from-preds Q_DIR PRED_DIR PREFIX SOURCE OUT.jsonl
      (PRED_DIR/PREFIX<family>.jsonl in the same row order as Q_DIR/<family>.jsonl; the v5 S1 table is reproduced
       byte-for-byte by `from-preds <s1_arch> <s1_arch> pred_ S1 OUT`)
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from ..laya_v5 import arch_questions as AQ

FAMILIES = ["F1_Q1", "F2_Q2", "F3_Q345", "F4_Q6", "F5_Q7", "F6_state"]
SPECS_ALL = ["AT6b", "AT6c", "CC4", "CC5"]      # same row set as the v5 S1 table (938 rows)
SOURCES = ("UNIFORM", "BASE", "S1")
EXPECTED_S1_SHA = "496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43"


def dumps(rows) -> str:
    return "".join(json.dumps(r) + "\n" for r in rows)


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def sha256_file(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def uniform_rows(specs=SPECS_ALL):
    """Rows in the same order as the S1 table (family-major, then question order)."""
    by_fam = {f: [] for f in FAMILIES}
    for spec in specs:
        for c, fam, qid, qd, _ctx in AQ.questions_for(spec):
            opts = list(qd["criteria"])
            by_fam[fam].append(dict(spec=spec, predicate=c["predicate"], qid=qid, family=fam, source="UNIFORM",
                                    probabilities={o: 1.0 / len(opts) for o in opts}))
    return [r for f in FAMILIES for r in by_fam[f]]


def rows_from_preds(q_dir, pred_dir, prefix, source):
    rows = []
    for fam in FAMILIES:
        qs = [json.loads(l)["meta"] for l in open(Path(q_dir) / f"{fam}.jsonl", encoding="utf-8")]
        ps = [json.loads(l) for l in open(Path(pred_dir) / f"{prefix}{fam}.jsonl", encoding="utf-8")]
        assert len(qs) == len(ps), (fam, len(qs), len(ps))
        for m, p in zip(qs, ps):
            assert m["qid"] == p["qid"], (fam, m["qid"], p["qid"])
            assert not p.get("truncated"), (fam, m["qid"], "truncated")
            rows.append(dict(spec=m["spec"], predicate=m["predicate"], qid=m["qid"], family=fam, source=source,
                             probabilities=p["probabilities"]))
    return rows


def load(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    srcs = {r["source"] for r in rows}
    assert len(srcs) == 1 and srcs <= set(SOURCES), srcs
    return rows, srcs.pop()


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if a[0] == "uniform":
        rows = uniform_rows()
        out = Path(a[1])
    elif a[0] == "from-preds":
        q_dir, pred_dir, prefix, source, out = a[1], a[2], a[3], a[4], Path(a[5])
        assert source in SOURCES
        rows = rows_from_preds(q_dir, pred_dir, prefix, source)
    else:
        raise SystemExit(__doc__)
    out.parent.mkdir(parents=True, exist_ok=True)
    s = dumps(rows)
    out.write_text(s)
    print(json.dumps(dict(path=str(out), n_rows=len(rows), sha256=sha256_text(s))))


if __name__ == "__main__":
    main()
