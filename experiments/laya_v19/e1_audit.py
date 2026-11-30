"""Laya v19 E1 tokenizer-only audit (box CPU, .venv-laya; no scoring, no labels).

Checks every planned state x every ordered option pair (and the base-option pairs used by the scoring-speed rule)
with the exact Laya sequence builder used by r3_score_server / v14 audit_tokens. Reports per encoder level:
truncated sequences, option collapse, 48-token option cap hits, max / mean sequence tokens and state tokens.

  /workspace/.venv-laya/bin/python -m experiments.laya_v19.e1_audit results/laya_v19/E1/e1_plan_texts.json --levels 4,5
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import laya
from laya.common import build_head, build_sequence

STATE_FILES = {4: "results/laya_v13/r2_inputs.json", 5: "results/laya_v14/r6_inputs_L5.json"}


def drop_chart_body(st: str) -> str:
    """Level "5C" (protocol E1.4 rule step 3): L5 summary with the CHART section reduced to its 'CHART <name>' line
    and its 'IO ...' line (Stateflow entries / transitions dropped). Everything before CHART is unchanged."""
    lines = st.split("\n")
    k = next(i for i, l in enumerate(lines) if l.startswith("CHART "))
    keep = lines[:k + 1] + [l for l in lines[k + 1:] if l.startswith("IO ")]
    assert len(keep) == k + 2, "expected exactly one IO line after CHART"
    return "\n".join(keep)


def summary_states(level) -> dict:
    lv = str(level)
    d = json.loads(Path(STATE_FILES[int(lv[0])]).read_text(encoding="utf-8"))
    if lv.startswith("5"):
        assert d["encoder_level"] == 5
    st = d["states"]
    if lv == "5C":
        st = {sp: drop_chart_body(s) for sp, s in st.items()}
    return st


def audit(ag, texts: dict, level: int, failed_cap=None, cap_fn=None) -> dict:
    tok, cfg = ag.tok, ag.cfg
    ML, HM = int(cfg["max_len"]), int(cfg["head_max_len"])
    states = summary_states(level)
    ins, base = texts["question"], texts["base_option"]
    seqs, sts = [], []
    n_tr = n_oc = n_c48 = pairs = 0
    tr_states = set()
    per_state = []
    for so in texts["states"]:
        st_text = states[so["spec"]] + so["parent_line"]
        sids = tok(st_text.replace(tok.mask_token, " "), add_special_tokens=False)["input_ids"]
        sts.append(len(sids))
        opts = list(so["options"])
        for o in opts + [base]:
            for lbl in (" A: ", " B: "):
                if len(tok(lbl + o, add_special_tokens=False)["input_ids"]) >= 48:
                    n_c48 += 1
        prs = [(i, j) for i in range(len(opts)) for j in range(len(opts)) if i != j]
        allo = opts + [base]
        b = len(opts)
        prs += [(i, b) for i in range(len(opts))] + [(b, i) for i in range(len(opts))]
        smax = 0; s_tr = 0
        for i, j in prs:
            q = ag._to_internal({"type": "choice", "instructions": ins, "criteria": {"A": allo[i], "B": allo[j]}})
            seq, _, os_, tr = build_sequence(tok, st_text, q, ML, HM, state_ids=sids, return_stats=True, return_truncation_stats=True)
            pairs += 1
            seqs.append(len(seq)); smax = max(smax, len(seq))
            if tr["truncated"] or tr["state_tokens_dropped"] > 0:
                n_tr += 1; s_tr += 1
            if os_["options_distinct"] < os_["options"] or os_["tokens_per_option"] is not None:
                n_oc += 1
        if s_tr:
            tr_states.add(so["sid"])
        per_state.append(dict(sid=so["sid"], state_tok=len(sids), max_seq=smax, truncated_pairs=s_tr))
    import statistics as S
    return dict(level=level, ML=ML, HM=HM, n_states=len(texts["states"]), pairs=pairs,
                summary_tokens_by_spec={sp: len(tok(s, add_special_tokens=False)["input_ids"]) for sp, s in states.items()},
                max_seq=max(seqs), mean_seq=round(S.mean(seqs), 1), max_state_tok=max(sts), mean_state_tok=round(S.mean(sts), 1),
                truncated_pairs=n_tr, truncated_states=len(tr_states), option_collapsed=n_oc, cap48=n_c48,
                per_state=per_state)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("texts")
    ap.add_argument("--levels", default="4,5")
    ap.add_argument("--out", default="results/laya_v19/E1/e1_token_audit.json")
    a = ap.parse_args()
    texts = json.loads(Path(a.texts).read_text(encoding="utf-8"))
    ag = laya.load("convaiinnovations/laya", subfolder="multilingual", device="cpu")
    res = [audit(ag, texts, l if l == "5C" else int(l)) for l in a.levels.split(",")]
    Path(a.out).write_text(json.dumps(dict(texts=a.texts, results=res), indent=1), encoding="utf-8")
    print(json.dumps([{k: v for k, v in r.items() if k != "per_state"} for r in res], indent=1))


if __name__ == "__main__":
    main()
