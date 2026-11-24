"""python -m experiments.laya_ft.test_encode  (no tokenizer needed). Mechanical checks of the encoder."""
import re
from pathlib import Path
from experiments.laya_ft import encode as E

M = Path("/workspace/exp-sf/experiments/models")
IO = {"throttle": "sig01", "brake": "sig02", "speed": "sig03", "rpm": "sig04", "gear": "sig05"}
AT = (M / "Autotrans_shift.mdl", M / "sldemo_autotrans_data.mat")


def test_deterministic():
    a = E.encode(*AT, targets=["speed", "RPM"], level=2).text
    assert a == E.encode(*AT, targets=["speed", "RPM"], level=2).text


def test_neutral_hides_names_and_keeps_structure():
    k = E.encode(*AT, targets=["speed", "RPM"], rename="keep", level=5)
    n = E.encode(*AT, targets=["speed", "RPM"], rename="neutral", io_map=IO, level=5)
    for w in ["EngineTorque", "ShiftLogic", "throttle", "brake", "TWAIT", "up_th", "gear_state", "steady_state", "Vehicle", "RPM"]:
        assert w not in n.text, w
    strip = lambda t: [re.sub(r"\(.*?\)", "()", l.split(" < ")[1]) if " < " in l else "" for l in t.split("\n") if re.match(r"^\S+ ", l)]
    ek = [l.split(" < ")[1] for l in k.text.split("\n") if " < " in l and not l.startswith("MODEL")]
    en = [l.split(" < ")[1] for l in n.text.split("\n") if " < " in l and not l.startswith("MODEL")]
    assert ek == en and len(ek) > 20             # identical connectivity
    assert k.stats == n.stats


def test_subsystem_flattening_and_trigger():
    e = E.encode(*AT, targets=["speed", "RPM"], level=0).text
    assert "t:" in e                            # trigger edge of ThresholdCalculation survived contraction
    assert "Inport" not in e and "Outport" not in e and "SubSystem" not in e.replace("S-Function", "")


def test_toys():
    for t in Path(__file__).with_name("toys").glob("*.mdl"):
        e = E.encode(t, level=0)
        assert e.stats["nodes"] >= 3, t


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
