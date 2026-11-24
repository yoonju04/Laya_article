"""Token measurement (tokenizer + question-head accounting only; Laya is NEVER asked anything). Run in /workspace/.venv-laya:
  /workspace/.venv-laya/bin/python -m experiments.laya_ft.measure_tokens
Per question: room = 1024 - len(question head) - 1 ([SEP]) as laya.common.state_room; the state (header + encoding) must be
<= the minimum room over the 6 v4 questions."""
from __future__ import annotations
import json, sys
from pathlib import Path
from laya.common import state_room
from laya.router import Router
from experiments.sf import hint_lib as H, laya_v4 as V4
from experiments.laya_ft import encode as E

M = Path("/workspace/exp-sf/experiments/models")
IO = {"throttle": "sig01", "brake": "sig02", "speed": "sig03", "rpm": "sig04", "gear": "sig05"}
IO_CC = {"in1": "sig01", "in2": "sig02", **{f"out{i}": f"sig{2+i:02d}" for i in range(1, 6)}}
_agent = Router().load("multilingual")
TOK, CFG = _agent.tok, _agent.cfg


def count(text: str) -> int:
    return len(TOK(text, add_special_tokens=False)["input_ids"])


def _patch_perspectives():
    """v4 ATOM_RE only parses single-signal atoms; for CC specs (differences of outputs) use the whole STL as one perspective
    (token measurement only; the question heads have the same structure and 15 window options)."""
    orig = V4.perspectives
    def pers(spec):
        try:
            return orig(spec)
        except ValueError:
            return [dict(text=V4.arch.SPECS[spec]["stl"], op="G", window=[0, 1], signal="y", rel="<", theta=0)]
    V4.perspectives = pers
_patch_perspectives()


def min_room(spec: str) -> int:
    rooms = []
    for perm in range(V4.N_PERM):
        for k, qd in V4.questions(spec, perm).items():
            q = _agent._to_internal(qd)
            rooms.append(state_room(TOK, q, CFG["max_len"], CFG["head_max_len"]))
    return min(rooms)


def header(spec):
    return f"REQUIREMENT: {H.spec_text(spec)}\n"


def compact_header_for(spec):
    from experiments.sf import arch, contam
    s, m = arch.SPECS[spec], arch.MODELS_I1[arch.SPECS[spec]["model"]]
    outs = contam.OUTPUTS_TEXT.replace(" (model outputs)", "") if contam.is_renamed(spec) else m["outputs"]
    ins = [(n, lo, hi, k) for n, lo, hi, k in H._sig_list(spec)]
    return E.compact_header(s["stl"], H.outer_window(spec), outs, ins, m["T"])


def measure(spec, mdl, mat, targets, io, rename, hdr="std"):
    room = min_room(spec)
    h = header(spec) if hdr == "std" else compact_header_for(spec)
    h_t = count(h)
    out = dict(spec=spec, rename=rename, header_kind=hdr, room_min=room, header_tokens=h_t)
    g = E.build_graph(mdl, mat)
    rows = []
    for lv in range(6):
        e = E.render(g, lv, targets, rename, io, None)
        t = count(h + e.text)
        rows.append(dict(level=lv, enc_tokens=count(e.text), state_tokens=t, fits=t <= room, dropped={k: v for k, v in e.dropped.items() if v}))
    out["levels"] = rows
    e = E.encode(mdl, mat, targets=targets, rename=rename, io_map=io, header=h, count_tokens=count, budget=room)
    out["chosen_level"], out["chosen_state_tokens"], out["fits"] = e.level, e.tokens, e.tokens <= room
    out["text"] = e.text
    return out


if __name__ == "__main__":
    res = []
    at = (M / "Autotrans_shift.mdl", M / "sldemo_autotrans_data.mat")
    cc = (M / "cars.mdl", None)
    toys = Path(__file__).parent / "toys"
    rows = [("AT6b", at, ["speed", "RPM"], IO, "keep"), ("AT6b_ren", at, ["speed", "RPM"], IO, "neutral"),
            ("AT6c", at, ["speed", "RPM"], IO, "keep"), ("AT1", at, ["speed"], IO, "keep"),
            ("CC1", cc, ["Out4", "Out5"], IO_CC, "keep"), ("CC1", cc, ["Out4", "Out5"], IO_CC, "neutral"),
            ("CC4", cc, ["Out4", "Out5"], IO_CC, "keep"), ("CC5", cc, ["Out1", "Out2", "Out4", "Out5"], IO_CC, "keep"),
            ("AT6b", (toys / "toy_integrator.mdl", None), None, IO, "keep"),
            ("AT6b", (toys / "toy_lag_lookup.mdl", None), None, IO, "keep"),
            ("AT6b", (toys / "toy_subsystem.mdl", None), None, IO, "neutral")]
    for spec, (mdl, mat), tg, io, rn in rows:
      for hk in ("std", "compact"):
        r = measure(spec, mdl, mat, tg, io, rn, hk)
        r["model"] = Path(mdl).name
        res.append(r)
        print(r["model"], spec, rn, hk, "room", r["room_min"], "hdr", r["header_tokens"],
              [(l["level"], l["state_tokens"]) for l in r["levels"]], "chosen", r["chosen_level"], r["fits"], flush=True)
    Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/enc_measure.json").write_text(json.dumps(res, indent=1))
