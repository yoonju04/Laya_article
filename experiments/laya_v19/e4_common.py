"""v19 E4 shared pieces (pure python + numpy; no laya import, no GPU, no simulation).

E4 evaluates R7a (E1 prompts at level 5C, all ordered pairs, order-symmetrised, chunk 1) on the 120 validation oracle
states (seeds 6-10) and on the 101 A3 direct-search states, plus the t584u auxiliary R3-5C row on the validation states.
Candidate rho1 / V2 values are read ONLY by e4_analyze.py, never by the scorer (the scorer imports only the prompt
builders below).

Prompt texts
  R7a (val)  : states_5C[spec] + labels.json parent_line (PARENT line + SEARCH STATE block; exactly the training format)
  R7a (A3)   : states_5C[spec] + format_parent_line + situation_block (search record from the logged campaign, atom
               summary from the A3 parent re-simulation; rule A = full no-gain list)  [v19 deviations [13a] 3.]
  R3-5C (val): states_5C[spec] + R3's own PARENT line with the PARENT RESULT line (taken from r3_eval_s6_10.jsonl), no
               SEARCH STATE block (protocol E4 addendum, t584u)
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

from experiments.laya_v19 import e1_text as T

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "results"
V19 = R / "laya_v19"
BASE_OPTION = T.BASE_OPTION
QUESTION = T.QUESTION


def _lit(v):
    return ast.literal_eval(v) if isinstance(v, str) else v


def load_states_5c(root: Path = ROOT) -> dict:
    d = json.loads((root / "results/laya_v19/E1/states_5C.json").read_text(encoding="utf-8"))
    assert d["level"] == "5C" and d["question"] == QUESTION and d["base_option"] == BASE_OPTION
    return d["states"]


def val_states(root: Path = ROOT) -> list[dict]:
    """The 120 E2 validation states (v9 OR-BEST seeds 6-10): sid, spec, cand_ids, options, parent_line (E1 block incl.)."""
    d = json.loads((root / "results/laya_v19/E2/labels.json").read_text(encoding="utf-8"))
    assert d["level"] == "5C" and d["question"] == QUESTION
    out = [dict(sid=s["sid"], set="e2_val", spec=s["spec"], cand_ids=list(s["cand_ids"]), options=list(s["options"]),
                parent_line=s["parent_line"]) for s in d["states"] if s["split"] == "val"]
    assert len(out) == 120, len(out)
    return out


def a3_states(a3_dir: Path | None = None, root: Path = ROOT) -> list[dict]:
    """The 101 A3 states with E1 prompts (needs A3_DONE and the per-state simulation results)."""
    a3d = a3_dir or (root / "results/laya_v19/A3")
    if not (a3d / "A3_DONE").exists():
        raise SystemExit("A3 not finished (no A3_DONE); refusing")
    out = []
    for st in json.loads((a3d / "a3_states.json").read_text(encoding="utf-8"))["states"]:
        res = json.loads((a3d / "states" / f"{int(st['idx']):04d}.json").read_text(encoding="utf-8"))
        assert res["sid"] == st["sid"] and res["parent_check"]["match"], st["sid"]
        rec, atom, delta = _lit(st["record"]), _lit(res["atom_summary"]), float(st["delta"])
        cands = _lit(st["cands"])
        line = T.format_parent_line(_lit(st["parent_u"]), delta) + T.situation_block(
            st["spec"], float(st["parent_rho"]), atom, rec["best_rho"], rec["steps_since_impr"], rec["n_tried"], rec["failed_types"])
        out.append(dict(sid=st["sid"], set="a3", spec=st["spec"], cand_ids=[int(c["cand"]) for c in cands],
                        options=[T.format_edit_option(c, delta) for c in cands], parent_line=line))
    assert len(out) == 101, len(out)
    return out


def r3_parent_lines(root: Path = ROOT) -> dict:
    """step_id -> (R3 PARENT line + PARENT RESULT line, {cand_id: option text}) from r3_eval_s6_10.jsonl (R3's own val rows).
    The L4 model summary in front of the PARENT line is dropped (the 5C summary is put there instead)."""
    sums4 = json.loads((root / "results/laya_v13/r2_inputs.json").read_text(encoding="utf-8"))["states"]
    out = {}
    for line in (root / "results/laya_v13/r3_eval_s6_10.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        m = r["meta"]; sid = m["step_id"]
        k = r["state"].index("\nPARENT (delta=")
        head, tail = r["state"][:k], r["state"][k:]
        assert head == sums4[m["spec"]], sid
        crit = r["questions"]["q"]["criteria"]
        d = out.setdefault(sid, dict(parent_line=tail, spec=m["spec"], options={}))
        assert d["parent_line"] == tail, sid
        for cid, txt in ((m["cand_a"], crit["A"]), (m["cand_b"], crit["B"])):
            assert d["options"].setdefault(int(cid), txt) == txt, sid
    return out


def r3_5c_val(root: Path = ROOT) -> list[dict]:
    r3 = r3_parent_lines(root)
    out = []
    for s in val_states(root):
        d = r3[s["sid"]]
        assert d["spec"] == s["spec"]
        for cid, opt in zip(s["cand_ids"], s["options"]):
            assert d["options"][cid] == opt, (s["sid"], cid)          # same option texts as R7a
        assert "SEARCH STATE" not in d["parent_line"] and "PARENT RESULT" in d["parent_line"], s["sid"]
        out.append(dict(sid=s["sid"], set="e2_val", spec=s["spec"], cand_ids=s["cand_ids"], options=s["options"],
                        parent_line=d["parent_line"]))
    return out
