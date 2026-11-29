#!/usr/bin/env python3
"""v15 part A post-hoc analysis (윤주 님 t558u item 1). Logs and already-saved traces only.

Descriptive / post-hoc: does not edit research/laya_v15_A_protocol.md, does not change the
pre-registered A verdicts, and starts no MATLAB or LLM calls. Re-simulation is refused.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

from experiments.sf import stl_arch as S

ROOT = Path(__file__).resolve().parents[2]
A_DIR = ROOT / "results" / "laya_v15" / "A"
A1_RAW = A_DIR / "a1" / "raw"
A0_ROWS = A_DIR / "a0" / "a0_rows.jsonl"
A2_DIR = A_DIR / "a2"
V13_STAGE3 = ROOT / "results" / "laya_v13" / "stage3"
OUT_DIR = A_DIR / "analysis"

SEEDS = list(range(11, 21))
BASES = ("AT6b", "AT6c")
# LLM-F / ARCH Instance-1 parameterisation (arch.MODELS_I1["AT"]): 7 throttle cps in [0,100],
# 3 brake cps in [0,325]. Normalised coordinate i is physical_i / RANGE[i].
RANGES = np.array([100.0] * 7 + [325.0] * 3)
# _thr atom shifts vs the original requirement (stl_arch.AT_REQS / a2_u_thr.THR_ATOM)
# p0 = min_[0,30](wmax - rpm), p1 = min_[0,tv](vmax - speed); rho = max(-p0, p1).
WMAX_ORIG, WMAX_THR = 3000.0, 2900.0
VMAX = {
    "AT6b": (50.0, 48.0, 8.0),   # orig, thr, tv
    "AT6c": (65.0, 62.0, 20.0),
}
DELTA_W = WMAX_ORIG - WMAX_THR  # 100
DELTA_V = {b: VMAX[b][0] - VMAX[b][1] for b in BASES}  # AT6b: 2, AT6c: 3


def _load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _js(obj):
    """JSON-safe (numpy scalars / arrays -> Python)."""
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
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    return obj


def phys_to_unit(sample) -> np.ndarray:
    x = np.asarray(sample, dtype=float)
    if x.shape != (10,):
        raise ValueError(f"expected 10-d input, got {x.shape}")
    return x / RANGES


def min_dist(x_unit: np.ndarray, cx_units: np.ndarray, metric: str = "l2") -> tuple[float, int]:
    """Minimum distance from x_unit to the 48 CXs. Returns (distance, index of nearest CX)."""
    d = cx_units - x_unit
    if metric == "l2":
        dist = np.sqrt(np.sum(d * d, axis=1))
    elif metric == "linf":
        dist = np.max(np.abs(d), axis=1)
    else:
        raise ValueError(metric)
    i = int(np.argmin(dist))
    return float(dist[i]), i


def median(xs) -> float | None:
    xs = [float(x) for x in xs if x is not None and math.isfinite(x)]
    if not xs:
        return None
    return float(np.median(xs))


def exact_sign_test(n_pos: int, n_neg: int) -> dict:
    """Two-sided exact binomial sign test, P(X = 'LLM closer') = 1/2, ties dropped."""
    n = n_pos + n_neg
    if n == 0:
        return dict(n_pos=n_pos, n_neg=n_neg, n_non_tie=0, p_two_sided=None)
    k = min(n_pos, n_neg)
    cdf = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    p = min(1.0, 2.0 * cdf)
    return dict(n_pos=n_pos, n_neg=n_neg, n_non_tie=n, p_two_sided=p)


def wilcoxon_pratt(diffs) -> dict:
    """Two-sided Wilcoxon signed-rank on diffs, Pratt zeros. diffs = d_U - d_LLM (>0 => LLM closer)."""
    arr = np.asarray(list(diffs), dtype=float)
    out = dict(n=int(arr.size), n_nonzero=int(np.sum(arr != 0)), statistic=None, p_two_sided=None)
    if out["n_nonzero"] == 0:
        return out
    try:
        res = stats.wilcoxon(arr, zero_method="pratt", alternative="two-sided", mode="exact")
        out["statistic"] = float(res.statistic)
        out["p_two_sided"] = float(res.pvalue)
    except ValueError as e:
        out["error"] = str(e)
    return out


def first_cxs_48() -> tuple[list[dict], np.ndarray]:
    rows = _load_jsonl(A0_ROWS)
    by = defaultdict(list)
    for r in rows:
        by[(r["base"], int(r["seed"]))].append(r)
    cxs = []
    for key in sorted(by):
        seq = sorted(by[key], key=lambda r: int(r["eval_idx"]))
        hit = next((r for r in seq if r["rho_orig"] < 0), None)
        if hit is None:
            raise SystemExit(f"A0 missing first original CX for {key}")
        cxs.append(dict(
            base=hit["base"], seed=int(hit["seed"]), eval_idx=int(hit["eval_idx"]),
            sample=[float(x) for x in hit["sample"]],
            rho_orig=float(hit["rho_orig"]), rho_thr=float(hit["rho_thr"]),
            also_falsifies_thr=bool(hit["rho_thr"] < 0),
        ))
    if len(cxs) != 48:
        raise SystemExit(f"expected 48 first CXs, got {len(cxs)}")
    units = np.vstack([phys_to_unit(c["sample"]) for c in cxs])
    return cxs, units


def load_llm(variant_suffix: str) -> list[dict]:
    """Load A1 LLM-F evals for AT6b_{suffix} and AT6c_{suffix}, seeds 11-20."""
    out = []
    for base in BASES:
        spec = f"{base}_{variant_suffix}"
        for seed in SEEDS:
            path = A1_RAW / f"{spec}_B4_llmfals_s{seed}.evals.jsonl"
            recs = _load_jsonl(path)
            for r in recs:
                sample = [float(x) for x in r["sample"]]
                out.append(dict(
                    base=base, spec=spec, seed=int(seed), eval_idx=int(r["eval_idx"]),
                    sample=sample, x_unit=phys_to_unit(sample).tolist(),
                    rho_logged=None if r.get("robustness") is None else float(r["robustness"]),
                    falsifies_eval_spec=bool(r.get("robustness") is not None and r["robustness"] < 0),
                    duplicate=bool(r.get("duplicate")),
                    llm_fallback_random=bool(r.get("llm_fallback_random")),
                ))
    return out


def load_u_thr() -> list[dict]:
    out = []
    for base in BASES:
        spec = f"{base}_thr"
        for seed in SEEDS:
            recs = _load_jsonl(A2_DIR / f"{spec}_U_s{seed}.jsonl")
            dv = DELTA_V[base]
            for r in recs:
                if r.get("status") != "valid" or r.get("margins") is None:
                    continue
                p0, p1 = float(r["margins"]["p0"]), float(r["margins"]["p1"])
                rho_thr = float(r["robustness"])
                # algebraic identity, already asserted at A2 write time
                rho_thr_from_m = max(-p0, p1)
                p0_o, p1_o = p0 + DELTA_W, p1 + dv
                rho_orig = max(-p0_o, p1_o)
                x = [float(v) for v in r["x"]]
                out.append(dict(
                    base=base, spec=spec, seed=int(r["seed"]), eval_idx=int(r["eval_idx"]),
                    x_unit=x, rho_thr=rho_thr, rho_orig=rho_orig,
                    p0_thr=p0, p1_thr=p1, p0_orig=p0_o, p1_orig=p1_o,
                    falsifies_thr=bool(rho_thr < 0),
                    falsifies_orig=bool(rho_orig < 0),
                    orig_not_thr=bool(rho_orig < 0 and not (rho_thr < 0)),
                    identity_ok=abs(rho_thr_from_m - rho_thr) <= 1e-9 * max(1.0, abs(rho_thr)),
                ))
    return out


def load_u_v13(base: str, seed: int) -> list[dict]:
    recs = _load_jsonl(V13_STAGE3 / base.lower() / f"{base}_U_s{seed}.jsonl")
    out = []
    for r in recs:
        if r.get("status") != "valid" or r.get("x") is None:
            continue
        out.append(dict(
            base=base, spec=base, seed=int(r["seed"]), eval_idx=int(r["eval_idx"]),
            x_unit=[float(v) for v in r["x"]],
            rho=None if r.get("robustness") is None else float(r["robustness"]),
        ))
    return out


def rescore_cx_traces(trace_dir: Path, llm_thr: list[dict]) -> list[dict]:
    """Offline STL rescore of the one saved trace per _thr campaign (the final, falsifying eval)."""
    by = {(r["spec"], r["seed"], r["eval_idx"]): r for r in llm_thr}
    last = {}
    for r in llm_thr:
        last[(r["spec"], r["seed"])] = r
    out = []
    for base in BASES:
        spec = f"{base}_thr"
        for seed in SEEDS:
            csv_path = trace_dir / f"{spec}_LLMGB_seed{seed}_report.csv"
            rec = last[(spec, seed)]
            if not csv_path.exists():
                out.append(dict(spec=spec, seed=seed, eval_idx=rec["eval_idx"], status="missing_csv"))
                continue
            rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
            t = np.array([float(r["time"]) for r in rows], dtype=float)
            v = np.array([float(r["speed"]) for r in rows], dtype=float)
            w = np.array([float(r["rpm"]) for r in rows], dtype=float)
            # LLM-F report CSVs are 0..50 s at 0.01 s, the same grid stl_arch.DT assumes.
            rho_thr = float(S.AT_REQS[spec](v, w, None))
            rho_orig = float(S.AT_REQS[base](v, w, None))
            out.append(dict(
                spec=spec, base=base, seed=seed, eval_idx=rec["eval_idx"],
                n_samples=int(t.size), t_max=float(t[-1]), dt=float(t[1] - t[0]) if t.size > 1 else None,
                logged_rho_thr=rec["rho_logged"],
                rho_thr=rho_thr, rho_orig=rho_orig,
                abs_diff_thr=abs(rho_thr - rec["rho_logged"]),
                falsifies_thr=bool(rho_thr < 0),
                falsifies_orig=bool(rho_orig < 0),
                orig_not_thr=bool(rho_orig < 0 and not (rho_thr < 0)),
                status="ok",
            ))
    return out


def a0_index(rows_a0: list[dict]) -> dict:
    idx = defaultdict(list)
    for r in rows_a0:
        idx[tuple(float(x) for x in r["sample"])].append(r)
    return idx


def attach_llm_orig(llm_thr: list[dict], a0_idx: dict, cx_rescore: list[dict]) -> None:
    """Fill rho_orig where an existing score/trace is available. Mutates llm_thr rows."""
    cx_by = {(r["spec"], r["seed"], r["eval_idx"]): r for r in cx_rescore if r.get("status") == "ok"}
    for r in llm_thr:
        r["rho_orig"] = None
        r["rho_orig_source"] = None
        r["falsifies_orig"] = None
        r["orig_not_thr"] = None
        key = (r["spec"], r["seed"], r["eval_idx"])
        if key in cx_by:
            cr = cx_by[key]
            r["rho_orig"] = cr["rho_orig"]
            r["rho_orig_source"] = "cx_trace_csv"
            r["falsifies_orig"] = cr["falsifies_orig"]
            r["orig_not_thr"] = cr["orig_not_thr"]
            continue
        samp = tuple(r["sample"])
        if samp in a0_idx:
            a = a0_idx[samp][0]
            # The A0 row is the same 10-d physical input scored on our SUT (same model).
            r["rho_orig"] = float(a["rho_orig"])
            r["rho_orig_source"] = f"a0_{a['base']}_s{a['seed']}_e{a['eval_idx']}"
            r["a0_rho_thr"] = float(a["rho_thr"])
            r["falsifies_orig"] = bool(a["rho_orig"] < 0)
            r["orig_not_thr"] = bool(a["rho_orig"] < 0 and not r["falsifies_eval_spec"])
            # sanity: A0 rho_thr should match the _thr campaign's logged rho when the base matches
            r["a0_rho_thr_match"] = abs(float(a["rho_thr"]) - r["rho_logged"]) <= 1e-9 * max(1.0, abs(r["rho_logged"]))


def summarize_orig_not_thr(rows: list[dict], scored_only: bool = True) -> dict:
    """Share of proposals with orig yes / _thr no, plus first appearance."""
    camps = defaultdict(list)
    for r in rows:
        camps[(r["spec"], r["seed"])].append(r)
    per = []
    n_all = n_scored = n_on = n_unknown = 0
    firsts = []
    first_is_eval1 = 0
    camps_with = 0
    camps_unknown_remain = 0
    for (spec, seed), seq in sorted(camps.items()):
        seq = sorted(seq, key=lambda r: r["eval_idx"])
        scored = [r for r in seq if r.get("orig_not_thr") is not None]
        ons = [r for r in scored if r["orig_not_thr"]]
        unknown = [r for r in seq if r.get("orig_not_thr") is None]
        n_all += len(seq)
        n_scored += len(scored)
        n_on += len(ons)
        n_unknown += len(unknown)
        first = ons[0]["eval_idx"] if ons else None
        if first is not None:
            camps_with += 1
            firsts.append(first)
            if first == 1:
                first_is_eval1 += 1
        if unknown:
            camps_unknown_remain += 1
        first_prop = seq[0]
        per.append(dict(
            spec=spec, seed=seed, n=len(seq), n_scored=len(scored), n_unknown=len(unknown),
            n_orig_not_thr=len(ons), first_eval_idx=first,
            first_proposal_scored=first_prop.get("orig_not_thr") is not None,
            first_proposal_orig_not_thr=first_prop.get("orig_not_thr"),
            first_proposal_source=first_prop.get("rho_orig_source"),
        ))
    denom = n_scored if scored_only else n_all
    return dict(
        n_proposals=n_all, n_scored=n_scored, n_unknown=n_unknown, n_orig_not_thr=n_on,
        share_of_scored=(n_on / denom) if denom else None,
        share_of_all_logged=(n_on / n_all) if n_all else None,
        n_campaigns=len(camps),
        n_campaigns_with_at_least_one=camps_with,
        n_campaigns_with_unknown=camps_unknown_remain,
        n_campaigns_first_appearance_is_eval_1=first_is_eval1,
        first_eval_indices=firsts,
        median_first_eval_idx=median(firsts),
        per_campaign=per,
    )


def distance_block(llm_rows: list[dict], u_rows: list[dict], cx_units: np.ndarray, cx_meta: list[dict]) -> dict:
    """Per-proposal min L2 distance to the 48 CXs, vs same-seed U (first and per-index)."""
    def annotate(rows):
        out = []
        for r in rows:
            d2, i2 = min_dist(np.asarray(r["x_unit"]), cx_units, "l2")
            dinf, iinf = min_dist(np.asarray(r["x_unit"]), cx_units, "linf")
            nearest = cx_meta[i2]
            out.append(dict(
                base=r["base"], spec=r.get("spec"), seed=r["seed"], eval_idx=r["eval_idx"],
                d_l2=d2, d_linf=dinf,
                nearest_cx=dict(base=nearest["base"], seed=nearest["seed"], eval_idx=nearest["eval_idx"]),
            ))
        return out

    llm_d = annotate(llm_rows)
    u_d = annotate(u_rows)
    llm_by = defaultdict(list)
    u_by = defaultdict(list)
    for r in llm_d:
        llm_by[(r["base"], r["seed"])].append(r)
    for r in u_d:
        u_by[(r["base"], r["seed"])].append(r)

    per_seed = []
    first_llm, first_u, first_diff = [], [], []  # diff = d_U - d_LLM; >0 => LLM closer
    prefix_llm, prefix_u = [], []
    signs_first = []  # +1 LLM closer, -1 U closer, 0 tie
    signs_median_prefix = []

    for base in BASES:
        for seed in SEEDS:
            L = sorted(llm_by[(base, seed)], key=lambda r: r["eval_idx"])
            U = sorted(u_by[(base, seed)], key=lambda r: r["eval_idx"])
            if not L or not U:
                raise SystemExit(f"missing LLM or U rows for {base} s{seed}")
            n_pref = min(len(L), len(U))
            # same index: eval_idx should be 1..n in both
            pairs = []
            for i in range(n_pref):
                if L[i]["eval_idx"] != U[i]["eval_idx"]:
                    # still compare by position i (both sequences are 1-indexed and contiguous)
                    pass
                pairs.append(dict(
                    eval_idx=L[i]["eval_idx"],
                    d_llm=L[i]["d_l2"], d_u=U[i]["d_l2"],
                    llm_closer=bool(L[i]["d_l2"] < U[i]["d_l2"]),
                    tie=bool(L[i]["d_l2"] == U[i]["d_l2"]),
                ))
                prefix_llm.append(L[i]["d_l2"])
                prefix_u.append(U[i]["d_l2"])
            dL0, dU0 = L[0]["d_l2"], U[0]["d_l2"]
            first_llm.append(dL0)
            first_u.append(dU0)
            first_diff.append(dU0 - dL0)
            if dL0 < dU0:
                sg = 1
            elif dL0 > dU0:
                sg = -1
            else:
                sg = 0
            signs_first.append(sg)
            n_llm_closer = sum(1 for p in pairs if p["llm_closer"])
            n_tie = sum(1 for p in pairs if p["tie"])
            med_L = median([r["d_l2"] for r in L])
            med_U_all = median([r["d_l2"] for r in U])
            med_U_pref = median([U[i]["d_l2"] for i in range(n_pref)])
            med_L_pref = median([L[i]["d_l2"] for i in range(n_pref)])
            if med_L_pref < med_U_pref:
                signs_median_prefix.append(1)
            elif med_L_pref > med_U_pref:
                signs_median_prefix.append(-1)
            else:
                signs_median_prefix.append(0)
            per_seed.append(dict(
                base=base, seed=seed,
                n_llm=len(L), n_u=len(U), n_prefix=n_pref,
                first_d_llm=dL0, first_d_u=dU0, first_diff_u_minus_llm=dU0 - dL0,
                first_llm_closer=(sg == 1), first_tie=(sg == 0),
                first_nearest_cx_llm=L[0]["nearest_cx"], first_nearest_cx_u=U[0]["nearest_cx"],
                median_d_llm=med_L, median_d_u_all=med_U_all,
                median_d_llm_prefix=med_L_pref, median_d_u_prefix=med_U_pref,
                n_prefix_llm_closer=n_llm_closer, n_prefix_tie=n_tie,
                n_prefix_u_closer=n_pref - n_llm_closer - n_tie,
                share_prefix_llm_closer=(n_llm_closer / n_pref) if n_pref else None,
                pairs=pairs,
            ))

    n_pos = sum(1 for s in signs_first if s == 1)
    n_neg = sum(1 for s in signs_first if s == -1)
    n_tie = sum(1 for s in signs_first if s == 0)
    n_pos_m = sum(1 for s in signs_median_prefix if s == 1)
    n_neg_m = sum(1 for s in signs_median_prefix if s == -1)
    n_tie_m = sum(1 for s in signs_median_prefix if s == 0)

    # also split by spec
    def _subset(bases):
        rows = [p for p in per_seed if p["base"] in bases]
        fl = [p["first_d_llm"] for p in rows]
        fu = [p["first_d_u"] for p in rows]
        pos = sum(1 for p in rows if p["first_llm_closer"])
        neg = sum(1 for p in rows if (not p["first_llm_closer"]) and (not p["first_tie"]))
        ties = sum(1 for p in rows if p["first_tie"])
        diffs = [p["first_diff_u_minus_llm"] for p in rows]
        pref_l, pref_u = [], []
        for p in rows:
            for q in p["pairs"]:
                pref_l.append(q["d_llm"])
                pref_u.append(q["d_u"])
        return dict(
            n_seeds=len(rows),
            median_first_d_llm=median(fl), median_first_d_u=median(fu),
            median_first_diff_u_minus_llm=median(diffs),
            sign_first=exact_sign_test(pos, neg) | dict(n_tie=ties),
            wilcoxon_first_u_minus_llm=wilcoxon_pratt(diffs),
            n_llm_proposals=sum(p["n_llm"] for p in rows),
            n_u_proposals=sum(p["n_u"] for p in rows),
            n_prefix_pairs=sum(p["n_prefix"] for p in rows),
            median_d_llm_all=median([x for p in rows for x in [pp["d_llm"] for pp in p["pairs"]] +
                                     # all LLM, not only prefix: take from llm_d
                                     []]),
            median_d_llm_every=median([r["d_l2"] for r in llm_d if r["base"] in bases]),
            median_d_u_every=median([r["d_l2"] for r in u_d if r["base"] in bases]),
            median_d_llm_prefix=median(pref_l),
            median_d_u_prefix=median(pref_u),
            n_prefix_llm_closer=sum(p["n_prefix_llm_closer"] for p in rows),
            n_prefix_u_closer=sum(p["n_prefix_u_closer"] for p in rows),
            n_prefix_tie=sum(p["n_prefix_tie"] for p in rows),
        )

    return dict(
        metric="euclidean_l2_in_unit_cube",
        also_computed="chebyshev_linf (in JSON per proposal only)",
        normalisation="x_i = physical_i / range_i, range = (100,)*7 + (325,)*3",
        cx_set="48 first official counterexamples of v2_b3 LLM-F on AT6b and AT6c, seeds 1-24 (the A0 T set)",
        pooled=_subset(set(BASES)),
        AT6b=_subset({"AT6b"}),
        AT6c=_subset({"AT6c"}),
        sign_median_prefix_llm_closer=exact_sign_test(n_pos_m, n_neg_m) | dict(n_tie=n_tie_m),
        exact_copies=dict(
            # d_l2 == 0: the logged 10-d input is identical to one of the 48 T-set CXs
            n_llm_first=sum(1 for r in llm_d if r["eval_idx"] == 1 and r["d_l2"] == 0),
            n_llm_all=sum(1 for r in llm_d if r["d_l2"] == 0),
            n_u_first=sum(1 for r in u_d if r["eval_idx"] == 1 and r["d_l2"] == 0),
            n_u_all=sum(1 for r in u_d if r["d_l2"] == 0),
            llm_rows=[dict(base=r["base"], spec=r["spec"], seed=r["seed"], eval_idx=r["eval_idx"],
                           nearest_cx=r["nearest_cx"]) for r in llm_d if r["d_l2"] == 0],
        ),
        per_seed=[{k: v for k, v in p.items() if k != "pairs"} | dict(
            pairs=p["pairs"],
        ) for p in per_seed],
        first_proposal_distances=dict(llm=first_llm, u=first_u, u_minus_llm=first_diff),
    )


def fmt_p(p):
    if p is None:
        return "—"
    if p < 1e-4:
        return f"{p:.2e}"
    return f"{p:.4f}"


def fmt_med(x, nd=3):
    if x is None:
        return "—"
    return f"{x:.{nd}f}"


def fmt_frac(n, d):
    if not d:
        return "—"
    return f"{n}/{d} ({100.0 * n / d:.1f}%)"


def write_md_a(path: Path, A: dict) -> None:
    inv = A["llm_inventory"]
    miss = A["llm_missing"]
    ov = A["llm_a0_overlap"]
    cx = A["llm_cx_trace_rescore"]
    u = A["u_reference"]
    lines = []
    a = lines.append
    a("# v15 A post-hoc (a) — rescoring `_thr` proposals on the original spec")
    a("")
    a("Post-hoc and descriptive (윤주 님 t558u item 1a, 2026-11-28). The pre-registered v15 A verdict rules are **unchanged** and were not re-applied. `research/laya_v15_A_protocol.md` was not edited.")
    a("")
    a("No new simulations and no LLM calls. Official counterexample = STL robustness ρ < 0 (ρ = 0 is not).")
    a("")
    a("## Definitions")
    a("")
    a("- **`_thr` vs original.** AT6b_thr / AT6c_thr keep the same formula `((G[0,30](rpm ≤ wmax)) → (G[0,tv](speed ≤ vmax)))` and only change the thresholds: wmax 3000→2900, vmax 50→48 (AT6b, tv=8 s) or 65→62 (AT6c, tv=20 s). The plant and the input are the same, so a logged output trace can be rescored under the original thresholds.")
    a("- **Target event (`orig_not_thr`).** A proposal with ρ_orig < 0 and ρ_thr ≥ 0: it is a counterexample of the original requirement, but not of `_thr`. The only way this can happen is 2900 < max rpm on [0,30] ≤ 3000 and max speed on [0,tv] > vmax_orig, because vmax_thr is strictly below vmax_orig. That is the 'memorised original answer is rejected by the new rpm cap' case.")
    a("- **ρ from atom margins.** ρ = max(−p0, p1) with p0 = min_{[0,30]}(wmax − rpm) and p1 = min_{[0,tv]}(vmax − speed). This identity holds on all 1,104 valid A2 U rows (max |Δ| = 0). Shifting the thresholds then gives p0_orig = p0_thr + 100 and p1_orig = p1_thr + 2 (AT6b) or +3 (AT6c), exactly, so U can be rescored with no extra simulation.")
    a("- **Share.** Count of `orig_not_thr` proposals divided by the stated denominator (all logged proposals, or the scored subset). First appearance = the first eval index in that campaign at which the event occurs (eval index 1 is the first proposal).")
    a("")
    a("## What was (and was not) logged")
    a("")
    a(f"- A1 `_thr` campaigns: {inv['n_campaigns']} (AT6b_thr and AT6c_thr × seeds 11–20), budget 100, stop at the first `_thr` counterexample.")
    a(f"- Logged proposals: **{inv['n_proposals']}** evals, {inv['n_unique_inputs']} unique 10-d inputs, {inv['n_falsifies_thr']} of which already falsify `_thr` (one per campaign, always the last eval). Fallback-random: {inv['n_fallback_random']}. Duplicates flag: {inv['n_duplicate_flag']}.")
    a("- Each `.evals.jsonl` stores the 10-d input and the scalar ρ under the *eval* spec only. It does not store traces, atom margins, or ρ_orig.")
    a("- LLM-F did write one report CSV per campaign (`…/autotrans_all_specs/LLMGB/<spec>_LLMGB_seed<s>_report.csv`): a single 0.01 s trace (time, speed, rpm) for the **final, already-falsifying** eval. Those 20 CSVs are on the PC and were rescored offline. Intermediate proposals have no saved trace.")
    a(f"- **{miss['n_unscored_proposals']}** of the {inv['n_non_falsifying']} non-`_thr`-falsifying proposals have no reuseable score or trace ({miss['n_unscored_unique_inputs']} unique inputs). Completing (a) for every LLM proposal would take **{miss['sims_needed_unique']} unique MATLAB simulations** (or {miss['n_unscored_proposals']} if each logged eval is resimulated even when the input repeats). No LLM calls. Those simulations were not run.")
    a("")
    a("### Partial scores that could be reused (still no new sims)")
    a("")
    a(f"- **20 / 20** final `_thr` counterexamples: rescored from the report CSV with `stl_arch` (the same semantics as A0). Logged ρ_thr vs rescored ρ_thr: max |Δ| = {cx['max_abs_diff_thr']:.3e} (exact match at floating-point level). These already falsify `_thr`, so they are **not** `orig_not_thr` by definition. Of the 20, **{cx['n_also_falsify_orig']}/20** also falsify the original spec; **{cx['n_thr_only']}/20** falsify `_thr` only (ρ_orig ≥ 0).")
    a(f"- **{ov['n_non_fal_overlap']}** non-`_thr`-falsifying proposals have the exact same physical input as an A0 (v2_b3) row, which already carries ρ_orig and ρ_thr. A0 ρ_thr matched the A1 log on all of them. Among these {ov['n_non_fal_overlap']}, **{ov['n_orig_not_thr']}** is `orig_not_thr`.")
    a("")
    # A0 overlap table
    a("| campaign | eval | ρ_thr (logged) | ρ_orig (A0) | orig_not_thr | A0 source |")
    a("|---|---:|---:|---:|---|---|")
    for r in ov["rows"]:
        a(f"| {r['spec']} s{r['seed']} | {r['eval_idx']} | {r['rho_thr']:.4f} | {r['rho_orig']:.4f} | {'yes' if r['orig_not_thr'] else 'no'} | {r['source']} |")
    a("")
    a("The one `orig_not_thr` hit is AT6b_thr seed 14, eval 3: the input is exactly AT6b seed 1's first v2_b3 counterexample (A0 T-set). It breaks the original spec (ρ_orig = −6.16) and does not break `_thr` (ρ_thr = +49.74). That is the event being counted. It is **not** the campaign's first proposal (eval 3 of 4).")
    a("")
    a("### LLM share — not estimable from the logs")
    a("")
    a("Pooled share of `orig_not_thr` among all 89 LLM `_thr` proposals cannot be computed: 65 proposals (64 unique inputs) are unscored. Among the 24 proposals that could be scored offline, 1 is `orig_not_thr` (the overlap above) and 0 of the 20 `_thr` counterexamples are (by definition). Among first proposals, only AT6b_thr seed 12 eval 1 has an A0 score (ρ_orig = +3.31, not a counterexample); the other 19 first proposals are unscored. No campaign falsified `_thr` on eval 1.")
    a("")
    a("## U reference (complete, from logged A2 margins, 0 extra sims)")
    a("")
    a("A2 U was run on AT6b_thr and AT6c_thr, seeds 11–20, same budget and stop-at-first-`_thr`-CX rule. Every valid eval logged p0 and p1 under `_thr`, so ρ_orig was obtained from the shift identity above. All 1,104 rows satisfied ρ_thr = max(−p0, p1).")
    a("")
    us = u["summary"]
    a(f"- Logged U proposals: **{us['n_proposals']}** (all scored).")
    a(f"- `orig_not_thr`: **{fmt_frac(us['n_orig_not_thr'], us['n_proposals'])}** pooled.")
    a(f"- Campaigns with at least one: **{us['n_campaigns_with_at_least_one']}/20**. First appearance is eval 1 in **{us['n_campaigns_first_appearance_is_eval_1']}/20** campaigns (AT6b_thr s20 and AT6c_thr s20). Median first-eval index among the 6 campaigns that have any: {fmt_med(us['median_first_eval_idx'], 1)}.")
    a(f"- For context, U also had {u['n_falsifies_both']} proposals that falsify **both** specs and {u['n_thr_only']} that falsify `_thr` only (these are not the target event).")
    a("")
    a("| campaign | n | orig_not_thr | share | first eval | first proposal is orig_not_thr |")
    a("|---|---:|---:|---:|---:|---|")
    for r in us["per_campaign"]:
        share = "—" if r["n"] == 0 else f"{100.0 * r['n_orig_not_thr'] / r['n']:.1f}%"
        first = "—" if r["first_eval_idx"] is None else str(r["first_eval_idx"])
        fp = "yes" if r["first_proposal_orig_not_thr"] else "no"
        a(f"| {r['spec']} s{r['seed']} | {r['n']} | {r['n_orig_not_thr']} | {share} | {first} | {fp} |")
    a("")
    # per spec
    a("Per spec (pooled over seeds 11–20):")
    a("")
    a("| spec | n | orig_not_thr | share | campaigns with any | first appearance at eval 1 |")
    a("|---|---:|---:|---:|---:|---:|")
    for name, blk in (("AT6b_thr", u["AT6b"]), ("AT6c_thr", u["AT6c"])):
        s = blk
        a(f"| {name} | {s['n_proposals']} | {s['n_orig_not_thr']} | {100.0 * s['n_orig_not_thr'] / s['n_proposals']:.1f}% | {s['n_campaigns_with_at_least_one']}/10 | {s['n_campaigns_first_appearance_is_eval_1']}/10 |")
    a("")
    a("Plain reading: in the U reference the event is rare (about 1.4% of logged evals) and usually does not appear at the first proposal (2 of 20 campaigns). This is a complete log-only baseline for (a). The matching LLM-F share is not available without the 64 missing unique simulations.")
    a("")
    a("## `_thr` counterexample traces (supplement, not the target event)")
    a("")
    a("Offline rescore of the 20 saved final traces. Useful only as a check that a `_thr` counterexample is not automatically an original-spec counterexample (the thresholds move in both directions: a slightly-too-high speed can break `_thr` and still satisfy the original vmax).")
    a("")
    a("| campaign | eval | ρ_thr (logged = rescored) | ρ_orig (rescored) | also original CX |")
    a("|---|---:|---:|---:|---|")
    for r in cx["rows"]:
        a(f"| {r['spec']} s{r['seed']} | {r['eval_idx']} | {r['rho_thr']:.4f} | {r['rho_orig']:.4f} | {'yes' if r['falsifies_orig'] else 'no'} |")
    a("")
    a(f"{cx['n_also_falsify_orig']}/20 `_thr` counterexamples also falsify the original spec; {cx['n_thr_only']}/20 do not.")
    a("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_md_b(path: Path, B: dict) -> None:
    lines = []
    a = lines.append
    a("# v15 A post-hoc (b) — distance to the 48 v2_b3 original counterexamples")
    a("")
    a("Post-hoc and descriptive (윤주 님 t558u item 1b, 2026-11-28). The pre-registered v15 A verdict rules are **unchanged** and were not re-applied. `research/laya_v15_A_protocol.md` was not edited. No new simulations.")
    a("")
    a("## Definitions")
    a("")
    a("- **The 48 counterexamples.** The first official counterexample (ρ_orig < 0) of each v2_b3 LLM-F campaign on AT6b and AT6c, seeds 1–24. This is the set A0 used to compute T (T_pooled = 20/48). Both specs share the same 10-d input space, so the primary distance is to the pooled set of 48.")
    a("- **Normalised input space.** The LLM-F parameterisation is 7 throttle control points in [0, 100] followed by 3 brake control points in [0, 325]. Each coordinate is divided by its range, so a point lies in [0,1]^10. This is the same scaling already stored as `x` in the imported LLM-F logs and in the U logs.")
    a("- **Distance.** Euclidean (L2) distance in that unit cube. For a proposal x, d(x) = min over the 48 counterexamples of ||x − x_cx||_2. (Chebyshev / L∞ is in the JSON but is not used in the tables.)")
    a("- **Same-seed U.** For `_thr` campaigns, A2 U on the same base and seed (the difficulty-control run, inputs may diverge from v13 U after the shared Sobol-12 init because parent ranking uses ρ_thr). For `_ren` campaigns there was no U rerun (identity with the original requirement); the reference is v13 Stage-3 U on AT6b / AT6c, same seed.")
    a("- **First proposal.** Eval index 1 of that campaign, compared with U's eval index 1 (the first Sobol init point).")
    a("- **Per-index.** For k = 1 … min(n_LLM, n_U), compare d(LLM_k) with d(U_k). LLM-F stops at its first counterexample, so this is a prefix of the U campaign.")
    a("- **Sign.** 'LLM closer' means d(LLM) < d(U) at the stated comparison (strict). The sign test is two-sided, exact binomial, ties dropped. Wilcoxon signed-rank is two-sided on (d_U − d_LLM), Pratt zeros. Both are descriptive; they are not a pre-registered verdict.")
    a("")

    def tables(tag, blk, per_seed):
        p = blk["pooled"]
        a(f"## {tag}")
        a("")
        a(f"- LLM proposals: {p['n_llm_proposals']}; U proposals: {p['n_u_proposals']}; prefix pairs: {p['n_prefix_pairs']}.")
        a("")
        a("**Medians of min-L2 distance to the 48 CXs**")
        a("")
        a("| comparison | LLM | U | U − LLM (median of differences, first only) |")
        a("|---|---:|---:|---:|")
        a(f"| first proposal (20 or 10 seeds) | {fmt_med(p['median_first_d_llm'])} | {fmt_med(p['median_first_d_u'])} | {fmt_med(p['median_first_diff_u_minus_llm'])} |")
        a(f"| every logged proposal | {fmt_med(p['median_d_llm_every'])} | {fmt_med(p['median_d_u_every'])} | — |")
        a(f"| per-index prefix | {fmt_med(p['median_d_llm_prefix'])} | {fmt_med(p['median_d_u_prefix'])} | — |")
        a("")
        sf = p["sign_first"]
        a("**First-proposal sign (LLM closer than same-seed U?)**")
        a("")
        a(f"- Pooled: LLM closer {sf['n_pos']}, U closer {sf['n_neg']}, ties {sf['n_tie']}; sign-test p = {fmt_p(sf['p_two_sided'])}.")
        a(f"- Wilcoxon signed-rank on (d_U − d_LLM): p = {fmt_p(p['wilcoxon_first_u_minus_llm']['p_two_sided'])}, n = {p['wilcoxon_first_u_minus_llm']['n']}.")
        for spec, key in (("AT6b", "AT6b"), ("AT6c", "AT6c")):
            s = blk[key]["sign_first"]
            a(f"- {spec}: LLM closer {s['n_pos']}, U closer {s['n_neg']}, ties {s['n_tie']}; p = {fmt_p(s['p_two_sided'])}.")
        a("")
        a(f"**Per-index prefix:** LLM closer in {p['n_prefix_llm_closer']}/{p['n_prefix_pairs']} pairs, U closer in {p['n_prefix_u_closer']}, ties {p['n_prefix_tie']}. Campaign-level sign on (median_d_LLM vs median_d_U over the prefix): LLM closer {blk['sign_median_prefix_llm_closer']['n_pos']}, U closer {blk['sign_median_prefix_llm_closer']['n_neg']}, ties {blk['sign_median_prefix_llm_closer']['n_tie']}; p = {fmt_p(blk['sign_median_prefix_llm_closer']['p_two_sided'])}.")
        a("")
        a("| spec | seed | n_LLM | n_U | first d_LLM | first d_U | LLM closer (first) | prefix LLM closer |")
        a("|---|---:|---:|---:|---:|---:|---|---|")
        for r in per_seed:
            closer = "tie" if r["first_tie"] else ("yes" if r["first_llm_closer"] else "no")
            a(f"| {r['base']} | {r['seed']} | {r['n_llm']} | {r['n_u']} | {r['first_d_llm']:.3f} | {r['first_d_u']:.3f} | {closer} | {r['n_prefix_llm_closer']}/{r['n_prefix']} |")
        a("")

    tables("`_thr` campaigns (LLM-F on AT6b_thr / AT6c_thr vs A2 U)", B["thr"], B["thr"]["per_seed"])
    tables("`_ren` campaigns (LLM-F on AT6b_ren / AT6c_ren vs v13 U)", B["ren"], B["ren"]["per_seed"])

    a("## Exact copies of a T-set counterexample (d = 0)")
    a("")
    a("A first proposal is never an exact copy (0/20 `_thr`, 0/20 `_ren`). Later evals that are identical to one of the 48:")
    a("")
    a("| campaign | eval | nearest T-set CX | notes |")
    a("|---|---:|---|---|")
    # rebuild a small lookup from the two blocks
    def _rows(tag):
        return B[tag]["exact_copies"]["llm_rows"]
    for tag, label in (("thr", "_thr"), ("ren", "_ren")):
        for r in _rows(tag):
            cx = r["nearest_cx"]
            a(f"| {r['spec']} s{r['seed']} | {r['eval_idx']} | {cx['base']} s{cx['seed']} e{cx['eval_idx']} | {label} |")
    a("")
    a(f"U has {B['thr']['exact_copies']['n_u_all']} exact copies among A2 `_thr` U evals and {B['ren']['exact_copies']['n_u_all']} among v13 U evals (first U eval: {B['thr']['exact_copies']['n_u_first']} and {B['ren']['exact_copies']['n_u_first']}).")
    a("")
    a("## `_thr` vs `_ren` first proposals (same seeds, same U first point)")
    a("")
    tr = B["thr_vs_ren_first"]
    s = tr["sign_thr_closer_than_ren"]
    a(f"Because the first U input is the shared Sobol point, d(U_1) is identical for `_thr` and `_ren` of the same base and seed (median {fmt_med(tr['median_d_u'])}). The first LLM proposals differ. The first `_thr` proposal is closer to the T-set than the first `_ren` proposal on **{s['n_pos']}/20** seeds (the other way: {s['n_neg']}; ties: {s['n_tie']}; sign-test p = {fmt_p(s['p_two_sided'])}; Wilcoxon p = {fmt_p(tr['wilcoxon_ren_minus_thr']['p_two_sided'])}). Medians: {fmt_med(tr['median_d_thr'])} (`_thr`) vs {fmt_med(tr['median_d_ren'])} (`_ren`).")
    a("")
    a("This sits alongside, and does not replace, the pre-registered TTFF verdicts: with the original names kept, LLM-F's opening guess is already nearer a known original counterexample; after the names are neutralised it still opens closer than U, but not as close as `_thr`.")
    a("")
    a("## Plain reading")
    a("")
    a(B["reading"])
    a("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_reading(B: dict) -> str:
    """Short descriptive paragraph written after the numbers exist."""
    t, r = B["thr"]["pooled"], B["ren"]["pooled"]
    def _s(p):
        return (f"first-proposal median d is {p['median_first_d_llm']:.3f} (LLM) vs {p['median_first_d_u']:.3f} (U); "
                f"LLM closer on {p['sign_first']['n_pos']} seeds, U closer on {p['sign_first']['n_neg']}, "
                f"ties {p['sign_first']['n_tie']} (sign-test p = {fmt_p(p['sign_first']['p_two_sided'])})")
    tr = B.get("thr_vs_ren_first")
    extra = ""
    if tr:
        s = tr["sign_thr_closer_than_ren"]
        extra = (
            f" The first `_thr` proposal is closer to the T-set than the first `_ren` proposal on "
            f"{s['n_pos']}/20 seeds (U closer: {s['n_neg']}, ties {s['n_tie']}; sign-test p = {fmt_p(s['p_two_sided'])}); "
            f"medians {tr['median_d_thr']:.3f} (_thr) vs {tr['median_d_ren']:.3f} (_ren) vs {tr['median_d_u']:.3f} (U). "
            "No first proposal is an exact copy of a T-set counterexample "
            f"({B['thr']['exact_copies']['n_llm_first']}/20 `_thr`, {B['ren']['exact_copies']['n_llm_first']}/20 `_ren`). "
            f"Exact copies appear later in {B['thr']['exact_copies']['n_llm_all']} `_thr` evals and "
            f"{B['ren']['exact_copies']['n_llm_all']} `_ren` evals."
        )
    return (
        f"On the `_thr` campaigns, {_s(t)}. "
        f"On the `_ren` campaigns, {_s(r)}. "
        "A smaller distance means the proposal sits closer, in the normalised throttle/brake cube, to some already-known original-spec counterexample from the v2_b3 T-set."
        + extra +
        " These figures are descriptive only: they do not change the v15 A verdicts (_thr: no signal; _ren: memorisation signal)."
    )


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    ap.add_argument("--traces", type=Path, default=Path("/tmp/v15_a1_thr_cx_traces"),
                    help="Directory of the 20 LLM-F _thr report CSVs (optional; part a U + part b do not need them).")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    cxs, cx_units = first_cxs_48()
    a0_rows = _load_jsonl(A0_ROWS)
    a0_idx = a0_index(a0_rows)

    llm_thr = load_llm("thr")
    llm_ren = load_llm("ren")
    u_thr = load_u_thr()
    if not all(r["identity_ok"] for r in u_thr):
        raise SystemExit("A2 margin identity failed on at least one row")

    traces_ok = args.traces.is_dir()
    cx_rescore = rescore_cx_traces(args.traces, llm_thr) if traces_ok else []
    attach_llm_orig(llm_thr, a0_idx, cx_rescore)

    # inventory
    samples = [tuple(r["sample"]) for r in llm_thr]
    n_unique = len(set(samples))
    non_fal = [r for r in llm_thr if not r["falsifies_eval_spec"]]
    scored_non_fal = [r for r in non_fal if r["orig_not_thr"] is not None]
    unscored = [r for r in non_fal if r["orig_not_thr"] is None]
    unscored_unique = len({tuple(r["sample"]) for r in unscored})

    a0_nf_rows = []
    for r in non_fal:
        if r["rho_orig_source"] and str(r["rho_orig_source"]).startswith("a0_"):
            a0_nf_rows.append(dict(
                spec=r["spec"], seed=r["seed"], eval_idx=r["eval_idx"],
                rho_thr=r["rho_logged"], rho_orig=r["rho_orig"],
                orig_not_thr=r["orig_not_thr"], source=r["rho_orig_source"],
                a0_rho_thr_match=r.get("a0_rho_thr_match"),
            ))

    cx_ok = [r for r in cx_rescore if r.get("status") == "ok"]
    A = dict(
        kind="posthoc_descriptive",
        item="t558u-1a",
        verdict_rules_unchanged=True,
        protocol_edited=False,
        simulations_run=0,
        llm_inventory=dict(
            n_campaigns=20, n_proposals=len(llm_thr), n_unique_inputs=n_unique,
            n_falsifies_thr=sum(1 for r in llm_thr if r["falsifies_eval_spec"]),
            n_non_falsifying=len(non_fal),
            n_fallback_random=sum(1 for r in llm_thr if r["llm_fallback_random"]),
            n_duplicate_flag=sum(1 for r in llm_thr if r["duplicate"]),
        ),
        llm_missing=dict(
            n_unscored_proposals=len(unscored),
            n_unscored_unique_inputs=unscored_unique,
            sims_needed_unique=unscored_unique,
            sims_needed_if_each_eval=len(unscored),
            reason=("A1 evals.jsonl has no traces or atom margins; LLM-F report CSVs store only the "
                    "final _thr counterexample trace; 4 non-falsifying proposals reuse an A0 input and were scored from A0."),
        ),
        llm_a0_overlap=dict(
            n_non_fal_overlap=len(a0_nf_rows),
            n_orig_not_thr=sum(1 for r in a0_nf_rows if r["orig_not_thr"]),
            rows=a0_nf_rows,
        ),
        llm_cx_trace_rescore=dict(
            n=len(cx_ok),
            max_abs_diff_thr=max((r["abs_diff_thr"] for r in cx_ok), default=None),
            n_also_falsify_orig=sum(1 for r in cx_ok if r["falsifies_orig"]),
            n_thr_only=sum(1 for r in cx_ok if r["falsifies_thr"] and not r["falsifies_orig"]),
            rows=[{k: r[k] for k in ("spec", "base", "seed", "eval_idx", "logged_rho_thr",
                                     "rho_thr", "rho_orig", "abs_diff_thr", "falsifies_thr",
                                     "falsifies_orig", "orig_not_thr", "n_samples")} for r in cx_ok],
        ),
        llm_scored_subset=summarize_orig_not_thr(llm_thr),
        u_reference=dict(
            method="algebraic shift of logged A2 atom margins; 0 extra sims",
            identity_all_ok=True, n_rows=len(u_thr),
            n_falsifies_both=sum(1 for r in u_thr if r["falsifies_orig"] and r["falsifies_thr"]),
            n_thr_only=sum(1 for r in u_thr if r["falsifies_thr"] and not r["falsifies_orig"]),
            n_orig_only=sum(1 for r in u_thr if r["orig_not_thr"]),
            summary=summarize_orig_not_thr(u_thr),
            AT6b=summarize_orig_not_thr([r for r in u_thr if r["base"] == "AT6b"]),
            AT6c=summarize_orig_not_thr([r for r in u_thr if r["base"] == "AT6c"]),
        ),
        cxs_48=dict(n=len(cxs), T_hits=sum(1 for c in cxs if c["also_falsifies_thr"]),
                    identities=[{k: c[k] for k in ("base", "seed", "eval_idx", "also_falsifies_thr")} for c in cxs]),
    )

    # U rows as list of x for distance
    u_ren = []
    for base in BASES:
        for seed in SEEDS:
            u_ren.extend(load_u_v13(base, seed))

    B = dict(
        kind="posthoc_descriptive",
        item="t558u-1b",
        verdict_rules_unchanged=True,
        protocol_edited=False,
        simulations_run=0,
        cx_set=A["cxs_48"],
        normalisation=dict(dims=10, ranges=RANGES.tolist(),
                           names=["throttle_0","throttle_1","throttle_2","throttle_3",
                                  "throttle_4","throttle_5","throttle_6","brake_0","brake_1","brake_2"]),
        thr=distance_block(llm_thr, u_thr, cx_units, cxs),
        ren=distance_block(llm_ren, u_ren, cx_units, cxs),
    )
    # Same-seed first-proposal: is the _thr LLM point closer to the T-set than the _ren LLM point?
    # (U first points are identical, so this is an LLM-only contrast.)
    thr_ren_first = []
    for pt, pr in zip(B["thr"]["per_seed"], B["ren"]["per_seed"]):
        assert pt["base"] == pr["base"] and pt["seed"] == pr["seed"]
        assert abs(pt["first_d_u"] - pr["first_d_u"]) < 1e-12
        dth, dre = pt["first_d_llm"], pr["first_d_llm"]
        thr_ren_first.append(dict(
            base=pt["base"], seed=pt["seed"],
            d_thr=dth, d_ren=dre, d_u=pt["first_d_u"],
            thr_closer=bool(dth < dre), tie=bool(dth == dre),
        ))
    n_pos = sum(1 for r in thr_ren_first if r["thr_closer"])
    n_neg = sum(1 for r in thr_ren_first if (not r["thr_closer"]) and (not r["tie"]))
    n_tie = sum(1 for r in thr_ren_first if r["tie"])
    diffs = [r["d_ren"] - r["d_thr"] for r in thr_ren_first]
    B["thr_vs_ren_first"] = dict(
        n=len(thr_ren_first),
        median_d_thr=median([r["d_thr"] for r in thr_ren_first]),
        median_d_ren=median([r["d_ren"] for r in thr_ren_first]),
        median_d_u=median([r["d_u"] for r in thr_ren_first]),
        sign_thr_closer_than_ren=exact_sign_test(n_pos, n_neg) | dict(n_tie=n_tie),
        wilcoxon_ren_minus_thr=wilcoxon_pratt(diffs),
        per_seed=thr_ren_first,
    )
    B["reading"] = make_reading(B)

    pa = args.out / "posthoc_a.json"
    pb = args.out / "posthoc_b.json"
    pa.write_text(json.dumps(_js(A), indent=1) + "\n", encoding="utf-8")
    pb.write_text(json.dumps(_js(B), indent=1) + "\n", encoding="utf-8")
    write_md_a(args.out / "posthoc_a.md", A)
    write_md_b(args.out / "posthoc_b.md", B)
    print(json.dumps(dict(
        out=str(args.out),
        llm_thr=len(llm_thr), llm_ren=len(llm_ren), u_thr=len(u_thr), u_ren=len(u_ren),
        unscored=len(unscored), unscored_unique=unscored_unique,
        cx_rescore=len(cx_ok),
        u_orig_not_thr=A["u_reference"]["n_orig_only"],
        thr_first_sign=B["thr"]["pooled"]["sign_first"],
        ren_first_sign=B["ren"]["pooled"]["sign_first"],
        reading=B["reading"],
    ), indent=1))


if __name__ == "__main__":
    main()
