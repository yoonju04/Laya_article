## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)
'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).

### AT6b
* P1_gp_human vs B1_gp: **≈** — n=16, ΔTTFF=-23.12 [-39.31, -7.56], p_Holm=0.1522; FR 0.875 vs 0.562 (McNemar p_Holm=1.0); W/T/L 9/1/6
* O3_gp_laya vs O1_gp_hcode: **≈** — n=14, ΔTTFF=-13.14 [-31.36, 7.64], p_Holm=1.0; FR 0.857 vs 0.643 (McNemar p_Holm=1.0); W/T/L 9/2/3
* O3_gp_laya vs O2_ridge_hcode: **>** — n=14, ΔTTFF=-28.93 [-44.71, -13.5], p_Holm=0.0469; FR 0.857 vs 0.214 (McNemar p_Holm=0.0352); W/T/L 9/3/2
* O3_gp_laya vs B1_gp: **≈** — n=14, ΔTTFF=-11.5 [-28.64, 6.86], p_Holm=0.9434; FR 0.857 vs 0.571 (McNemar p_Holm=1.0); W/T/L 8/2/4
* O3_gp_laya vs B0g_gen_random: **≈** — n=14, ΔTTFF=0.93 [-15.93, 18.0], p_Holm=1.0; FR 0.857 vs 0.786 (McNemar p_Holm=1.0); W/T/L 6/1/7
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=14, ΔTTFF=-14.29 [-37.86, 10.5], p_Holm=1.0; FR 0.786 vs 0.643 (McNemar p_Holm=1.0); W/T/L 6/4/4
* O1_gp_hcode vs B1_gp: **≈** — n=15, ΔTTFF=4.13 [-9.6, 19.8], p_Holm=1.0; FR 0.6 vs 0.6 (McNemar p_Holm=1.0); W/T/L 6/3/6
* O1_gp_hcode vs B0g_gen_random: **≈** — n=15, ΔTTFF=15.4 [-1.07, 33.0], p_Holm=0.6841; FR 0.6 vs 0.8 (McNemar p_Holm=1.0); W/T/L 5/2/8
* B1_gp vs B0g_gen_random: **≈** — n=16, ΔTTFF=13.81 [-1.25, 29.13], p_Holm=0.6841; FR 0.562 vs 0.812 (McNemar p_Holm=1.0); W/T/L 3/2/11
* P1_gp_human vs B0g_gen_random: **≈** — n=16, ΔTTFF=-9.31 [-26.0, 6.94], p_Holm=0.9025; FR 0.875 vs 0.812 (McNemar p_Holm=1.0); W/T/L 8/1/7
* O3_gp_laya vs B3_llmfals: **≈** — n=7, ΔTTFF=61.57 [38.29, 80.71], p_Holm=0.2812; FR 0.857 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/6
* B1_gp vs B3_llmfals: **≈** — n=7, ΔTTFF=75.14 [46.0, 97.86], p_Holm=0.2812; FR 0.286 vs 1.0 (McNemar p_Holm=0.5625); W/T/L 1/0/6

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 > O1/O2 → Laya contribution; see decomposition ablations.
* Nothing beats B0g → **effect comes from the candidate generator**.

### AT6c
* P1_gp_human vs B1_gp: **≈** — n=13, ΔTTFF=-0.15 [-12.16, 10.0], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 6/1/6
* O3_gp_laya vs O1_gp_hcode: **≈** — n=11, ΔTTFF=8.36 [-13.64, 28.64], p_Holm=1.0; FR 0.818 vs 0.909 (McNemar p_Holm=1.0); W/T/L 3/1/7
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=11, ΔTTFF=-13.36 [-31.0, 3.18], p_Holm=0.3125; FR 0.818 vs 0.545 (McNemar p_Holm=1.0); W/T/L 6/3/2
* O3_gp_laya vs B1_gp: **≈** — n=11, ΔTTFF=7.91 [-7.18, 22.36], p_Holm=1.0; FR 0.818 vs 1.0 (McNemar p_Holm=1.0); W/T/L 3/1/7
* O3_gp_laya vs B0g_gen_random: **≈** — n=11, ΔTTFF=6.55 [-12.0, 22.91], p_Holm=1.0; FR 0.818 vs 0.818 (McNemar p_Holm=1.0); W/T/L 1/2/8
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=11, ΔTTFF=0.45 [-19.73, 20.55], p_Holm=1.0; FR 0.818 vs 0.909 (McNemar p_Holm=1.0); W/T/L 5/1/5
* O1_gp_hcode vs B1_gp: **≈** — n=12, ΔTTFF=-0.58 [-19.25, 17.5], p_Holm=1.0; FR 0.917 vs 1.0 (McNemar p_Holm=1.0); W/T/L 5/2/5
* O1_gp_hcode vs B0g_gen_random: **≈** — n=12, ΔTTFF=-3.67 [-23.09, 17.58], p_Holm=1.0; FR 0.917 vs 0.833 (McNemar p_Holm=1.0); W/T/L 7/1/4
* B1_gp vs B0g_gen_random: **≈** — n=13, ΔTTFF=-6.46 [-22.23, 8.92], p_Holm=1.0; FR 1.0 vs 0.846 (McNemar p_Holm=1.0); W/T/L 5/2/6
* P1_gp_human vs B0g_gen_random: **≈** — n=13, ΔTTFF=-6.62 [-23.38, 9.31], p_Holm=1.0; FR 1.0 vs 0.846 (McNemar p_Holm=1.0); W/T/L 6/1/6
* O3_gp_laya vs B3_llmfals: **≈** — n=7, ΔTTFF=57.57 [33.71, 81.01], p_Holm=0.1406; FR 0.714 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/7
* B1_gp vs B3_llmfals: **≈** — n=7, ΔTTFF=55.43 [40.71, 71.57], p_Holm=0.1406; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/7

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC4
* P1_gp_human vs B1_gp: **≈** — n=6, ΔTTFF=-4.5 [-13.5, 0.0], p_Holm=1.0; FR 0.167 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/5/0
* O3_gp_laya vs O1_gp_hcode: **≈** — n=6, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/6/0
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=6, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/6/0
* O3_gp_laya vs B1_gp: **≈** — n=6, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/6/0
* O3_gp_laya vs B0g_gen_random: **≈** — n=6, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/6/0
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=6, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/6/0
* O1_gp_hcode vs B1_gp: **≈** — n=6, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/6/0
* O1_gp_hcode vs B0g_gen_random: **≈** — n=6, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/6/0
* B1_gp vs B0g_gen_random: **≈** — n=6, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/6/0
* P1_gp_human vs B0g_gen_random: **≈** — n=6, ΔTTFF=-4.5 [-13.5, 0.0], p_Holm=1.0; FR 0.167 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/5/0
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC5
* P1_gp_human vs B1_gp: **≈** — n=19, ΔTTFF=0.68 [-9.47, 10.11], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 4/8/7
* O3_gp_laya vs O1_gp_hcode: **≈** — n=19, ΔTTFF=0.47 [-6.42, 7.11], p_Holm=1.0; FR 0.947 vs 1.0 (McNemar p_Holm=1.0); W/T/L 7/7/5
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=19, ΔTTFF=-2.95 [-12.63, 5.42], p_Holm=1.0; FR 0.947 vs 0.947 (McNemar p_Holm=1.0); W/T/L 6/8/5
* O3_gp_laya vs B1_gp: **≈** — n=19, ΔTTFF=1.0 [-3.05, 5.95], p_Holm=1.0; FR 0.947 vs 1.0 (McNemar p_Holm=1.0); W/T/L 6/8/5
* O3_gp_laya vs B0g_gen_random: **≈** — n=19, ΔTTFF=-0.26 [-5.89, 6.58], p_Holm=1.0; FR 0.947 vs 1.0 (McNemar p_Holm=1.0); W/T/L 9/7/3
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=19, ΔTTFF=-1.84 [-5.63, 1.79], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 8/7/4
* O1_gp_hcode vs B1_gp: **≈** — n=19, ΔTTFF=0.53 [-5.21, 5.95], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 5/7/7
* O1_gp_hcode vs B0g_gen_random: **≈** — n=19, ΔTTFF=-0.74 [-7.89, 6.26], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 5/9/5
* B1_gp vs B0g_gen_random: **≈** — n=19, ΔTTFF=-1.26 [-9.16, 6.26], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 7/8/4
* P1_gp_human vs B0g_gen_random: **≈** — n=19, ΔTTFF=-0.58 [-11.42, 11.05], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 7/7/5
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.
