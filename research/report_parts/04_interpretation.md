## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)
'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).

### AT6b
* P1_gp_human vs B1_gp: **≈** — n=28, ΔTTFF=-15.86 [-27.36, -4.89], p_Holm=0.0766; FR 0.857 vs 0.607 (McNemar p_Holm=0.27); W/T/L 14/4/10
* O3_gp_laya vs O1_gp_hcode: **≈** — n=28, ΔTTFF=-10.39 [-24.47, 4.57], p_Holm=0.742; FR 0.893 vs 0.643 (McNemar p_Holm=0.3271); W/T/L 17/3/8
* O3_gp_laya vs O2_ridge_hcode: **>** — n=28, ΔTTFF=-26.75 [-38.25, -16.07], p_Holm=0.0005; FR 0.893 vs 0.214 (McNemar p_Holm=0.0); W/T/L 20/5/3
* O3_gp_laya vs B1_gp: **≈** — n=28, ΔTTFF=-10.25 [-23.39, 3.36], p_Holm=0.4611; FR 0.893 vs 0.607 (McNemar p_Holm=0.27); W/T/L 16/3/9
* O3_gp_laya vs B0g_gen_random: **≈** — n=28, ΔTTFF=0.75 [-13.25, 15.29], p_Holm=1.0; FR 0.893 vs 0.821 (McNemar p_Holm=1.0); W/T/L 13/2/13
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=28, ΔTTFF=-13.64 [-28.61, 1.57], p_Holm=0.5646; FR 0.786 vs 0.643 (McNemar p_Holm=0.6875); W/T/L 13/7/8
* O1_gp_hcode vs B1_gp: **≈** — n=28, ΔTTFF=0.14 [-10.57, 11.25], p_Holm=0.9839; FR 0.643 vs 0.607 (McNemar p_Holm=1.0); W/T/L 11/7/10
* O1_gp_hcode vs B0g_gen_random: **≈** — n=28, ΔTTFF=11.14 [-1.68, 23.86], p_Holm=0.4304; FR 0.643 vs 0.821 (McNemar p_Holm=1.0); W/T/L 9/4/15
* B1_gp vs B0g_gen_random: **≈** — n=28, ΔTTFF=11.0 [-0.14, 22.18], p_Holm=0.3375; FR 0.607 vs 0.821 (McNemar p_Holm=0.876); W/T/L 6/4/18
* P1_gp_human vs B0g_gen_random: **≈** — n=28, ΔTTFF=-4.86 [-15.96, 5.75], p_Holm=1.0; FR 0.857 vs 0.821 (McNemar p_Holm=1.0); W/T/L 12/3/13
* O3_gp_laya vs B3_llmfals: **<** — n=15, ΔTTFF=61.8 [45.87, 76.07], p_Holm=0.0011; FR 0.933 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/14
* B1_gp vs B3_llmfals: **<** — n=15, ΔTTFF=73.4 [56.33, 87.67], p_Holm=0.0011; FR 0.533 vs 1.0 (McNemar p_Holm=0.0938); W/T/L 1/0/14

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 > O1/O2 → Laya contribution; see decomposition ablations.
* Nothing beats B0g → **effect comes from the candidate generator**.

### AT6c
* P1_gp_human vs B1_gp: **≈** — n=26, ΔTTFF=-9.0 [-21.88, 2.62], p_Holm=0.6988; FR 0.962 vs 0.808 (McNemar p_Holm=0.875); W/T/L 12/3/11
* O3_gp_laya vs O1_gp_hcode: **≈** — n=24, ΔTTFF=9.62 [-5.0, 23.33], p_Holm=0.6278; FR 0.875 vs 0.917 (McNemar p_Holm=1.0); W/T/L 6/2/16
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=24, ΔTTFF=-7.75 [-20.33, 4.75], p_Holm=0.7664; FR 0.875 vs 0.625 (McNemar p_Holm=0.3271); W/T/L 12/4/8
* O3_gp_laya vs B1_gp: **≈** — n=24, ΔTTFF=-0.33 [-14.88, 13.67], p_Holm=1.0; FR 0.875 vs 0.833 (McNemar p_Holm=1.0); W/T/L 9/3/12
* O3_gp_laya vs B0g_gen_random: **≈** — n=24, ΔTTFF=-1.54 [-12.33, 8.96], p_Holm=1.0; FR 0.875 vs 0.875 (McNemar p_Holm=1.0); W/T/L 8/4/12
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=24, ΔTTFF=-1.92 [-15.21, 10.83], p_Holm=0.7903; FR 0.917 vs 0.917 (McNemar p_Holm=1.0); W/T/L 9/3/12
* O1_gp_hcode vs B1_gp: **≈** — n=26, ΔTTFF=-13.77 [-27.77, -0.23], p_Holm=0.4269; FR 0.923 vs 0.808 (McNemar p_Holm=1.0); W/T/L 14/4/8
* O1_gp_hcode vs B0g_gen_random: **≈** — n=26, ΔTTFF=-13.35 [-25.96, -0.27], p_Holm=0.3247; FR 0.923 vs 0.885 (McNemar p_Holm=1.0); W/T/L 18/2/6
* B1_gp vs B0g_gen_random: **≈** — n=26, ΔTTFF=0.42 [-12.0, 13.12], p_Holm=1.0; FR 0.808 vs 0.885 (McNemar p_Holm=1.0); W/T/L 10/3/13
* P1_gp_human vs B0g_gen_random: **≈** — n=26, ΔTTFF=-8.58 [-18.92, 1.58], p_Holm=0.5086; FR 0.962 vs 0.885 (McNemar p_Holm=1.0); W/T/L 15/2/9
* O3_gp_laya vs B3_llmfals: **<** — n=13, ΔTTFF=54.62 [37.23, 71.46], p_Holm=0.0022; FR 0.846 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/12
* B1_gp vs B3_llmfals: **<** — n=14, ΔTTFF=53.07 [38.29, 67.93], p_Holm=0.0022; FR 0.857 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/13

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC4
* P1_gp_human vs B1_gp: **≈** — n=13, ΔTTFF=-2.77 [-7.62, 0.0], p_Holm=1.0; FR 0.154 vs 0.0 (McNemar p_Holm=1.0); W/T/L 2/11/0
* O3_gp_laya vs O1_gp_hcode: **≈** — n=12, ΔTTFF=-1.92 [-5.75, 0.0], p_Holm=1.0; FR 0.083 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/11/0
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=12, ΔTTFF=-1.92 [-5.75, 0.0], p_Holm=1.0; FR 0.083 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/11/0
* O3_gp_laya vs B1_gp: **≈** — n=12, ΔTTFF=-1.92 [-5.75, 0.0], p_Holm=1.0; FR 0.083 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/11/0
* O3_gp_laya vs B0g_gen_random: **≈** — n=12, ΔTTFF=-1.92 [-5.75, 0.0], p_Holm=1.0; FR 0.083 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/11/0
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=12, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/12/0
* O1_gp_hcode vs B1_gp: **≈** — n=12, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/12/0
* O1_gp_hcode vs B0g_gen_random: **≈** — n=12, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/12/0
* B1_gp vs B0g_gen_random: **≈** — n=13, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/13/0
* P1_gp_human vs B0g_gen_random: **≈** — n=13, ΔTTFF=-2.77 [-7.62, 0.0], p_Holm=1.0; FR 0.154 vs 0.0 (McNemar p_Holm=1.0); W/T/L 2/11/0
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC5
* P1_gp_human vs B1_gp: **≈** — n=30, ΔTTFF=5.63 [-1.87, 12.87], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 4/11/15
* O3_gp_laya vs O1_gp_hcode: **≈** — n=30, ΔTTFF=0.37 [-6.0, 6.17], p_Holm=1.0; FR 0.967 vs 1.0 (McNemar p_Holm=1.0); W/T/L 11/11/8
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=30, ΔTTFF=-1.37 [-8.83, 5.5], p_Holm=1.0; FR 0.967 vs 0.967 (McNemar p_Holm=1.0); W/T/L 11/11/8
* O3_gp_laya vs B1_gp: **≈** — n=30, ΔTTFF=3.13 [-0.53, 7.17], p_Holm=1.0; FR 0.967 vs 1.0 (McNemar p_Holm=1.0); W/T/L 7/13/10
* O3_gp_laya vs B0g_gen_random: **≈** — n=30, ΔTTFF=1.5 [-3.13, 6.57], p_Holm=1.0; FR 0.967 vs 1.0 (McNemar p_Holm=1.0); W/T/L 12/11/7
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=30, ΔTTFF=-2.0 [-6.8, 2.6], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 12/11/7
* O1_gp_hcode vs B1_gp: **≈** — n=30, ΔTTFF=2.77 [-2.47, 8.73], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 8/11/11
* O1_gp_hcode vs B0g_gen_random: **≈** — n=30, ΔTTFF=1.13 [-4.93, 8.17], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 8/12/10
* B1_gp vs B0g_gen_random: **≈** — n=30, ΔTTFF=-1.63 [-7.17, 3.57], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 11/11/8
* P1_gp_human vs B0g_gen_random: **≈** — n=30, ΔTTFF=4.0 [-4.5, 12.93], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 8/10/12
* O3_gp_laya vs B3_llmfals: **≈** — n=3, ΔTTFF=-17.67 [-49.0, 5.0], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/0/1
* B1_gp vs B3_llmfals: **≈** — n=3, ΔTTFF=-18.0 [-49.0, 4.0], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/0/1

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.
