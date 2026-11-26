"""v11 16-candidate menus m1..m10 (reusing v10 m1..m5 + identical generation for m6..m10),
plus L0 JOINT input export for m6..m10 and pre-MATLAB JOINT / RAND-1 candidate assignments.

Dev specs only: AT6b, AT6c. Refuses AT6a, AT6abc, or any other spec.
Zero simulation outcomes or robustness values enter any Laya input or ranking.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from experiments.laya_v10 import menu as M10
from experiments.laya_v10 import prompts as P10

K_MENUS_V11 = 10


def generate_menu_v11(spec: str, menu_idx: int) -> dict:
    """Identical v10 4x4 stratified menu generation for menu_idx in 1..10."""
    M10.check_spec(spec)
    if not (1 <= menu_idx <= K_MENUS_V11):
        raise ValueError(f"menu_idx must be in 1..{K_MENUS_V11}, got {menu_idx}")
    seed = M10.BASE_SEEDS[spec] + menu_idx
    rng = np.random.default_rng(seed)
    cells = [(tr, br) for tr in M10.THROTTLE_REGIMES for br in M10.BRAKE_REGIMES]
    raw_cands = []
    for tr, br in cells:
        thr = M10._draw_throttle(rng, tr)
        brk = M10._draw_brake(rng, br)
        u = M10.to_unit_vector(thr, brk)
        traj_sha, U = M10.trajectory_hash(spec, u)
        raw_cands.append(
            dict(
                throttle_regime=tr,
                brake_regime=br,
                throttle=thr,
                brake=brk,
                u=u,
                text=M10.format_candidate(thr, brk),
                traj_sha256=traj_sha,
                _U=U,
            )
        )
    perm = rng.permutation(len(raw_cands))
    cands = []
    hashes = set()
    tables = []
    for slot_idx, src_idx in enumerate(perm):
        c = dict(raw_cands[int(src_idx)])
        U = c.pop("_U")
        c["cid"] = f"C{slot_idx:02d}"
        c["idx"] = slot_idx
        c["cell_idx"] = int(src_idx)
        assert c["traj_sha256"] not in hashes, f"Duplicate interpolated trajectory in {spec} m{menu_idx}"
        for prev_U in tables:
            assert float(np.max(np.abs(U - prev_U))) > 1e-6, f"Near-duplicate trajectory in {spec} m{menu_idx}"
        hashes.add(c["traj_sha256"])
        tables.append(U)
        cands.append(c)

    return dict(
        spec=spec,
        dev_spec=True,
        menu_idx=menu_idx,
        menu_id=f"{spec}_m{menu_idx}",
        seed=seed,
        n_candidates=16,
        n_unique_post_interp=len(hashes),
        candidates=cands,
    )


def generate_all_menus_v11(v10_menus_path: str | Path = "results/laya_v10/menus.json") -> dict:
    v10 = json.loads(Path(v10_menus_path).read_text(encoding="utf-8"))
    v10_by_id = {m["menu_id"]: m for m in v10["menus"]}

    menus = []
    all_hashes = {}
    for spec in M10.DEV_SPECS:
        M10.check_spec(spec)
        for m_idx in range(1, K_MENUS_V11 + 1):
            menu = generate_menu_v11(spec, m_idx)
            if m_idx <= 5:
                ref = v10_by_id[menu["menu_id"]]
                assert menu == ref, f"Mismatch with v10 menu {menu['menu_id']}"
            menus.append(menu)
            for c in menu["candidates"]:
                all_hashes.setdefault(c["traj_sha256"], []).append((menu["menu_id"], c["cid"]))

    return dict(
        protocol="laya_v11",
        dev_specs=list(M10.DEV_SPECS),
        k_per_spec=K_MENUS_V11,
        total_menus=len(menus),
        total_menu_slots=sum(m["n_candidates"] for m in menus),
        unique_trajectories_across_all_menus=len(all_hashes),
        reusable_duplicates_across_menus=sum(len(v) - 1 for v in all_hashes.values()),
        menus=menus,
    )


def rand1_choice(spec: str, menu_idx: int) -> int:
    M10.check_spec(spec)
    s_idx = 0 if spec == "AT6b" else 1
    rng = np.random.default_rng(np.random.SeedSequence([11100, s_idx, menu_idx]))
    return int(rng.integers(0, 16))


def export_m6_m10_l0_inputs(menus_path: str | Path, out_path: str | Path) -> dict:
    """Export L0 JOINT pairwise tasks for m6..m10 ONLY (240 pairs * 10 menus = 2400 tasks)."""
    data = json.loads(Path(menus_path).read_text(encoding="utf-8"))
    states = P10.build_states(tuple(data["dev_specs"]), level=4)
    m6_10 = [m for m in data["menus"] if int(m["menu_idx"]) >= 6]
    assert len(m6_10) == 10, len(m6_10)
    sub_menus = dict(dev_specs=data["dev_specs"], menus=m6_10)

    # Build joint-only tasks using identical v10 JOINT instruction
    tasks = []
    for menu in sub_menus["menus"]:
        spec = menu["spec"]
        M10.check_spec(spec)
        menu_id = menu["menu_id"]
        cands = menu["candidates"]
        assert len(cands) == 16
        for c in cands:
            for fk in ("robustness", "rho", "violation", "sim_s", "margins"):
                assert fk not in c, f"Leakage key {fk} found in menu candidate"
        ins = P10.VIEW_INSTRUCTIONS[spec]["joint"]
        for i in range(16):
            for j in range(16):
                if i == j:
                    continue
                tasks.append(
                    dict(
                        menu_id=menu_id,
                        spec=spec,
                        view="joint",
                        idx_a=i,
                        idx_b=j,
                        cid_a=cands[i]["cid"],
                        cid_b=cands[j]["cid"],
                        instructions=ins,
                        crit_a=cands[i]["text"],
                        crit_b=cands[j]["text"],
                    )
                )

    payload = dict(
        protocol="laya_v11_m6_m10_joint",
        checkpoint="convaiinnovations/laya/multilingual",
        encoding_level=4,
        views=["joint"],
        states=states,
        n_tasks=len(tasks),
        tasks=tasks,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return payload


def build_pre_matlab_joint_m1_m10(
    menus_path: str | Path,
    v10_rankings_path: str | Path,
    m6_10_preds_path: str | Path,
    out_path: str | Path,
) -> dict:
    """Combine v10 m1..m5 JOINT rankings with L0 m6..m10 JOINT rankings + RAND-1 choices."""
    menus_data = json.loads(Path(menus_path).read_text(encoding="utf-8"))
    v10_rk = json.loads(Path(v10_rankings_path).read_text(encoding="utf-8"))
    v10_by_id = {m["menu_id"]: m for m in v10_rk["menus"]}

    raw = json.loads(Path(m6_10_preds_path).read_text(encoding="utf-8"))
    assert raw["n_truncated"] == 0
    assert raw["n_option_collapsed"] == 0
    assert raw["n_option_capped_48"] == 0

    grouped: dict[str, dict[tuple[int, int], tuple[float, float]]] = {}
    for row in raw["predictions"]:
        assert row["view"] == "joint"
        grouped.setdefault(row["menu_id"], {})[(int(row["idx_a"]), int(row["idx_b"]))] = (
            float(row["pA"]),
            float(row["pB"]),
        )

    out_menus = []
    for menu in menus_data["menus"]:
        mid = menu["menu_id"]
        spec = menu["spec"]
        m_idx = int(menu["menu_idx"])
        cands = menu["candidates"]
        if m_idx <= 5:
            joint_res = v10_by_id[mid]["laya_joint"]
            source = "v10_reused"
        else:
            agg = P10.aggregate_pairwise_scores(grouped[mid], n=16)
            joint_res = P10.rank_single_view(agg["scores"], spec, mid, "joint")
            source = "v11_l0_scored"

        r_idx = rand1_choice(spec, m_idx)
        out_menus.append(
            dict(
                menu_id=mid,
                spec=spec,
                menu_idx=m_idx,
                seed=menu["seed"],
                joint_source=source,
                cids=[c["cid"] for c in cands],
                laya_joint=joint_res,
                joint_top1_idx=joint_res["order"][0],
                joint_top3_idx=joint_res["order"][:3],
                rand1_idx=r_idx,
                rand1_cid=cands[r_idx]["cid"],
            )
        )

    out_obj = dict(
        protocol="laya_v11_part_c_pre_matlab",
        checkpoint=raw["checkpoint"],
        m6_m10_tokenization_verified=dict(
            n_tasks=raw["n_tasks"],
            n_truncated=raw["n_truncated"],
            n_option_collapsed=raw["n_option_collapsed"],
            n_option_capped_48=raw["n_option_capped_48"],
            max_head_tokens=raw["max_head_tokens"],
            max_seq_tokens=raw["max_seq_tokens"],
            max_state_tokens=raw["max_state_tokens"],
        ),
        menus=out_menus,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_obj, indent=2), encoding="utf-8")
    return out_obj


if __name__ == "__main__":
    import sys

    cmd = sys.argv[1]
    if cmd == "gen-menus":
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("results/laya_v11/menus_m1_m10.json")
        d = generate_all_menus_v11()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(d, indent=2), encoding="utf-8")
        print(f"Generated {d['total_menus']} menus -> {out}")
    elif cmd == "export-l0":
        p = export_m6_m10_l0_inputs(sys.argv[2], sys.argv[3])
        print(f"Exported {p['n_tasks']} m6..m10 JOINT tasks -> {sys.argv[3]}")
    elif cmd == "rank-joint":
        r = build_pre_matlab_joint_m1_m10(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
        print(f"Built m1..m10 pre-MATLAB JOINT & RAND-1 selections ({len(r['menus'])} menus) -> {sys.argv[5]}")
    else:
        raise ValueError(cmd)
