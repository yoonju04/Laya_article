"""R3-s5 diagnosis part a: log analysis only, NO simulations. R3-s5 vs U on the same seeds/specs (11-20, AT6b+AT6c).
Writes results/laya_v13/r3s5_diag/part_a_analysis.json and part_a_tables.md."""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

R = Path("results/laya_v13")
OUT = R / "r3s5_diag"
SPECS = ("AT6b", "AT6c")
SEEDS = range(11, 21)
ARMS = {"R3-s5": ("R", lambda sp, sd: OUT / "r3s5_stage3_logs" / sp.lower() / f"{sp}_R3-s5_s{sd}.jsonl"),
        "U": ("U", lambda sp, sd: R / "stage3" / sp.lower() / f"{sp}_U_s{sd}.jsonl")}
DIMS = ("signal", "segment", "statistic", "direction", "cand")


def load(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def H(counts) -> float:
    n = sum(counts.values())
    return float(-sum(c / n * math.log2(c / n) for c in counts.values() if c)) if n else float("nan")


def edit_keys(e: dict) -> dict:
    return dict(signal=e["signal"], segment=f"s{e['scale']}l{e['location']}[{e['window'][0]:g},{e['window'][1]:g}]",
                statistic=e["statistic"], direction=int(e["direction"]), cand=int(e["cand"]))


def campaign(rows: list[dict], src: str) -> dict:
    spec, seed = rows[0]["property"], rows[0]["seed"]
    valid = [r for r in rows if r["status"] == "valid"]
    fals = [r for r in rows if r["violation"]]
    root = {}
    for r in rows:
        p = r.get("parent_eval_idx")
        root[r["eval_idx"]] = root[p] if (r["round"] >= 1 and p in root) else r["eval_idx"]
    steps = [r for r in rows if r.get("cand_source") == src]
    cnt = {d: Counter() for d in DIMS}
    for r in steps:
        for d, v in edit_keys(r["edit"]).items():
            cnt[d][v] += 1
    # top-4 parents (valid evals before the step, ascending rho) -> distinct lineages
    nlin, same_all, used_roots, improved, repeats = [], 0, [], 0, 0
    prev = None
    by_idx = {r["eval_idx"]: r for r in rows}
    for r in steps:
        pool = sorted([q for q in valid if q["eval_idx"] < r["eval_idx"]], key=lambda q: (q["robustness"], q["eval_idx"]))[:4]
        roots = [root[q["eval_idx"]] for q in pool]
        nlin.append(len(set(roots)))
        same_all += int(len(set(roots)) == 1 and len(roots) == 4)
        used_roots.append(root[r["parent_eval_idx"]])
        if r["status"] == "valid" and r["robustness"] < r["parent_rho"]:
            improved += 1
        c = int(r["edit"]["cand"])
        repeats += int(prev is not None and c == prev)
        prev = c
    n = len(steps)
    run, last_imp = float("inf"), 0
    for r in rows:
        if r["status"] == "valid" and r["robustness"] < run - 1e-12:
            run, last_imp = r["robustness"], r["eval_idx"]
    top = Counter(int(r["edit"]["cand"]) for r in steps).most_common(1)
    mode_cand, mode_n = (top[0] if top else (None, 0))
    last = rows[-1]
    return dict(
        spec=spec, seed=seed, outcome="falsified" if fals else "budget", n_evals=len(rows), n_steps=n,
        ttff=len(rows) if fals else None, ttff_c101=len(rows) if fals else 101,
        best_rho=min(r["robustness"] for r in valid), last_best_improvement_eval=last_imp,
        best_rho_after_init=min([r["robustness"] for r in valid if r["round"] == 0] or [float("nan")]),
        H={d: (abs(H(cnt[d])) if n else None) for d in DIMS},
        counts={d: {str(k): v for k, v in cnt[d].items()} for d in DIMS},
        mean_distinct_lineages_top4=float(np.mean(nlin)) if n else None,
        frac_steps_top4_one_lineage=same_all / n if n else None,
        n_distinct_parent_lineages_used=len(set(used_roots)),
        top_lineage_share_of_parent_uses=(Counter(used_roots).most_common(1)[0][1] / n) if n else None,
        frac_child_better_than_parent=improved / n if n else None,
        mode_cand=mode_cand, mode_cand_share=mode_n / n if n else None, n_distinct_cands=len(cnt["cand"]),
        repeat_prev_rate=repeats / (n - 1) if n > 1 else None,
        n_valid_cands_mean=float(np.mean([r["n_valid_cands"] for r in steps])) if n else None,
    ), cnt


def main():
    res = {}
    pooled = {}
    for arm, (src, path) in ARMS.items():
        rows_c, pc = [], {d: Counter() for d in DIMS}
        for sp in SPECS:
            for sd in SEEDS:
                c, cnt = campaign(load(path(sp, sd)), src)
                rows_c.append(c)
                for d in DIMS:
                    pc[d].update(cnt[d])
        res[arm] = rows_c
        pooled[arm] = pc
    summ = {}
    for arm, cs in res.items():
        stp = [c for c in cs if c["n_steps"] > 0]
        w = np.array([c["n_steps"] for c in stp], float)
        summ[arm] = dict(
            n_campaigns=len(cs), successes=sum(c["outcome"] == "falsified" for c in cs),
            mean_ttff_c101=float(np.mean([c["ttff_c101"] for c in cs])),
            total_evals=sum(c["n_evals"] for c in cs), total_steps=int(w.sum()),
            pooled_H={d: H(pooled[arm][d]) for d in DIMS},
            mean_campaign_H={d: float(np.mean([c["H"][d] for c in stp])) for d in DIMS},
            mean_distinct_lineages_top4=float(np.mean([c["mean_distinct_lineages_top4"] for c in stp])),
            frac_steps_top4_one_lineage=float(np.average([c["frac_steps_top4_one_lineage"] for c in stp], weights=w)),
            mean_distinct_parent_lineages_used=float(np.mean([c["n_distinct_parent_lineages_used"] for c in stp])),
            frac_child_better_than_parent=float(np.average([c["frac_child_better_than_parent"] for c in stp], weights=w)),
            mean_mode_cand_share=float(np.mean([c["mode_cand_share"] for c in stp])),
            mean_repeat_prev_rate=float(np.mean([c["repeat_prev_rate"] for c in stp if c["repeat_prev_rate"] is not None])),
            mean_distinct_cands=float(np.mean([c["n_distinct_cands"] for c in stp])),
            pooled_top_cands=[(int(k), v) for k, v in pooled[arm]["cand"].most_common(5)],
            pooled_counts={d: {str(k): v for k, v in pooled[arm][d].items()} for d in DIMS},
            failed_mean_last_improvement_eval=float(np.mean([c["last_best_improvement_eval"] for c in cs if c["outcome"] != "falsified"])),
            failed_best_rho=[round(c["best_rho"], 3) for c in cs if c["outcome"] != "falsified"],
            n_campaigns_with_steps=len(stp),
        )
    json.dump(dict(per_campaign=res, summary=summ), (OUT / "part_a_analysis.json").open("w", encoding="utf-8"), indent=1)
    # ---- markdown tables
    L = []
    L.append("### Per-campaign (R3-s5 | U)\n")
    L.append("| spec | seed | R3 outcome | R3 TTFF | R3 last best ρ | U outcome | U TTFF | U last best ρ |")
    L.append("|---|---|---|---|---|---|---|---|")
    for a, b in zip(res["R3-s5"], res["U"]):
        f = lambda c: (c["outcome"], c["ttff"] if c["ttff"] else "-", f"{c['best_rho']:.2f}" if c["outcome"] != "falsified" else "(<0)")
        L.append(f"| {a['spec']} | {a['seed']} | " + " | ".join(map(str, f(a))) + " | " + " | ".join(map(str, f(b))) + " |")
    L.append("\n### Per-campaign edit distribution (steps, entropy bits; max: signal 1, direction 1, statistic 0.81, segment 2, joint 4)\n")
    L.append("| arm | spec | seed | steps | H signal | H segment | H stat | H dir | H joint | #distinct cand | mode cand (share) | repeat prev | top-4 lineages (mean) | steps w/ 1 lineage | child<parent |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in ("R3-s5", "U"):
        for c in res[arm]:
            if c["n_steps"] == 0:
                L.append(f"| {arm} | {c['spec']} | {c['seed']} | 0 | – | – | – | – | – | – | – | – | – | – | – |")
                continue
            h = c["H"]
            L.append(f"| {arm} | {c['spec']} | {c['seed']} | {c['n_steps']} | {h['signal']:.2f} | {h['segment']:.2f} | {h['statistic']:.2f} | {h['direction']:.2f} | {h['cand']:.2f} | {c['n_distinct_cands']} | #{c['mode_cand']} ({c['mode_cand_share']:.2f}) | {c['repeat_prev_rate'] if c['repeat_prev_rate'] is None else round(c['repeat_prev_rate'],2)} | {c['mean_distinct_lineages_top4']:.2f} | {c['frac_steps_top4_one_lineage']:.2f} | {c['frac_child_better_than_parent']:.2f} |")
    L.append("\n### Summary\n")
    L.append("| metric | R3-s5 | U |")
    L.append("|---|---|---|")
    S, T = summ["R3-s5"], summ["U"]
    rows = [("successes /20", S["successes"], T["successes"]), ("mean TTFF (censored 101)", f"{S['mean_ttff_c101']:.2f}", f"{T['mean_ttff_c101']:.2f}"),
            ("campaigns with ≥1 step", S["n_campaigns_with_steps"], T["n_campaigns_with_steps"]), ("total steps", S["total_steps"], T["total_steps"])]
    for d in DIMS:
        rows.append((f"pooled entropy {d} (bits)", f"{S['pooled_H'][d]:.2f}", f"{T['pooled_H'][d]:.2f}"))
    for d in DIMS:
        rows.append((f"mean per-campaign entropy {d}", f"{S['mean_campaign_H'][d]:.2f}", f"{T['mean_campaign_H'][d]:.2f}"))
    for k, lab in (("mean_distinct_lineages_top4", "mean #lineages among top-4 parents"), ("frac_steps_top4_one_lineage", "frac steps top-4 all one lineage"),
                   ("mean_distinct_parent_lineages_used", "mean #lineages actually used as parent / campaign"),
                   ("frac_child_better_than_parent", "frac steps child ρ < parent ρ"), ("mean_mode_cand_share", "mean share of most-used candidate"),
                   ("mean_repeat_prev_rate", "mean P(same cand as previous step)"), ("mean_distinct_cands", "mean #distinct candidates used / campaign")):
        rows.append((lab, f"{S[k]:.3f}", f"{T[k]:.3f}"))
    for lab, a, b in rows:
        L.append(f"| {lab} | {a} | {b} |")
    L.append(f"\nR3-s5 top pooled candidates (id, count): {S['pooled_top_cands']}; U: {T['pooled_top_cands']}")
    L.append(f"\nFailed (budget) campaigns: mean eval index of the LAST best-ρ improvement — R3-s5: {S['failed_mean_last_improvement_eval']:.1f} (n={len(S['failed_best_rho'])}); U: {T['failed_mean_last_improvement_eval']:.1f} (n={len(T['failed_best_rho'])})")
    L.append(f"\nFailed campaigns' final best ρ — R3-s5: {sorted(S['failed_best_rho'])}; U: {sorted(T['failed_best_rho'])}")
    (OUT / "part_a_tables.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
