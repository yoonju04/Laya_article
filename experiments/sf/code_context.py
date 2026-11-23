"""Full, untruncated, mechanical text rendering of a Simulink .mdl (text format) for the v2 hint pipeline.

v1's code_digest had three information losses found after the pilot: (1) numeric arrays cut at 24 elements,
(2) Stateflow initial values (nested under props{}) never extracted, (3) per-chart duplicates collapsed, and it
listed only Stateflow/lookup blocks (no Gain/Integrator/Sum/Constant/Fcn blocks, no signal lines), so the vehicle
dynamics were invisible. code_context renders, with the same generic rules for every model:
  * per subsystem (path), every block: BlockType, name and its numeric/expression parameters (whitelist below);
    workspace variables from the model .mat are expanded in full
  * per subsystem, every signal line "src:port -> dst:port" (branches expanded)
  * every Stateflow chart: its states, transitions and data (scope, name, initialValue)
Nothing here sees a simulation, robustness value or verdict.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

PARAMS = ("Gain", "InitialCondition", "Value", "Expr", "Inputs", "Operator", "Table", "InputValues", "RowIndex",
          "ColumnIndex", "UpperLimit", "LowerLimit", "UpperSaturationLimit", "LowerSaturationLimit", "Numerator",
          "Denominator", "Threshold", "Criteria", "Port", "Ports", "SourceType", "MaskValueString", "MaskVariables",
          "OutputDataTypeScalingMode", "Function", "MATLABFcn", "SampleTime", "Multiplication", "IconShape",
          "relop", "Operator", "DelayLength", "BreakpointsForDimension1", "BreakpointsForDimension2", "Table", "ZeroCross")


def _fmt_arr(v) -> str:
    a = np.asarray(v, dtype=float)
    shp = "x".join(str(s) for s in a.shape)
    return f"[{shp}: " + " ".join(f"{x:.6g}" for x in a.ravel()) + "]"


def _parse_tree(text: str):
    """Minimal recursive parser of the .mdl brace format -> nested (key, value|children) lists."""
    lines = text.splitlines()
    pos = 0

    def node():
        nonlocal pos
        items = []
        while pos < len(lines):
            s = lines[pos].strip()
            pos += 1
            if not s:
                continue
            if s == "}":
                return items
            if s.endswith("{"):
                items.append((s[:-1].strip(), node()))
            else:
                m = re.match(r"(\S+)\s+(.*)$", s)
                if m:
                    items.append((m.group(1), m.group(2).strip()))
                elif items and isinstance(items[-1][1], str) and s.startswith('"'):
                    k, v = items[-1]
                    items[-1] = (k, v[:-1] + s[1:] if v.endswith('"') else v + s)
        return items
    return node()


def _kv(items, k, default=None):
    for kk, v in items:
        if kk == k and isinstance(v, str):
            return v.strip('"')
    return default


def _render_system(items, path, mat, out):
    blocks, lines, subs = [], [], []
    for k, v in items:
        if k == "Block" and isinstance(v, list):
            bt, name = _kv(v, "BlockType", "?"), _kv(v, "Name", "?").replace("\\n", " ")
            ps = []
            for kk, vv in v:
                if kk in PARAMS and isinstance(vv, str):
                    val = vv.strip('"')
                    ps.append(f"{kk}={val}" + (_fmt_arr(mat[val]) if val in mat else ""))
            masks = []

            def walk(it):
                for kk, vv in it:
                    if isinstance(vv, list) and kk != "System":
                        nm, val = _kv(vv, "Name"), _kv(vv, "Value")
                        if nm is not None and val is not None and _kv(vv, "Type", "").endswith("MaskParameter") or (
                                nm is not None and val is not None and kk == "Object" and _kv(vv, "Prompt") is not None):
                            masks.append(f"{nm}={val}" + (_fmt_arr(mat[val]) if val in mat else ""))
                        walk(vv)
            walk(v)
            if masks:
                ps.append("mask{" + ", ".join(masks) + "}")
            blocks.append(f"  [{bt}] {name}" + (" | " + ", ".join(dict.fromkeys(ps)) if ps else ""))
            sysv = [vv for kk, vv in v if kk == "System" and isinstance(vv, list)]
            for s in sysv:
                subs.append((s, f"{path}/{name}"))
        elif k == "Line" and isinstance(v, list):
            src = f"{_kv(v, 'SrcBlock', '?')}:{_kv(v, 'SrcPort', '?')}".replace("\\n", " ")

            def dsts(it):
                r = []
                if _kv(it, "DstBlock"):
                    r.append(f"{_kv(it, 'DstBlock')}:{_kv(it, 'DstPort', '?')}".replace("\\n", " "))
                for kk, vv in it:
                    if kk == "Branch" and isinstance(vv, list):
                        r.extend(dsts(vv))
                return r
            lines.append(f"  {src} -> {', '.join(dsts(v))}")
    out.append(f"SYSTEM {path}")
    out.extend(blocks)
    if lines:
        out.append(" lines:")
        out.extend(lines)
    for s, p in subs:
        _render_system(s, p, mat, out)


def _stateflow(tree, out):
    sf = [v for k, v in tree if k == "Stateflow"]
    if not sf:
        return
    sf = sf[0]
    charts = {_kv(v, "id"): _kv(v, "name") for k, v in sf if k == "chart"}
    states = {_kv(v, "id"): v for k, v in sf if k == "state"}

    def chart_of(v):
        for kk, vv in v:
            if kk in ("chart", "linkNode") and isinstance(vv, str):
                ids = re.findall(r"\d+", vv)
                for i in ids:
                    if i in charts:
                        return charts[i]
        return "?"

    def label(v):
        return re.sub(r"\s+", " ", (_kv(v, "labelString", "") or "").replace("\\n", " ")).strip()
    sname = {i: label(v).split(" ")[0] for i, v in states.items()}
    for cid, cname in charts.items():
        out.append(f"STATEFLOW CHART {cname}")
        for i, v in states.items():
            if chart_of(v) == cname:
                out.append(f"  state: {label(v)}")
        for k, v in sf:
            if k == "transition" and chart_of(v) == cname:
                src = [vv for kk, vv in v if kk == "src"]
                dst = [vv for kk, vv in v if kk == "dst"]
                s_id = _kv(src[0], "id") if src else None
                d_id = _kv(dst[0], "id") if dst else None
                s = sname.get(s_id, f"junction{s_id}") if s_id else "(default)"
                d = sname.get(d_id, f"junction{d_id}") if d_id else "?"
                out.append(f"  transition: {s} -> {d} : {label(v) or '(no label)'}")
        for k, v in sf:
            if k == "data" and chart_of(v) == cname:
                props = [vv for kk, vv in v if kk == "props"]
                iv = _kv(props[0], "initialValue") if props else None
                out.append(f"  data: {(_kv(v, 'scope', '?') or '?').replace('_DATA', '').lower()} {_kv(v, 'name')}"
                           + (f" init={iv}" if iv not in (None, "") else ""))


def code_context(mdl_path: Path, mat_path: Path | None = None) -> str:
    text = Path(mdl_path).read_text(errors="replace")
    mat = {}
    if mat_path is not None and Path(mat_path).exists():
        import scipy.io
        mat = {k: v for k, v in scipy.io.loadmat(str(mat_path)).items() if not k.startswith("__")}
    tree = _parse_tree(text)
    out = []
    model = [v for k, v in tree if k == "Model"]
    if model:
        sysv = [v for k, v in model[0] if k == "System"]
        if sysv:
            _render_system(sysv[0], _kv(sysv[0], "Name", "root"), mat, out)
    _stateflow(tree, out)
    used = [k for k in mat if re.search(r"\b%s\b" % re.escape(k), text)]
    if used:
        out.append("MODEL WORKSPACE (.mat) VARIABLES REFERENCED BY THE MODEL:")
        for k in used:
            out.append(f"  {k}={_fmt_arr(mat[k])}")
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    print(code_context(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None))
