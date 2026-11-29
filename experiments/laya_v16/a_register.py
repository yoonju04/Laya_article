"""v16-A (box): after selection, write chosen.json, register AT6b_thr2/AT6c_thr2 in arch.SPECS / stl_arch.AT_REQS, and
generate the LLM-F script experiments/laya_v16/pc/autotrans_thr2_specs.py = autotrans_contam_specs.py (sha256 919bf1e8...)
plus the two _thr2 specs (named, default descriptions). Idempotent."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONTAM = Path("/workspace/exp-sf/experiments/sf/pc/autotrans_contam_specs.py")
CONTAM_SHA = "919bf1e81ab6fab945a0d0272fb052c05b8ad9be1f11db536ab2f6aa34209c63"


def main():
    sel = json.loads((REPO / "results/laya_v16/A/select/selection.json").read_text())
    ch = {}
    for b in ("AT6b", "AT6c"):
        c = sel["specs"][b]["choice"]
        if c is None:
            sys.exit(f"{b}: no choice ({sel['specs'][b]['status']}) - stop")
        assert float(c["W"]).is_integer() and float(c["V"]).is_integer()
        ch[b] = dict(W=int(c["W"]), V=int(c["V"]), T_own=c["T_own"], T_all=c["T_all"], N=c["N"], N0=c["N0"], ratio=c["ratio"], d=c["d"])
    (REPO / "results/laya_v16/A/select/chosen.json").write_text(json.dumps(ch, indent=1))
    tv = {"AT6b": 8, "AT6c": 20}
    arch = REPO / "experiments/sf/arch.py"; s = arch.read_text()
    if "AT6b_thr2" not in s:
        anchor = '    "AT6c_thr": dict(model="AT", base="AT6c", stl="(G[0,30] (rpm < 2900)) -> (G[0,20] (speed < 62))"),\n'
        assert anchor in s
        add = "".join(f'    "{b}_thr2": dict(model="AT", base="{b}", stl="(G[0,30] (rpm < {ch[b]["W"]})) -> (G[0,{tv[b]}] (speed < {ch[b]["V"]}))"),\n'
                      for b in ("AT6b", "AT6c"))
        s = s.replace(anchor, anchor + "    # v16-A _thr2 (research/laya_v16A_protocol.md §2 selection)\n" + add)
        arch.write_text(s)
    st = REPO / "experiments/sf/stl_arch.py"; s = st.read_text()
    if "AT6b_thr2" not in s:
        anchor = 'AT_REQS["AT6c_thr"] = lambda v, w, g: _at6(v, w, 20, 62, 2900)\n'
        assert anchor in s
        add = "".join(f'AT_REQS["{b}_thr2"] = lambda v, w, g: _at6(v, w, {tv[b]}, {ch[b]["V"]}, {ch[b]["W"]})\n' for b in ("AT6b", "AT6c"))
        s = s.replace(anchor, anchor + "# v16-A _thr2 (research/laya_v16A_protocol.md §2 selection)\n" + add)
        st.write_text(s)
    src = CONTAM.read_bytes()
    assert hashlib.sha256(src).hexdigest() == CONTAM_SHA
    t = src.decode("utf-8")
    a1 = '    AT6c_ren_phi = "((G[0, 30] (sig04 <= 3000)) -> (G[0,20] (sig03 <= 65)))"\n'
    a2 = '        "AT6c_ren": RTAMTDense(AT6c_ren_phi, {"sig03": 0, "sig04": 1}),\n'
    assert a1 in t and a2 in t
    t = t.replace(a1, a1 + "    # v16-A _thr2 (names kept, memorised answers voided; laya_v16A_protocol.md §2)\n" + "".join(
        f'    {b}_thr2_phi = "((G[0, 30] (rpm <= {ch[b]["W"]})) -> (G[0,{tv[b]}] (speed <= {ch[b]["V"]})))"\n' for b in ("AT6b", "AT6c")))
    t = t.replace(a2, a2 + "".join(f'        "{b}_thr2": RTAMTDense({b}_thr2_phi, {{"speed": 0, "rpm": 1}}),\n' for b in ("AT6b", "AT6c")))
    out = REPO / "experiments/laya_v16/pc/autotrans_thr2_specs.py"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(t.encode("utf-8"))
    print(json.dumps(ch), hashlib.sha256(t.encode()).hexdigest()[:12])


if __name__ == "__main__":
    main()
