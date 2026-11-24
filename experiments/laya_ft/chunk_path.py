"""Chunking for states that do not fit + input-path visibility rule (research/laya_ft_rows.md §chunking).
Rule fixed 2026-11-23 ~10:35 PST, committed BEFORE any aggregate was computed.

Chunker (io-repeat): the L5 encoding is split on line boundaries; EVERY chunk repeats the legend line, all root IN
lines and all root OUT lines (a chunk without them cannot name the asked input or the spec output; with plain
encode.chunk() the IN lines are only in the first and the OUT lines only in the last chunk, so no input->output path
could ever be visible in one chunk). Internal block lines are distributed in encoding order; header + chunk <= room.

Required path R(question), on the encoded graph (ids; edges = the '<' source lists):
  * signal path(s): one shortest directed path IN(signal) -> OUT(predicate output). Signals: Q1 -> every input;
    Q2..Q7 -> the question's context signal; state_braking / state_post_release -> throttle; state_rank_braking ->
    throttle and brake.
  * state questions also need: the interlock RelationalOperator (brake > th) and its gate Switch when the model has an
    interlock; the cruise max(driver, cmd) MinMax and the cruise command source block when it has a cruise controller.
Visibility of R in a chunk (IN/OUT lines are always present): full = every node line of R present; partial = some
internal node of R present; none = no internal node of R present. No directed path in the model -> 'no_path'.
Training/eval use: only the FIRST chunk with full visibility becomes a row (the question's original label); partial,
none and no_path chunks are excluded (recorded, never trained as if answerable)."""
from __future__ import annotations

import re
from collections import deque

LINE = re.compile(r"^(\S+) (\S+)(.*)$")


def parse(text: str):
    """Encoded text -> (lines {id: line}, kind {id: 'in'|'out'|'blk'}, name {id: name or ''}, src {id: [ids]})."""
    lines, kind, name, src = {}, {}, {}, {}
    for ln in text.split("\n")[1:]:
        m = LINE.match(ln)
        if not m or ln.startswith("CHART"):
            continue
        i, typ, rest = m.groups()
        body, _, srcs = rest.partition(" < ")
        lines[i] = ln
        kind[i] = "in" if typ == "IN" else "out" if typ == "OUT" else "blk"
        nm = body.strip().split(" (")[0].strip()
        name[i] = nm if nm and not nm.startswith("(") else ""
        src[i] = [t for tok in srcs.split() for t in tok.split("/") if t not in ("_",) and not t.startswith("t=")]
    return lines, kind, name, src


def shortest_path(src, a, b):
    dst = {}
    for n, ss in src.items():
        for s in ss:
            dst.setdefault(s, []).append(n)
    prev, q = {a: None}, deque([a])
    while q:
        u = q.popleft()
        if u == b:
            break
        for v in dst.get(u, []):
            if v not in prev:
                prev[v] = u; q.append(v)
    if b not in prev:
        return None
    p, u = [], b
    while u is not None:
        p.append(u); u = prev[u]
    return p[::-1]


def required(full_l0: str, qtype: str, signal: str | None, output: str, inputs: list[str], extra_names: list[str]):
    """Required node ids (L0 text has names; ids are level-independent). Returns (set, info) or (None, 'no_path')."""
    lines, kind, name, src = parse(full_l0)
    by_name = {}
    for i, n in name.items():
        if n:
            by_name.setdefault((kind[i], n), i)
    out_id = by_name.get(("out", output))
    if qtype == "Q1":
        sigs = list(inputs)
    elif qtype == "state_rank_braking":
        sigs = [inputs[0], inputs[1]]
    elif qtype.startswith("state_"):
        sigs = [inputs[0]]
    else:
        sigs = [signal]
    R = set()
    for s in sigs:
        p = shortest_path(src, by_name.get(("in", s)), out_id)
        if p is None:
            return None, "no_path"
        R |= set(p)
    if qtype.startswith("state_"):
        for n in extra_names:
            i = by_name.get(("blk", n))
            if i is not None:
                R.add(i)
    return R, dict(signals=sigs, n_required=len(R))


def io_chunks(text_l5: str, count_tokens, room: int, header: str):
    lines = text_l5.split("\n")
    legend, body = lines[0], lines[1:]
    io = [l for l in body if LINE.match(l) and LINE.match(l).group(2) in ("IN", "OUT")]
    inner = [l for l in body if l not in io]
    fixed = [legend] + [l for l in io if " IN " in f" {l} "]
    outs = [l for l in io if l not in fixed]
    secs, cur = [], []
    def text(c):
        return "\n".join(fixed + c + outs)
    for ln in inner:
        if cur and count_tokens(header + text(cur + [ln])) > room:
            secs.append(text(cur)); cur = []
        cur.append(ln)
    if cur:
        secs.append(text(cur))
    return secs


def visibility(chunk_text: str, R: set):
    present = set(parse(chunk_text)[0])
    lines, kind, _, _ = parse(chunk_text)
    internal = {i for i in R}
    if internal <= present:
        return "full"
    return "partial" if (internal & present) - {i for i in present if kind.get(i) in ("in", "out")} else "none"
