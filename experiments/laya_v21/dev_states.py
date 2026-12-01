"""Laya v21 step 1: development-state prompts (texts only; no robustness value is written to the prompt file).

python -m experiments.laya_v21.dev_states [--a3]
  -> results/laya_v21/dev/dev_prompts.json : [{sid, set, spec, cand_ids, summary_level, parent_line}]
     set "e2_val" = the 120 E2 validation states (v9 OR-BEST seeds 6-10; parent_line incl. the v19 E1.2 block,
     exactly the E4 prompt text); set "a3" = the 101 A3 states (only with --a3, after A3_DONE: the block is rebuilt
     with experiments.laya_v19.e1_text from the A3 parent re-simulation's atom summary and the logged search record,
     exactly as E4 does for A3; rule A = full no-gain list, level 5C).
The block carries only the v19 E1 exception items (parent rho, per-atom min margins and times, best rho, steps since
last improvement, edits tried, no-gain edit types); candidate rho1 is never read here except to skip nothing.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

from experiments.laya_v19 import e1_text as E1

from . import families as F

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/laya_v21/dev"


def e2_val() -> list[dict]:
    d = json.loads((ROOT / "results/laya_v19/E2/labels.json").read_text(encoding="utf-8"))
    return [dict(sid=s["sid"], set="e2_val", spec=s["spec"], cand_ids=list(s["cand_ids"]), summary_level="5C",
                 parent_line=s["parent_line"]) for s in d["states"] if s["split"] == "val"]


def _lit(v):
    return ast.literal_eval(v) if isinstance(v, str) else v


def a3() -> list[dict]:
    a3d = ROOT / "results/laya_v19/A3"
    if not (a3d / "A3_DONE").exists():
        raise SystemExit("A3 not finished (no A3_DONE); A3 prompts are built only after A3")
    out = []
    for st in json.loads((a3d / "a3_states.json").read_text(encoding="utf-8"))["states"]:
        res = json.loads((a3d / "states" / f"{int(st['idx']):04d}.json").read_text(encoding="utf-8"))
        rec = _lit(st["record"]); atom = _lit(res["atom_summary"])
        failed = [F.TEMPLATES[int(i)] for i in rec["failed_ids"]]
        line = E1.format_parent_line(_lit(st["parent_u"]), float(st["delta"])) + E1.situation_block(
            st["spec"], float(st["parent_rho"]), atom, rec["best_rho"], rec["steps_since_impr"], rec["n_tried"], failed)
        out.append(dict(sid=st["sid"], set="a3", spec=st["spec"], cand_ids=[int(c["cand"]) for c in _lit(st["cands"])],
                        summary_level="5C", parent_line=line))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--a3", action="store_true"); a = ap.parse_args(argv)
    states = e2_val() + (a3() if a.a3 else [])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dev_prompts.json").write_text(json.dumps(dict(level="5C", states=states), indent=1), encoding="utf-8")
    print("dev prompts", len(states))


if __name__ == "__main__":
    main()
