"""Laya v19 E1: fixed situation-information template (pure text; no simulator, no laya imports).

Everything here is deterministic and frozen by research/laya_v19_protocol.md section E1.
The situation block is generated from the STL atoms of the spec formula (no AT-specific wording):
  - parent trajectory summary: per atom, min margin and its first time (closest-to-violation), parent overall rho;
  - search record: best rho so far, steps since the last improvement of the best rho, edits tried on this parent,
    the list of edit types tried on this parent that did not improve it.
"""
from __future__ import annotations

import re

import numpy as np

# Official STL formulas of the dev specs (identical to experiments.laya_v13.data_v13.R2_SPEC_REPLACEMENTS[spec][0]).
SPEC_FORMULA = {
    "AT6b": "SPEC: (G[0,30] (RPM < 3000)) -> (G[0,8] (speed < 50)).",
    "AT6c": "SPEC: (G[0,30] (RPM < 3000)) -> (G[0,20] (speed < 65)).",
}
ATOM_RE = re.compile(r"G\[(\d+(?:\.\d+)?),(\d+(?:\.\d+)?)\] \((\w+) (<=|>=|<|>) (-?\d+(?:\.\d+)?)\)")
# column of each output signal in the stored parent trajectory arrays [t, speed, RPM, gear]
TRACE_COL = {"speed": 1, "RPM": 2}
BASE_OPTION = "no edit (keep the parent as is)"
QUESTION = "From this PARENT, which edit lowers the overall margin (rho) the most?"  # = v13 V13_QUESTION (R3)


def atoms(spec: str) -> list[dict]:
    out = []
    for a, b, sig, op, thr in ATOM_RE.findall(SPEC_FORMULA[spec]):
        out.append(dict(a=float(a), b=float(b), signal=sig, op=op, thr=float(thr)))
    assert len(out) >= 1, spec
    return out


def atom_summaries(spec: str, traj: np.ndarray) -> list[dict]:
    """traj: (N, 4) [t, speed, RPM, gear] on the 0.01 s grid. Margin = thr - x for '<'/'<=', x - thr for '>'/'>='."""
    tg = np.asarray(traj[:, 0], float)
    res = []
    for at in atoms(spec):
        sel = (tg >= at["a"] - 1e-9) & (tg <= at["b"] + 1e-9)
        x = np.asarray(traj[:, TRACE_COL[at["signal"]]], float)[sel]
        m = (at["thr"] - x) if at["op"] in ("<", "<=") else (x - at["thr"])
        i = int(np.argmin(m))
        res.append(dict(min_margin=float(m[i]), t_min=float(tg[sel][i])))
    return res


def edit_type_short(c: dict) -> str:
    a, b = c["window"]
    return f"{'+' if int(c['direction']) > 0 else '-'}{c['signal']} {c['statistic']} [{a:g},{b:g}]"


def _num(v: float) -> str:
    return f"{float(v):.1f}"


def _snum(v: float) -> str:
    return f"{float(v):+.1f}"


def situation_block(spec: str, parent_rho: float, atom_sum: list[dict], best_rho: float, steps_since_impr: int,
                    n_tried: int, failed_types: list[dict], max_failed_listed: int | None = None) -> str:
    """The E1 block (replaces R3's PARENT RESULT line). failed_types: template dicts, ordered by template id.

    max_failed_listed is the rule-B shortening knob (protocol E1.4); None = full list (rule A)."""
    parts = [f"\nSEARCH STATE: parent rho {_num(parent_rho)}."]
    for k, (at, s) in enumerate(zip(atoms(spec), atom_sum), 1):
        parts.append(f" Check {k}, {at['signal']} {at['op']} {at['thr']:g} on [{at['a']:g},{at['b']:g}]s: "
                     f"closest at {s['t_min']:.1f}s, margin {_snum(s['min_margin'])}.")
    parts.append(f" Best rho so far {_num(best_rho)}; {int(steps_since_impr)} steps since last improvement.")
    names = [edit_type_short(c) for c in failed_types]
    if max_failed_listed is not None and len(names) > max_failed_listed:
        extra = len(names) - max_failed_listed
        names = names[:max_failed_listed] + [f"+{extra} more"]
    parts.append(f" This parent: {int(n_tried)} edits tried; no gain from: {'; '.join(names) if names else 'none'}.")
    return "".join(parts)


def format_parent_line(parent_u, delta: float) -> str:
    """Identical to experiments.laya_v11.part_a_prep.format_parent_line (R3 / R3-s5 PARENT line)."""
    thr = [round(float(x) * 100.0, 1) for x in parent_u[:7]]
    brk = [round(float(x) * 325.0, 1) for x in parent_u[7:10]]
    return f"\nPARENT (delta={delta:.3f}): T {' '.join(f'{v:.1f}' for v in thr)}; B {' '.join(f'{b:.1f}' for b in brk)}"


def format_edit_option(c: dict, delta: float) -> str:
    """Identical to experiments.laya_v11.part_a_prep.format_edit_option (R3 option text)."""
    verb = "increase" if int(c["direction"]) > 0 else "decrease"
    a, b = c["window"]
    return f"{verb} {c['signal']} {c['statistic']} over [{a:g},{b:g}]s (delta={delta:.3f})"


def search_record(rows: list[dict], state_eval_idx: int, parent_idx: int, cand_key: str) -> dict:
    """Search record at the step whose child has eval index `state_eval_idx` (only evals with index < it are used).

    rows: the campaign's eval rows (eval_idx, robustness, status, parent_eval_idx, edit{...}).
    cand_key: name of the template-id field inside row['edit'] ('cand' or 'oracle_cand')."""
    prior = [r for r in rows if int(r["eval_idx"]) < state_eval_idx]
    rho = {int(r["eval_idx"]): (r["robustness"] if r.get("status") == "valid" else None) for r in rows}
    best, best_idx = None, None
    for r in sorted(prior, key=lambda r: int(r["eval_idx"])):
        v = rho[int(r["eval_idx"])]
        if v is not None and (best is None or v < best):
            best, best_idx = v, int(r["eval_idx"])
    steps_since = (state_eval_idx - 1) - best_idx
    p_rho = rho[parent_idx]
    tried = [r for r in prior if r.get("parent_eval_idx") == parent_idx and isinstance(r.get("edit"), dict)]
    failed = {}
    for r in tried:
        v = rho[int(r["eval_idx"])]
        if v is None or not (v < p_rho):
            e = r["edit"]
            failed[int(e[cand_key])] = dict(signal=e["signal"], window=list(e["window"]), statistic=e["statistic"],
                                            direction=int(e["direction"]))
    return dict(best_rho=float(best), steps_since_impr=int(steps_since), n_tried=len(tried),
                failed_types=[failed[k] for k in sorted(failed)], failed_ids=sorted(failed))
