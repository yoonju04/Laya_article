"""Laya v21 tokenizer-only audit of the 17 family questions (box CPU, .venv-laya; no scoring, no labels).

/workspace/.venv-laya/bin/python -m experiments.laya_v21.family_audit results/laya_v21/dev/dev_prompts.json
Checks every state x block {on, off} x question with the exact laya build_sequence: truncated sequences, state tokens
dropped, option collapse. Rule (as v19 E1.3/E1.4): any truncation = stop and report (no improvised cut).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import laya
from laya.common import build_sequence

from . import families as F

ROOT = Path(__file__).resolve().parents[2]


def main():
    src = Path(sys.argv[1]); out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_name("family_token_audit.json")
    d = json.loads(src.read_text(encoding="utf-8"))
    summ = json.loads((ROOT / "results/laya_v19/E1/states_5C.json").read_text(encoding="utf-8"))["states"]
    ag = laya.load("convaiinnovations/laya", subfolder="multilingual", device="cpu")
    tok, ML, HM = ag.tok, int(ag.cfg["max_len"]), int(ag.cfg["head_max_len"])
    qs = {k: ag._to_internal(v) for k, v in F.questions().items()}
    res = {}
    for block in (True, False):
        n = tr = oc = 0; mx = 0
        for s in d["states"]:
            st = F.state_text(summ[s["spec"]], s["parent_line"], block)
            sids = tok(st.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
            for qid, q in qs.items():
                seq, _, os_, t = build_sequence(tok, st, q, ML, HM, state_ids=sids, return_stats=True,
                                                return_truncation_stats=True)
                n += 1; mx = max(mx, len(seq))
                tr += bool(t["truncated"] or t["state_tokens_dropped"] > 0)
                oc += os_["options_distinct"] < os_["options"]
        res["on" if block else "off"] = dict(sequences=n, max_seq=mx, truncated=tr, option_collapsed=oc)
    out.write_text(json.dumps(dict(src=str(src), ML=ML, HM=HM, results=res), indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
