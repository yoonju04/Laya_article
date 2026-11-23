"""By-model hold-out for the small fine-tune (plan B). python -m experiments.laya_ft.ft_split ROWS_DIR OUT_DIR
Validation models = the N_VAL models with kept brake-state rows that come first by crc32("laya_ft_val|<model>")
(deterministic, decided before any training). No model has questions in both files. Writes train.jsonl / val.jsonl
(Laya format: state, questions, gold) + val_meta.jsonl + split.json."""
import gzip
import json
import sys
import zlib
from collections import Counter
from pathlib import Path

N_VAL = 6
SALT = "laya_ft_val"


def main(rd: Path, out: Path, fixed: Path | None = None):
    out.mkdir(parents=True, exist_ok=True)
    R = [json.loads(l) for l in gzip.open(rd / "rows.jsonl.gz", "rt")]
    assert all(r["meta"]["split"] == "train" for r in R)       # synthetic training models only
    models = sorted({r["meta"]["system"] for r in R})
    st_models = sorted({r["meta"]["system"] for r in R if r["meta"]["qtype"].startswith("state")})
    val = sorted(st_models, key=lambda m: zlib.crc32(f"{SALT}|{m}".encode()))[:N_VAL]
    if fixed:                     # keep the holdout models of an earlier split (before/after comparability)
        val = json.loads(Path(fixed).read_text())["val_models"]
    tr = [r for r in R if r["meta"]["system"] not in val]; va = [r for r in R if r["meta"]["system"] in val]
    assert not ({r["meta"]["system"] for r in tr} & {r["meta"]["system"] for r in va})
    for f, rows in (("train.jsonl", tr), ("val.jsonl", va)):
        (out / f).write_text("".join(json.dumps(dict(state=r["state"], questions=r["questions"], gold=r["gold"]),
                                                ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    (out / "val_meta.jsonl").write_text("".join(json.dumps(r["meta"]) + "\n" for r in va))
    (out / "train_meta.jsonl").write_text("".join(json.dumps(r["meta"]) + "\n" for r in tr))
    s = dict(rule=f"first {N_VAL} state-row models by crc32('{SALT}|model')" + (f"; fixed from {fixed}" if fixed else ""), val_models=val,
             n_train_chunked=sum(r["meta"].get("chunked", False) for r in tr), n_val_chunked=sum(r["meta"].get("chunked", False) for r in va),
             train_models=sorted({r["meta"]["system"] for r in tr}), n_train=len(tr), n_val=len(va),
             train_qtypes=dict(Counter(r["meta"]["qtype"] for r in tr)), val_qtypes=dict(Counter(r["meta"]["qtype"] for r in va)))
    (out / "split.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
