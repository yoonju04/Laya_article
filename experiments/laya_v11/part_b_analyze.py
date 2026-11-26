"""Analyze Part B Upper Bound (OR-BEST from best menu candidate) and emit pre-committed verdict."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np


def summarize_spec(rows: list[dict], label: str) -> dict:
    n = len(rows)
    ttffs = [r["ttff_censored101"] for r in rows]
    succ = [r["ttff"] for r in rows if r["outcome"] == "falsified"]
    return dict(
        label=label,
        n_campaigns=n,
        n_falsified=len(succ),
        start_falsified=sum(1 for r in rows if r["start_falsified"]),
        ttff_censored101=dict(
            median=round(float(np.median(ttffs)), 4),
            mean=round(float(np.mean(ttffs)), 4),
            min=int(min(ttffs)),
            max=int(max(ttffs)),
        ),
        ttff_success_only=dict(
            n=len(succ),
            median=round(float(np.median(succ)), 4) if succ else None,
            mean=round(float(np.mean(succ)), 4) if succ else None,
        ),
        real_menu_sims_total=sum(int(r["real_menu_sims"]) for r in rows),
        post_start_oracle_sims_total=sum(int(r["post_start_oracle_sims"]) for r in rows),
        fb_sims_total=sum(int(r["fb_sims"]) for r in rows),
        total_matlab_sims_incl_menu=sum(int(r["total_matlab_sims_incl_menu"]) for r in rows),
        oracle_sim_s_total=round(sum(float(r["oracle_sim_s"]) for r in rows), 2),
        wall_s_total=round(sum(float(r["wall_s"]) for r in rows), 2),
    )


def analyze(part_b_dir: str | Path, out_path: str | Path) -> dict:
    p = Path(part_b_dir)
    rows = []
    for cf in sorted(glob.glob(str(p / "**/campaigns.jsonl"), recursive=True)):
        for line in Path(cf).read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    # Deduplicate by (property, seed) if resumed cleanly
    by_key = {(r["property"], int(r["seed"])): r for r in rows}
    ordered = [by_key[(spec, s)] for spec in ("AT6b", "AT6c") for s in range(1, 11) if (spec, s) in by_key]
    assert len(ordered) == 20, f"Expected 20 Part B campaigns, got {len(ordered)}"

    pooled = summarize_spec(ordered, "pooled_20")
    by_spec = {
        spec: summarize_spec([r for r in ordered if r["property"] == spec], spec)
        for spec in ("AT6b", "AT6c")
    }
    med = pooled["ttff_censored101"]["median"]
    verdict = "count-competitive (횟수 경쟁 가능)" if med <= 5.0 else "not count-competitive"

    out_obj = dict(
        protocol="laya_v11_part_b",
        verdict=verdict,
        verdict_rule="pooled median TTFF <= 5 => count-competitive (횟수 경쟁 가능), else not count-competitive",
        pooled=pooled,
        by_spec=by_spec,
        campaigns=ordered,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_obj, indent=2), encoding="utf-8")
    return out_obj


if __name__ == "__main__":
    import sys

    res = analyze(sys.argv[1], sys.argv[2])
    print("VERDICT:", res["verdict"])
    print("POOLED:", json.dumps(res["pooled"], indent=2))
    print("BY SPEC:", json.dumps(res["by_spec"], indent=2))
