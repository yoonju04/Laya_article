"""Apply the fixed interpretation rules (protocol §11) mechanically to results/summary_v2_paired.csv.
'>' iff Holm-adjusted p < 0.05 AND the bootstrap CI of the paired TTFF difference excludes 0 in the method's favour
(TTFF), or Holm-adjusted McNemar p < 0.05 with more method-only falsifications (FR). Otherwise '≈ (no detectable
difference)'; '<' symmetric. Writes research/report_parts/04_interpretation.md."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "results" / "summary_v2_paired.csv"
OUT = ROOT / "research" / "report_parts" / "04_interpretation.md"


def rel(rows, spec, m, ref):
    r = next((x for x in rows if x["property"] == spec and x["method"] == m and x["ref"] == ref), None)
    if r is None:
        return None, "not measured"
    pt, lo, hi = float(r["ttff_p_holm"]), float(r["ttff_ci_lo"]), float(r["ttff_ci_hi"])
    pf, b, c = float(r["fr_mcnemar_p_holm"]), int(r["fr_only_m"]), int(r["fr_only_ref"])
    txt = (f"n={r['n_paired']}, ΔTTFF={r['ttff_diff_mean']} [{lo}, {hi}], p_Holm={pt}; FR {r['fr_m']} vs {r['fr_ref']}"
           f" (McNemar p_Holm={pf}); W/T/L {r['wins']}/{r['ties']}/{r['losses']}")
    if (pt < 0.05 and hi < 0) or (pf < 0.05 and b > c):
        return ">", txt
    if (pt < 0.05 and lo > 0) or (pf < 0.05 and c > b):
        return "<", txt
    return "≈", txt


def main():
    if not P.exists():
        OUT.write_text("## Interpretation (fixed rules, protocol §11)\n\n_IN PROGRESS: no paired results yet._\n")
        return
    rows = list(csv.DictReader(P.open()))
    specs = sorted({r["property"] for r in rows})
    s = ["## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)\n",
         "'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable "
         "difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).\n"]
    for sp in specs:
        s.append(f"\n### {sp}\n")
        res = {}
        for m, ref in [("P1_gp_human", "B1_gp"), ("O3_gp_laya", "O1_gp_hcode"), ("O3_gp_laya", "O2_ridge_hcode"),
                       ("O3_gp_laya", "B1_gp"), ("O3_gp_laya", "B0g_gen_random"), ("O4_gp_hcode_laya", "O1_gp_hcode"),
                       ("O1_gp_hcode", "B1_gp"), ("O1_gp_hcode", "B0g_gen_random"), ("B1_gp", "B0g_gen_random"),
                       ("P1_gp_human", "B0g_gen_random"), ("O3_gp_laya", "B3_llmfals"), ("B1_gp", "B3_llmfals")]:
            v, t = rel(rows, sp, m, ref)
            res[(m, ref)] = v
            s.append(f"* {m} vs {ref}: **{v or 'n/a'}** — {t}\n")
        rank_ok = res.get(("P1_gp_human", "B1_gp")) == ">"
        s.append("\nRule outcomes:\n")
        if not rank_ok:
            s.append("* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).\n")
        o3 = [res.get(("O3_gp_laya", "O1_gp_hcode")), res.get(("O3_gp_laya", "O2_ridge_hcode"))]
        if o3[0] == ">" and o3[1] == ">":
            s.append("* O3 > O1 and O3 > O2 → Laya contribution; see decomposition ablations.\n")
        elif ">" in o3:
            which = "O2 (ridge)" if o3[1] == ">" else "O1 (GP)"
            s.append(f"* O3 > {which} only, O3 ≈ the other. Literal rule ('O3 > O1/O2') is met, so the decomposition "
                     "ablations were run; but under the matched GP surrogate (O1) no Laya contribution is detected "
                     "when O1 is the ≈ side — reported as **mixed / ambiguous** (rule wording 'O1/O2' did not fix this case).\n")
        elif o3.count(None) == 2:
            s.append("* O3 vs O1/O2 not measured.\n")
        else:
            s.append("* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.\n")
        beats_b0g = [m for m in ("B1_gp", "P1_gp_human", "O1_gp_hcode", "O3_gp_laya") if res.get((m, "B0g_gen_random")) == ">"]
        if not beats_b0g:
            s.append("* Nothing beats B0g → **effect comes from the candidate generator**.\n")
        else:
            s.append(f"* Beats B0g: {', '.join(beats_b0g)}.\n")
    OUT.write_text("".join(s))
    print(OUT.read_text())


if __name__ == "__main__":
    main()
