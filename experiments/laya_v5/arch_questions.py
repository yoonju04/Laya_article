"""S1 family questions for ARCH specs (user t473u step 2). Builds ONE Laya row per question for the six S1 family
models, with the SAME state format and question text as the S1 training rows (build_rows.py + questions.py):

  state  = encode.compact_header(stl, (0, T), outputs, inputs, T) + encode.encode(mdl, rename="keep", budget=room)
  question = questions.render_question / render_state_question with the goal prefix for (condition, role)

Only spec / condition text, port names and time windows enter. No simulation result, robustness or gold.
Never builds AT6a / AT6abc (refused in code). ALL Q7 cells (2 signals x 15 windows x 4 stats) are asked per condition:
the training-time 'top-8 cells' selection uses simulation gold and is NOT used at ARCH inference.

Name mapping (mechanical, recorded): STL signal names are rewritten to the model's own port names, as in training,
where the header and the encoding share names: AT rpm -> RPM (speed unchanged); CC y_i -> Out_i. Input names are
the model inport names (AT: throttle, brake; CC: In1 = throttle, In2 = brake; arch.MODELS_I1 signal order).

  python -m experiments.laya_v5.arch_questions OUT_DIR [--specs AT6b,AT6c,CC4,CC5]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from ..laya_ft import encode as E
from ..laya_ft import questions as QR
from ..laya_ft.laya_labels import Q7_OPTIONS, SCALES, STATS
from ..sf import arch

FORBIDDEN_SPECS = ("AT6a", "AT6abc")
NUMBER_SIG = 4                                  # = build_rows.NUMBER_SIG
MODELS = Path(arch.MODELS)
PORTS = {"AT": dict(inputs=["throttle", "brake"], rename={"rpm": "RPM"}),
         "CC": dict(inputs=["In1", "In2"], rename={f"y{i}": f"Out{i}" for i in range(1, 6)})}
STATE_Q = {"state_braking": ["no effect", "small effect", "large effect"],
           "state_post_release": ["no effect", "small effect", "large effect"],
           "state_rank_braking": ["throttle", "brake", "neither"]}

# Atomic conditions and roles, same convention as specs.draw_specs: one atom -> violate; antecedent -> preserve
# (a violation needs it to hold), consequent -> violate (needs it to fail). Nested specs: atom = innermost temporal
# sub-formula with its own interval (relative times, as written in the STL) - OUT OF TRAINING DISTRIBUTION (flagged).
ATOMS = {
    "AT6b": [("p0", "G[0,30] (rpm < 3000)", "preserve", ["rpm"]), ("p1", "G[0,8] (speed < 50)", "violate", ["speed"])],
    "AT6c": [("p0", "G[0,30] (rpm < 3000)", "preserve", ["rpm"]), ("p1", "G[0,20] (speed < 65)", "violate", ["speed"])],
    "CC4": [("p0", "G[0,65] F[0,30] G[0,5] (y5 - y4 >= 8)", "violate", ["y4", "y5"])],
    "CC5": [("p0", "G[0,5] (y2 - y1 >= 9)", "preserve", ["y1", "y2"]), ("p1", "G[5,20] (y5 - y4 >= 9)", "violate", ["y4", "y5"])],
    "AT1": [("p0", "G[0,20] (speed < 120)", "violate", ["speed"])],
    "CC1": [("p0", "G[0,100] (y5 - y4 <= 40)", "violate", ["y4", "y5"])],
}
NESTED = {"CC4", "CC5"}
FAMILY = {"Q1": "F1_Q1", "Q2": "F2_Q2", "Q3": "F3_Q345", "Q4": "F3_Q345", "Q5": "F3_Q345", "Q6": "F4_Q6",
          "Q7": "F5_Q7", "state": "F6_state"}


def _ren(text: str, model: str) -> str:
    for a, b in PORTS[model]["rename"].items():
        text = re.sub(rf"\b{a}\b", b, text)
    return text


def conditions(spec: str) -> list[dict]:
    if spec in FORBIDDEN_SPECS or spec.startswith("AT6a"):
        raise ValueError(f"{spec} is a reserved confirmation spec and is never built")
    model = arch.SPECS[spec]["model"]
    return [dict(spec=spec, predicate=p, text=_ren(t, model), role=r, outputs=", ".join(_ren(o, model) for o in outs),
                 nested=spec in NESTED) for p, t, r, outs in ATOMS[spec]]


def questions_for(spec: str) -> list[tuple[dict, str, str, dict, dict]]:
    """-> [(condition, family, qid, question dict, context)]; all Q1..Q7 cells + 3 F6 state questions per condition."""
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    T, sigs = m["T"], PORTS[arch.SPECS[spec]["model"]]["inputs"]
    stl = _ren(arch.SPECS[spec]["stl"], arch.SPECS[spec]["model"])
    out = []
    for c in conditions(spec):
        g = QR.goal(stl, c["text"], c["role"])
        p = c["predicate"]

        def add(q, ctx, options):
            out.append((c, FAMILY[q], QR.q_key(p, q, ctx), QR.render_question(q, ctx, options, g, T), ctx))
        add("Q1", {}, sigs)
        for s in sigs:
            add("Q2", dict(signal=s), SCALES)
            for q, n in (("Q3", 2), ("Q4", 4), ("Q5", 8)):
                add(q, dict(signal=s, scale=n), list(range(1, n + 1)))
            add("Q6", dict(signal=s), STATS)
            for n in SCALES:
                for loc in range(1, n + 1):
                    for st in STATS:
                        add("Q7", dict(signal=s, scale=n, location=loc, statistic=st), Q7_OPTIONS)
        for qt, opts in STATE_Q.items():
            out.append((c, "F6_state", f"{p}.{qt}", QR.render_state_question(qt, opts, stl, c["text"], c["role"]), {}))
    return out


def header(spec: str, cond: dict) -> str:
    model = arch.SPECS[spec]["model"]
    m = arch.MODELS_I1[model]
    ins = [(n, lo, hi, k) for n, (_, lo, hi, k) in zip(PORTS[model]["inputs"], m["signals"])]
    return E.compact_header(_ren(arch.SPECS[spec]["stl"], model), (0, m["T"]), cond["outputs"], ins, m["T"])


def model_files(spec: str):
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    mdl, mat = m["src"]
    return str(MODELS / mdl), (str(MODELS / mat) if mat else None)


def build(out: Path, specs):
    from laya.common import build_head, build_sequence
    from laya.router import Router
    from laya.train import encode_state
    ag = Router().load("multilingual"); tok, cfg = ag.tok, ag.cfg
    ML, HM = cfg["max_len"], cfg["head_max_len"]
    count = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
    out.mkdir(parents=True, exist_ok=True)
    fh = {f: open(out / f"{f}.jsonl", "w", encoding="utf-8") for f in sorted(set(FAMILY.values()))}
    summary = []
    for spec in specs:
        mdl, mat = model_files(spec)
        for c, fam, qid, qd, ctx in questions_for(spec):
            hdr = header(spec, c)
            q = ag._to_internal(qd)
            ids, _markers, _st = build_head(tok, q, HM)
            room = ML - len(ids) - 1
            enc = E.encode(mdl, mat, rename="keep", header=hdr, count_tokens=count, budget=room, number_sig=NUMBER_SIG)
            state = hdr + enc.text
            sids = encode_state(tok, state, ML)
            _, _, tr = build_sequence(tok, state, q, ML, HM, state_ids=sids, return_truncation_stats=True)
            trunc = bool(tr["truncated"] or len(sids) < count(state))
            meta = dict(spec=spec, predicate=c["predicate"], condition=c["text"], role=c["role"], nested=c["nested"],
                        family=fam, qid=qid, context=ctx, enc_level=enc.level, state_tokens=len(sids),
                        head_tokens=len(ids), room=room, truncated=trunc)
            fh[fam].write(json.dumps(dict(state=state, questions={qid: qd}, meta=meta), ensure_ascii=False) + "\n")
            summary.append(meta)
    for f in fh.values():
        f.close()
    agg = {}
    for s in summary:
        a = agg.setdefault(f"{s['spec']}|{s['family']}", dict(n=0, truncated=0, levels=set(), max_state=0, min_room=10**9))
        a["n"] += 1; a["truncated"] += s["truncated"]; a["levels"].add(s["enc_level"])
        a["max_state"] = max(a["max_state"], s["state_tokens"]); a["min_room"] = min(a["min_room"], s["room"])
    for a in agg.values():
        a["levels"] = sorted(a["levels"])
    (out / "build.json").write_text(json.dumps(dict(n_rows=len(summary), per_spec_family=agg), indent=1))
    return summary, agg


if __name__ == "__main__":
    specs = ["AT6b", "AT6c", "CC4", "CC5"]
    if "--specs" in sys.argv:
        specs = sys.argv[sys.argv.index("--specs") + 1].split(",")
    _, agg = build(Path(sys.argv[1]), specs)
    print(json.dumps(agg, indent=1))
