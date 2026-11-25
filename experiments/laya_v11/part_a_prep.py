"""Extract v9 OR-BEST parent steps for Part A WITHOUT any robustness/margin/outcome leakage."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np

from experiments.laya_v10.menu import DEV_SPECS, check_spec
from experiments.laya_v10.prompts import build_states


def format_parent_line(parent_u: list[float], delta: float) -> str:
    thr = [round(float(x) * 100.0, 1) for x in parent_u[:7]]
    brk = [round(float(x) * 325.0, 1) for x in parent_u[7:10]]
    t_str = " ".join(f"{v:.1f}" for v in thr)
    b_str = " ".join(f"{b:.1f}" for b in brk)
    return f"\nPARENT (delta={delta:.3f}): T {t_str}; B {b_str}"


def format_edit_option(c: dict, delta: float) -> str:
    verb = "increase" if int(c["direction"]) > 0 else "decrease"
    a, b = c["window"]
    return f"{verb} {c['signal']} {c['statistic']} over [{a:g},{b:g}]s (delta={delta:.3f})"


def extract_parents(v9_glob: str = "results/laya_v9/lane*/*.oracle.jsonl") -> dict:
    oracle_files = sorted(glob.glob(v9_glob))
    assert len(oracle_files) == 20, f"Expected 20 v9 oracle files, got {len(oracle_files)}"
    states = build_states(DEV_SPECS, level=4)

    steps = []
    for ofile in oracle_files:
        op = Path(ofile)
        ep = op.with_name(op.name.replace(".oracle.jsonl", ".jsonl"))
        eval_rows = {}
        for line in ep.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            eval_rows[int(r["eval_idx"])] = r

        for line in op.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            spec = row["property"] if "property" in row else ("AT6b" if "AT6b_" in op.name else "AT6c")
            check_spec(spec)
            seed = int(op.stem.split("_s")[1].split(".")[0])
            pe_idx = int(row["parent_eval_idx"])
            parent_u = [float(x) for x in eval_rows[pe_idx]["x"]]
            delta = float(row["delta"])

            valid_cands = []
            for c in row["candidates"]:
                # Pre-sim validity only (check_edit + cache); zero rho/outcome checked
                if c["status"] == "valid":
                    valid_cands.append(
                        dict(
                            cand=int(c["cand"]),
                            signal=c["signal"],
                            scale=int(c["scale"]),
                            location=int(c["location"]),
                            window=[float(c["window"][0]), float(c["window"][1])],
                            statistic=c["statistic"],
                            direction=int(c["direction"]),
                            text=format_edit_option(c, delta),
                        )
                    )
            assert len(valid_cands) == int(row["n_valid"]), (op.name, row["eval_idx"])
            step_id = f"{spec}_s{seed}_e{int(row['eval_idx'])}"
            steps.append(
                dict(
                    step_id=step_id,
                    spec=spec,
                    seed=seed,
                    eval_idx=int(row["eval_idx"]),
                    round=int(row["round"]),
                    slot=int(row["slot"]),
                    parent_eval_idx=pe_idx,
                    parent_u=parent_u,
                    delta=delta,
                    parent_line=format_parent_line(parent_u, delta),
                    n_valid=len(valid_cands),
                    valid_cands=valid_cands,
                )
            )

    return dict(
        protocol="laya_v11_part_a",
        dev_specs=list(DEV_SPECS),
        instruction="From the current PARENT trajectory above, which candidate edit is most likely to violate the whole SPEC?",
        states=states,
        n_steps=len(steps),
        n_steps_by_spec={s: sum(1 for x in steps if x["spec"] == s) for s in DEV_SPECS},
        steps=steps,
    )


def main(out_path: str | Path = "results/laya_v11/part_a_parents.json") -> None:
    data = extract_parents()
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(
        f"Extracted {data['n_steps']} v9 parent steps ({data['n_steps_by_spec']}) -> {out}"
    )


if __name__ == "__main__":
    main()
