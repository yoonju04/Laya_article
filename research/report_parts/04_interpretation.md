## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)
'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).

### AT6b
* P1_gp_human vs B1_gp: **n/a** — not measured
* O3_gp_laya vs O1_gp_hcode: **n/a** — not measured
* O3_gp_laya vs O2_ridge_hcode: **n/a** — not measured
* O3_gp_laya vs B1_gp: **n/a** — not measured
* O3_gp_laya vs B0g_gen_random: **n/a** — not measured
* O4_gp_hcode_laya vs O1_gp_hcode: **n/a** — not measured
* O1_gp_hcode vs B1_gp: **n/a** — not measured
* O1_gp_hcode vs B0g_gen_random: **n/a** — not measured
* B1_gp vs B0g_gen_random: **n/a** — not measured
* P1_gp_human vs B0g_gen_random: **n/a** — not measured
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 vs O1/O2 not measured.
* Nothing beats B0g → **effect comes from the candidate generator**.
