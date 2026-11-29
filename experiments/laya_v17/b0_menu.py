"""B0: mechanically parse each spec's STL, fill the Q1/Q2 menu, build L4 states, record
human and rule answers. Must be committed before any Laya scoring (v17 B protocol).

  python -m experiments.laya_v17.b0_menu --out results/laya_v17/B/b0
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from experiments.laya_ft import encode as E
from experiments.laya_v17 import refuse_spec, SECTION4_SPECS
from experiments.sf import arch

# Duplicated from arch_questions so this module does not import laya_labels (threadpoolctl).
NUMBER_SIG = 4
PORTS = {"AT": dict(inputs=["throttle", "brake"], rename={"rpm": "RPM"}),
         "CC": dict(inputs=["In1", "In2"], rename={f"y{i}": f"Out{i}" for i in range(1, 6)})}


def _port_ren_aq(text: str, model: str) -> str:
    for a, b in PORTS[model]["rename"].items():
        text = re.sub(rf"\b{a}\b", b, text)
    return text


def model_files(spec: str):
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    mdl, mat = m["src"]
    return str(arch.MODELS / mdl), (str(arch.MODELS / mat) if mat else None)

# Base specs scored in B1 (dwell variants and _ren are derived).
BASE_SPECS = ("AT1", "AT51", "AT54", "AT6b", "AT6c", "CC1", "CC4", "CC5")
DWELL_VARIANTS = (("AT51", 2.0), ("AT51", 3.0), ("AT54", 2.0), ("AT54", 3.0))

AT_IO_MAP = {"throttle": "sig01", "brake": "sig02", "speed": "sig03", "rpm": "sig04", "RPM": "sig04", "gear": "sig05"}
CC_IO_MAP = {"throttle": "sig01", "brake": "sig02", "In1": "sig01", "In2": "sig02",
             **{f"y{i}": f"sig{2+i:02d}" for i in range(1, 6)},
             **{f"Out{i}": f"sig{2+i:02d}" for i in range(1, 6)}}

AT_PORTS = ["throttle", "brake", "speed", "RPM", "gear"]
CC_PORTS = ["In1", "In2", "Out1", "Out2", "Out3", "Out4", "Out5"]

# Human reference answers (protocol §B0.4). q1 is a list: any of these counts as agreement.
HUMAN = {
    "AT51": {"q1": ["o3"], "q2": "speed"},
    "AT54": {"q1": ["o3"], "q2": "speed"},
    "AT1": {"q1": ["o1", "o2"], "q2": None},
    "AT6b": {"q1": ["o1", "o2"], "q2": None},
    "AT6c": {"q1": ["o1", "o2"], "q2": None},
    "CC1": {"q1": ["o1", "o2"], "q2": None},
    "CC4": {"q1": ["o1", "o2"], "q2": None},
    "CC5": {"q1": ["o1", "o2"], "q2": None},
}

GOAL = "A violation needs the SPEC to fail."
Q1_INSTRUCTIONS = GOAL + " Which measurement best shows how close we are to violating this condition?"


def _port_ren(text: str, model: str) -> str:
    return _port_ren_aq(text, model)


def _io_map(model: str) -> dict:
    return AT_IO_MAP if model == "AT" else CC_IO_MAP


def _ports(model: str) -> list[str]:
    return list(AT_PORTS if model == "AT" else CC_PORTS)


def _apply_neutral(text: str, model: str) -> str:
    """Replace every known signal / port name with sigNN. Longer names first."""
    mp = _io_map(model)
    items = sorted(mp.items(), key=lambda kv: -len(kv[0]))
    out = text
    for src, dst in items:
        out = re.sub(rf"\b{re.escape(src)}\b", dst, out)
    return out


def _human_base(spec_id: str) -> str:
    if spec_id.startswith("AT51"):
        return "AT51"
    if spec_id.startswith("AT54"):
        return "AT54"
    for b in BASE_SPECS:
        if spec_id == b or spec_id.startswith(b + "_"):
            return b
    raise KeyError(spec_id)


def parse_stl(stl: str, model: str) -> dict:
    """Mechanical parse of one STL string (already port-renamed or already _ren)."""
    mdef = re.search(r"gi\s*:=\s*\(i-0\.5\s*<=\s*(\w+)\s*<=\s*i\+0\.5\)", stl)
    disc_sig = mdef.group(1) if mdef else None
    discrete = []
    seen = set()
    for m in re.finditer(r"\bg(\d+)\b", stl):
        if not disc_sig:
            continue
        val = int(m.group(1))
        key = (disc_sig, val)
        if key not in seen:
            seen.add(key)
            discrete.append({"signal": disc_sig, "value": val})
    body = re.sub(r",?\s*gi\s*:=.*$", "", stl)
    t_req = None
    mreq = re.search(r"G\[0,\s*([0-9.]+)\]\s*g\d+", body)
    if mreq:
        t_req = float(mreq.group(1))
    continuous = []
    for m in re.finditer(r"\b(\w+)\s*-\s*(\w+)\s*(<=|<|>=|>)\s*([0-9.]+)", body):
        a, b, op, thr = m.group(1), m.group(2), m.group(3), float(m.group(4))
        if a.startswith("g") and a[1:].isdigit():
            continue
        continuous.append({"kind": "diff", "left": a, "right": b, "op": op, "thr": thr})
    used_spans = [m.span() for m in re.finditer(r"\b(\w+)\s*-\s*(\w+)\s*(<=|<|>=|>)\s*([0-9.]+)", body)]
    masked = list(body)
    for a, b in used_spans:
        for i in range(a, b):
            masked[i] = " "
    body2 = "".join(masked)
    for m in re.finditer(r"\b([A-Za-z_]\w*)\s*(<=|<|>=|>)\s*([0-9.]+)", body2):
        sig, op, thr = m.group(1), m.group(2), float(m.group(3))
        if sig.startswith("g") and sig[1:].isdigit():
            continue
        if sig == "gi":
            continue
        continuous.append({"kind": "simple", "signal": sig, "op": op, "thr": thr})
    return dict(discrete=discrete, continuous=continuous, t_req=t_req, disc_sig=disc_sig, stl=stl)


def q1_criteria(parsed: dict) -> dict[str, str]:
    crit = {
        "o1": "whole-condition robustness rho",
        "o2": "the minimum of the per-atom margins",
    }
    if parsed["discrete"]:
        # one primary (X, s): the first discrete value atom (AT51: gear, 1; AT54: gear, 4)
        X = parsed["discrete"][0]["signal"]
        s = parsed["discrete"][0]["value"]
        crit["o3"] = f"the shortest time discrete signal {X} stayed at value {s}"
        crit["o4"] = f"the shortest interval between changes of {X}"
    cont_names = []
    for c in parsed["continuous"]:
        if c["kind"] == "simple":
            cont_names.append(c["signal"])
        else:
            cont_names.extend([c["left"], c["right"]])
    # unique, stable order
    seen, uniq = set(), []
    for n in cont_names:
        if n not in seen:
            seen.add(n)
            uniq.append(n)
    if uniq:
        named = ", ".join(uniq)
        crit["o5"] = f"the maximum or minimum of a continuous signal that appears in the condition ({named})"
    if parsed["discrete"]:
        X = parsed["discrete"][0]["signal"]
        s = parsed["discrete"][0]["value"]
        crit["o6"] = f"the first time {X} entered value {s}"
    return crit


def q2_question(parsed: dict, ports: list[str]) -> dict | None:
    if not parsed["discrete"]:
        return None
    X = parsed["discrete"][0]["signal"]
    s = parsed["discrete"][0]["value"]
    return dict(
        type="choice",
        instructions=GOAL + f" Which signal most directly affects {X} changing to value {s}?",
        criteria={p: f"signal {p}" for p in ports},
    )


def rule_answer(parsed: dict, model: str) -> dict:
    """Protocol §B0.5: if G contains a discrete-signal value atom then o3, else o1.
    Q2, when o3: first continuous I/O that appears in a shift table for X, else first input port.
    AT gear -> speed (shift table); CC -> In1."""
    if parsed["discrete"]:
        X = parsed["discrete"][0]["signal"]
        if model == "AT" and X in {"gear", "sig05"}:
            q2 = "speed" if X == "gear" else "sig03"
        else:
            q2 = _ports(model)[0] if X != "sig05" else "sig03"
            if model == "CC":
                q2 = "In1"
            # _ren CC would already have renamed ports; handled by caller via ports list.
        return dict(q1="o3", q2=q2)
    return dict(q1="o1", q2=None)


def _human_for(spec_id: str, renormalised: bool, model: str) -> dict:
    h = HUMAN[_human_base(spec_id)]
    q2 = h["q2"]
    if renormalised and q2 is not None:
        q2 = _io_map(model)[q2]
    return dict(q1=list(h["q1"]), q2=q2)


def _spec_catalog() -> list[dict]:
    """Every B1 item: base, dwell variants, and _ren of each."""
    items = []
    def add(spec_id, model, stl, dwell, renormalised, source):
        refuse_spec(spec_id)
        items.append(dict(spec_id=spec_id, model=model, stl=stl, dwell_s=dwell,
                          renormalised=renormalised, source=source,
                          section4=_human_base(spec_id) in SECTION4_SPECS))
    for s in BASE_SPECS:
        meta = arch.SPECS[s]
        add(s, meta["model"], meta["stl"], None, False, s)
        add(s + "_ren", meta["model"], meta["stl"], None, True, s)
    for src, dwell in DWELL_VARIANTS:
        meta = arch.SPECS[src]
        stl = re.sub(r"G\[0,2\.5\]", f"G[0,{dwell:g}]", meta["stl"], count=1)
        tag = f"{src}_d{str(dwell).replace('.', 'p')}"
        add(tag, meta["model"], stl, dwell, False, src)
        add(tag + "_ren", meta["model"], stl, dwell, True, src)
    return items


def _outputs_text(model: str, renormalised: bool) -> str:
    if model == "AT":
        text = "speed (mph), RPM, gear"
    else:
        text = "Out1, Out2, Out3, Out4, Out5"
    return _apply_neutral(text, model) if renormalised else text


def _inputs_tuples(model: str, renormalised: bool) -> list[tuple]:
    m = arch.MODELS_I1[model]
    ports = PORTS[model]["inputs"]  # throttle,brake or In1,In2
    out = []
    for name, (n_phys, lo, hi, k) in zip(ports, m["signals"]):
        nm = _apply_neutral(name, model) if renormalised else name
        out.append((nm, lo, hi, k))
    return out


def build_state(item: dict) -> dict:
    model = item["model"]
    m = arch.MODELS_I1[model]
    stl_keep = _port_ren(item["stl"], model)
    stl = _apply_neutral(stl_keep, model) if item["renormalised"] else stl_keep
    hdr = E.compact_header(stl, (0, m["T"]), _outputs_text(model, item["renormalised"]),
                           _inputs_tuples(model, item["renormalised"]), m["T"])
    # model files are shared per SUT (AT1 / CC1 are in arch.SPECS and use the same .mdl).
    mdl, mat = model_files({"AT": "AT1", "CC": "CC1"}[model])
    if item["renormalised"]:
        enc = E.encode(mdl, mat, rename="neutral", io_map=_io_map(model), header=hdr,
                       level=4, number_sig=NUMBER_SIG)
    else:
        enc = E.encode(mdl, mat, rename="keep", header=hdr, level=4, number_sig=NUMBER_SIG)
    state = hdr + enc.text
    return dict(header=hdr, encoding_level=int(getattr(enc, "level", 4) or 4),
                encoding_chars=len(enc.text), state=state, stl_prompt=stl)


def build_menu_item(item: dict, state_rec: dict) -> dict:
    model = item["model"]
    stl_keep = _port_ren(item["stl"], model)
    stl = _apply_neutral(stl_keep, model) if item["renormalised"] else stl_keep
    parsed = parse_stl(stl, model)
    ports = [_apply_neutral(p, model) if item["renormalised"] else p for p in _ports(model)]
    q1 = dict(type="choice", instructions=Q1_INSTRUCTIONS, criteria=q1_criteria(parsed))
    q2 = q2_question(parsed, ports)
    rule = rule_answer(parsed, model)
    if item["renormalised"] and rule["q2"] is not None and rule["q2"] in _io_map(model):
        rule["q2"] = _io_map(model)[rule["q2"]]
    # For _ren AT, rule_answer already maps gear/sig05 -> sig03 when disc_sig is sig05
    if item["renormalised"] and parsed["discrete"] and rule["q1"] == "o3":
        X = parsed["discrete"][0]["signal"]
        if X == "sig05":
            rule["q2"] = "sig03"
        elif model == "CC":
            rule["q2"] = "sig01"
    human = _human_for(item["spec_id"], item["renormalised"], model)
    return dict(
        **item,
        stl_prompt=stl,
        parse=parsed,
        q1=q1,
        q2=q2,
        human=human,
        rule=rule,
        ports=ports,
        section4_label="4절 사양" if item["section4"] else None,
        state_sha256=hashlib.sha256(state_rec["state"].encode("utf-8")).hexdigest(),
        encoding_level=state_rec["encoding_level"],
        encoding_chars=state_rec["encoding_chars"],
    )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/laya_v17/B/b0")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    catalog = _spec_catalog()
    states = {}
    menu = []
    # cache encoding per (model, renormalised) because the model text is shared
    enc_cache = {}
    for item in catalog:
        key = (item["model"], item["renormalised"])
        # still need per-spec header, so don't cache the full state; cache only encoding text
        state_rec = build_state(item)
        states[item["spec_id"]] = state_rec["state"]
        menu.append(build_menu_item(item, state_rec))
        print(f"built {item['spec_id']}: opts={list(menu[-1]['q1']['criteria'])} "
              f"rule={menu[-1]['rule']} human={menu[-1]['human']} chars={len(state_rec['state'])}", flush=True)
    (out / "menu.json").write_text(json.dumps(dict(protocol="laya_v17_B", n=len(menu), items=menu), indent=2),
                                   encoding="utf-8")
    (out / "states.json").write_text(json.dumps(states, indent=2), encoding="utf-8")
    # compact answer key
    key = [{k: it[k] for k in ("spec_id", "section4", "section4_label", "human", "rule", "stl_prompt")}
           | {"q1_options": list(it["q1"]["criteria"])} for it in menu]
    (out / "answer_key.json").write_text(json.dumps(key, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out}/menu.json, states.json, answer_key.json ({len(menu)} items)", flush=True)


if __name__ == "__main__":
    main()
