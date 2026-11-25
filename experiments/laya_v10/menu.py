"""Pre-registered 16-candidate start-menu generator and post-interpolation duplicate checker.

Dev specs only: AT6b, AT6c. Refuses AT6a, AT6abc, or any other spec.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from experiments.sf import arch

DEV_SPECS = ("AT6b", "AT6c")
FORBIDDEN_PREFIXES = ("AT6a",)
K_MENUS = 5
BASE_SEEDS = {"AT6b": 10100, "AT6c": 10200}

THROTTLE_REGIMES = ("T_early", "T_late", "T_sustained", "T_gentle")
BRAKE_REGIMES = ("B_none", "B_early", "B_mid", "B_late")


def check_spec(spec: str) -> None:
    if spec not in DEV_SPECS or any(spec.startswith(p) for p in FORBIDDEN_PREFIXES):
        raise ValueError(f"Spec {spec!r} is forbidden or not a v10 dev spec ({DEV_SPECS})")


def _draw_throttle(rng: np.random.Generator, regime: str) -> list[int]:
    if regime == "T_early":
        early = rng.integers(65, 101, size=3)
        late = rng.integers(0, 56, size=4)
        vals = np.concatenate([early, late])
    elif regime == "T_late":
        early = rng.integers(0, 46, size=3)
        late = rng.integers(65, 101, size=4)
        vals = np.concatenate([early, late])
    elif regime == "T_sustained":
        vals = rng.integers(55, 101, size=7)
    elif regime == "T_gentle":
        vals = rng.integers(5, 56, size=7)
    else:
        raise ValueError(f"Unknown throttle regime: {regime}")
    return [int(x) for x in vals]


def _draw_brake(rng: np.random.Generator, regime: str) -> list[int]:
    if regime == "B_none":
        vals = rng.integers(0, 36, size=3)
    elif regime == "B_early":
        vals = [int(rng.integers(160, 326)), int(rng.integers(0, 86)), int(rng.integers(0, 86))]
    elif regime == "B_mid":
        vals = [int(rng.integers(0, 86)), int(rng.integers(160, 326)), int(rng.integers(0, 86))]
    elif regime == "B_late":
        vals = [int(rng.integers(0, 86)), int(rng.integers(0, 86)), int(rng.integers(160, 326))]
    else:
        raise ValueError(f"Unknown brake regime: {regime}")
    return [int(x) for x in vals]


def to_unit_vector(throttle: list[int], brake: list[int]) -> list[float]:
    if len(throttle) != 7 or len(brake) != 3:
        raise ValueError("AT requires 7 throttle and 3 brake control points")
    return [float(v) / 100.0 for v in throttle] + [float(b) / 325.0 for b in brake]


def format_candidate(throttle: list[int], brake: list[int]) -> str:
    t_str = " ".join(str(int(v)) for v in throttle)
    b_str = " ".join(str(int(b)) for b in brake)
    return f"T {t_str}; B {b_str}"


def trajectory_hash(spec: str, u: list[float]) -> tuple[str, np.ndarray]:
    check_spec(spec)
    U = arch.input_table(spec, u)
    key = hashlib.sha256(np.round(U, 12).tobytes()).hexdigest()
    return key, U


def generate_menu(spec: str, menu_idx: int) -> dict:
    """Generate one 16-candidate menu with post-interpolation uniqueness check."""
    check_spec(spec)
    if not (1 <= menu_idx <= K_MENUS):
        raise ValueError(f"menu_idx must be in 1..{K_MENUS}, got {menu_idx}")
    seed = BASE_SEEDS[spec] + menu_idx
    rng = np.random.default_rng(seed)
    cells = [(tr, br) for tr in THROTTLE_REGIMES for br in BRAKE_REGIMES]
    raw_cands = []
    for tr, br in cells:
        thr = _draw_throttle(rng, tr)
        brk = _draw_brake(rng, br)
        u = to_unit_vector(thr, brk)
        traj_sha, U = trajectory_hash(spec, u)
        raw_cands.append(
            dict(
                throttle_regime=tr,
                brake_regime=br,
                throttle=thr,
                brake=brk,
                u=u,
                text=format_candidate(thr, brk),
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


def generate_all_menus(specs=DEV_SPECS, k: int = K_MENUS) -> dict:
    menus = []
    all_hashes = {}
    for spec in specs:
        check_spec(spec)
        for m in range(1, k + 1):
            menu = generate_menu(spec, m)
            menus.append(menu)
            for c in menu["candidates"]:
                all_hashes.setdefault(c["traj_sha256"], []).append((menu["menu_id"], c["cid"]))
    return dict(
        protocol="laya_v10",
        dev_specs=list(specs),
        k_per_spec=k,
        total_menus=len(menus),
        total_menu_slots=sum(m["n_candidates"] for m in menus),
        unique_trajectories_across_all_menus=len(all_hashes),
        reusable_duplicates_across_menus=sum(len(v) - 1 for v in all_hashes.values()),
        menus=menus,
    )


def main(out_path: str | Path = "results/laya_v10/menus.json") -> None:
    data = generate_all_menus()
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(
        f"Saved {data['total_menus']} menus ({data['total_menu_slots']} slots, "
        f"{data['unique_trajectories_across_all_menus']} unique post-interp trajectories) to {out}"
    )


if __name__ == "__main__":
    main()
