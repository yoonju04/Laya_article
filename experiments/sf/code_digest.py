"""Mechanical, system-agnostic text digest of a Simulink .mdl (text format) for the Laya hint state.

Same rules for every model; nothing is hand-picked per benchmark (a hand-written summary would be an expert hint).
Section order (fixed, generic): transitions, states, data, lookup tables, ports, workspace constants:
  * every Stateflow state label (whitespace collapsed) and every transition "SRC -> DST : label"
    (SRC/DST = first line of the state label, or "junction<id>"; default transitions shown as "(default) -> DST")
  * every Stateflow data item: scope + name (+ initialValue when present)
  * every lookup-table block (BlockType Lookup / Lookup_n-D / Lookup2D): block name, Table / InputValues /
    RowIndex / ColumnIndex / BreakpointsForDimension* parameters; if a parameter is a variable stored in the model's
    data .mat (given), its values are printed (rounded to 4 significant digits, at most MAX_ELEMS numbers)
  * root-level Inport / Outport names
The digest never sees a simulation, a requirement verdict or an answer. Size is reported in characters; the Laya
state budget (tokens) is enforced by the caller.
"""
from __future__ import annotations

import re
from pathlib import Path

MAX_ELEMS = 24
LOOKUP_TYPES = {"Lookup", "Lookup_n-D", "Lookup2D", "Lookup2D_n-D"}


def _blocks(text: str):
    """Yield (depth, block-type, name, params dict) for every 'Block {' with direct key/value lines."""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].strip() == "Block {":
            depth, j, params = 1, i + 1, {}
            while j < len(lines) and depth > 0:
                s = lines[j].strip()
                if s.endswith("{"):
                    depth += 1
                elif s == "}":
                    depth -= 1
                elif depth == 1:
                    m = re.match(r"(\w+)\s+(.*)$", s)
                    if m:
                        params.setdefault(m.group(1), m.group(2).strip().strip('"'))
                j += 1
            yield params
        i += 1


def _sf_objects(text: str, kind: str):
    """Top-level Stateflow objects of a kind ('state', 'transition', 'data', 'junction') as dicts of simple fields,
    with nested src/dst ids for transitions."""
    out = []
    for m in re.finditer(r"^  %s \{\n(.*?)^  \}" % kind, text, flags=re.S | re.M):
        body = m.group(1)
        d = {}
        for k in ("id", "labelString", "name", "scope", "initialValue", "chart"):
            mm = re.search(r"^\s{4}%s\s+(.*)$" % k, body, flags=re.M)
            if mm:
                d[k] = mm.group(1).strip().strip('"')
        for side in ("src", "dst"):
            mm = re.search(r"^\s{4}%s \{\n\s+id\s+(\d+)" % side, body, flags=re.M)
            d[side] = mm.group(1) if mm else None
        out.append(d)
    return out


def _clean(label: str) -> str:
    return re.sub(r"\s+", " ", label.replace("\\n", " ")).strip()


def _fmt(v) -> str:
    import numpy as np
    a = np.asarray(v, dtype=float).ravel()
    a = a[: MAX_ELEMS]
    s = " ".join(f"{x:.4g}" for x in a)
    return f"[{s}]" if np.asarray(v).size <= MAX_ELEMS else f"[{s} ...]"


def digest(mdl_path: Path, mat_path: Path | None = None) -> str:
    text = Path(mdl_path).read_text(errors="replace")
    mat = {}
    if mat_path is not None and Path(mat_path).exists():
        import scipy.io
        mat = {k: v for k, v in scipy.io.loadmat(str(mat_path)).items() if not k.startswith("__")}
    states = _sf_objects(text, "state")
    sname = {s["id"]: _clean(s.get("labelString", "")).split(" ")[0] for s in states if s.get("id")}
    out = []
    trans = _sf_objects(text, "transition")
    if trans:
        out.append("STATEFLOW TRANSITIONS:")
        for t in trans:
            src = sname.get(t["src"], f"junction{t['src']}") if t["src"] else "(default)"
            dst = sname.get(t["dst"], f"junction{t['dst']}") if t["dst"] else "?"
            out.append(f"- {src} -> {dst} : {_clean(t.get('labelString', '')) or '(no label)'}")
    if states:
        out.append("STATEFLOW STATES:")
        for s in states:
            lab = _clean(s.get("labelString", ""))
            if lab:
                out.append(f"- {lab}")
    data = _sf_objects(text, "data")
    if data:
        out.append("STATEFLOW DATA:")
        for d in data:
            if d.get("name"):
                iv = f" init={d['initialValue']}" if d.get("initialValue") else ""
                out.append(f"- {d.get('scope', '?').replace('_DATA', '').lower()} {d['name']}{iv}")
    luts = []
    ports = {"Inport": [], "Outport": []}
    for p in _blocks(text):
        bt = p.get("BlockType", "")
        if bt in LOOKUP_TYPES or p.get("SourceType", "").startswith("Lookup"):
            keys = [k for k in p if k in ("Table", "InputValues", "RowIndex", "ColumnIndex") or k.startswith("BreakpointsForDimension")]
            items = []
            for k in keys:
                v = p[k]
                if v in mat:
                    items.append(f"{k}={v}{_fmt(mat[v])}")
                else:
                    items.append(f"{k}={v}")
            luts.append(f"- {_clean(p.get('Name', '?'))}: " + ", ".join(items))
        elif bt in ports and p.get("Name"):
            ports[bt].append(_clean(p["Name"]))
    if luts:
        out.append("LOOKUP TABLES:")
        out.extend(luts)
    for k in ("Inport", "Outport"):
        if ports[k]:
            out.append(f"{k.upper()}S (all levels): " + ", ".join(dict.fromkeys(ports[k])))
    mdl_vars = [k for k in mat if re.search(r"\b%s\b" % re.escape(k), text) and k not in " ".join(luts)]
    if mdl_vars:
        out.append("MODEL WORKSPACE CONSTANTS USED IN THE MODEL:")
        for k in mdl_vars:
            out.append(f"- {k}={_fmt(mat[k])}")
    return "\n".join(_dedupe(out))


def _dedupe(lines: list[str]) -> list[str]:
    """Identical lines (e.g. the same chart instantiated k times) are printed once with '(xk)'; order kept."""
    from collections import Counter
    c = Counter(lines)
    seen, out = set(), []
    for ln in lines:
        if ln in seen:
            continue
        seen.add(ln)
        out.append(ln + (f" (x{c[ln]})" if c[ln] > 1 and ln.startswith("- ") else ""))
    return out


if __name__ == "__main__":
    import sys
    print(digest(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None))
