"""Tokenizer-only 0-truncation audit (identical checks to v13 pc_stage1_score.py) for v14 inputs. CPU, no scoring.

Usage: python -m experiments.laya_v14.audit_tokens results/laya_v14/r6_inputs_L5.json [more.json ...]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import laya
from laya.common import build_head, build_sequence


def audit(ag, path: str) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    tok, cfg = ag.tok, ag.cfg
    ML, HM = int(cfg["max_len"]), int(cfg["head_max_len"])
    ins = data["instruction"]
    st_tok = {sp: len(tok(s, add_special_tokens=False)["input_ids"]) for sp, s in data["states"].items()}
    max_st = max_hd = max_sq = n_tr = n_oc = n_c48 = pairs = 0
    max_opt = 0
    for so in data["steps"]:
        st_text = data["states"][so["spec"]] + so["parent_line"]
        sids = tok(st_text.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
        max_st = max(max_st, len(sids))
        cands = so["valid_cands"]
        for c in cands:
            for lbl in (" A: ", " B: "):
                L = len(tok(lbl + c["text"], add_special_tokens=False)["input_ids"])
                max_opt = max(max_opt, L)
                if L >= 48:
                    n_c48 += 1
        n = len(cands)
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                pairs += 1
                q = ag._to_internal({"type": "choice", "instructions": ins, "criteria": {"A": cands[i]["text"], "B": cands[j]["text"]}})
                h, _, _ = build_head(tok, q, HM)
                seq, _, os_, tr = build_sequence(tok, st_text, q, ML, HM, state_ids=sids, return_stats=True, return_truncation_stats=True)
                max_hd = max(max_hd, len(h)); max_sq = max(max_sq, len(seq))
                if tr["truncated"] or tr["state_tokens_dropped"] > 0:
                    n_tr += 1
                if os_["options_distinct"] < os_["options"] or os_["tokens_per_option"] is not None:
                    n_oc += 1
    return dict(file=path, encoder_level=data.get("encoder_level"), summary_tokens_by_spec=st_tok, steps=len(data["steps"]),
                pairs=pairs, max_st=max_st, max_hd=max_hd, max_sq=max_sq, ML=ML, HM=HM, max_option_tok=max_opt,
                trunc=n_tr, oc=n_oc, cap48=n_c48)


if __name__ == "__main__":
    ag = laya.load("convaiinnovations/laya", subfolder="multilingual", device="cpu")
    res = [audit(ag, p) for p in sys.argv[1:]]
    print(json.dumps(res, indent=1))
