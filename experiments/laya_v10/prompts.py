"""Laya v10 prompt builder, split-scoring pairwise tasks, and pre-registered rank combination.

Zero simulation results or robustness values ever enter any state or question.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from experiments.laya_ft import encode as E
from experiments.laya_v5 import arch_questions as aq
from experiments.laya_v10.menu import DEV_SPECS, check_spec

VIEWS_SINGLE = ("joint",)
VIEWS_MULTI = ("v1_preserve", "v2_violate", "v3_both")
ALL_VIEWS = VIEWS_SINGLE + VIEWS_MULTI

VIEW_INSTRUCTIONS = {
    "AT6b": {
        "joint": "For the SPEC above, which input trajectory is most likely to violate this spec?",
        "v1_preserve": "Condition G[0,30] (RPM < 3000) of the SPEC must hold for a violation. Which input is more likely to keep G[0,30] (RPM < 3000) holding?",
        "v2_violate": "Condition G[0,8] (speed < 50) of the SPEC must fail for a violation. Which input is more likely to break G[0,8] (speed < 50)?",
        "v3_both": "To violate the SPEC, G[0,30] (RPM < 3000) must hold while G[0,8] (speed < 50) fails. Which input is more likely to achieve both?",
    },
    "AT6c": {
        "joint": "For the SPEC above, which input trajectory is most likely to violate this spec?",
        "v1_preserve": "Condition G[0,30] (RPM < 3000) of the SPEC must hold for a violation. Which input is more likely to keep G[0,30] (RPM < 3000) holding?",
        "v2_violate": "Condition G[0,20] (speed < 65) of the SPEC must fail for a violation. Which input is more likely to break G[0,20] (speed < 65)?",
        "v3_both": "To violate the SPEC, G[0,30] (RPM < 3000) must hold while G[0,20] (speed < 65) fails. Which input is more likely to achieve both?",
    },
}


def build_state_text(spec: str, level: int = 4) -> str:
    """Build identical L4 state text (SPEC header + AT Simulink/ShiftLogic encoding) for a dev spec."""
    check_spec(spec)
    mdl, mat = aq.model_files(spec)
    hdr = aq.header(spec, aq.conditions(spec)[0]).replace("Outputs: RPM.", "Outputs: speed, RPM.")
    hdr = hdr.replace(
        "Inputs (pchip control points over [0,50]s): throttle [0,100] 7cp; brake [0,325] 3cp.",
        "Inputs (pchip over [0,50]s): T=throttle [0,100] at 7 uniform pts; B=brake [0,325] at 3 uniform pts.",
    )
    enc = E.encode(mdl, mat, rename="keep", header=hdr, level=level, number_sig=4)
    return hdr + enc.text


def build_states(specs=DEV_SPECS, level: int = 4) -> dict[str, str]:
    return {s: build_state_text(s, level=level) for s in specs}


def build_pairwise_tasks(menus_data: dict, states: dict[str, str] | None = None) -> list[dict]:
    """Create all ordered pairwise tasks (menu x view x 240 ordered pairs) for PC L0 inference."""
    if states is None:
        states = build_states(tuple(menus_data["dev_specs"]))
    tasks = []
    for menu in menus_data["menus"]:
        spec = menu["spec"]
        check_spec(spec)
        menu_id = menu["menu_id"]
        cands = menu["candidates"]
        assert len(cands) == 16
        # Verify no simulation leakage fields exist
        for c in cands:
            for forbidden_key in ("robustness", "rho", "violation", "sim_s"):
                assert forbidden_key not in c, f"Leakage key {forbidden_key} found in menu candidate"
        for view in ALL_VIEWS:
            ins = VIEW_INSTRUCTIONS[spec][view]
            for i in range(16):
                for j in range(16):
                    if i == j:
                        continue
                    tasks.append(
                        dict(
                            menu_id=menu_id,
                            spec=spec,
                            view=view,
                            idx_a=i,
                            idx_b=j,
                            cid_a=cands[i]["cid"],
                            cid_b=cands[j]["cid"],
                            instructions=ins,
                            crit_a=cands[i]["text"],
                            crit_b=cands[j]["text"],
                        )
                    )
    return tasks


def export_l0_inputs(menus_path: str | Path, out_path: str | Path) -> dict:
    menus_data = json.loads(Path(menus_path).read_text(encoding="utf-8"))
    states = build_states(tuple(menus_data["dev_specs"]))
    tasks = build_pairwise_tasks(menus_data, states=states)
    payload = dict(
        protocol="laya_v10",
        checkpoint="convaiinnovations/laya/multilingual",
        encoding_level=4,
        views=list(ALL_VIEWS),
        states=states,
        n_tasks=len(tasks),
        tasks=tasks,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return payload


def tie_keys(spec: str, menu_id: str, method: str, n: int = 16) -> list[float]:
    h = hashlib.sha256(f"v10_tie|{spec}|{menu_id}|{method}".encode("utf-8")).digest()
    seed = int.from_bytes(h[:8], "little")
    rng = np.random.default_rng(seed)
    return [float(x) for x in rng.random(n)]


def average_ranks_desc(scores: list[float]) -> list[float]:
    """1-based average ranks where highest score gets rank 1."""
    n = len(scores)
    order = sorted(range(n), key=lambda idx: -scores[idx])
    ranks = [0.0] * n
    k = 0
    while k < n:
        end = k + 1
        while end < n and scores[order[end]] == scores[order[k]]:
            end += 1
        avg_r = 0.5 * ((k + 1) + end)
        for pos in range(k, end):
            ranks[order[pos]] = avg_r
        k = end
    return ranks


def aggregate_pairwise_scores(pair_probs: dict[tuple[int, int], tuple[float, float]], n: int = 16) -> dict:
    """Compute symmetrized pairwise win-rate matrix P[i > j] and mean score s[i].

    pair_probs[(i, j)] = (P(A | A=i, B=j), P(B | A=i, B=j)).
    """
    win = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            pA_ij, pB_ij = pair_probs[(i, j)]
            pA_ji, pB_ji = pair_probs[(j, i)]
            p_i_beats_j = 0.5 * (float(pA_ij) + float(pB_ji))
            p_j_beats_i = 0.5 * (float(pB_ij) + float(pA_ji))
            # Normalize tiny numerical drift so p_ij + p_ji == 1
            tot = p_i_beats_j + p_j_beats_i
            if tot > 0:
                p_i_beats_j /= tot
                p_j_beats_i /= tot
            win[i, j] = p_i_beats_j
            win[j, i] = p_j_beats_i
    scores = [float(np.sum(win[i]) / (n - 1)) for i in range(n)]
    return dict(scores=scores, win_matrix=win.tolist())


def rank_single_view(scores: list[float], spec: str, menu_id: str, method: str) -> dict:
    n = len(scores)
    tk = tie_keys(spec, menu_id, method, n=n)
    avg_r = average_ranks_desc(scores)
    order = sorted(range(n), key=lambda i: (-scores[i], tk[i]))
    ord_rank = [0] * n
    for pos, idx in enumerate(order):
        ord_rank[idx] = pos + 1
    return dict(
        scores=scores,
        avg_ranks=avg_r,
        order=order,
        ordinal_ranks=ord_rank,
        top1=order[0],
        tie_keys=tk,
    )


def rank_multi_views(
    view_results: dict[str, dict],
    spec: str,
    menu_id: str,
    views: tuple[str, ...] = VIEWS_MULTI,
) -> dict:
    """Combine multiple views via pre-registered mean-of-ranks + deterministic tie-breakers."""
    n = len(view_results[views[0]]["scores"])
    tk = tie_keys(spec, menu_id, "MULTI", n=n)
    mean_ranks = []
    mean_scores = []
    v3_scores = view_results["v3_both"]["scores"]
    for i in range(n):
        mean_ranks.append(float(sum(view_results[v]["avg_ranks"][i] for v in views) / len(views)))
        mean_scores.append(float(sum(view_results[v]["scores"][i] for v in views) / len(views)))
    order = sorted(
        range(n),
        key=lambda i: (mean_ranks[i], -mean_scores[i], -v3_scores[i], tk[i]),
    )
    ord_rank = [0] * n
    for pos, idx in enumerate(order):
        ord_rank[idx] = pos + 1
    return dict(
        mean_ranks=mean_ranks,
        mean_scores=mean_scores,
        order=order,
        ordinal_ranks=ord_rank,
        top1=order[0],
        tie_keys=tk,
    )


def build_pre_matlab_rankings(menus_path: str | Path, raw_preds_path: str | Path, out_path: str | Path) -> dict:
    """Compute and save all Laya per-candidate scores and full rankings BEFORE any MATLAB run."""
    menus_data = json.loads(Path(menus_path).read_text(encoding="utf-8"))
    raw = json.loads(Path(raw_preds_path).read_text(encoding="utf-8"))
    assert raw["n_truncated"] == 0, f"Truncation detected: {raw['n_truncated']}"
    assert raw["n_option_collapsed"] == 0, f"Option collapse detected: {raw['n_option_collapsed']}"

    # Group predictions by (menu_id, view) -> {(idx_a, idx_b): (pA, pB)}
    grouped: dict[tuple[str, str], dict[tuple[int, int], tuple[float, float]]] = {}
    for row in raw["predictions"]:
        key = (row["menu_id"], row["view"])
        grouped.setdefault(key, {})[(int(row["idx_a"]), int(row["idx_b"]))] = (
            float(row["pA"]),
            float(row["pB"]),
        )

    menu_rankings = []
    for menu in menus_data["menus"]:
        spec = menu["spec"]
        menu_id = menu["menu_id"]
        cands = menu["candidates"]
        view_res = {}
        for view in ALL_VIEWS:
            agg = aggregate_pairwise_scores(grouped[(menu_id, view)], n=16)
            view_res[view] = rank_single_view(agg["scores"], spec, menu_id, view)
        multi_res = rank_multi_views(view_res, spec, menu_id)

        # Agreement stats (evaluated before MATLAB)
        top1_views = {v: view_res[v]["top1"] for v in ALL_VIEWS}
        distinct_multi_top1 = len({top1_views[v] for v in VIEWS_MULTI})
        menu_rankings.append(
            dict(
                menu_id=menu_id,
                spec=spec,
                dev_spec=True,
                seed=menu["seed"],
                cids=[c["cid"] for c in cands],
                views=view_res,
                laya_joint=view_res["joint"],
                laya_multi=multi_res,
                view_top1=top1_views,
                distinct_multi_top1=distinct_multi_top1,
            )
        )

    out_data = dict(
        protocol="laya_v10",
        checkpoint=raw["checkpoint"],
        tokenization_verified=dict(
            n_tasks=raw["n_tasks"],
            n_truncated=raw["n_truncated"],
            n_option_collapsed=raw["n_option_collapsed"],
            max_head_tokens=raw["max_head_tokens"],
            max_seq_tokens=raw["max_seq_tokens"],
            max_state_tokens=raw["max_state_tokens"],
        ),
        menus=menu_rankings,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_data, indent=2), encoding="utf-8")
    return out_data


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1]
    if cmd == "export":
        export_l0_inputs(sys.argv[2], sys.argv[3])
    elif cmd == "rank":
        build_pre_matlab_rankings(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise ValueError(f"Unknown command {cmd}")
