"""Laya v21 step 1/2: family-question scoring on the GPU (PC, .venv-laya-gpu, HF_HUB_OFFLINE=1). NOT RUN YET.

python -u -m experiments.laya_v21.pc_family_score <dev_prompts.json> <model: base|ckpt_dir> <block: on|off> <out.jsonl>
One laya `system_one(state, 17 questions)` call per state (the 17 heads share the state). Writes per state:
{sid, set, spec, cand_ids, block, model, probs: {qid: {option: p}}, truncated, t_s}. Reads only prompt texts; no
robustness value and no label is opened. Order: run after E4 (GPU one job at a time; never with training or E4).
Versions for the selection rule (draft section B): (base, off), (base, on), (ckpt_family, on).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from . import families as F

ROOT = Path(__file__).resolve().parents[2]


def main():
    src, model, block, out = sys.argv[1:5]
    assert block in ("on", "off")
    import laya
    ag = (laya.load("convaiinnovations/laya", subfolder="multilingual", device="cuda") if model == "base"
          else laya.load(model, device="cuda"))
    summ = json.loads((ROOT / "results/laya_v19/E1/states_5C.json").read_text(encoding="utf-8"))["states"]
    qs = F.questions()
    states = json.loads(Path(src).read_text(encoding="utf-8"))["states"]
    t_all = time.time(); n_tr = 0
    with open(out, "w", encoding="utf-8") as fo:
        for s in states:
            st = F.state_text(summ[s["spec"]], s["parent_line"], block == "on")
            t0 = time.time()
            res = ag.system_one(st, qs)
            dt = time.time() - t0
            probs = {k: res["answers"][k]["probabilities"] for k in qs}
            tr = bool(res["usage"]["truncated"]); n_tr += tr
            fo.write(json.dumps(dict(sid=s["sid"], set=s["set"], spec=s["spec"], cand_ids=s["cand_ids"], block=block,
                                     model=model, probs=probs, truncated=tr, t_s=round(dt, 4))) + "\n")
    print("DONE", len(states), "states", round(time.time() - t_all, 1), "s; truncated", n_tr, flush=True)
    if n_tr:
        raise SystemExit("truncation: stop and report")


if __name__ == "__main__":
    main()
