#!/usr/bin/env python3
"""Deterministic MATLAB replay for v15 A post-hoc (a) and v16-A orig-vs-_thr2.

No LLM calls. Inputs are used exactly as logged. One simulation per unique 10-d physical
input; the same trace is scored under the original spec and the campaign's variant
(`_thr` and/or `_thr2`). Already-scored rows (A0 exact input match, or a saved LLM-F
report CSV for the final counterexample) are not resimulated.

Requires --i-am-launching. Refuses to start a new engine if MATLAB.exe count >= 5 or
if free physical RAM after a 2.5 GB engine would be below 4 GB. Never kills MATLAB.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from experiments.sf import arch
from experiments.sf import stl_arch as S
from experiments.sf.import_llmfals import to_unit
from experiments.laya_v15.a0_transfer import start_engine, make_sim

ROOT = Path(__file__).resolve().parents[2]
A15 = ROOT / "results" / "laya_v15" / "A"
A16 = ROOT / "results" / "laya_v16" / "A"
A0_ROWS = A15 / "a0" / "a0_rows.jsonl"
A15_RAW = A15 / "a1" / "raw"
A16_RAW = A16 / "llmf" / "raw"
A16_U = A16 / "u"
CX_CSV_DIR = ROOT / "llm-falsifier" / "archcomp" / "autotrans_all_specs" / "LLMGB"

SEEDS = list(range(11, 21))
BASES = ("AT6b", "AT6c")
ENGINE_MB = 2500
RAM_FLOOR_MB = 4096
MAX_MATLAB = 5

# (tv, vmax, wmax) — same atoms as stl_arch / a2_u_thr / v16 chosen.json
ATOMS = {
    "AT6b": (8.0, 50.0, 3000.0),
    "AT6c": (20.0, 65.0, 3000.0),
    "AT6b_thr": (8.0, 48.0, 2900.0),
    "AT6c_thr": (20.0, 62.0, 2900.0),
    "AT6b_thr2": (8.0, 47.0, 2825.0),
    "AT6c_thr2": (20.0, 61.0, 2825.0),
}


def _load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _js(obj):
    if isinstance(obj, dict):
        return {str(k): _js(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_js(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def samp_key(sample) -> tuple:
    return tuple(float(x) for x in sample)


def matlab_count() -> int:
    """Count MATLAB.exe without killing anything. Windows-only at runtime."""
    if os.name != "nt":
        return 0
    import subprocess
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq MATLAB.exe", "/FO", "CSV", "/NH"],
                       capture_output=True)
    raw = r.stdout or b""
    for enc in ("cp949", "oem", "utf-8", "latin-1"):
        try:
            t = raw.decode(enc)
            break
        except UnicodeDecodeError:
            t = None
    if t is None:
        t = raw.decode("latin-1")
    # CSV rows start with "MATLAB.exe" when processes exist
    return sum(1 for line in t.splitlines() if line.upper().startswith('"MATLAB.EXE"') or line.upper().startswith("MATLAB.EXE"))


def ram_free_mb() -> float:
    if os.name != "nt":
        return float("inf")
    import ctypes

    class MEMSTAT(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    m = MEMSTAT()
    m.dwLength = ctypes.sizeof(MEMSTAT)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / 2 ** 20


def precheck() -> dict:
    n = matlab_count()
    free = ram_free_mb()
    after = free - ENGINE_MB
    ok = n < MAX_MATLAB and after >= RAM_FLOOR_MB
    return dict(matlab=n, free_mb=round(free, 1), after_engine_mb=round(after, 1),
                ok=ok, reason=None if ok else (
                    f"MATLAB count {n} >= {MAX_MATLAB}" if n >= MAX_MATLAB
                    else f"free RAM after engine {after:.1f} MB < {RAM_FLOOR_MB} MB"))


def load_llm_campaigns(raw_dir: Path, suffix: str) -> list[dict]:
    """suffix is 'thr' or 'thr2'."""
    out = []
    for base in BASES:
        spec = f"{base}_{suffix}"
        for seed in SEEDS:
            path = raw_dir / f"{spec}_B4_llmfals_s{seed}.evals.jsonl"
            if not path.exists():
                raise SystemExit(f"missing {path}")
            for r in _load_jsonl(path):
                sample = [float(x) for x in r["sample"]]
                out.append(dict(
                    base=base, spec=spec, seed=int(seed), eval_idx=int(r["eval_idx"]),
                    sample=sample, key=samp_key(sample),
                    rho_logged=None if r.get("robustness") is None else float(r["robustness"]),
                    falsifies_eval_spec=bool(r.get("robustness") is not None and r["robustness"] < 0),
                    llm_fallback_random=bool(r.get("llm_fallback_random")),
                ))
    return out


def a0_by_sample() -> dict:
    idx = defaultdict(list)
    for r in _load_jsonl(A0_ROWS):
        idx[samp_key(r["sample"])].append(r)
    return idx


def rescore_csv(path: Path, base: str, variant: str) -> dict | None:
    if not path.exists():
        return None
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    if not rows or "speed" not in rows[0] or "rpm" not in rows[0]:
        return None
    v = np.array([float(r["speed"]) for r in rows], dtype=float)
    w = np.array([float(r["rpm"]) for r in rows], dtype=float)
    rho_var = float(S.AT_REQS[variant](v, w, None))
    rho_orig = float(S.AT_REQS[base](v, w, None))
    return dict(rho_orig=rho_orig, rho_variant=rho_var, n_samples=int(v.size), source="cx_trace_csv")


def attach_existing(rows: list[dict], variant_suffix: str, a0_idx: dict) -> None:
    """Fill rho_orig / rho_variant from A0 exact match or the campaign's final report CSV."""
    last = {}
    for r in rows:
        last[(r["spec"], r["seed"])] = r
        r["rho_orig"] = None
        r["rho_variant"] = None
        r["source"] = None

    # Final-eval report CSVs (one trace per campaign, the last eval)
    for (spec, seed), rec in last.items():
        path = CX_CSV_DIR / f"{spec}_LLMGB_seed{seed}_report.csv"
        sc = rescore_csv(path, rec["base"], spec)
        if sc is None:
            continue
        # only attach to the last eval of that campaign (the CSV is that trace)
        rec["rho_orig"] = sc["rho_orig"]
        rec["rho_variant"] = sc["rho_variant"]
        rec["source"] = "cx_trace_csv"
        rec["csv_n_samples"] = sc["n_samples"]

    # A0 exact physical-input match (has rho_orig and rho_thr, not rho_thr2)
    if variant_suffix != "thr":
        return
    for r in rows:
        if r["source"] is not None:
            continue
        hits = a0_idx.get(r["key"]) or []
        if not hits:
            continue
        a = hits[0]
        r["rho_orig"] = float(a["rho_orig"])
        r["rho_variant"] = float(a["rho_thr"])
        r["source"] = f"a0_{a['base']}_s{a['seed']}_e{a['eval_idx']}"
        r["a0_rho_thr_match"] = abs(float(a["rho_thr"]) - (r["rho_logged"] if r["rho_logged"] is not None else 0)) <= 1e-6 * max(1.0, abs(r["rho_logged"] or 0)) or (r["rho_logged"] is None)


def unique_needed(rows: list[dict]) -> list[tuple]:
    """Unique (base, key) pairs that still need a simulation.

    The plant is independent of the spec, but we keep the base so logs stay
    grouped; the same physical input on AT6b and AT6c still shares one sim
    (handled by a second index on key alone).
    """
    needed = []
    seen = set()
    for r in rows:
        if r["source"] is not None:
            continue
        if r["key"] in seen:
            continue
        seen.add(r["key"])
        needed.append(r["key"])
    return needed


def score_trace(t, y, specs: list[str]) -> dict:
    out = {}
    for sp in specs:
        rho = float(arch.robustness_from_trace(sp, t, y))
        out[sp] = dict(rho=rho)
    return out


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(_js(row), ensure_ascii=False) + "\n")
        f.flush()


def already_keys(path: Path) -> set:
    return {samp_key(r["sample"]) for r in _load_jsonl(path) if "sample" in r}


def rescore_u_thr2() -> dict:
    """Algebraic orig vs _thr2 from logged A2-style margins. No simulation."""
    rows = []
    n_id_fail = 0
    for base in BASES:
        spec = f"{base}_thr2"
        dv = ATOMS[base][1] - ATOMS[spec][1]
        dw = ATOMS[base][2] - ATOMS[spec][2]
        for seed in SEEDS:
            recs = _load_jsonl(A16_U / f"{spec}_U_s{seed}.jsonl")
            if not recs:
                raise SystemExit(f"missing U campaign {spec} s{seed}")
            for r in recs:
                if r.get("status") != "valid" or r.get("margins") is None:
                    rows.append(dict(base=base, spec=spec, seed=int(r.get("seed", seed)),
                                     eval_idx=int(r["eval_idx"]), status=r.get("status"),
                                     source="missing_margins", orig_not_variant=None))
                    continue
                p0, p1 = float(r["margins"]["p0"]), float(r["margins"]["p1"])
                rho_v = float(r["robustness"])
                if abs(max(-p0, p1) - rho_v) > 1e-9 * max(1.0, abs(rho_v)):
                    n_id_fail += 1
                    ident = False
                else:
                    ident = True
                p0_o, p1_o = p0 + dw, p1 + dv
                rho_o = max(-p0_o, p1_o)
                rows.append(dict(
                    base=base, spec=spec, seed=int(r["seed"]), eval_idx=int(r["eval_idx"]),
                    status="valid", source="u_margins",
                    rho_variant=rho_v, rho_orig=rho_o,
                    p0_thr2=p0, p1_thr2=p1, p0_orig=p0_o, p1_orig=p1_o,
                    identity_ok=ident,
                    falsifies_variant=bool(rho_v < 0),
                    falsifies_orig=bool(rho_o < 0),
                    orig_not_variant=bool(rho_o < 0 and not (rho_v < 0)),
                    x=r.get("x"),
                ))
    return dict(rows=rows, n=len(rows), n_identity_fail=n_id_fail,
                n_orig_not_variant=sum(1 for r in rows if r.get("orig_not_variant")),
                delta_w=ATOMS["AT6b"][2] - ATOMS["AT6b_thr2"][2],
                delta_v={"AT6b": ATOMS["AT6b"][1] - ATOMS["AT6b_thr2"][1],
                         "AT6c": ATOMS["AT6c"][1] - ATOMS["AT6c_thr2"][1]})


def summarize_event(rows: list[dict], event_key: str = "orig_not_variant") -> dict:
    camps = defaultdict(list)
    for r in rows:
        camps[(r["spec"], r["seed"])].append(r)
    per, firsts = [], []
    n_all = n_evt = n_unknown = 0
    n_camps_any = n_first_is_1 = 0
    for (spec, seed), seq in sorted(camps.items()):
        seq = sorted(seq, key=lambda r: r["eval_idx"])
        evs = [r for r in seq if r.get(event_key)]
        unk = [r for r in seq if r.get(event_key) is None]
        n_all += len(seq)
        n_evt += len(evs)
        n_unknown += len(unk)
        first = evs[0]["eval_idx"] if evs else None
        if first is not None:
            n_camps_any += 1
            firsts.append(first)
            if first == 1:
                n_first_is_1 += 1
        per.append(dict(
            spec=spec, seed=seed, n=len(seq), n_event=len(evs), n_unknown=len(unk),
            share=(len(evs) / len(seq)) if seq else None,
            first_eval_idx=first,
            first_proposal_is_event=bool(seq and seq[0].get(event_key)),
        ))
    med = float(np.median(firsts)) if firsts else None
    return dict(
        n_proposals=n_all, n_event=n_evt, n_unknown=n_unknown,
        share=(n_evt / n_all) if n_all else None,
        n_campaigns=len(camps),
        n_campaigns_with_any=n_camps_any,
        n_campaigns_first_is_eval_1=n_first_is_1,
        first_eval_indices=firsts,
        median_first_eval_idx=med,
        per_campaign=per,
    )


def exact_copies(rows: list[dict], cxs: list[dict]) -> list[dict]:
    cxset = {samp_key(c["sample"]): c for c in cxs}
    out = []
    for r in rows:
        c = cxset.get(r["key"] if "key" in r else samp_key(r.get("sample") or r.get("x_phys") or []))
        if not c:
            # try sample
            k = samp_key(r["sample"]) if "sample" in r else None
            c = cxset.get(k) if k else None
        if c:
            out.append(dict(spec=r["spec"], seed=r["seed"], eval_idx=r["eval_idx"],
                            cx_base=c["base"], cx_seed=c["seed"], cx_eval_idx=c["eval_idx"],
                            falsifies_eval_spec=r.get("falsifies_eval_spec")))
    return out


def load_48_cxs() -> list[dict]:
    rows = _load_jsonl(A0_ROWS)
    by = defaultdict(list)
    for r in rows:
        by[(r["base"], int(r["seed"]))].append(r)
    cxs = []
    for key in sorted(by):
        seq = sorted(by[key], key=lambda r: int(r["eval_idx"]))
        hit = next((r for r in seq if r["rho_orig"] < 0), None)
        if hit is None:
            raise SystemExit(f"missing first CX {key}")
        cxs.append(dict(base=hit["base"], seed=int(hit["seed"]), eval_idx=int(hit["eval_idx"]),
                        sample=[float(x) for x in hit["sample"]]))
    if len(cxs) != 48:
        raise SystemExit(f"expected 48 CXs, got {len(cxs)}")
    return cxs


def apply_sim_scores(rows: list[dict], scores_by_key: dict, variant_suffix: str) -> None:
    for r in rows:
        if r["source"] is not None and r["rho_orig"] is not None:
            r["orig_not_variant"] = bool(r["rho_orig"] < 0 and not r["falsifies_eval_spec"])
            # keep logged eval-spec rho as the campaign rho; also record variant rescore
            continue
        sc = scores_by_key.get(r["key"])
        if not sc:
            continue
        base = r["base"]
        var = r["spec"]
        r["rho_orig"] = sc[base]["rho"]
        r["rho_variant"] = sc[var]["rho"]
        r["source"] = r.get("source") or "matlab_replay"
        r["orig_not_variant"] = bool(r["rho_orig"] < 0 and not (r["rho_variant"] < 0))
        if r["rho_logged"] is not None:
            r["abs_diff_logged"] = abs(r["rho_variant"] - r["rho_logged"])
            r["verdict_match_logged"] = (r["rho_variant"] < 0) == (r["rho_logged"] < 0)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=A15 / "analysis" / "replay")
    ap.add_argument("--v16-out", type=Path, default=A16 / "analysis" / "replay")
    ap.add_argument("--i-am-launching", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="List jobs; start no MATLAB.")
    args = ap.parse_args(argv)
    if not args.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")

    a0_idx = a0_by_sample()
    v15 = load_llm_campaigns(A15_RAW, "thr")
    v16 = load_llm_campaigns(A16_RAW, "thr2")
    attach_existing(v15, "thr", a0_idx)
    attach_existing(v16, "thr2", a0_idx)

    need15 = unique_needed(v15)
    need16 = unique_needed(v16)
    # union of physical inputs (plant is spec-independent)
    need = []
    seen = set()
    for k in need15 + need16:
        if k not in seen:
            seen.add(k)
            need.append(k)

    n15_scored = sum(1 for r in v15 if r["source"] is not None)
    n16_scored = sum(1 for r in v16 if r["source"] is not None)
    plan = dict(
        v15_proposals=len(v15), v15_already_scored=n15_scored,
        v15_unscored_evals=sum(1 for r in v15 if r["source"] is None),
        v15_unscored_unique=len(need15),
        v16_proposals=len(v16), v16_already_scored=n16_scored,
        v16_unscored_evals=sum(1 for r in v16 if r["source"] is None),
        v16_unscored_unique=len(need16),
        union_unique_to_sim=len(need),
        a0_present=A0_ROWS.exists(),
    )
    print("PLAN", json.dumps(plan), flush=True)
    if len(need15) != 64:
        print(f"WARNING: unique unscored v15 inputs = {len(need15)} (expected 64)", flush=True)

    args.out.mkdir(parents=True, exist_ok=True)
    args.v16_out.mkdir(parents=True, exist_ok=True)
    (args.out / "plan.json").write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")

    if args.dry_run:
        return

    gate = precheck()
    (args.out / "precheck.json").write_text(json.dumps(gate, indent=1) + "\n", encoding="utf-8")
    print("PRECHECK", json.dumps(gate), flush=True)
    if not gate["ok"]:
        raise SystemExit(f"refusing to start MATLAB: {gate['reason']}")

    traces_path = args.out / "unique_traces.jsonl"
    done = already_keys(traces_path)
    todo = [k for k in need if k not in done]
    print(f"RESUME already={len(done)} todo={len(todo)}", flush=True)

    eng = None
    t0 = time.time()
    try:
        if todo:
            eng = start_engine()
            sim = make_sim(eng)
            specs = [f"{b}{s}" for b in BASES for s in ("", "_thr", "_thr2")]
            for i, key in enumerate(todo, 1):
                sample = list(key)
                # input_table uses the model of the spec; AT6b/AT6c/variants share AT
                u = to_unit("AT6b", sample)
                st, y = sim("AT6b", u)
                scores = score_trace(st, y, specs)
                row = dict(sample=sample, scores=scores, sim_s=None, i=i, n=len(todo))
                append_jsonl(traces_path, row)
                # compare logged rhos later; print a heartbeat
                if i == 1 or i % 10 == 0 or i == len(todo):
                    print(f"SIM {i}/{len(todo)} elapsed_s={time.time()-t0:.1f}", flush=True)
    finally:
        if eng is not None:
            try:
                eng.quit()
            except Exception:
                pass

    # load all unique scores
    scores_by_key = {}
    for r in _load_jsonl(traces_path):
        scores_by_key[samp_key(r["sample"])] = r["scores"]

    apply_sim_scores(v15, scores_by_key, "thr")
    apply_sim_scores(v16, scores_by_key, "thr2")

    # flag leftover unknowns
    for r in v15 + v16:
        if r.get("orig_not_variant") is None and r.get("rho_orig") is not None and r.get("rho_variant") is not None:
            r["orig_not_variant"] = bool(r["rho_orig"] < 0 and not (r["rho_variant"] < 0))

    u16 = rescore_u_thr2()
    cxs = load_48_cxs()

    def pack_row(r):
        return {k: r[k] for k in (
            "base", "spec", "seed", "eval_idx", "sample", "rho_logged", "falsifies_eval_spec",
            "rho_orig", "rho_variant", "source", "orig_not_variant", "llm_fallback_random",
            "abs_diff_logged", "verdict_match_logged",
        ) if k in r}

    out15 = dict(
        kind="posthoc_descriptive_replay", item="t559u-v15-a",
        verdict_rules_unchanged=True, protocol_edited=False,
        plan=plan, wall_s=round(time.time() - t0, 1),
        llm=summarize_event(v15),
        llm_AT6b=summarize_event([r for r in v15 if r["base"] == "AT6b"]),
        llm_AT6c=summarize_event([r for r in v15 if r["base"] == "AT6c"]),
        rows=[pack_row(r) for r in v15],
        exact_copies=exact_copies(v15, cxs),
        logged_vs_ours=dict(
            n_compared=sum(1 for r in v15 if r.get("abs_diff_logged") is not None),
            max_abs_diff=max((r["abs_diff_logged"] for r in v15 if r.get("abs_diff_logged") is not None), default=None),
            n_verdict_mismatch=sum(1 for r in v15 if r.get("verdict_match_logged") is False),
        ),
    )
    out16 = dict(
        kind="posthoc_descriptive_replay", item="t559u-v16-thr2",
        verdict_rules_unchanged=True, protocol_edited=False,
        plan=plan, wall_s=round(time.time() - t0, 1),
        llm=summarize_event(v16),
        llm_AT6b=summarize_event([r for r in v16 if r["base"] == "AT6b"]),
        llm_AT6c=summarize_event([r for r in v16 if r["base"] == "AT6c"]),
        u=summarize_event(u16["rows"]),
        u_AT6b=summarize_event([r for r in u16["rows"] if r["base"] == "AT6b"]),
        u_AT6c=summarize_event([r for r in u16["rows"] if r["base"] == "AT6c"]),
        u_identity_fail=u16["n_identity_fail"],
        rows_llm=[pack_row(r) for r in v16],
        exact_copies_llm=exact_copies(v16, cxs),
        # U exact copies: need physical x. U stores unit x; convert to phys for compare
        logged_vs_ours=dict(
            n_compared=sum(1 for r in v16 if r.get("abs_diff_logged") is not None),
            max_abs_diff=max((r["abs_diff_logged"] for r in v16 if r.get("abs_diff_logged") is not None), default=None),
            n_verdict_mismatch=sum(1 for r in v16 if r.get("verdict_match_logged") is False),
        ),
        u_delta=dict(delta_w=u16["delta_w"], delta_v=u16["delta_v"]),
    )

    # U exact copies of the 48 (unit vs physical)
    ranges = np.array([100.0] * 7 + [325.0] * 3)
    cx_phys = {samp_key(c["sample"]) for c in cxs}
    u_exact = []
    for r in u16["rows"]:
        if not r.get("x"):
            continue
        phys = tuple(float(r["x"][i] * ranges[i]) for i in range(10))
        # compare with modest tolerance
        hit = None
        for c in cxs:
            if np.allclose(phys, c["sample"], atol=1e-9, rtol=0):
                hit = c
                break
        if hit:
            u_exact.append(dict(spec=r["spec"], seed=r["seed"], eval_idx=r["eval_idx"],
                                cx_base=hit["base"], cx_seed=hit["seed"], cx_eval_idx=hit["eval_idx"]))
    out16["exact_copies_u"] = u_exact

    p15 = args.out / "v15_replay_summary.json"
    p16 = args.v16_out / "v16_replay_summary.json"
    p15.write_text(json.dumps(_js(out15), indent=1) + "\n", encoding="utf-8")
    p16.write_text(json.dumps(_js(out16), indent=1) + "\n", encoding="utf-8")
    # also a slim U row dump
    (args.v16_out / "v16_u_rescore.jsonl").write_text(
        "".join(json.dumps(_js({k: r[k] for k in r if k != "x"})) + "\n" for r in u16["rows"]),
        encoding="utf-8")
    print("DONE", json.dumps(_js(dict(
        wall_s=out15["wall_s"],
        v15_llm=out15["llm"],
        v16_llm=out16["llm"],
        v16_u=out16["u"],
        v15_logged=out15["logged_vs_ours"],
        v16_logged=out16["logged_vs_ours"],
        v15_exact=len(out15["exact_copies"]),
        v16_exact_llm=len(out16["exact_copies_llm"]),
        v16_exact_u=len(out16["exact_copies_u"]),
        u_identity_fail=out16["u_identity_fail"],
    ))), flush=True)


if __name__ == "__main__":
    main()
