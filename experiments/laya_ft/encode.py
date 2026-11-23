"""Compressed, deterministic, model-agnostic text encoding of a Simulink .mdl for Laya (1024-token limit).

Pipeline (all mechanical; nothing here sees a simulation, robustness value, verdict or Laya answer):
  1. parse the .mdl brace tree (reuses experiments.sf.code_context._parse_tree, read-only import)
  2. build a hierarchy-flattened block graph: subsystem boundaries, root/inner Inport/Outport and Trigger/Enable ports
     are contracted away, so only leaf blocks remain (Stateflow charts stay one node with a compact chart section)
  3. prune to the cone of influence of the spec signals (ancestors of the target outputs, incl. constants/loops)
  4. render: SIG line, N lines (id Type name key-params), E line (edges grouped by source), CHART sections
  5. if the caller supplies a token counter + budget, choose the lowest information-loss level L0..L5 that fits
     (fixed, ordered drops -- see LEVELS); if even L5 does not fit the caller falls back to chunk() (sections)
Neutral renaming (rename='neutral') applies the same consistent mapping idea as experiments/sf/contam.py (I/O ->
sigNN via io_map, every other identifier -> blkNN by order of first appearance in the *encoding*), mechanically.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from experiments.sf.code_context import _parse_tree, _kv

LEVELS = {
    0: "full compact encoding",
    1: "drop unresolved mask-parameter lines",
    2: "lookup tables: drop value min..max (keep dims, axis range, monotonicity)",
    3: "drop Stateflow parameter/local declarations and bare-state entries",
    4: "keep only essential block parameters; drop lookup axis breakpoints (keep table dims/range/monotonicity)",
    5: "drop block names (keep type + parameters)",
}
# parameters kept (key -> short key). Port/SampleTime/ZeroCross/data-type and mask-variable bookkeeping are never kept.
PARAM_KEYS = {"Gain": "K", "InitialCondition": "ic", "Value": "val", "Expr": "expr", "Inputs": "in", "Operator": "op",
              "UpperLimit": "hi", "LowerLimit": "lo", "UpperSaturationLimit": "sathi", "LowerSaturationLimit": "satlo",
              "Numerator": "num", "Denominator": "den", "Threshold": "thr", "Criteria": "crit", "relop": "relop",
              "Function": "fn", "MATLABFcn": "fn", "Multiplication": "mult", "DelayLength": "delay",
              "DelayTime": "delay", "Bias": "bias", "Slope": "slope"}
ESSENTIAL = {"Gain", "Value", "Expr", "Inputs", "Operator", "InitialCondition", "UpperSaturationLimit",
             "LowerSaturationLimit", "DelayLength", "DelayTime", "Bias", "Slope", "UpperLimit", "LowerLimit", "Numerator", "Denominator", "relop", "Threshold",
             "Function"}  # Function (MinMax min|max) added 2026-11-22 for laya-ft rows: without it max(driver, cmd) is unreadable
TABLE_KEYS = {"RowIndex": "rows", "ColumnIndex": "cols", "BreakpointsForDimension1": "bp1",
              "BreakpointsForDimension2": "bp2", "InputValues": "x", "Table": "tab"}
SMALL_ARRAY = 6            # arrays up to this length are printed in full (gear ratios, transfer-function coefficients)
PIN_TYPES = {"Inport", "Outport", "TriggerPort", "EnablePort", "ActionPort"}
KEEP_WORDS = {"state", "transition", "data", "entry", "during", "exit", "default", "input", "output", "parameter", "local",
              "constant", "after", "before", "tick", "sec", "msec", "every", "when", "u", "pi", "inf", "eps", "off", "on",
              "if", "else", "elseif", "end", "for", "while", "true", "false", "sin", "cos", "tan", "abs", "sqrt", "exp",
              "log", "min", "max", "sign", "floor", "ceil", "round", "mod", "atan", "atan2", "pow", "sat", "in", "op",
              "K", "ic", "delay", "bias", "slope", "d1", "d2", "val", "expr", "relop", "num", "den", "thr", "tab", "rows", "cols", "x", "fn", "mult", "crit",
              "hi", "lo", "sathi", "satlo", "inc", "dec", "nonmono", "const", "mask", "T", "SIG", "N", "E", "CHART"}
ID_RE = re.compile(r"(?<![0-9A-Za-z_])([A-Za-z_][A-Za-z0-9_]*)")


# ----------------------------------------------------------------------------------------------- graph
@dataclass
class Node:
    nid: str
    path: str
    name: str
    btype: str
    params: dict
    pin_kind: str | None = None          # for pins: 'in'|'out'|'trig'
    pin_no: str | None = None
    root_io: bool = False
    chart: str | None = None


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\\n", " ")).strip()


def _load_system(items, path):
    blocks, lines = {}, []
    for k, v in items:
        if k == "Block" and isinstance(v, list):
            name = _clean(_kv(v, "Name", "?"))
            b = dict(type=_kv(v, "BlockType", "?"), name=name, params={kk: vv.strip('"') for kk, vv in v
                                                                     if isinstance(vv, str)}, sub=None)
            masks = []

            def walk(it):
                for kk, vv in it:
                    if isinstance(vv, list) and kk != "System":
                        nm, val = _kv(vv, "Name"), _kv(vv, "Value")
                        if nm is not None and val is not None and (_kv(vv, "Type", "").endswith("MaskParameter") or (
                                kk == "Object" and _kv(vv, "Prompt") is not None)):
                            masks.append((nm, val))
                        walk(vv)
            walk(v)
            b["masks"] = masks
            sysv = [vv for kk, vv in v if kk == "System" and isinstance(vv, list)]
            if sysv:
                b["sub"] = _load_system(sysv[0], f"{path}/{name}")
            blocks[name] = b
        elif k == "Line" and isinstance(v, list):
            src = (_clean(_kv(v, "SrcBlock", "?")), _kv(v, "SrcPort", "1"))

            def dsts(it):
                r = []
                if _kv(it, "DstBlock"):
                    r.append((_clean(_kv(it, "DstBlock")), _kv(it, "DstPort", "1")))
                for kk, vv in it:
                    if kk == "Branch" and isinstance(vv, list):
                        r.extend(dsts(vv))
                return r
            lines.append((src, dsts(v)))
    return dict(path=path, blocks=blocks, lines=lines)


def _load_mat(mat_path):
    if mat_path is None or not Path(mat_path).exists():
        return {}
    import scipy.io
    return {k: np.asarray(v, dtype=float) for k, v in scipy.io.loadmat(str(mat_path)).items()
            if not k.startswith("__") and np.asarray(v).dtype.kind in "fiu"}


def _chart_texts(tree):
    sf = [v for k, v in tree if k == "Stateflow"]
    if not sf:
        return {}
    sf = sf[0]
    charts = {_kv(v, "id"): _kv(v, "name") for k, v in sf if k == "chart"}
    states = {_kv(v, "id"): v for k, v in sf if k == "state"}

    def chart_of(v):
        for kk, vv in v:
            if kk in ("chart", "linkNode") and isinstance(vv, str):
                for i in re.findall(r"\d+", vv):
                    if i in charts:
                        return charts[i]
        return "?"

    def label(v):
        return re.sub(r"\s+", " ", (_kv(v, "labelString", "") or "").replace("\\n", " ")).strip()
    sname = {i: label(v).split(" ")[0] for i, v in states.items()}
    out = {}
    for cname in charts.values():
        st, tr, da = [], [], []
        for i, v in states.items():
            if chart_of(v) == cname:
                st.append(label(v))
        for k, v in sf:
            if k == "transition" and chart_of(v) == cname:
                src = [vv for kk, vv in v if kk == "src"]
                dst = [vv for kk, vv in v if kk == "dst"]
                s_id = _kv(src[0], "id") if src else None
                d_id = _kv(dst[0], "id") if dst else None
                s = sname.get(s_id, f"j{s_id}") if s_id else "*"
                d = sname.get(d_id, f"j{d_id}") if d_id else "?"
                tr.append((s, d, label(v)))
            if k == "data" and chart_of(v) == cname:
                props = [vv for kk, vv in v if kk == "props"]
                iv = _kv(props[0], "initialValue") if props else None
                da.append(((_kv(v, "scope", "?") or "?").replace("_DATA", "").lower(), _kv(v, "name"), iv))
        out[cname] = dict(states=st, trans=tr, data=da)
    return out


@dataclass
class Graph:
    nodes: dict = field(default_factory=dict)       # nid -> Node (leaf nodes + root IO)
    edges: list = field(default_factory=list)       # (src, dst, port)
    charts: dict = field(default_factory=dict)      # chart name -> dict
    mat: dict = field(default_factory=dict)
    maskvars: dict = field(default_factory=dict)    # subsystem inner path -> {mask param: expression}


def build_graph(mdl_path, mat_path=None) -> Graph:
    text = Path(mdl_path).read_text(errors="replace")
    tree = _parse_tree(text)
    model = [v for k, v in tree if k == "Model"]
    sysv = [v for k, v in model[0] if k == "System"]
    root = _load_system(sysv[0], _kv(sysv[0], "Name", "root"))
    g = Graph(mat=_load_mat(mat_path), charts=_chart_texts(tree))
    allnodes: dict[str, Node] = {}

    def nid_of(path, name):
        return f"{path}/{name}"

    def pin_no(blk, order):
        return blk["params"].get("Port") or str(order)

    def walk(sys, is_root):
        n_in = n_out = 0
        for name, b in sys["blocks"].items():
            t = b["type"]
            nid = nid_of(sys["path"], name)
            if b["sub"] is not None and t == "SubSystem":
                if b.get("masks"):
                    g.maskvars[b["sub"]["path"]] = dict(b["masks"])
                walk(b["sub"], False)
                continue
            node = Node(nid, sys["path"], name, t, dict(b["params"]))
            node.params["__masks"] = b.get("masks", [])
            if t == "Inport":
                n_in += 1
                node.pin_kind, node.pin_no, node.root_io = "in", pin_no(b, n_in), is_root
            elif t == "Outport":
                n_out += 1
                node.pin_kind, node.pin_no, node.root_io = "out", pin_no(b, n_out), is_root
            elif t in ("TriggerPort", "EnablePort", "ActionPort"):
                node.pin_kind = "trig"
            if t == "S-Function":
                last = sys["path"].split("/")[-1]
                node.chart = last if last in g.charts else (next(iter(g.charts)) if len(g.charts) == 1 else None)
            allnodes[nid] = node

    walk(root, True)

    def find_sys(path):
        cur = root
        for part in path.split("/")[1:]:
            cur = cur["blocks"][part]["sub"]
        return cur

    def dst_resolve(sys, blk, port):
        b = sys["blocks"].get(blk)
        if b is None:
            return None
        if b["sub"] is not None and b["type"] == "SubSystem":
            inner = b["sub"]
            for nm, ib in inner["blocks"].items():
                if port in ("trigger", "enable", "ifaction") and ib["type"] in ("TriggerPort", "EnablePort", "ActionPort"):
                    return nid_of(inner["path"], nm), "t"
            ins = [(nm, ib) for nm, ib in inner["blocks"].items() if ib["type"] == "Inport"]
            for i, (nm, ib) in enumerate(ins, 1):
                if pin_no(ib, i) == port:
                    return nid_of(inner["path"], nm), port
            return None
        return nid_of(sys["path"], blk), port

    def src_resolve(sys, blk, port):
        b = sys["blocks"].get(blk)
        if b is None:
            return None
        if b["sub"] is not None and b["type"] == "SubSystem":
            inner = b["sub"]
            outs = [(nm, ib) for nm, ib in inner["blocks"].items() if ib["type"] == "Outport"]
            for i, (nm, ib) in enumerate(outs, 1):
                if pin_no(ib, i) == port:
                    return nid_of(inner["path"], nm)
            return None
        return nid_of(sys["path"], blk)

    edges = []

    def collect(sys):
        for src, dsts in sys["lines"]:
            s = src_resolve(sys, *src)
            for d in dsts:
                r = dst_resolve(sys, *d)
                if s and r:
                    edges.append((s, r[0], r[1]))
        for b in sys["blocks"].values():
            if b["sub"] is not None and b["type"] == "SubSystem":
                collect(b["sub"])
    collect(root)
    # trigger/enable pins act as control inputs of the leaf blocks feeding the subsystem's Outports
    extra = []
    for nid, n in allnodes.items():
        if n.pin_kind == "trig":
            for (a, p, _) in edges:
                pass
            sysn = [e for e in edges if False]
    by_path_out = {}
    for nid, n in allnodes.items():
        if n.pin_kind == "out" and not n.root_io:
            by_path_out.setdefault(n.path, []).append(nid)
    for nid, n in allnodes.items():
        if n.pin_kind == "trig":
            for o in by_path_out.get(n.path, []):
                for (a, p, _) in list(edges):
                    if p == o:
                        extra.append((nid, a, "t"))
    edges += extra
    # contract non-root pins
    pins = [nid for nid, n in allnodes.items() if n.pin_kind and not n.root_io]
    for p in pins:
        ins_ = [e for e in edges if e[1] == p and e[0] != p]
        outs = [e for e in edges if e[0] == p and e[1] != p]
        edges = [e for e in edges if e[0] != p and e[1] != p]
        for a, _, _ in ins_:
            for _, b, bp in outs:
                edges.append((a, b, bp))
    keep = {nid for nid, n in allnodes.items() if not (n.pin_kind and not n.root_io)}
    seen, e2 = set(), []
    for a, b, p in edges:
        if a in keep and b in keep and (a, b, p) not in seen:
            seen.add((a, b, p))
            e2.append((a, b, p))
    g.nodes = {nid: allnodes[nid] for nid in allnodes if nid in keep}
    g.edges = e2
    return g


def cone(g: Graph, targets: list[str] | None):
    """Ancestors (incl. the targets) of the target root Outports; targets=None -> all root Outports."""
    outs = [nid for nid, n in g.nodes.items() if n.root_io and n.pin_kind == "out"]
    if targets is not None:
        tl = {t.lower() for t in targets}
        sel = [o for o in outs if g.nodes[o].name.lower() in tl]
        outs = sel or outs
    pred = {}
    for a, b, _ in g.edges:
        pred.setdefault(b, []).append(a)
    seen, st = set(outs), list(outs)
    while st:
        x = st.pop()
        for a in pred.get(x, []):
            if a not in seen:
                seen.add(a)
                st.append(a)
    return seen


# ----------------------------------------------------------------------------------------------- render
_ALPHA = json.loads((Path(__file__).with_name("id_alphabet.json")).read_text())["ids"]   # 527 single-token ids


_POOL = _ALPHA[::-1]           # neutral names: single-token ids taken from the END of the alphabet (node ids use the start)


class Namer:
    def __init__(self, mode: str, io_map: dict | None):
        self.mode, self.io = mode, {k.lower(): v for k, v in (io_map or {}).items()}
        self.map: dict[str, str] = {}

    def ident(self, s: str) -> str:
        if self.mode == "keep" or s in KEEP_WORDS or s.lower() in KEEP_WORDS:
            return s
        if s.lower() in self.io:
            return self.io[s.lower()]
        if s not in self.map:
            self.map[s] = _POOL[len(self.map)]
        return self.map[s]

    def text(self, s: str) -> str:
        return s if self.mode == "keep" else ID_RE.sub(lambda m: self.ident(m.group(1)), s)

    def name(self, s: str) -> str:
        """a block/signal name (possibly multi-word) -> one word"""
        if self.mode == "keep":
            return s.replace(" ", "_")
        low = s.lower()
        if low in self.io:
            return self.io[low]
        if s not in self.map:
            self.map[s] = _POOL[len(self.map)]
        return self.map[s]


def _num(x) -> str:
    return f"{float(x):.4g}"


def _mono(a: np.ndarray) -> str:
    d = np.diff(a)
    return "inc" if (d >= 0).all() else "dec" if (d <= 0).all() else "mix"


# --- variable resolution: workspace (.mat) variables, optionally through subsystem mask parameters
_IDX = re.compile(r"(\w+)\(\s*(:|\d+)\s*(?:,\s*(:|\d+)\s*)?\)")


def _index(arr: np.ndarray, i, j):
    a = np.atleast_2d(arr)
    if arr.ndim <= 1 or (arr.ndim == 2 and 1 in arr.shape and j is None):
        v = arr.ravel()
        return v if i == ":" else v[[int(i) - 1]]
    r = a if i == ":" else a[[int(i) - 1], :]
    return r if j in (None, ":") else r[:, [int(j) - 1]] if j != ":" else r


def _eval_expr(expr: str, scope) -> float | None:
    """numeric value of a mask expression like 'vehicledata(6)/vehicledata(4)*vehicledata(1)' (scalars, + - * / only)"""
    def sub(m):
        a = scope(m.group(0))
        return _num(a.ravel()[0]) if a is not None and a.size == 1 else "?"
    e = _IDX.sub(lambda m: sub(m), expr)
    e = ID_RE.sub(lambda m: sub(m) if scope(m.group(1)) is not None else "?", e)
    if "?" in e or not re.fullmatch(r"[0-9eE+\-*/(). ]+", e):
        return None
    try:
        return float(eval(e, {"__builtins__": {}}))
    except Exception:
        return None


def make_resolver(g: Graph, path: str):
    def lookup(name: str, depth=0):
        name = name.strip()
        if depth > 4:
            return None
        if re.fullmatch(r"-?\d+(\.\d+)?([eE][-+]?\d+)?", name):
            return np.array([float(name)])
        m = re.fullmatch(r"\[([^\[\]]*)\]", name)
        if m:
            body = m.group(1).strip()
            r = re.fullmatch(r"(-?\d+)\s*:\s*(-?\d+)", body)
            try:
                return (np.arange(int(r.group(1)), int(r.group(2)) + 1, dtype=float) if r else
                        np.array([float(t) for t in re.split(r"[\s,;]+", body) if t]))
            except ValueError:
                return None
        m = _IDX.fullmatch(name)
        if m and m.group(1) in g.mat:
            return _index(g.mat[m.group(1)], m.group(2), m.group(3))
        if name in g.mat:
            return g.mat[name]
        p = path
        while p:
            mv = g.maskvars.get(p, {})
            if name in mv and mv[name].strip() != name:
                ex = mv[name].strip()
                r = lookup(ex, depth + 1)
                if r is not None:
                    return r
                v = _eval_expr(ex, lambda t: lookup(t, depth + 1))
                return None if v is None else np.array([v])
            p = p.rsplit("/", 1)[0] if "/" in p else ""
        return None
    return lookup


_OPS = re.compile(r"\s*(==|~=|!=|<=|>=|&&|\|\||[=<>+*/-])\s*")


def _tight(s: str) -> str:
    """whitespace-normalise code text: no spaces around operators, no trailing ';'"""
    return _OPS.sub(r"\1", re.sub(r"\s+", " ", s)).replace(";", " ").strip().replace("  ", " ")


def _subst(expr: str, lookup, nm: Namer) -> str:
    """replace identifiers that resolve to scalars by their value; others stay (renamed when neutral)"""
    expr = _tight(expr.split("%")[0])           # '%' starts a comment (also removes Stateflow's default label template)
    def f(m):
        a = lookup(m.group(1)) if m.group(1) not in KEEP_WORDS else None
        return _num(a.ravel()[0]) if a is not None and a.size == 1 else nm.ident(m.group(1))
    return ID_RE.sub(f, expr)


def _arr_summary(a: np.ndarray, stats: bool = True) -> str:
    if a.size == 1:
        return _num(a.ravel()[0])
    if a.ndim == 2 and min(a.shape) == 1:
        a = a.ravel()
    if a.ndim == 1 and a.size <= SMALL_ARRAY:
        return "[" + " ".join(_num(x) for x in a) + "]"
    if a.ndim == 1:
        return f"{a.size}:{_num(a.min())}..{_num(a.max())} {_mono(a)}" if stats else f"{a.size} {_mono(a)}"
    d1 = {_mono(a[:, j]) for j in range(a.shape[1])}
    d2 = {_mono(a[i, :]) for i in range(a.shape[0])}
    m1 = next(iter(d1)) if len(d1) == 1 else "mix"
    m2 = next(iter(d2)) if len(d2) == 1 else "mix"
    return (f"{a.shape[0]}x{a.shape[1]}:{_num(a.min())}..{_num(a.max())}" if stats else f"{a.shape[0]}x{a.shape[1]}") \
        + f" d1:{m1} d2:{m2}"


def _is_index_axis(a: np.ndarray) -> bool:
    a = a.ravel()
    return a.size > 0 and np.array_equal(a, np.arange(1, a.size + 1))


def _render_params(n: Node, g: Graph, lvl: int, nm: Namer, dropped: dict) -> str:
    p, lookup = n.params, make_resolver(g, n.path)
    ps = []
    for k, short in PARAM_KEYS.items():
        if k in p:
            if lvl >= 4 and k not in ESSENTIAL:
                dropped["nonessential_params"] += 1
                continue
            a = lookup(p[k])
            ps.append(f"{short}={_arr_summary(a) if a is not None and a.size > 1 else _subst(p[k], lookup, nm)}")
    if n.btype in ("Lookup", "Lookup2D", "Lookup_n-D", "LookupNDDirect"):
        for k, short in TABLE_KEYS.items():
            if k not in p:
                continue
            a = lookup(p[k])
            if a is None:
                ps.append(f"{short}={nm.text(p[k])}")
                continue
            if short != "tab" and (_is_index_axis(a) or lvl >= 4):
                if lvl >= 4 and not _is_index_axis(a):
                    dropped["table_axes"] += 1
                continue                                   # trivial 1..n index axis carries no information
            if short == "tab" and lvl >= 2:
                dropped["table_value_ranges"] += 1
            ps.append(f"{short}={_arr_summary(a, lvl < 2 or short != 'tab')}")
    return ",".join(ps)


def _render_chart(cname, ch, lvl, nm, dropped, lookup):
    out = [f"CHART {nm.name(cname)}"]
    for s in ch["states"]:
        if " " in s:                                       # states with an action; bare states appear in transitions
            out.append(_subst(s, lookup, nm))
        elif lvl < 3:
            pass
    for s, d, lab in ch["trans"]:
        out.append(f"{nm.text(s)}>{nm.text(d)}" + (f" {_subst(lab, lookup, nm)}" if lab else ""))
    io_in = [d[1] for d in ch["data"] if d[0] == "input"]
    io_out = [d[1] for d in ch["data"] if d[0] == "output"]
    if io_in or io_out:
        out.append("IO in:" + ",".join(nm.text(x) for x in io_in) + " out:" + ",".join(nm.text(x) for x in io_out))
    other = [(sc, name, iv) for sc, name, iv in ch["data"] if sc not in ("input", "output")]
    if lvl >= 3:
        dropped["chart_data_decls"] += len(other)
    else:
        for sc, name, iv in other:
            if iv not in (None, ""):
                out.append(f"D {nm.text(name)}={_subst(iv, lookup, nm)}")
    return out


@dataclass
class Encoded:
    text: str
    level: int
    dropped: dict
    stats: dict
    tokens: int | None = None


def render(g: Graph, lvl: int, targets, rename: str, io_map, inputs=None) -> Encoded:
    dropped = dict(nodes_outside_cone=0, mask_params=0, table_value_ranges=0, chart_data_decls=0,
                   nonessential_params=0, block_names=0, table_axes=0)
    keep = cone(g, targets)
    dropped["nodes_outside_cone"] = len(set(g.nodes) - keep)
    nm = Namer(rename, io_map)
    order = [nid for nid in g.nodes if nid in keep]
    order.sort(key=lambda x: (0 if g.nodes[x].pin_kind == "in" else 2 if g.nodes[x].pin_kind == "out" else 1))
    if len(order) > len(_ALPHA):
        raise ValueError(f"{len(order)} nodes exceed the {len(_ALPHA)} single-token ids -> use chunk()")
    ids = {nid: _ALPHA[i] for i, nid in enumerate(order)}
    nm.n_nodes = len(order)
    ins: dict[str, dict] = {}
    for a, b, p in g.edges:
        if a in keep and b in keep:
            ins.setdefault(b, {}).setdefault(p, []).append(a)
    lines, charts = [], []
    for nid in order:
        n = g.nodes[nid]
        label = f"{ids[nid]} "
        if n.pin_kind == "in":
            lines.append(label + f"IN {nm.name(n.name)}")
            continue
        label += "OUT" if n.pin_kind == "out" else n.btype
        if lvl < 5 or n.pin_kind == "out":
            label += " " + nm.name(n.name)
        else:
            dropped["block_names"] += 1
        pr = _render_params(n, g, lvl, nm, dropped) if n.pin_kind is None else ""
        if pr:
            label += f" ({pr})"
        if n.chart:
            label += f" @{nm.name(n.chart)}"
            charts.append(n.chart)
        pm = ins.get(nid, {})
        if pm:
            nums = sorted(int(k) for k in pm if k.isdigit())
            seq = [("/".join(ids[a] for a in pm[str(k)]) if str(k) in pm else "_") for k in range(1, (nums[-1] if nums else 0) + 1)]
            if "t" in pm:
                seq.append("t:" + "/".join(ids[a] for a in pm["t"]))
            label += " < " + " ".join(seq)
        lines.append(label)
    out = ["MODEL id Type name (params) < sources by input port, t=trigger"] + lines
    for sname, mv in sorted(g.maskvars.items()):
        unres = {k: v for k, v in mv.items() if make_resolver(g, sname)(k) is None}
        if lvl >= 1:
            dropped["mask_params"] += len(unres)
        elif unres:
            out.append(f"MASK {nm.name(sname.split('/')[-1])}: " + ",".join(f"{nm.ident(a)}={nm.text(b)}" for a, b in unres.items()))
    seen_body: dict[str, list] = {}
    for c in dict.fromkeys(charts):                      # identical chart bodies (e.g. 4 identical cars) are printed once
        body = _render_chart(c, g.charts[c], lvl, nm, dropped, make_resolver(g, ""))
        seen_body.setdefault("\n".join(sorted(body[1:])), []).append((c, body))
    for _, lst in seen_body.items():
        out.append("CHART " + " ".join(nm.name(c) for c, _ in lst))
        out += lst[0][1][1:]
    text = "\n".join(out)
    if rename != "keep" and len(order) + len(nm.map) > len(_ALPHA):
        raise ValueError("node ids + neutral names exceed the single-token id pool -> use chunk()")
    return Encoded(text, lvl, dropped, dict(nodes=len(order), nodes_total=len(g.nodes), edges=sum(len(v) for d in ins.values() for v in d.values()),
                                            charts=len(set(charts))))


def round_numbers(text: str, sig: int | None) -> str:
    """Mechanical number compaction (laya-ft rows, 2026-11-22): every decimal literal -> `sig` significant digits.
    Must be applied identically to training and evaluation states."""
    if not sig:
        return text
    return re.sub(r"(?<![\w.])-?\d+\.\d+(?:[eE][-+]?\d+)?", lambda m: f"{float(m.group(0)):.{sig}g}", text)


def encode(mdl_path, mat_path=None, *, targets=None, inputs=None, rename="keep", io_map=None, header: str = "",
           count_tokens=None, budget: int | None = None, level: int | None = None, number_sig: int | None = None) -> Encoded:
    """Lowest-loss level whose (header + encoding) token count is <= budget (budget = min over the questions of
    1024 - question head - 1, see measure_tokens.min_room). The L5 result may still not fit -> caller uses chunk()."""
    g = build_graph(mdl_path, mat_path)
    e = None
    for lv in ([level] if level is not None else range(6)):
        e = render(g, lv, targets, rename, io_map, inputs)
        e.text = round_numbers(e.text, number_sig)
        if count_tokens is not None:
            e.tokens = count_tokens(header + e.text)
            if budget is not None and e.tokens <= budget:
                return e
        elif budget is None:
            return e
    return e


def chunk(text: str, count_tokens, budget: int, header: str = "") -> list[str]:
    """FALLBACK ONLY (when even level 5 exceeds the budget or the graph has > 527 nodes). Sections of the level-5 text:
    first line (legend) repeated in every section; split on line boundaries (a line longer than the budget is split on
    spaces); every section's header+text token count <= budget. Caller asks each section and averages probabilities."""
    lines = text.split("\n")
    pre, body = lines[:1], lines[1:]
    secs, cur = [], []
    for ln in body:
        if cur and count_tokens(header + "\n".join(pre + cur + [ln])) > budget:
            secs.append("\n".join(pre + cur))
            cur = []
        cur.append(ln)
    if cur:
        secs.append("\n".join(pre + cur))
    return secs


def compact_header(stl: str, outer_window, outputs: str, inputs: list[tuple], horizon: float) -> str:
    """Optional shorter spec header (same facts as hint_lib.spec_text, ~half the tokens). inputs = [(name, lo, hi, n_cp)]."""
    ins = "; ".join(f"{n} [{lo:g},{hi:g}] {k}cp" for n, lo, hi, k in inputs)
    return (f"SPEC: {stl}. Window [{outer_window[0]:g},{outer_window[1]:g}]s. Violated if robustness<0. "
            f"Outputs: {outputs}. Inputs (pchip control points over [0,{horizon:g}]s): {ins}.\n")
