"""v15 part A (LLM-Falsifier memorisation vs reasoning) shared constants and readers. Nothing here simulates."""
from __future__ import annotations

import json
from pathlib import Path

BASES = ("AT6b", "AT6c")
VARIANTS = ("thr", "ren")
A_SEEDS = tuple(range(11, 21))
BUDGET = 100
CENSOR = 101
FORBIDDEN = ("AT6a", "AT6abc", "AT52", "AT53", "CC2", "CC3", "CCx")
A_SPECS = ("AT6b_thr", "AT6c_thr", "AT6b_ren", "AT6c_ren")
PRICE_IN, PRICE_OUT = 0.25e-6, 2.0e-6      # gpt-5-mini list $/token (output includes reasoning), as v2 import_llmfals


def variant(base: str, v: str) -> str:
    assert base in BASES and v in VARIANTS
    return f"{base}_{v}"


def a1_job_order(seeds=A_SEEDS):
    """Interleaved order fixed in the protocol: AT6b_thr s -> AT6c_thr s -> AT6b_ren s -> AT6c_ren s -> next seed."""
    return [(sp, s) for s in seeds for sp in A_SPECS]


def read_jsonl(p: Path) -> list[dict]:
    """Reads UTF-8 or UTF-16 (PowerShell redirected) JSONL."""
    b = Path(p).read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or (len(b) > 1 and b[1:2] == b"\x00"):
        t = b.decode("utf-16")
    else:
        t = b.decode("utf-8-sig")
    out = []
    for ln in t.splitlines():
        ln = ln.strip()
        if ln:
            out.append(json.loads(ln))
    return out


def ttff(rows: list[dict], key: str = "robustness") -> int | None:
    for r in rows:
        v = r.get(key)
        if v is not None and v < 0:
            return int(r["eval_idx"])
    return None


def cens(t: int | None) -> int:
    return CENSOR if t is None else int(t)


def cost_of_rows(rows: list[dict]) -> float:
    return sum((r.get("input_tokens") or 0) * PRICE_IN + (r.get("output_tokens") or 0) * PRICE_OUT for r in rows)


def assert_allowed(spec: str) -> None:
    if spec in FORBIDDEN or spec.startswith("AT5") or spec.startswith("CC"):
        raise SystemExit(f"refusing spec {spec} in v15 part A")
