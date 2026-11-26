"""Score v9 Stage-1 OR-BEST campaigns per research/laya_v9_protocol.md (committed before any MATLAB run)."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np

from ..laya_v6.score_direct_edit import CENSOR, a_summary, binom_two_sided, campaign_summary, load_rows, stats

SPECS = ("AT6b", "AT6c")
SEEDS = range(1, 11)
PAT = re.compile(r"^(AT6b|AT6c)_(U|ORBEST)_s(\d+)\.jsonl$")


def stage1_verdict(succ_best: int, succ_a: int, faster_vs_a: int, slower_vs_a: int, p_vs_a: float | None) -> str:
    """Exact Section-6 decision rule of research/laya_v9_protocol.md."""
    if p_vs_a is not None and p_vs_a < 0.05 and faster_vs_a > slower_vs_a and succ_best >= succ_a + 3:
        return "upper_bound_gt_gp"
    if succ_best <= succ_a:
        return "upper_bound_le_gp"
    return "inconclusive"


def find_logs(dirs):
    out = {}
    for d in dirs:
        if not Path(d).exists():
            continue
        for p in Path(d).rglob("*.jsonl"):
            m = PAT.match(p.name)
            if m:
                out[(m[1], m[2], int(m[3]))] = p
    return out


def oracle_diagnostics(rows):
    edits = [r for r in rows if r.get("cand_source") == "oracle_edit"]
    n = len(edits)
    n_th = sum(1 for r in edits if r["edit"]["signal"] == "throttle")
    drhos = [r["parent_robustness"] - r["robustness"] for r in edits if r.get("robustness") is not None]
    drhos_th = [r["parent_robustness"] - r["robustness"] for r in edits
                if r.get("robustness") is not None and r["edit"]["signal"] == "throttle"]
    drhos_br = [r["parent_robustness"] - r["robustness"] for r in edits
                if r.get("robustness") is not None and r["edit"]["signal"] == "brake"]
    return dict(
        n_edit=n,
        n_throttle=n_th,
        n_brake=n - n_th,
        n_fallback=sum(1 for r in rows if r.get("cand_source") == "fallback_sobol"),
        drhos=drhos,
        drhos_th=drhos_th,
        drhos_br=drhos_br,
    )


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--v6", required=True)
    ap.add_argument("--a-dir", required=True)
    ap.add_argument("--v9", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    logs = find_logs([a.v6, a.v9])
    camp_meta = {}
    for d in (a.v9,):
        if Path(d).exists():
            for cp in Path(d).rglob("campaigns.jsonl"):
                for r in load_rows(cp):
                    camp_meta[(r["property"], r["cond"], r["seed"])] = r

    S = {}
    diag_by = {}
    for spec in SPECS:
        for seed in SEEDS:
            S[(spec, "A", seed)] = a_summary(a.a_dir, spec, seed)
            for c in ("U", "ORBEST"):
                if (spec, c, seed) in logs:
                    rows = load_rows(logs[(spec, c, seed)])
                    s = campaign_summary(rows)
                    if c == "ORBEST":
                        meta = camp_meta.get((spec, c, seed), {})
                        s["outcome"] = meta.get("outcome", "falsified" if s["falsified"] else "budget")
                        if s["outcome"] == "cap_exceeded":
                            s["falsified"] = False
                            s["ttff"] = None
                            s["ttff_c"] = CENSOR
                        s["oracle_sims"] = meta.get("oracle_sims", 0)
                        s["oracle_sim_s"] = meta.get("oracle_sim_s", 0.0)
                        s["init_sims"] = meta.get("init_sims", 0)
                        s["fb_sims"] = meta.get("fb_sims", 0)
                        s["wall_s"] = meta.get("wall_s", s.get("wall_s") or 0.0)
                        diag_by[(spec, seed)] = oracle_diagnostics(rows)
                    S[(spec, c, seed)] = s

    table, pairs, diag = {}, {}, {}
    for spec in SPECS + ("pooled",):
        sp = SPECS if spec == "pooled" else (spec,)
        for c in ("ORBEST", "A", "U"):
            ss = [S[(x, c, s)] for x in sp for s in SEEDS if (x, c, s) in S]
            if not ss:
                continue
            opp = [x for x in ss if not x["init_falsified"]]
            row = dict(
                n=len(ss),
                succ=sum(x["falsified"] for x in ss),
                succ_post_init=sum(x["falsified"] for x in opp),
                opportunities=len(opp),
                ttff_success=stats([x["ttff"] for x in ss if x["falsified"]]),
                ttff_censored=stats([x["ttff_c"] for x in ss]),
                budget_sims=sum(x["sims"] for x in ss),
            )
            if c == "ORBEST":
                row["oracle_sims"] = sum(x.get("oracle_sims", 0) for x in ss)
                row["init_sims"] = sum(x.get("init_sims", 0) for x in ss)
                row["fb_sims"] = sum(x.get("fb_sims", 0) for x in ss)
                row["total_matlab_sims"] = row["oracle_sims"] + row["init_sims"] + row["fb_sims"]
                row["oracle_sim_s"] = round(sum(x.get("oracle_sim_s", 0.0) for x in ss), 2)
                row["wall_s"] = round(sum(x.get("wall_s", 0.0) for x in ss), 2)
                row["cap_exceeded"] = sum(1 for x in ss if x.get("outcome") == "cap_exceeded")
                ds = [diag_by[(x, s)] for x in sp for s in SEEDS if (x, s) in diag_by]
                n_ed = sum(d["n_edit"] for d in ds)
                n_th = sum(d["n_throttle"] for d in ds)
                dr = [v for d in ds for v in d["drhos"]]
                dr_th = [v for d in ds for v in d["drhos_th"]]
                dr_br = [v for d in ds for v in d["drhos_br"]]
                diag[spec] = dict(
                    n_edit=n_ed,
                    n_throttle=n_th,
                    n_brake=n_ed - n_th,
                    throttle_share=round(n_th / n_ed, 4) if n_ed else None,
                    best_cand_throttle_share=round(n_th / n_ed, 4) if n_ed else None,
                    n_fallback=sum(d["n_fallback"] for d in ds),
                    drho_mean=round(float(np.mean(dr)), 4) if dr else None,
                    drho_median=round(float(np.median(dr)), 4) if dr else None,
                    drho_pos_frac=round(float(np.mean([v > 0 for v in dr])), 4) if dr else None,
                    drho_throttle_mean=round(float(np.mean(dr_th)), 4) if dr_th else None,
                    drho_brake_mean=round(float(np.mean(dr_br)), 4) if dr_br else None,
                )
            table[f"{spec}|{c}"] = row

        for ref in ("A", "U"):
            f = sl = t = 0
            for z in sp:
                for s in SEEDS:
                    if (z, "ORBEST", s) in S and (z, ref, s) in S:
                        dx, dy = S[(z, "ORBEST", s)]["ttff_c"], S[(z, ref, s)]["ttff_c"]
                        f += dx < dy; sl += dx > dy; t += dx == dy
            pairs[f"{spec}|ORBEST_vs_{ref}"] = dict(
                faster=f, slower=sl, tie=t, p=round(binom_two_sided(f, f + sl), 4) if f + sl else None
            )

    verdict = None
    stage2_est = None
    if "pooled|ORBEST" in table and "pooled|A" in table and "pooled|ORBEST_vs_A" in pairs:
        pb, pa, cmp_a = table["pooled|ORBEST"], table["pooled|A"], pairs["pooled|ORBEST_vs_A"]
        verdict = stage1_verdict(pb["succ"], pa["succ"], cmp_a["faster"], cmp_a["slower"], cmp_a["p"])
        if verdict == "upper_bound_gt_gp":
            tot_m = pb["total_matlab_sims"]
            sec_per_sim = pb["wall_s"] / tot_m if tot_m else 1.0
            n_ed = diag["pooled"]["n_edit"]
            # OR-PEDAL uses 16 oracle sims/step; OR-WITHIN uses 8 oracle sims/step; max 88 steps/campaign
            stage2_est = dict(
                observed_sec_per_sim=round(sec_per_sim, 3),
                or_pedal_sims_min_if_same_steps=n_ed * 16,
                or_pedal_sims_max_budget_exhausted=20 * 88 * 16,
                or_within_sims_min_if_same_steps=n_ed * 8,
                or_within_sims_max_budget_exhausted=20 * 88 * 8,
                est_total_wall_3_lanes_min_hours=round(((n_ed * 24 + 480) * sec_per_sim) / 3 / 3600, 2),
                est_total_wall_3_lanes_max_hours=round(((20 * 88 * 24 + 480) * sec_per_sim) / 3 / 3600, 2),
            )

    out = dict(
        table=table, pairs=pairs, diagnostics=diag, verdict=verdict, stage2_cost_reestimate=stage2_est,
        per_campaign={f"{k[0]}|{k[1]}|{k[2]}": s for k, s in S.items()},
    )
    Path(a.out).write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(dict(verdict=verdict, table=table, pairs=pairs, diagnostics=diag), default=float)[:2500])


if __name__ == "__main__":
    main()
