"""v15.2: Korean Windows console output (CP949) must not crash the orchestrator's MATLAB count / gate."""
from experiments.laya_v15 import a_orchestrator as O


def test_decode_cp949_no_match_message():
    b = "정보: 지정된 조건에 일치하는 작업이 없습니다.\r\n".encode("cp949")
    t = O.decode_console(b)
    assert isinstance(t, str)
    assert O.count_matlab_lines(t) == 0


def test_count_with_rows():
    b = ('"MATLAB.exe","61932","Console","1","1,826,000 K"\r\n'
         '"MATLAB.exe","70072","Console","1","2,000,000 K"\r\n').encode("cp949")
    assert O.count_matlab_lines(O.decode_console(b)) == 2


def test_decode_none_and_str():
    assert O.decode_console(None) == ""
    assert O.decode_console("abc") == "abc"


def test_gate_never_raises(monkeypatch):
    o = O.Orchestrator.__new__(O.Orchestrator) if hasattr(O, "Orchestrator") else None
    if o is None:
        return
    def boom(kind):
        raise AttributeError("'NoneType' object has no attribute 'splitlines'")
    monkeypatch.setattr(o, "_gate", boom, raising=False)
    monkeypatch.setattr(O, "log", lambda *a, **k: None)
    assert o.gate("A1").startswith("G9")
