"""Apply the committed static Q2 rule in research/laya_v17_B1_static_rule.md.

MATLAB-free parse of Autotrans_shift.mdl. No simulation, no GPU.

  python -m experiments.laya_v17.b1_static_rule
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from experiments.sf.code_context import _parse_tree
from experiments.laya_v17.b0_menu import AT_IO_MAP, AT_PORTS

ROOT = Path(__file__).resolve().parents[2]
MDL = ROOT / "experiments/models/Autotrans_shift.mdl"
OUT = ROOT / "results/laya_v17/B/b1_static_rule"
PROTOCOL = "laya_v17_B1_static_rule"
NATIVE_X = "gear"
ELIGIBLE = ["throttle", "brake", "speed", "RPM"]
PORT_ORDER = list(ELIGIBLE)
GEAR_SPECS = [
    "AT51", "AT51_ren",
    "AT54", "AT54_ren",
    "AT51_d2p0", "AT51_d2p0_ren",
    "AT51_d3p0", "AT51_d3p0_ren",
    "AT54_d2p0", "AT54_d2p0_ren",
    "AT54_d3p0", "AT54_d3p0_ren",
]


def kv(v, key, default=None):
    if not isinstance(v, list) or not v or not isinstance(v[0], tuple):
        return default
    for k, x in v:
        if k == key:
            return x
    return default


def unquote(s) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in {'"', "'"}:
        s = s[1:-1]
    return s.replace("\\n", "\n").strip()


def parse_sf_label(label: str) -> dict:
    """Split a Stateflow label into trigger, condition, action."""
    raw = unquote(label).strip()
    action = ""
    cond = ""
    trigger = raw
    m_act = re.search(r"\{([^{}]*)\}\s*$", raw)
    if m_act:
        action = m_act.group(1).strip()
        raw = raw[: m_act.start()].rstrip()
    m_cond = re.search(r"\[([^\[\]]*)\]\s*$", raw)
    if m_cond:
        cond = m_cond.group(1).strip()
        trigger = raw[: m_cond.start()].rstrip()
    else:
        trigger = raw
    return dict(trigger=trigger, condition=cond, action=action, raw=unquote(label).strip())


def identifiers(expr: str) -> list[str]:
    return re.findall(r"[A-Za-z_][A-Za-z0-9_]*", expr or "")


def assignments_to(x: str, text: str) -> list[str]:
    """Return RHS strings of assignments to x in a Stateflow action text."""
    out = []
    for m in re.finditer(rf"\b{re.escape(x)}\s*=\s*([^;]+)", text or "", flags=re.I):
        out.append(m.group(1).strip())
    return out


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def find_model_system(tree):
    for k, v in tree:
        if k == "Model":
            return kv(v, "System")
    return None


def iter_blocks(system, prefix=""):
    if not isinstance(system, list):
        return
    for k, v in system:
        if k == "Block":
            name = unquote(kv(v, "Name"))
            typ = unquote(kv(v, "BlockType"))
            yield prefix, typ, name, v
            inner = kv(v, "System")
            if inner:
                yield from iter_blocks(inner, f"{prefix}/{name}" if prefix else name)
        elif k == "System":
            yield from iter_blocks(v, prefix)


def collect_lines(v, acc, prefix):
    """Flatten Line / Branch into (src_block, src_port, dst_block, dst_port) under prefix."""
    if not isinstance(v, list) or not v or not isinstance(v[0], tuple):
        return
    src_b, src_p = unquote(kv(v, "SrcBlock")), unquote(kv(v, "SrcPort"))
    dst_b, dst_p = unquote(kv(v, "DstBlock")), unquote(kv(v, "DstPort"))
    branches = [x for k, x in v if k == "Branch"]
    if dst_b:
        acc.append((prefix, src_b, src_p, dst_b, dst_p))
    for b in branches:
        # a Branch may have its own Src inherited and Dst, or nested Branch
        bdst_b, bdst_p = unquote(kv(b, "DstBlock")), unquote(kv(b, "DstPort"))
        if bdst_b:
            acc.append((prefix, src_b, src_p, bdst_b, bdst_p))
        collect_lines(b, acc, prefix)


def all_lines(system, prefix=""):
    acc = []
    if not isinstance(system, list):
        return acc
    for k, v in system:
        if k == "Line":
            collect_lines(v, acc, prefix)
        elif k == "Block":
            name = unquote(kv(v, "Name"))
            inner = kv(v, "System")
            if inner:
                acc.extend(all_lines(inner, f"{prefix}/{name}" if prefix else name))
        elif k == "System":
            acc.extend(all_lines(v, prefix))
    return acc


def top_level_ports(system) -> dict:
    """name -> ('in'|'out') for root-level inports/outports."""
    out = {}
    for k, v in system:
        if k != "Block":
            continue
        typ = unquote(kv(v, "BlockType"))
        name = unquote(kv(v, "Name"))
        if typ == "Inport":
            out[name] = "in"
        elif typ == "Outport":
            out[name] = "out"
    return out


def map_chart_io_to_top(system) -> dict:
    """Map chart-subsystem I/O names to top-level inports/outports.

    Follows protocol §4: name match or Simulink lines (Goto/From, branches) to a
    top-level port. Stops at a computing block or subsystem; lookup outputs are
    not aliases of their inputs.
    """
    tops = top_level_ports(system)
    mapping = {n: n for n in tops}
    chart_ports = {}
    for prefix, typ, name, v in iter_blocks(system):
        if prefix == "ShiftLogic" and typ in {"Inport", "Outport"}:
            chart_ports[name] = typ
            if name in tops:
                mapping[name] = name  # e.g. speed, gear
    # Port numbers of ShiftLogic I/O (declaration order if Port is empty)
    sl_in, sl_out = [], []
    for prefix, typ, name, v in iter_blocks(system):
        if prefix != "ShiftLogic":
            continue
        if typ == "Inport":
            sl_in.append(name)
        elif typ == "Outport":
            sl_out.append(name)
    sl_inport_num = {str(i + 1): n for i, n in enumerate(sl_in)}
    sl_outport_num = {str(i + 1): n for i, n in enumerate(sl_out)}

    # Transparent wiring only: Goto/From at the same level. Anything else that
    # is not a top-level in/out port is a computing endpoint and stops the walk.
    gotos, froms = {}, {}  # tag -> block name (root level)
    for prefix, typ, name, v in iter_blocks(system):
        if prefix != "":
            continue
        if typ == "Goto":
            gotos[unquote(kv(v, "GotoTag"))] = name
        elif typ == "From":
            froms.setdefault(unquote(kv(v, "GotoTag")), []).append(name)

    root_lines = [(sb, sp, db, dp) for pref, sb, sp, db, dp in all_lines(system, "") if pref == ""]

    def neighbours(block, port=None):
        out = []
        for sb, sp, db, dp in root_lines:
            if sb == block and (port is None or sp == port):
                out.append((db, dp, "fwd"))
            if db == block and (port is None or dp == port):
                out.append((sb, sp, "back"))
        return out

    def is_transparent(name):
        for prefix, typ, bname, v in iter_blocks(system):
            if prefix == "" and bname == name:
                return typ in {"Goto", "From", "Mux", "Demux", "Inport", "Outport"}
        return False

    def reach_top(start_block, start_port):
        seen=set(); stack=[(start_block, start_port)]; found=[]
        while stack:
            b,p = stack.pop()
            if (b,p) in seen:
                continue
            seen.add((b,p))
            if b in tops:
                found.append(b)
                continue  # do not walk through a top-level port into the rest of the model
            if b != start_block and not is_transparent(b) and b != "ShiftLogic":
                # computing block / subsystem (e.g. ThresholdCalculation, Vehicle)
                continue
            for nb, np, _ in neighbours(b, p if p else None):
                stack.append((nb, np))
        return found

    for num, cname in {**{f"in:{k}": v for k,v in sl_inport_num.items()},
                       **{f"out:{k}": v for k,v in sl_outport_num.items()}}.items():
        if cname in mapping:
            continue
        kind, port = num.split(":", 1)
        found = reach_top("ShiftLogic", port)
        # only accept a unique top-level port that is not reached by flooding
        if len(set(found)) == 1:
            mapping[cname] = found[0]
        # else leave unmapped (intermediate)
    return dict(mapping=mapping, tops=tops, chart_ports=chart_ports,
                sl_inport_num=sl_inport_num, sl_outport_num=sl_outport_num)



def parse_chart(tree):
    sf = [v for k, v in tree if k == "Stateflow"]
    if not sf:
        raise RuntimeError("no Stateflow section")
    sf = sf[0]
    charts = {kv(v, "id"): unquote(kv(v, "name")) for k, v in sf if k == "chart"}
    params, io_data = set(), {}
    for k, v in sf:
        if k != "data":
            continue
        name = unquote(kv(v, "name"))
        scope = unquote(kv(v, "scope"))
        if scope == "PARAMETER_DATA":
            params.add(name)
        elif scope in {"INPUT_DATA", "OUTPUT_DATA"}:
            io_data[name] = scope

    def chart_of(v):
        for kk, vv in v:
            if kk in ("chart", "linkNode") and isinstance(vv, str):
                for i in re.findall(r"\d+", vv):
                    if i in charts:
                        return charts[i]
        return "?"

    states = {}
    for k, v in sf:
        if k != "state":
            continue
        sid = kv(v, "id")
        lab = parse_sf_label("")  # placeholder
        raw = unquote(kv(v, "labelString"))
        # state labels: "name entry: ... during: ... exit: ..."
        states[sid] = dict(id=sid, raw=raw, chart=chart_of(v), typ=kv(v, "type"))

    def state_actions(raw: str) -> dict:
        # split "name entry: ...; during: ...; exit: ..."
        text = raw or ""
        # drop leading state name (first token before entry/during/exit or end)
        parts = dict(entry="", during="", exit="")
        m = re.search(r"\b(entry|during|exit)\s*:", text, flags=re.I)
        if not m:
            return parts
        body = text[m.start():]
        cur = None
        acc = []
        for tok in re.split(r"\b(entry|during|exit)\s*:", body, flags=re.I):
            if tok.lower() in {"entry", "during", "exit"}:
                if cur:
                    parts[cur] = "".join(acc).strip()
                cur = tok.lower()
                acc = []
            else:
                acc.append(tok)
        if cur:
            parts[cur] = "".join(acc).strip()
        return parts

    for sid, st in states.items():
        st["actions"] = state_actions(st["raw"])
        st["name"] = (st["raw"].split() or [sid])[0]
        assigns = []
        for kind, body in st["actions"].items():
            for rhs in assignments_to(NATIVE_X, body):
                assigns.append((kind, rhs))
        st["x_assigns"] = assigns

    trans = []
    for k, v in sf:
        if k != "transition":
            continue
        src = kv(v, "src")
        dst = kv(v, "dst")
        s_id = kv(src, "id") if src else None
        d_id = kv(dst, "id") if dst else None
        lab = parse_sf_label(kv(v, "labelString") or "")
        trans.append(dict(
            id=kv(v, "id"),
            src=s_id,
            dst=d_id,
            src_name=states[s_id]["name"] if s_id in states else None,
            dst_name=states[d_id]["name"] if d_id in states else None,
            default=s_id is None,
            chart=chart_of(v),
            **lab,
        ))
    return dict(charts=charts, params=sorted(params), io_data=io_data, states=states, trans=trans)


def event_triggers_from_action(action: str) -> set[str]:
    """Identifiers used as event broadcasts, including dotted gear_state.UP -> UP."""
    ev = set()
    for tok in identifiers(action):
        ev.add(tok)
    for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*\.\s*([A-Za-z_][A-Za-z0-9_]*)", action or ""):
        ev.add(m.group(2))
    # assignment targets are not events
    for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=", action or ""):
        ev.discard(m.group(1))
    return ev


def qualifies(tr, states) -> list[str]:
    """Return list of reasons this transition changes X. Empty => does not count."""
    reasons = []
    if assignments_to(NATIVE_X, tr["action"]):
        reasons.append("action_assigns_X")
    if tr["default"]:
        return reasons  # initialisation does not count under (2)
    dst = states.get(tr["dst"])
    src = states.get(tr["src"])
    if dst and dst["x_assigns"]:
        dst_vals = {rhs for _, rhs in dst["x_assigns"]}
        src_vals = {rhs for _, rhs in src["x_assigns"]} if src else set()
        # change if dest assigns X and it is not the same singleton value as source
        if not src_vals or dst_vals != src_vals:
            reasons.append("dest_state_assigns_X")
    return reasons


def apply_rule(mdl: Path) -> dict:
    text = mdl.read_text(encoding="utf-8", errors="replace")
    tree = _parse_tree(text)
    system = find_model_system(tree)
    io_map_info = map_chart_io_to_top(system)
    chart = parse_chart(tree)
    params = set(chart["params"])

    # First pass: (1) and (2)
    for tr in chart["trans"]:
        tr["reasons"] = qualifies(tr, chart["states"])
        tr["changes_x"] = bool(tr["reasons"])

    # Event names that trigger a (1)/(2) transition
    changing_events = set()
    for tr in chart["trans"]:
        if tr["changes_x"] and tr["trigger"]:
            # trigger may be a bare event name (not after(...))
            trig = tr["trigger"].strip()
            if trig and not trig.lower().startswith("after(") and "[" not in trig:
                changing_events.add(trig)

    # Second pass: (3) one-hop event broadcast
    for tr in chart["trans"]:
        ev = event_triggers_from_action(tr["action"])
        hit = ev & changing_events
        if hit and "event_broadcast_to_changing_transition" not in tr["reasons"]:
            # only add (3) if this hop is the broadcast, even if not already (1)/(2)
            tr["reasons"].append("event_broadcast_to_changing_transition:" + ",".join(sorted(hit)))
            tr["changes_x"] = True

    def mapped_name(ident: str) -> str | None:
        if ident in params or ident.lower() in {"tick", "true", "false"}:
            return None
        # chart I/O or top-level
        cand = io_map_info["mapping"].get(ident)
        if cand in ELIGIBLE:
            return cand
        if ident in ELIGIBLE:
            return ident
        if ident == "rpm":
            return "RPM"
        return None

    qualifying = [tr for tr in chart["trans"] if tr["changes_x"]]
    counts = Counter()
    unmapped_counts = Counter()
    per_tr = []
    for tr in qualifying:
        ids = identifiers(tr["condition"])
        mapped, unmapped = [], []
        seen_m, seen_u = set(), set()
        for ident in ids:
            if ident in params or ident.lower() in {"tick"}:
                continue
            m = mapped_name(ident)
            if m and m not in seen_m:
                seen_m.add(m)
                mapped.append(m)
                counts[m] += 1
            elif not m and ident not in seen_u:
                seen_u.add(ident)
                unmapped.append(ident)
                unmapped_counts[ident] += 1
        per_tr.append(dict(
            id=tr["id"],
            src=tr["src_name"],
            dst=tr["dst_name"],
            default=tr["default"],
            trigger=tr["trigger"],
            condition=tr["condition"],
            action=tr["action"],
            reasons=tr["reasons"],
            identifiers=ids,
            mapped=mapped,
            unmapped=unmapped,
        ))

    if not counts:
        pick = None
        tie = False
    else:
        mx = max(counts.values())
        tops = [n for n in PORT_ORDER if counts[n] == mx]
        # also any eligible not in PORT_ORDER (shouldn't happen)
        for n, c in counts.items():
            if c == mx and n not in tops:
                tops.append(n)
        tie = len(tops) > 1
        pick = tops[0]  # port-order tie-break if count >= 1
        if mx < 1:
            pick = None

    return dict(
        model=str(mdl.relative_to(ROOT)),
        sha256=sha256_file(mdl),
        eligible=ELIGIBLE,
        chart_io_mapping=io_map_info["mapping"],
        top_level_ports=io_map_info["tops"],
        parameters=chart["params"],
        counts={k: counts[k] for k in PORT_ORDER if counts[k]},
        counts_unmapped=dict(unmapped_counts),
        pick=pick,
        tie=tie,
        no_answer=pick is None,
        n_transitions=len(chart["trans"]),
        n_qualifying=len(qualifying),
        qualifying=per_tr,
        states={sid: dict(name=st["name"], x_assigns=st["x_assigns"]) for sid, st in chart["states"].items()},
    )


def rename(name, renormalised: bool):
    if name is None:
        return None
    if not renormalised:
        return name
    return AT_IO_MAP.get(name, AT_IO_MAP.get(name.lower(), name))


def main() -> None:
    native = apply_rule(MDL)
    bprime = json.loads((ROOT / "results/laya_v17/Bprime/bprime_scores.json").read_text(encoding="utf-8"))
    b1 = json.loads((ROOT / "results/laya_v17/B/b1/b1_scores.json").read_text(encoding="utf-8"))
    bp = {r["spec_id"]: r for r in bprime["rows"]}
    b1r = {r["spec_id"]: r for r in b1["rows"]}

    rows = []
    for sid in GEAR_SPECS:
        ren = sid.endswith("_ren")
        pick = rename(native["pick"], ren)
        counts = {rename(k, ren): v for k, v in native["counts"].items()}
        human = (bp.get(sid) or b1r[sid])["human"]["q2"]
        laya = bp[sid]["laya"]["q2"] if sid in bp else b1r[sid]["laya"]["q2"]
        rows.append(dict(
            spec_id=sid,
            section4_label="4절 사양",
            renormalised=ren,
            X="sig05" if ren else "gear",
            static_pick=pick,
            static_pick_display="정의 없음" if pick is None else pick,
            counts=counts,
            counts_unmapped=native["counts_unmapped"],
            human_q2=human,
            laya_bprime_q2=laya,
            agrees_human=(pick == human) if pick is not None and human is not None else None,
            agrees_laya_bprime=(pick == laya) if pick is not None and laya is not None else None,
        ))

    OUT.mkdir(parents=True, exist_ok=True)
    payload = dict(protocol=PROTOCOL, model=native, rows=rows)
    (OUT / "static_rule.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Laya v17 B1 static Q2 rule (Stateflow conditions that change X)",
        "",
        f"Protocol: `research/laya_v17_B1_static_rule.md`. Model: `{native['model']}` (sha256 `{native['sha256']}`).",
        "MATLAB-free `.mdl` parse; no simulation and no GPU. All twelve rows are **4절 사양**.",
        "",
        f"Native pick (named specs): **{native['pick'] or '정의 없음'}**. Counts: "
        + (", ".join(f"{k}={v}" for k, v in native['counts'].items()) or "none")
        + (f". Unmapped identifiers (not counted): {native['counts_unmapped']}" if native["counts_unmapped"] else "."),
        "",
        "| spec | X | static-rule pick | counts | Laya B' Q2 | human Q2 | agrees human | agrees Laya B' |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        cnt = ", ".join(f"{k}={v}" for k, v in r["counts"].items()) or "—"
        ah = "—" if r["agrees_human"] is None else ("yes" if r["agrees_human"] else "no")
        al = "—" if r["agrees_laya_bprime"] is None else ("yes" if r["agrees_laya_bprime"] else "no")
        lines.append(
            f"| {r['spec_id']} | {r['X']} | {r['static_pick_display']} | {cnt} | "
            f"{r['laya_bprime_q2'] if r['laya_bprime_q2'] is not None else '—'} | "
            f"{r['human_q2'] if r['human_q2'] is not None else '—'} | {ah} | {al} |"
        )
    lines += [
        "",
        "Qualifying transitions (native names; same set for every named item):",
        "",
    ]
    for tr in native["qualifying"]:
        lines.append(
            f"- `{tr['src'] or '*'} → {tr['dst'] or '?'}` cond=`{tr['condition'] or '∅'}` "
            f"action=`{tr['action'] or '∅'}` trigger=`{tr['trigger'] or '∅'}` "
            f"reasons={tr['reasons']}; mapped={tr['mapped'] or '—'} unmapped={tr['unmapped'] or '—'}"
        )
    lines.append("")
    (OUT / "static_rule.md").write_text("\n".join(lines), encoding="utf-8")
    print((OUT / "static_rule.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
