"""Contamination controls (protocol v2-final §15): consistent neutral renaming of identifiers in the code context and
the interface seen by gpt-5-mini / Laya, for specs flagged rename=True in arch.SPECS. Mechanical, model-agnostic rules;
the mapping is deterministic (order of first appearance). Nothing here sees a simulation or robustness value."""
from __future__ import annotations

import re

from . import arch, code_context

IO_MAP = {"throttle": "sig01", "brake": "sig02", "speed": "sig03", "rpm": "sig04", "gear": "sig05"}
OUTPUTS_TEXT = "sig03, sig04, sig05 (model outputs)"
KEEP = set(code_context.PARAMS) | {
    "SYSTEM", "lines", "STATEFLOW", "CHART", "MODEL", "WORKSPACE", "mat", "VARIABLES", "REFERENCED", "BY", "THE",
    "state", "transition", "data", "entry", "during", "default", "no", "label", "input", "output", "parameter",
    "local", "constant", "after", "tick", "mask", "u", "pi", "off", "on", "rectangular", "round", "trigger"}
ID_RE = re.compile(r"(?<![0-9A-Za-z_])([A-Za-z_][A-Za-z0-9_]*)")
TYPE_RE = re.compile(r"^(\s*)\[([^\]]+)\](.*)$")


def is_renamed(spec: str) -> bool:
    return bool(arch.SPECS[spec].get("rename"))


def io_name(name: str) -> str:
    return IO_MAP.get(name.lower(), name)


def _block_names(ctx: str) -> list[str]:
    out = []
    for ln in ctx.splitlines():
        m = TYPE_RE.match(ln)
        if m and not m.group(2)[0].isdigit():
            nm = m.group(3).split(" | ")[0].strip()
            if nm and nm not in out:
                out.append(nm)
    return out


def rename_context(ctx: str) -> tuple[str, dict]:
    mapping: dict[str, str] = {}
    counter = [0]

    def tok(name):
        low = name.lower()
        if low in IO_MAP:
            return IO_MAP[low]
        if name not in mapping:
            counter[0] += 1
            mapping[name] = f"blk{counter[0]:02d}"
        return mapping[name]

    # 1) multi-word / non-identifier block names first (exact string), longest first
    multi = [n for n in _block_names(ctx) if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n)]
    for n in multi:
        tok(n)
    out_lines = []
    for ln in ctx.splitlines():
        m = TYPE_RE.match(ln)
        head, body = ("", ln)
        if m and not m.group(2)[0].isdigit():          # protect the block TYPE in "[Type] name | params"
            head, body = f"{m.group(1)}[{m.group(2)}]", m.group(3)
        for n in sorted(multi, key=len, reverse=True):
            body = body.replace(n, f"\x00{mapping[n]}\x00")
        parts = body.split("\x00")
        for i in range(0, len(parts), 2):                # only outside protected tokens
            parts[i] = ID_RE.sub(lambda mm: mm.group(1) if mm.group(1) in KEEP else tok(mm.group(1)), parts[i])
        out_lines.append(head + "".join(parts))
    full = {**{k: v for k, v in IO_MAP.items()}, **mapping}
    return "\n".join(out_lines) + ("\n" if ctx.endswith("\n") else ""), full


def context(spec: str) -> str:
    m = arch.MODELS_I1[arch.SPECS[spec]["model"]]
    mdl, mat = m["src"]
    ctx = code_context.code_context(arch.MODELS / mdl, arch.MODELS / mat if mat else None)
    return rename_context(ctx)[0] if is_renamed(spec) else ctx
