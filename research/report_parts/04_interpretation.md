## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)
'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).

### AT6b
* P1_gp_human vs B1_gp: **≈** — n=5, ΔTTFF=-26.4 [-57.8, 1.0], p_Holm=1.0; FR 1.0 vs 0.4 (McNemar p_Holm=1.0); W/T/L 3/1/1
* O3_gp_laya vs O1_gp_hcode: **≈** — n=5, ΔTTFF=2.4 [-4.8, 10.8], p_Holm=1.0; FR 0.8 vs 0.8 (McNemar p_Holm=1.0); W/T/L 1/2/2
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=5, ΔTTFF=-9.4 [-28.4, 7.6], p_Holm=1.0; FR 0.8 vs 0.4 (McNemar p_Holm=1.0); W/T/L 2/2/1
* O3_gp_laya vs B1_gp: **≈** — n=5, ΔTTFF=-6.4 [-28.4, 14.8], p_Holm=1.0; FR 0.8 vs 0.4 (McNemar p_Holm=1.0); W/T/L 2/2/1
* O3_gp_laya vs B0g_gen_random: **≈** — n=5, ΔTTFF=-3.0 [-16.4, 12.6], p_Holm=1.0; FR 0.8 vs 0.8 (McNemar p_Holm=1.0); W/T/L 3/1/1
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=5, ΔTTFF=-14.0 [-45.6, 3.6], p_Holm=1.0; FR 1.0 vs 0.8 (McNemar p_Holm=1.0); W/T/L 1/3/1
* O1_gp_hcode vs B1_gp: **≈** — n=5, ΔTTFF=-8.8 [-24.4, 6.4], p_Holm=1.0; FR 0.8 vs 0.4 (McNemar p_Holm=1.0); W/T/L 2/2/1
* O1_gp_hcode vs B0g_gen_random: **≈** — n=5, ΔTTFF=-5.4 [-25.2, 13.6], p_Holm=1.0; FR 0.8 vs 0.8 (McNemar p_Holm=1.0); W/T/L 3/1/1
* B1_gp vs B0g_gen_random: **≈** — n=5, ΔTTFF=3.4 [-27.4, 24.8], p_Holm=1.0; FR 0.4 vs 0.8 (McNemar p_Holm=1.0); W/T/L 1/1/3
* P1_gp_human vs B0g_gen_random: **≈** — n=5, ΔTTFF=-23.0 [-47.4, 1.4], p_Holm=1.0; FR 1.0 vs 0.8 (McNemar p_Holm=1.0); W/T/L 3/1/1
* O3_gp_laya vs B3_llmfals: **≈** — n=5, ΔTTFF=60.0 [27.4, 84.8], p_Holm=0.875; FR 0.8 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/4
* B1_gp vs B3_llmfals: **≈** — n=5, ΔTTFF=66.4 [26.2, 97.8], p_Holm=0.875; FR 0.4 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/4

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### AT6c
* P1_gp_human vs B1_gp: **≈** — n=3, ΔTTFF=-25.67 [-55.0, -3.0], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 3/0/0
* O3_gp_laya vs O1_gp_hcode: **≈** — n=3, ΔTTFF=8.67 [-45.0, 67.0], p_Holm=1.0; FR 0.667 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/2
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=3, ΔTTFF=-35.0 [-71.0, 0.0], p_Holm=1.0; FR 0.667 vs 0.333 (McNemar p_Holm=1.0); W/T/L 2/1/0
* O3_gp_laya vs B1_gp: **≈** — n=3, ΔTTFF=-15.33 [-41.0, 8.0], p_Holm=1.0; FR 0.667 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/0/1
* O3_gp_laya vs B0g_gen_random: **≈** — n=3, ΔTTFF=-17.0 [-71.0, 12.0], p_Holm=1.0; FR 0.667 vs 0.667 (McNemar p_Holm=1.0); W/T/L 1/0/2
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=3, ΔTTFF=41.67 [26.0, 67.0], p_Holm=1.0; FR 0.333 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/3
* O1_gp_hcode vs B1_gp: **≈** — n=3, ΔTTFF=-24.0 [-59.0, 32.0], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/0/1
* O1_gp_hcode vs B0g_gen_random: **≈** — n=3, ΔTTFF=-25.67 [-59.0, 8.0], p_Holm=1.0; FR 1.0 vs 0.667 (McNemar p_Holm=1.0); W/T/L 2/0/1
* B1_gp vs B0g_gen_random: **≈** — n=3, ΔTTFF=-1.67 [-58.0, 53.0], p_Holm=1.0; FR 1.0 vs 0.667 (McNemar p_Holm=1.0); W/T/L 1/1/1
* P1_gp_human vs B0g_gen_random: **≈** — n=3, ΔTTFF=-27.33 [-61.0, 34.0], p_Holm=1.0; FR 1.0 vs 0.667 (McNemar p_Holm=1.0); W/T/L 2/0/1
* O3_gp_laya vs B3_llmfals: **≈** — n=3, ΔTTFF=54.33 [24.0, 98.0], p_Holm=1.0; FR 0.667 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/3
* B1_gp vs B3_llmfals: **≈** — n=3, ΔTTFF=69.67 [37.0, 90.0], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/3

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC4
* P1_gp_human vs B1_gp: **n/a** — not measured
* O3_gp_laya vs O1_gp_hcode: **n/a** — not measured
* O3_gp_laya vs O2_ridge_hcode: **n/a** — not measured
* O3_gp_laya vs B1_gp: **n/a** — not measured
* O3_gp_laya vs B0g_gen_random: **n/a** — not measured
* O4_gp_hcode_laya vs O1_gp_hcode: **n/a** — not measured
* O1_gp_hcode vs B1_gp: **n/a** — not measured
* O1_gp_hcode vs B0g_gen_random: **n/a** — not measured
* B1_gp vs B0g_gen_random: **≈** — n=2, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/2/0
* P1_gp_human vs B0g_gen_random: **n/a** — not measured
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 vs O1/O2 not measured.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC5
* P1_gp_human vs B1_gp: **≈** — n=5, ΔTTFF=-11.4 [-39.6, 10.6], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/2/1
* O3_gp_laya vs O1_gp_hcode: **≈** — n=5, ΔTTFF=8.0 [-0.8, 23.4], p_Holm=1.0; FR 0.8 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/1/2
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=5, ΔTTFF=-7.6 [-40.6, 21.6], p_Holm=1.0; FR 0.8 vs 0.8 (McNemar p_Holm=1.0); W/T/L 2/1/2
* O3_gp_laya vs B1_gp: **≈** — n=5, ΔTTFF=-2.4 [-8.2, 2.8], p_Holm=1.0; FR 0.8 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/2/1
* O3_gp_laya vs B0g_gen_random: **≈** — n=5, ΔTTFF=7.8 [-11.6, 27.6], p_Holm=1.0; FR 0.8 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/1/2
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=5, ΔTTFF=0.0 [-7.6, 6.8], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/1/2
* O1_gp_hcode vs B1_gp: **≈** — n=5, ΔTTFF=-10.4 [-20.8, -1.6], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 3/1/1
* O1_gp_hcode vs B0g_gen_random: **≈** — n=5, ΔTTFF=-0.2 [-13.4, 9.6], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/2/2
* B1_gp vs B0g_gen_random: **≈** — n=6, ΔTTFF=8.5 [-5.33, 24.17], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/2/2
* P1_gp_human vs B0g_gen_random: **≈** — n=5, ΔTTFF=-1.2 [-22.2, 24.4], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 3/1/1
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.
