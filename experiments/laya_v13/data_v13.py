"""Extract v9 OR-BEST steps, build R1/R2 states (0-truncation format), and export R3 training JSONLs."""
from __future__ import annotations

import glob
import json
from pathlib import Path

from experiments.laya_v10.menu import DEV_SPECS, check_spec
from experiments.laya_v10.prompts import build_states
from experiments.laya_v11.part_a_prep import format_edit_option, format_parent_line

V13_QUESTION = "From this PARENT, which edit lowers the overall margin (rho) the most?"
R2_SPEC_REPLACEMENTS = {
    "AT6b": (
        "SPEC: (G[0,30] (RPM < 3000)) -> (G[0,8] (speed < 50)).",
        "SPEC: If RPM stays below 3000 for the first 30 s, speed must stay below 50 for the first 8 s. "
        "A counterexample keeps RPM below 3000 for 30 s AND reaches speed 50 or more within 8 s.",
    ),
    "AT6c": (
        "SPEC: (G[0,30] (RPM < 3000)) -> (G[0,20] (speed < 65)).",
        "SPEC: If RPM stays below 3000 for the first 30 s, speed must stay below 65 for the first 20 s. "
        "A counterexample keeps RPM below 3000 for 30 s AND reaches speed 65 or more within 20 s.",
    ),
}
AT_VMAX_TV = {"AT6b": (8, 50.0), "AT6c": (20, 65.0)}


def format_parent_result_line(spec: str, rho: float, p0: float, p1: float) -> str:
    check_spec(spec)
    _, vmax = AT_VMAX_TV[spec]
    max_rpm = 3000.0 - float(p0)
    max_spd = float(vmax) - float(p1)
    return (
        f"\nPARENT RESULT: rho={float(rho):.0f}; "
        f"RPM p0={float(p0):+.0f} max={max_rpm:.0f}; "
        f"speed p1={float(p1):+.0f} max={max_spd:.0f}"
    )


def build_v13_states() -> dict[str, dict[str, str]]:
    base = build_states(DEV_SPECS, level=4)
    r2 = {}
    for sp, st in base.items():
        old_s, new_s = R2_SPEC_REPLACEMENTS[sp]
        assert old_s in st, f"Missing expected STL spec prefix in {sp}"
        r2[sp] = st.replace(old_s, new_s)
    return {"R1": base, "R2": r2}


def extract_v9_dataset(v9_glob: str = "results/laya_v9/lane*/*.oracle.jsonl") -> dict:
    oracle_files = sorted(glob.glob(v9_glob))
    assert len(oracle_files) == 20, f"Expected 20 v9 oracle files, got {len(oracle_files)}"
    states_by_mode = build_v13_states()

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
            pe = eval_rows[pe_idx]
            parent_u = [float(x) for x in pe["x"]]
            parent_rho = float(pe["robustness"])
            parent_p0 = float(pe["margins"]["p0"])
            parent_p1 = float(pe["margins"]["p1"])
            delta = float(row["delta"])
            pline = format_parent_line(parent_u, delta)
            rline = format_parent_result_line(spec, parent_rho, parent_p0, parent_p1)

            valid_cands = []
            for c in row["candidates"]:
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
                            robustness=float(c["robustness"]),
                            p0=float(c["margins"]["p0"]),
                            p1=float(c["margins"]["p1"]),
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
                    parent_rho=parent_rho,
                    parent_p0=parent_p0,
                    parent_p1=parent_p1,
                    delta=delta,
                    parent_suffix=pline + rline,
                    n_valid=len(valid_cands),
                    valid_cands=valid_cands,
                )
            )

    return dict(
        protocol="laya_v13",
        dev_specs=list(DEV_SPECS),
        instruction=V13_QUESTION,
        states_r1=states_by_mode["R1"],
        states_r2=states_by_mode["R2"],
        n_steps=len(steps),
        steps=steps,
    )


def export_v13_inputs(
    v9_glob: str = "results/laya_v9/lane*/*.oracle.jsonl",
    out_dir: str | Path = "results/laya_v13",
) -> dict:
    ds = extract_v9_dataset(v9_glob)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Leakage-stripped scoring inputs for R1 and R2 (no cand rho/p0/p1 in scoring JSON)
    for mode, states_key in [("r1", "states_r1"), ("r2", "states_r2")]:
        clean_steps = []
        for st in ds["steps"]:
            clean_cands = [
                {k: v for k, v in c.items() if k not in ("robustness", "p0", "p1")}
                for c in st["valid_cands"]
            ]
            clean_steps.append(
                dict(
                    step_id=st["step_id"],
                    spec=st["spec"],
                    seed=st["seed"],
                    eval_idx=st["eval_idx"],
                    parent_line=st["parent_suffix"],
                    n_valid=st["n_valid"],
                    valid_cands=clean_cands,
                )
            )
        payload = dict(
            protocol=f"laya_v13_{mode}",
            dev_specs=ds["dev_specs"],
            instruction=ds["instruction"],
            states=ds[states_key],
            n_steps=len(clean_steps),
            steps=clean_steps,
        )
        (out / f"{mode}_inputs.json").write_text(json.dumps(payload, indent=1), encoding="utf-8")

    # Save full oracle metadata (for offline R4, GP ref, and Stage 1/2 analysis)
    (out / "v9_oracle_dataset.json").write_text(json.dumps(ds, indent=1), encoding="utf-8")

    # Export R3 training JSONL splits (R2 state format, |drho| >= 0.01, both orders as consecutive 2-row blocks)
    def write_r3_split(fname: str, step_pred) -> int:
        n_rows = 0
        with (out / fname).open("w", encoding="utf-8") as f:
            for st in ds["steps"]:
                if not step_pred(st):
                    continue
                st_text = ds["states_r2"][st["spec"]] + st["parent_suffix"]
                cands = st["valid_cands"]
                for i in range(len(cands)):
                    for j in range(i + 1, len(cands)):
                        ri, rj = cands[i]["robustness"], cands[j]["robustness"]
                        if abs(ri - rj) < 0.01:
                            continue
                        ans_ab = "A" if ri < rj else "B"
                        ans_ba = "B" if ri < rj else "A"
                        row_ab = {
                            "state": st_text,
                            "questions": {"q": {
                                "type": "choice",
                                "instructions": ds["instruction"],
                                "criteria": {"A": cands[i]["text"], "B": cands[j]["text"]},
                            }},
                            "expected": {"q": ans_ab},
                            "meta": {
                                "step_id": st["step_id"],
                                "spec": st["spec"],
                                "seed": st["seed"],
                                "cand_a": cands[i]["cand"],
                                "cand_b": cands[j]["cand"],
                                "drho": round(ri - rj, 6),
                            },
                        }
                        row_ba = {
                            "state": st_text,
                            "questions": {"q": {
                                "type": "choice",
                                "instructions": ds["instruction"],
                                "criteria": {"A": cands[j]["text"], "B": cands[i]["text"]},
                            }},
                            "expected": {"q": ans_ba},
                            "meta": {
                                "step_id": st["step_id"],
                                "spec": st["spec"],
                                "seed": st["seed"],
                                "cand_a": cands[j]["cand"],
                                "cand_b": cands[i]["cand"],
                                "drho": round(rj - ri, 6),
                            },
                        }
                        f.write(json.dumps(row_ab) + "\n")
                        f.write(json.dumps(row_ba) + "\n")
                        n_rows += 2
        return n_rows

    counts = {
        "r3_train_s1_5": write_r3_split("r3_train_s1_5.jsonl", lambda s: 1 <= int(s["seed"]) <= 5),
        "r3_eval_s6_10": write_r3_split("r3_eval_s6_10.jsonl", lambda s: 6 <= int(s["seed"]) <= 10),
        "r3_train_at6b_s1_10": write_r3_split("r3_train_at6b_s1_10.jsonl", lambda s: s["spec"] == "AT6b"),
        "r3_train_at6c_s1_10": write_r3_split("r3_train_at6c_s1_10.jsonl", lambda s: s["spec"] == "AT6c"),
        "r3_train_all_s1_10": write_r3_split("r3_train_all_s1_10.jsonl", lambda s: True),
    }
    return dict(n_steps=ds["n_steps"], r3_row_counts=counts)


if __name__ == "__main__":
    res = export_v13_inputs()
    print(json.dumps(res, indent=2))
