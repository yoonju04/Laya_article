"""R3-s5 diagnosis part b analysis: actual rank of R3's chosen edit among its simulated candidates (descriptive)."""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from experiments.laya_v13.metrics_v13 import avg_ranks_asc, uniform_step_expectations

OUT = Path("results/laya_v13/r3s5_diag")
ORACLE_MEAN_RANK = 3.28


def main(sims_path=OUT / "part_b_sims.jsonl", inputs_path=OUT / "part_b_inputs.json", out_prefix="part_b"):
    inp = json.loads(Path(inputs_path).read_text(encoding="utf-8"))
    sims = defaultdict(dict)
    for l in Path(sims_path).read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            sims[(r["spec"], r["seed"], r["round"])][r["cand"]] = r
    rows, repro = [], []
    n_sims = sum(len(v) for v in sims.values())
    for s in inp["steps"]:
        d = sims.get((s["spec"], s["seed"], s["round"]), {})
        val = {c: r["robustness"] for c, r in d.items() if r["status"] == "valid"}
        ch = s["chosen_cand"]
        if ch not in val or len(val) < 2:
            rows.append(dict(spec=s["spec"], seed=s["seed"], round=s["round"], sample_pos=s["sample_pos"], skipped=True)); continue
        cids = sorted(val)
        rho = [val[c] for c in cids]
        rk = dict(zip(cids, avg_ranks_asc(rho)))
        unif = uniform_step_expectations(rho)
        parent = s["parent_rho"]
        repro.append(abs(val[ch] - s["logged_rho"]) / max(1.0, abs(s["logged_rho"])))
        rows.append(dict(spec=s["spec"], seed=s["seed"], round=s["round"], sample_pos=s["sample_pos"], n_valid=len(val),
                         chosen_cand=ch, rank=float(rk[ch]), uniform_expected_rank=unif["expected_rank"],
                         regret=val[ch] - min(rho), min_rho=min(rho), chosen_rho=val[ch], parent_rho=parent,
                         chosen_improves_parent=val[ch] < parent, best_improves_parent=min(rho) < parent,
                         n_improving_cands=int(sum(r < parent for r in rho)), top1=bool(rk[ch] <= 1.0), top3=bool(rk[ch] <= 3.0),
                         # simple order-independent reference: rank of the chosen edit would be 1.0 if it were the argmin
                         ))
    ok = [r for r in rows if not r.get("skipped")]
    rk = np.array([r["rank"] for r in ok]); ue = np.array([r["uniform_expected_rank"] for r in ok])
    def summ(sel):
        a = np.array([r["rank"] for r in sel]); u = np.array([r["uniform_expected_rank"] for r in sel])
        if not len(a):
            return None
        return dict(n_steps=len(a), mean_rank=float(a.mean()), median_rank=float(np.median(a)), mean_uniform_expected_rank=float(u.mean()),
                    top1_rate=float(np.mean([r["top1"] for r in sel])), top3_rate=float(np.mean([r["top3"] for r in sel])),
                    mean_regret=float(np.mean([r["regret"] for r in sel])),
                    chosen_improves_parent=float(np.mean([r["chosen_improves_parent"] for r in sel])),
                    best_improves_parent=float(np.mean([r["best_improves_parent"] for r in sel])))
    camp = defaultdict(list)
    for r in ok:
        camp[(r["spec"], r["seed"])].append(r["rank"])
    camp_means = {f"{k[0]}_s{k[1]}": float(np.mean(v)) for k, v in sorted(camp.items())}
    hist = Counter(int(np.ceil(x)) for x in rk)
    out = dict(oracle_mean_rank=ORACLE_MEAN_RANK, n_steps_planned=inp["n_steps"], n_steps_scored=len(ok), n_sims_run=n_sims,
               n_sims_planned=inp["n_sims"], n_invalid_sims=sum(1 for v in sims.values() for r in v.values() if r["status"] != "valid"),
               chosen_resim_max_rel_diff_vs_logged=float(max(repro)) if repro else None,
               overall=summ(ok), mean_of_campaign_means=float(np.mean(list(camp_means.values()))), median_of_campaign_means=float(np.median(list(camp_means.values()))),
               campaign_means=camp_means,
               by_spec={sp: summ([r for r in ok if r["spec"] == sp]) for sp in ("AT6b", "AT6c")},
               by_sample_pos={str(p): summ([r for r in ok if r["sample_pos"] == p]) for p in range(1, 6)},
               rank_histogram_ceil={str(k): v for k, v in sorted(hist.items())},
               chosen_cand_counts={str(k): v for k, v in Counter(r["chosen_cand"] for r in ok).most_common()}, rows=rows)
    Path(OUT / f"{out_prefix}_analysis.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    o = out["overall"]
    L = [f"steps scored {len(ok)}/{inp['n_steps']}, sims {n_sims}/{inp['n_sims']}, invalid {out['n_invalid_sims']}, chosen re-sim max rel diff {out['chosen_resim_max_rel_diff_vs_logged']}",
         f"MEAN rank {o['mean_rank']:.2f} | median {o['median_rank']:.2f} | uniform-expected {o['mean_uniform_expected_rank']:.2f} | oracle-trajectory {ORACLE_MEAN_RANK}",
         f"top1 {o['top1_rate']:.3f} top3 {o['top3_rate']:.3f} | mean regret {o['mean_regret']:.2f} | chosen improves parent {o['chosen_improves_parent']:.3f} | best-of-K improves parent {o['best_improves_parent']:.3f}",
         f"mean of campaign means {out['mean_of_campaign_means']:.2f}, median {out['median_of_campaign_means']:.2f}", "rank hist (ceil): " + str(out["rank_histogram_ceil"])]
    for k in ("by_spec", "by_sample_pos"):
        for a, v in out[k].items():
            if v:
                L.append(f"{k} {a}: n={v['n_steps']} mean {v['mean_rank']:.2f} median {v['median_rank']:.2f} uniform {v['mean_uniform_expected_rank']:.2f} top1 {v['top1_rate']:.2f} chosen-improves-parent {v['chosen_improves_parent']:.2f} best-improves-parent {v['best_improves_parent']:.2f}")
    Path(OUT / f"{out_prefix}_summary.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
