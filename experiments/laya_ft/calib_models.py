"""Calibration set for the AT-similarity rule: hand-written textbook-style systems (negatives), an AT-like composition
built from textbook blocks with different vocabulary (hard case), and AT-derived positives (renamed / parameters
changed / one subsystem removed). Everything is emitted in the code_context export format. No LLM, no simulation.
Run: python -m experiments.laya_ft.calib_models   (writes calib/*.txt, scores them, writes calib/calibration.json)"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
CAL = HERE / "calib"


def emit(systems: dict, charts: list[str] = ()) -> str:
    out = []
    for path, (blocks, lines) in systems.items():
        out.append(f"SYSTEM {path}")
        for b in blocks:
            out.append(f"  [{b[0]}] {b[1]}" + (f" | {b[2]}" if len(b) > 2 else ""))
        out.append(" lines:")
        for a, bs in lines:
            out.append(f"  {a}:1 -> " + ", ".join(f"{x}:1" for x in bs))
    out += list(charts)
    return "\n".join(out)


def I(n): return ("Inport", n)
def O(n): return ("Outport", n)


NEG = {}
NEG["ev_drive"] = emit({"EV": ([I("pedal"), I("brk"), ("Gain", "cmd", "Gain=1.0"), ("TransferFcn", "current loop", "Numerator=[1], Denominator=[0.03 1]"),
    ("Lookup", "envelope"), ("MinMax", "limit"), ("Gain", "reduction"), ("Gain", "to force"), ("Sum", "net", "Inputs=+--"), ("Fcn", "drag", "Expr=a+b*u^2"),
    ("Gain", "inv mass"), ("Integrator", "v state"), ("Integrator", "soc", "UpperLimit=1"), ("Gain", "ptoc"), ("Outport", "v"), O("soc")],
    [("pedal", ["cmd"]), ("cmd", ["current loop"]), ("current loop", ["limit"]), ("v state", ["envelope", "drag", "v"]), ("envelope", ["limit"]),
     ("limit", ["reduction", "ptoc"]), ("reduction", ["to force"]), ("to force", ["net"]), ("brk", ["net"]), ("drag", ["net"]), ("net", ["inv mass"]),
     ("inv mass", ["v state"]), ("ptoc", ["soc"]), ("soc", ["soc"])])})
NEG["manual_clutch"] = emit({"Car": ([I("thr"), I("pedal2"), I("clutch"), ("SubSystem", "Eng"), ("SubSystem", "Clutch"), ("Lookup", "ratios", "InputValues=[1 2 3 4 5]"), ("Product", "mult"), ("SubSystem", "Body"), O("kmh")],
    [("thr", ["Eng"]), ("Eng", ["Clutch"]), ("clutch", ["Clutch"]), ("Clutch", ["mult"]), ("ratios", ["mult"]), ("mult", ["Body"]), ("Body", ["kmh", "Eng"])]),
  "Car/Eng": ([I("a"), I("w"), ("Lookup2D", "map"), ("Sum", "net"), ("Gain", "ginv"), ("Integrator", "w state"), O("tq"), O("w out")],
    [("a", ["map"]), ("w state", ["map", "w out"]), ("map", ["net", "tq"]), ("net", ["ginv"]), ("ginv", ["w state"])]),
  "Car/Clutch": ([I("cmd"), I("t"), ("Saturation", "cap"), ("MinMax", "m"), O("t out")], [("cmd", ["cap"]), ("cap", ["m"]), ("t", ["m"]), ("m", ["t out"])]),
  "Car/Body": ([I("F"), ("Gain", "g"), ("Integrator", "i"), ("Fcn", "drag"), ("Sum", "s"), O("v")], [("F", ["s"]), ("drag", ["s"]), ("s", ["g"]), ("g", ["i"]), ("i", ["drag", "v"])])})
NEG["cruise_pi"] = emit({"Cruise": ([I("ref"), I("v"), ("Sum", "e", "Inputs=+-"), ("Gain", "kp"), ("Integrator", "int", "UpperLimit=100"), ("Gain", "ki"), ("Sum", "u"), ("Saturation", "sat"),
    ("TransferFcn", "actuator"), ("Gain", "plant gain"), ("Integrator", "plant"), O("throttle"), O("vout")],
    [("ref", ["e"]), ("v", ["e"]), ("e", ["kp", "int"]), ("int", ["ki"]), ("kp", ["u"]), ("ki", ["u"]), ("u", ["sat"]), ("sat", ["actuator", "throttle"]), ("actuator", ["plant gain"]), ("plant gain", ["plant"]), ("plant", ["vout"])])})
NEG["cvt"] = emit({"CVT": ([I("th"), I("vel"), ("Lookup2D", "target ratio"), ("RateLimiter", "slew"), ("Saturation", "clip"), ("Product", "tq mult"), ("Gain", "eng gain"), ("TransferFcn", "lag"), ("Integrator", "vint"), ("Gain", "k"), O("v"), O("ratio")],
    [("th", ["target ratio", "eng gain"]), ("vel", ["target ratio"]), ("target ratio", ["slew"]), ("slew", ["clip"]), ("clip", ["tq mult", "ratio"]), ("eng gain", ["lag"]), ("lag", ["tq mult"]), ("tq mult", ["k"]), ("k", ["vint"]), ("vint", ["v"])])})
NEG["pointmass_brake"] = emit({"PM": ([I("brake cmd"), ("TransferFcn", "hyd lag"), ("Gain", "bg"), ("Saturation", "bsat"), ("Sum", "net"), ("Integrator", "vel"), ("Gain", "im"), ("Constant", "grade"), O("v")],
    [("brake cmd", ["hyd lag"]), ("hyd lag", ["bg"]), ("bg", ["bsat"]), ("bsat", ["net"]), ("grade", ["net"]), ("net", ["im"]), ("im", ["vel"]), ("vel", ["v"])])})
NEG["hybrid_power_split"] = emit({"HEV": ([I("pedal"), ("SubSystem", "Ctl"), ("SubSystem", "Mot"), ("SubSystem", "Ice"), ("Sum", "tsum"), ("Gain", "red"), ("SubSystem", "Veh"), O("v"), O("soc")],
    [("pedal", ["Ctl"]), ("Ctl", ["Mot", "Ice"]), ("Mot", ["tsum"]), ("Ice", ["tsum"]), ("tsum", ["red"]), ("red", ["Veh"]), ("Veh", ["v", "Ctl"]), ("Mot", ["soc"])]),
  "HEV/Ctl": ([I("p"), I("vv"), ("Lookup", "split"), ("Switch", "sw"), ("Constant", "z"), O("a"), O("b")], [("p", ["split", "sw"]), ("vv", ["split"]), ("split", ["sw"]), ("z", ["sw"]), ("sw", ["a", "b"])]),
  "HEV/Mot": ([I("c"), ("TransferFcn", "lagm"), ("Saturation", "sm"), O("t")], [("c", ["lagm"]), ("lagm", ["sm"]), ("sm", ["t"])]),
  "HEV/Ice": ([I("c"), ("Lookup", "m"), ("TransportDelay", "d"), O("t")], [("c", ["m"]), ("m", ["d"]), ("d", ["t"])]),
  "HEV/Veh": ([I("t"), ("Gain", "g"), ("Integrator", "i"), ("Abs", "ab"), O("v")], [("t", ["g"]), ("g", ["i"]), ("i", ["ab"]), ("ab", ["v"])])})
# AT-like composition from textbook blocks with a different vocabulary (hard case: same topology, other names)
NEG["atlike_composition"] = emit({
 "Drv": ([I("accel"), I("brk"), ("SubSystem", "Motor"), ("SubSystem", "Fluid Coupling"), ("SubSystem", "Gearset"), ("SubSystem", "GearSelector"), ("SubSystem", "SchedTable"), ("SubSystem", "Chassis"), O("v"), O("n"), O("g")],
  [("Fluid Coupling", ["Motor"]), ("Motor", ["Fluid Coupling", "n"]), ("Chassis", ["GearSelector", "v"]), ("GearSelector", ["Gearset", "SchedTable", "g"]), ("SchedTable", ["GearSelector"]), ("accel", ["Motor", "SchedTable"]), ("Gearset", ["Chassis"]), ("brk", ["Chassis"])]),
 "Drv/Motor": ([I("lt"), I("pd"), ("Lookup2D", "tmap"), ("Sum", "bal", "Inputs=-+"), ("Gain", "inv j"), ("Integrator", "w", "UpperSaturationLimit=7000"), O("w out")],
  [("pd", ["tmap"]), ("w", ["tmap", "w out"]), ("tmap", ["bal"]), ("lt", ["bal"]), ("bal", ["inv j"]), ("inv j", ["w"])]),
 "Drv/Fluid Coupling": ([I("we"), I("wt"), ("Product", "sr", "Inputs=*/"), ("Lookup", "kf"), ("Lookup", "tr"), ("Fcn", "sq", "Expr=u^2"), ("Product", "tt"), O("ti"), O("to")],
  [("wt", ["sr"]), ("we", ["sr"]), ("sr", ["kf", "tr"]), ("kf", ["sq"]), ("sq", ["tt", "ti"]), ("tr", ["tt"]), ("tt", ["to"])]),
 "Drv/Gearset": ([I("tin"), I("gi"), I("wo"), ("Lookup", "rt"), ("Product", "p1"), ("Product", "p2"), O("tout"), O("win")],
  [("gi", ["rt"]), ("rt", ["p1", "p2"]), ("tin", ["p1"]), ("wo", ["p2"]), ("p1", ["tout"]), ("p2", ["win"])]),
 "Drv/Chassis": ([I("tq"), I("bk"), ("Gain", "fd"), ("Sum", "fn", "Inputs=+-"), ("Fcn", "res", "Expr=a+b*u^2"), ("Sum", "fn2"), ("Gain", "im"), ("Integrator", "vi"), O("vel"), O("wr")],
  [("tq", ["fd"]), ("fd", ["fn"]), ("bk", ["fn2"]), ("res", ["fn2"]), ("fn2", ["fn"]), ("fn", ["im"]), ("im", ["vi"]), ("vi", ["res", "vel", "wr"])])},
 charts=["STATEFLOW CHART GearSelector", "  state: g1 entry: gear = 1;", "  state: g2 entry: gear = 2;", "  state: g3 entry: gear = 3;", "  state: g4 entry: gear = 4;",
  "  state: hold", "  state: goup", "  state: godown", "  transition: (default) -> g1 : (no label)", "  transition: g1 -> g2 : UP", "  transition: g2 -> g3 : UP", "  transition: g3 -> g4 : UP",
  "  transition: g2 -> g1 : DOWN", "  transition: g3 -> g2 : DOWN", "  transition: g4 -> g3 : DOWN", "  transition: (default) -> hold : (no label)",
  "  transition: hold -> goup : [speed > up_th]", "  transition: hold -> godown : [speed < dn_th]", "  transition: goup -> hold : after(W,tick) [speed >= up_th] {UP}", "  transition: godown -> hold : after(W,tick) [speed <= dn_th] {DOWN}"])


def at_variants(at_text: str) -> dict:
    sys.path.insert(0, str(HERE.parent.parent))
    from experiments.sf import contam
    rng = random.Random(0)
    v = {"AT_renamed": contam.rename_context(at_text)[0]}
    v["AT_params_changed"] = re.sub(r"(?<![A-Za-z_\[])(\d+\.?\d*)(?![A-Za-z_\]])", lambda m: f"{float(m.group(1)) * rng.uniform(0.6, 1.5):.4g}", at_text)
    secs = re.split(r"(?m)^(?=SYSTEM |STATEFLOW CHART |MODEL WORKSPACE)", at_text)
    v["AT_minus_torque_converter"] = "".join(s for s in secs if not s.startswith("SYSTEM Autotrans_shift/Transmission/TorqueConverter")).replace("[SubSystem] TorqueConverter", "[Gain] TorqueConverter")
    v["AT_minus_statemachine"] = "".join(s for s in secs if not s.startswith("STATEFLOW CHART"))
    v["AT_renamed_params_changed"] = contam.rename_context(v["AT_params_changed"])[0]
    return v


def main():
    from experiments.laya_ft import at_similarity as A
    CAL.mkdir(exist_ok=True)
    mdl = A.find_at_mdl()
    at_text = A.export_mdl(mdl)
    groups = {"negative": dict(NEG), "at_positive": {"AT_self": at_text, **at_variants(at_text)}}
    cars = mdl.with_name("cars.mdl")
    if cars.exists():
        groups["negative"]["cars_cc_export"] = A.export_mdl(cars)
    res = {}
    ref = A.reference()
    for g, d in groups.items():
        for n, t in d.items():
            (CAL / f"{g}__{n}.txt").write_text(t)
            res[f"{g}/{n}"] = A.score_text(t, ref)
            print(f"{g:12} {n:28} struct={res[f'{g}/{n}']['struct']:.3f} type={res[f'{g}/{n}']['type_cos']:.3f} wl={res[f'{g}/{n}']['wl_cos']:.3f} name={res[f'{g}/{n}']['name']:.2f} excl={res[f'{g}/{n}']['exclude']}")
    (CAL / "calibration.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
