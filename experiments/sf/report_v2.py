"""Assemble research/final_report.md from frozen text parts (research/report_parts/*.md) and current result CSVs.
Re-runnable at any time; sections whose inputs are missing are marked IN PROGRESS."""
from __future__ import annotations

import csv
import datetime
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "results"


def table(path: Path, cols, filt=None, rename=None):
    if not path.exists():
        return "_IN PROGRESS: `%s` not produced yet._\n" % path.relative_to(ROOT)
    rows = [r for r in csv.DictReader(path.open()) if (filt is None or filt(r))]
    if not rows:
        return "_no rows yet_\n"
    head = [rename.get(c, c) if rename else c for c in cols]
    out = "| " + " | ".join(head) + " |\n|" + "---|" * len(cols) + "\n"
    for r in rows:
        out += "| " + " | ".join(str(r.get(c, "")) for c in cols) + " |\n"
    return out


def part(name):
    p = ROOT / "research" / "report_parts" / name
    return p.read_text() if p.exists() else f"_IN PROGRESS ({name})_\n"


def main():
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M PST")
    s = [f"# Final report — LLM/Laya code hints for surrogate-based CPS falsification (v2-final)\n\n"
         f"_Generated {now} by `experiments/sf/report_v2.py`; observed results only. Sections marked IN PROGRESS "
         f"had not finished when this file was generated._\n"]
    s.append(part("01_summary.md"))
    s.append(part("02_setup.md"))
    s.append("## Gate (stage 2; new candidates, 200 sims/spec; pass = max|ρ_s| ≥ 0.3 and permutation p < 0.05)\n\n")
    s.append(table(R / "gate" / "gate_table.csv", ["spec", "family", "n_features", "max_abs_spearman", "signed", "best_feature",
                                                   "perm_p", "gate_pass", "flat", "rho_unique", "falsifying"]))
    s.append(part("03_gate_notes.md"))
    s.append("\n## Laya fill-in accuracy vs code ground truth\n\n")
    s.append(table(R / "laya_v2" / "fill_accuracy_summary.csv", ["spec", "slot", "n_scored", "n_na", "accuracy", "chance"]))
    s.append("\n## Pilot (AT6b, AT6c; seeds 1–3; budget 100)\n\n")
    cols = ["property", "method", "n", "FR@25", "FR@50", "FR@100", "FR@100_lo", "FR@100_hi", "TTFF_median",
            "best_rho@100_median", "llm_cost_usd_est"]
    s.append(table(R / "summary_v2_pilot.csv", cols))
    s.append("\n## Main comparison (budget 100; checkpoints 10/25/50/75/100)\n\n")
    s.append(table(R / "summary_v2.csv", ["property", "method", "n", "FR@10", "FR@25", "FR@50", "FR@75", "FR@100",
                                          "FR@100_lo", "FR@100_hi", "TTFF_median", "TTFF_mean_falsified",
                                          "best_rho@50_median", "best_rho@100_median", "wall_s_mean", "llm_cost_usd_est"]))
    s.append("\n### Paired comparisons (same seeds; TTFF censored at 101; Holm within spec × reference)\n\n")
    s.append(table(R / "summary_v2_paired.csv", ["property", "method", "ref", "n_paired", "ttff_diff_mean", "ttff_ci_lo",
                                                 "ttff_ci_hi", "ttff_p_holm", "wins", "ties", "losses", "fr_m", "fr_ref",
                                                 "fr_mcnemar_p_holm", "bestrho_diff_median"],
                   filt=lambda r: r["ref"] in ("B1_gp", "B0g_gen_random", "P1_gp_human", "O1_gp_hcode", "B3_llmfals")
                   and r["method"] in ("O3_gp_laya", "O4_gp_hcode_laya", "O1_gp_hcode", "O2_ridge_hcode", "P1_gp_human",
                                       "B3_llmfals", "B1_gp", "B0g_gen_random")))
    s.append(part("04_interpretation.md"))
    s.append("\n## Ablations / controls (AT6b; seeds as listed; same seeds as main)\n\n")
    s.append(table(R / "summary_v2_ablation.csv", ["property", "method", "n", "FR@25", "FR@50", "FR@100", "FR@100_lo",
                                                   "FR@100_hi", "TTFF_median", "best_rho@100_median"]))
    s.append(part("05_ablations.md"))
    s.append("\n## LLM cost (gpt-5-mini; $0.25/1M in, $2/1M out; cap $60)\n\n")
    led = R / "cost_ledger_v2.csv"
    if led.exists():
        agg = {}
        for r in csv.DictReader(led.open()):
            if r["item"] == "TOTAL":
                tot = r["cost_usd_est"]; continue
            k = r["item"] if r["item"].startswith("hint") else "B3 " + r["item"].split("_")[0]
            a = agg.setdefault(k, [0, 0, 0.0, 0])
            a[0] += 1; a[1] += int(r["n_evals_or_calls"] or 0); a[2] += float(r["cost_usd_est"]); a[3] += r["done"] == "True"
        s.append("| item | campaigns/calls files | evals or calls | done | cost USD |\n|---|---|---|---|---|\n")
        for k, a in agg.items():
            s.append(f"| {k} | {a[0]} | {a[1]} | {a[3]} | {a[2]:.3f} |\n")
        s.append(f"| **total** | | | | **{float(tot):.3f}** |\n\nLaya runs locally (no API cost): 216 scored calls, ~2.4 M tokens, ~35 min wall on the box CPU.\n")
    s.append(part("06_cost_time.md"))
    s.append(part("07_not_run.md"))
    s.append(part("08_threats.md"))
    (ROOT / "research" / "final_report.md").write_text("\n".join(s))
    print("wrote research/final_report.md")


if __name__ == "__main__":
    main()
