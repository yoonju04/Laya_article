"""Structural similarity of an exported model text (experiments/sf/code_context.py format) to the AT model.

Used as an exclusion rule for synthetic / external training systems of the Laya fine-tuning (stage 1).
Nothing here sees a simulation, a robustness value or a verdict. Only block types, graph wiring, Stateflow topology
and name tokens are used; numeric parameters are ignored.

score components (all in [0,1]):
  type_cos : cosine of block-type multisets (Simulink block types + SFState/SFTransition/SFTransAfter/SFTransGuard)
  wl_cos   : cosine of Weisfeiler-Lehman label histograms (h=3) of the block-type-labelled directed graph
             (signal edges + subsystem containment + Stateflow transitions), pooled over iterations 0..h
  struct   : 0.5*type_cos + 0.5*wl_cos
  name     : fraction of AT's *distinctive* name tokens present in the candidate (tokens of AT block/state names that
             are NOT in the generic automotive/control vocabulary; see GENERIC_VOCAB)
EXCLUDE if struct >= TAU_STRUCT or name >= TAU_NAME.  Constants fixed below (rationale in research/laya_ft_structures.md).

CLI:
  python -m experiments.laya_ft.at_similarity FILE_OR_DIR ... [--out scores.jsonl] [--rebuild-reference]
Each FILE is a code_context export (.txt) or a Simulink text .mdl (exported on the fly). Appends one JSON line per
file to --out (default experiments/laya_ft/at_similarity_log.jsonl) and prints the distribution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
REF_PATH = HERE / "at_reference.json"
WL_H = 3
TAU_STRUCT = 0.80   # fixed before any synthetic generation; rationale in research/laya_ft_structures.md
TAU_NAME = 0.30

GENERIC_VOCAB = set("""
inport outport gain sum product integrator scope lookup table port input output signal subsystem constant switch
saturation delay lag fcn demux mux signum abs trigger run state steady entry during after tick data parameter
engine torque speed gear gears vehicle brake throttle rpm drive final ratio converter transmission shift logic
threshold thresholds load road inertia integr map wheel motor clutch controller control up down first second third
fourth fifth sixth selection sensor error ref cmd command limit max min mph out
impeller turbine quotient torqueconverter torqueratio speedratio roadload signedload signed sign linear function look
interp calculation linearspeed enginetorque braketorque outputtorque vehiclespeed transmissionrpm tin tout nin nout
""".split())

TOK_RE = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")


def tokens(name: str) -> set[str]:
    out = set()
    for part in re.split(r"[^A-Za-z0-9]+", name):
        for m in TOK_RE.findall(part):
            m = m.lower()
            if len(m) >= 3 and not m.isdigit():
                out.add(m)
        whole = part.lower()
        if len(whole) >= 5 and whole.isalpha():
            out.add(whole)           # also the joined form (e.g. 'shiftlogic') to catch exact name reuse
    return out


# ----------------------------------------------------------------------------------------------- parsing
def parse_export(text: str):
    """-> (nodes: {id: label}, edges: [(src, dst, kind)], names: set[str])"""
    nodes: dict[str, str] = {}
    edges: list[tuple[str, str, str]] = []
    names: set[str] = set()
    path = None
    sf_chart = None
    state_ids: dict[str, str] = {}
    sections = re.split(r"(?m)^(?=SYSTEM |STATEFLOW CHART |MODEL WORKSPACE)", text)
    for sec in sections:
        lines = sec.splitlines()
        if not lines:
            continue
        head = lines[0]
        if head.startswith("SYSTEM "):
            path = head[7:].strip()
            in_lines = False
            for ln in lines[1:]:
                if ln.strip() == "lines:":
                    in_lines = True
                    continue
                if not in_lines:
                    m = re.match(r"^\s*\[([^\]]+)\]\s*(.*?)(?:\s\|\s.*)?$", ln)
                    if m:
                        bt, nm = m.group(1), m.group(2).strip()
                        nodes[f"{path}::{nm}"] = bt
                        names |= tokens(nm)
                        if bt == "SubSystem":
                            edges.append((f"{path}::{nm}", f"@{path}/{nm}", "contain_sys"))
                else:
                    if "->" not in ln:
                        continue
                    src, dsts = ln.split("->", 1)
                    s = src.strip().rsplit(":", 1)[0].strip()
                    for d in dsts.split(","):
                        d = d.strip().rsplit(":", 1)[0].strip()
                        if s and d:
                            edges.append((f"{path}::{s}", f"{path}::{d}", "sig"))
            for k in [k for k in nodes if k.startswith(f"{path}::")]:
                edges.append((f"@{path}", k, "contain"))
        elif head.startswith("STATEFLOW CHART "):
            sf_chart = head[len("STATEFLOW CHART "):].strip()
            cid = f"SF::{sf_chart}"
            nodes[cid] = "SFChart"
            names |= tokens(sf_chart)
            sid: dict[str, str] = {}
            for ln in lines[1:]:
                m = re.match(r"^\s*state:\s*(\S+)\s*(.*)$", ln)
                if m:
                    nm, rest = m.group(1), m.group(2)
                    kind = "SFState" + ("_entry" if "entry:" in rest else "") + ("_during" if "during:" in rest else "")
                    nodes[f"{cid}/{nm}"] = kind
                    sid[nm] = f"{cid}/{nm}"
                    names |= tokens(nm)
                    edges.append((cid, f"{cid}/{nm}", "contain"))
            for ln in lines[1:]:
                m = re.match(r"^\s*transition:\s*(\S+)\s*->\s*(\S+)\s*:\s*(.*)$", ln)
                if m:
                    a, b, lab = m.groups()
                    a = sid.get(a, f"{cid}/(default)")
                    b = sid.get(b, f"{cid}/(default)")
                    nodes.setdefault(f"{cid}/(default)", "SFDefault")
                    kind = "tr" + ("_after" if "after(" in lab else "") + ("_guard" if "[" in lab else "") + (
                        "_event" if re.search(r"\{|^[A-Z]+$", lab.strip()) else "")
                    nodes_tr = f"{a}>{b}#{len(edges)}"
                    nodes[nodes_tr] = {"tr": "SFTransition"}.get(kind, "SFTransition") + kind[2:]
                    edges.append((a, nodes_tr, "t_src"))
                    edges.append((nodes_tr, b, "t_dst"))
    # bind subsystem container nodes: '@path' ids carry the label of the SubSystem block they unfold
    for n in [e[1] for e in edges if e[2] == "contain_sys"]:
        nodes.setdefault(n, "SysBody")
    for e in list(edges):
        if e[0].startswith("@"):
            nodes.setdefault(e[0], "SysBody")
    nodes = {k: v for k, v in nodes.items()}
    return nodes, edges, names


# ----------------------------------------------------------------------------------------------- features
def _h(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()[:10]


def wl_hist(nodes, edges, h=WL_H) -> Counter:
    out_n, in_n = {n: [] for n in nodes}, {n: [] for n in nodes}
    for s, d, k in edges:
        if s in nodes and d in nodes:
            out_n[s].append((k, d))
            in_n[d].append((k, s))
    lab = {n: nodes[n] for n in nodes}
    hist = Counter()
    for n in nodes:
        hist[("0", lab[n])] += 1
    for it in range(1, h + 1):
        new = {}
        for n in nodes:
            o = sorted(f"{k}>{lab[d]}" for k, d in out_n[n])
            i = sorted(f"{k}<{lab[s]}" for k, s in in_n[n])
            new[n] = _h(lab[n] + "|" + ",".join(o) + "|" + ",".join(i))
        lab = new
        for n in nodes:
            hist[(str(it), lab[n])] += 1
    return hist


def type_hist(nodes) -> Counter:
    return Counter(v for v in nodes.values() if v not in ("SysBody",))


def cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def fingerprint(text: str) -> dict:
    nodes, edges, names = parse_export(text)
    return {"type": type_hist(nodes), "wl": wl_hist(nodes, edges), "names": names,
            "n_nodes": len(nodes), "n_edges": len(edges)}


def _ser(fp):
    return {"type": dict(fp["type"]), "wl": {"|".join(k): v for k, v in fp["wl"].items()}, "names": sorted(fp["names"]),
            "n_nodes": fp["n_nodes"], "n_edges": fp["n_edges"], "wl_h": WL_H}


def _de(d):
    return {"type": Counter(d["type"]), "wl": Counter({tuple(k.split("|", 1)): v for k, v in d["wl"].items()}),
            "names": set(d["names"]), "n_nodes": d["n_nodes"], "n_edges": d["n_edges"]}


def find_at_mdl() -> Path | None:
    for p in [Path("experiments/models/Autotrans_shift.mdl"),
              Path("/workspace/exp-v4/experiments/models/Autotrans_shift.mdl"),
              Path("/workspace/exp-sf/experiments/models/Autotrans_shift.mdl")]:
        if p.exists():
            return p
    return None


def export_mdl(mdl: Path) -> str:
    sys.path.insert(0, str(HERE.parent.parent))
    from experiments.sf import code_context
    mat = mdl.with_name("sldemo_autotrans_data.mat")
    return code_context.code_context(mdl, mat if mat.exists() else None)


def reference(rebuild=False) -> dict:
    if REF_PATH.exists() and not rebuild:
        return _de(json.loads(REF_PATH.read_text()))
    mdl = find_at_mdl()
    if mdl is None:
        raise SystemExit("AT model not found and no at_reference.json")
    fp = fingerprint(export_mdl(mdl))
    ref = _ser(fp)
    ref["distinctive_names"] = sorted(t for t in fp["names"] if t not in GENERIC_VOCAB)
    REF_PATH.write_text(json.dumps(ref, indent=1, sort_keys=True))
    return _de(ref)


def distinctive(ref_names: set[str]) -> set[str]:
    return {t for t in ref_names if t not in GENERIC_VOCAB}


def score_text(text: str, ref: dict | None = None) -> dict:
    ref = ref or reference()
    fp = fingerprint(text)
    tc, wc = cosine(fp["type"], ref["type"]), cosine(fp["wl"], ref["wl"])
    dn = distinctive(ref["names"])
    nm = len(dn & fp["names"]) / len(dn) if dn else 0.0
    st = 0.5 * tc + 0.5 * wc
    return {"type_cos": round(tc, 4), "wl_cos": round(wc, 4), "struct": round(st, 4), "name": round(nm, 4),
            "n_nodes": fp["n_nodes"], "exclude": bool(st >= TAU_STRUCT or nm >= TAU_NAME),
            "tau_struct": TAU_STRUCT, "tau_name": TAU_NAME}


def score_file(p: Path, ref=None) -> dict:
    text = export_mdl(p) if p.suffix == ".mdl" else p.read_text()
    r = score_text(text, ref)
    r["file"] = str(p)
    r["sha256"] = hashlib.sha256(text.encode()).hexdigest()[:16]
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--out", default=str(HERE / "at_similarity_log.jsonl"))
    ap.add_argument("--rebuild-reference", action="store_true")
    a = ap.parse_args()
    ref = reference(a.rebuild_reference)
    files = []
    for p in map(Path, a.paths):
        files += sorted(q for q in p.rglob("*") if q.suffix in (".txt", ".mdl")) if p.is_dir() else [p]
    rows = [score_file(f, ref) for f in files]
    with open(a.out, "a") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    for r in rows:
        print(f"{r['struct']:.3f} name={r['name']:.2f} excl={r['exclude']!s:5} {r['file']}")
    if rows:
        s = sorted(r["struct"] for r in rows)
        q = lambda f: s[min(len(s) - 1, int(f * len(s)))]
        print(f"n={len(s)} struct min/median/p90/max = {s[0]:.3f}/{q(.5):.3f}/{q(.9):.3f}/{s[-1]:.3f}; "
              f"excluded={sum(r['exclude'] for r in rows)}")


if __name__ == "__main__":
    main()
