## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)
'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).

### AT6b
* P1_gp_human vs B1_gp: **≈** — n=10, ΔTTFF=-24.7 [-43.8, -7.6], p_Holm=0.4375; FR 1.0 vs 0.5 (McNemar p_Holm=0.5625); W/T/L 6/1/3
* O3_gp_laya vs O1_gp_hcode: **≈** — n=9, ΔTTFF=-17.78 [-37.56, -0.11], p_Holm=0.9844; FR 0.889 vs 0.556 (McNemar p_Holm=1.0); W/T/L 5/2/2
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=9, ΔTTFF=-24.89 [-44.78, -4.89], p_Holm=0.4375; FR 0.889 vs 0.333 (McNemar p_Holm=0.5); W/T/L 5/2/2
* O3_gp_laya vs B1_gp: **≈** — n=9, ΔTTFF=-13.0 [-27.78, 3.11], p_Holm=1.0; FR 0.889 vs 0.444 (McNemar p_Holm=0.875); W/T/L 5/2/2
* O3_gp_laya vs B0g_gen_random: **≈** — n=9, ΔTTFF=-10.67 [-28.78, 6.11], p_Holm=1.0; FR 0.889 vs 0.667 (McNemar p_Holm=1.0); W/T/L 5/1/3
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=8, ΔTTFF=-16.0 [-44.76, 6.25], p_Holm=1.0; FR 0.875 vs 0.625 (McNemar p_Holm=1.0); W/T/L 2/4/2
* O1_gp_hcode vs B1_gp: **≈** — n=10, ΔTTFF=2.7 [-15.4, 24.9], p_Holm=1.0; FR 0.6 vs 0.5 (McNemar p_Holm=1.0); W/T/L 4/3/3
* O1_gp_hcode vs B0g_gen_random: **≈** — n=10, ΔTTFF=5.3 [-13.8, 28.1], p_Holm=1.0; FR 0.6 vs 0.7 (McNemar p_Holm=1.0); W/T/L 5/2/3
* B1_gp vs B0g_gen_random: **≈** — n=10, ΔTTFF=2.6 [-14.7, 17.7], p_Holm=1.0; FR 0.5 vs 0.7 (McNemar p_Holm=1.0); W/T/L 2/2/6
* P1_gp_human vs B0g_gen_random: **≈** — n=10, ΔTTFF=-22.1 [-40.7, -3.5], p_Holm=0.4922; FR 1.0 vs 0.7 (McNemar p_Holm=1.0); W/T/L 6/1/3
* O3_gp_laya vs B3_llmfals: **≈** — n=7, ΔTTFF=61.57 [38.29, 80.71], p_Holm=0.2812; FR 0.857 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/6
* B1_gp vs B3_llmfals: **≈** — n=7, ΔTTFF=75.14 [46.0, 97.86], p_Holm=0.2812; FR 0.286 vs 1.0 (McNemar p_Holm=0.5625); W/T/L 1/0/6

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### AT6c
* P1_gp_human vs B1_gp: **≈** — n=7, ΔTTFF=-6.14 [-24.71, 8.29], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 4/0/3
* O3_gp_laya vs O1_gp_hcode: **≈** — n=6, ΔTTFF=-4.67 [-37.67, 29.0], p_Holm=1.0; FR 0.833 vs 0.833 (McNemar p_Holm=1.0); W/T/L 3/0/3
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=6, ΔTTFF=-24.17 [-50.17, 5.33], p_Holm=1.0; FR 0.833 vs 0.5 (McNemar p_Holm=1.0); W/T/L 4/1/1
* O3_gp_laya vs B1_gp: **≈** — n=6, ΔTTFF=-2.0 [-22.33, 20.33], p_Holm=1.0; FR 0.833 vs 1.0 (McNemar p_Holm=1.0); W/T/L 3/0/3
* O3_gp_laya vs B0g_gen_random: **≈** — n=6, ΔTTFF=2.33 [-32.33, 32.5], p_Holm=1.0; FR 0.833 vs 0.833 (McNemar p_Holm=1.0); W/T/L 1/0/5
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=6, ΔTTFF=4.0 [-33.83, 38.67], p_Holm=1.0; FR 0.667 vs 0.833 (McNemar p_Holm=1.0); W/T/L 2/0/4
* O1_gp_hcode vs B1_gp: **≈** — n=7, ΔTTFF=3.29 [-27.86, 32.43], p_Holm=1.0; FR 0.857 vs 1.0 (McNemar p_Holm=1.0); W/T/L 3/0/4
* O1_gp_hcode vs B0g_gen_random: **≈** — n=7, ΔTTFF=1.29 [-29.72, 34.29], p_Holm=1.0; FR 0.857 vs 0.714 (McNemar p_Holm=1.0); W/T/L 4/0/3
* B1_gp vs B0g_gen_random: **≈** — n=7, ΔTTFF=-2.0 [-27.71, 22.29], p_Holm=1.0; FR 1.0 vs 0.714 (McNemar p_Holm=1.0); W/T/L 2/1/4
* P1_gp_human vs B0g_gen_random: **≈** — n=7, ΔTTFF=-8.14 [-35.43, 17.71], p_Holm=1.0; FR 1.0 vs 0.714 (McNemar p_Holm=1.0); W/T/L 3/0/4
* O3_gp_laya vs B3_llmfals: **≈** — n=5, ΔTTFF=44.4 [21.6, 71.8], p_Holm=0.2812; FR 0.8 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/5
* B1_gp vs B3_llmfals: **≈** — n=6, ΔTTFF=56.0 [37.83, 75.33], p_Holm=0.2812; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/6

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC4
* P1_gp_human vs B1_gp: **≈** — n=4, ΔTTFF=-6.75 [-20.25, 0.0], p_Holm=1.0; FR 0.25 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/3/0
* O3_gp_laya vs O1_gp_hcode: **≈** — n=2, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/2/0
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=2, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/2/0
* O3_gp_laya vs B1_gp: **≈** — n=2, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/2/0
* O3_gp_laya vs B0g_gen_random: **≈** — n=2, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/2/0
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=2, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/2/0
* O1_gp_hcode vs B1_gp: **≈** — n=4, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/4/0
* O1_gp_hcode vs B0g_gen_random: **≈** — n=4, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/4/0
* B1_gp vs B0g_gen_random: **≈** — n=4, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/4/0
* P1_gp_human vs B0g_gen_random: **≈** — n=4, ΔTTFF=-6.75 [-20.25, 0.0], p_Holm=1.0; FR 0.25 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/3/0
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC5
* P1_gp_human vs B1_gp: **≈** — n=14, ΔTTFF=0.36 [-13.0, 12.93], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/7/5
* O3_gp_laya vs O1_gp_hcode: **≈** — n=13, ΔTTFF=-1.92 [-11.23, 7.15], p_Holm=1.0; FR 0.923 vs 1.0 (McNemar p_Holm=1.0); W/T/L 6/5/2
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=13, ΔTTFF=-5.62 [-18.77, 5.62], p_Holm=1.0; FR 0.923 vs 0.923 (McNemar p_Holm=1.0); W/T/L 5/6/2
* O3_gp_laya vs B1_gp: **≈** — n=13, ΔTTFF=-2.69 [-5.85, 0.15], p_Holm=0.875; FR 0.923 vs 1.0 (McNemar p_Holm=1.0); W/T/L 5/6/2
* O3_gp_laya vs B0g_gen_random: **≈** — n=13, ΔTTFF=1.54 [-6.23, 11.0], p_Holm=1.0; FR 0.923 vs 1.0 (McNemar p_Holm=1.0); W/T/L 6/5/2
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=13, ΔTTFF=-3.46 [-7.92, 0.85], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 6/5/2
* O1_gp_hcode vs B1_gp: **≈** — n=14, ΔTTFF=-0.71 [-7.43, 6.29], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 4/6/4
* O1_gp_hcode vs B0g_gen_random: **≈** — n=14, ΔTTFF=3.21 [-3.71, 11.14], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/8/4
* B1_gp vs B0g_gen_random: **≈** — n=14, ΔTTFF=3.93 [-2.36, 11.43], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 4/6/4
* P1_gp_human vs B0g_gen_random: **≈** — n=14, ΔTTFF=4.29 [-7.07, 18.43], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 4/6/4
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.
