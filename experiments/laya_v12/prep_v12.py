"""Pre-run preparation for v12: deterministic RAND-3 selections and Arm A verification."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from experiments.laya_v10.menu import DEV_SPECS, check_spec
from experiments.sf import methods_v2 as M2


def draw_rand3(spec: str, seed: int) -> list[int]:
    check_spec(spec)
    s_idx = 0 if spec == "AT6b" else 1
    rng = np.random.default_rng(np.random.SeedSequence([12100, s_idx, seed]))
    return [int(x) for x in rng.choice(16, size=3, replace=False)]


def build_rand3_pre(menus_path: str | Path, out_path: str | Path) -> dict:
    menus = json.loads(Path(menus_path).read_text(encoding="utf-8"))
    out_menus = []
    for m in menus["menus"]:
        spec = m["spec"]
        seed = int(m["menu_idx"])
        idxs = draw_rand3(spec, seed)
        out_menus.append(
            dict(
                menu_id=m["menu_id"],
                spec=spec,
                seed=seed,
                rand3_idx=idxs,
                rand3_cids=[m["candidates"][i]["cid"] for i in idxs],
            )
        )
    obj = dict(protocol="laya_v12_rand3_pre", menus=out_menus)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    return obj


def verify_arm_a_logs(v5_dir: str | Path = "results/laya_v5/arch_ab/main") -> list[dict]:
    rows_out = []
    for spec in DEV_SPECS:
        for seed in range(1, 11):
            p = Path(v5_dir) / spec / f"{spec}_A_s{seed}.jsonl"
            assert p.exists(), f"Missing Arm A log: {p}"
            lines = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
            assert len(lines) <= 100
            X0 = M2.init_design(10, seed)
            for i in range(min(12, len(lines))):
                assert np.allclose(lines[i]["x"], X0[i], atol=1e-12)
                assert lines[i]["selected_by"] == "init"
            if len(lines) > 12:
                assert lines[12]["selected_by"] == "gp"
                C, _src = M2.candidates(
                    10,
                    seed,
                    1,
                    np.array([r["x"] for r in lines[:12]]),
                    np.array([r["robustness"] for r in lines[:12]]),
                    {np.round(r["x"], 12).tobytes() for r in lines[:12]},
                )
                assert lines[12]["n_candidates"] == len(C)
            fals = bool(lines[-1]["violation"])
            rows_out.append(
                dict(
                    property=spec,
                    arm="A",
                    seed=seed,
                    outcome="falsified" if fals else "budget",
                    ttff=len(lines) if fals else None,
                    ttff_censored101=len(lines) if fals else 101,
                    attempted=len(lines),
                    start_falsified=bool(fals and len(lines) <= 12),
                    source_log=str(p),
                )
            )
    return rows_out


if __name__ == "__main__":
    build_rand3_pre("results/laya_v11/menus_m1_m10.json", "results/laya_v12/rand3_pre.json")
    a_rows = verify_arm_a_logs()
    print(f"Verified {len(a_rows)} Arm A logs and saved results/laya_v12/rand3_pre.json")
