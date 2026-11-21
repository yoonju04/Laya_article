## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)
'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).

### AT6b
* P1_gp_human vs B1_gp: **≈** — n=19, ΔTTFF=-18.37 [-33.16, -4.16], p_Holm=0.226; FR 0.789 vs 0.526 (McNemar p_Holm=0.7188); W/T/L 9/3/7
* O3_gp_laya vs O1_gp_hcode: **≈** — n=18, ΔTTFF=-15.11 [-30.39, 1.83], p_Holm=0.6377; FR 0.889 vs 0.556 (McNemar p_Holm=0.5625); W/T/L 12/2/4
* O3_gp_laya vs O2_ridge_hcode: **>** — n=18, ΔTTFF=-28.56 [-41.17, -16.0], p_Holm=0.0023; FR 0.889 vs 0.167 (McNemar p_Holm=0.0022); W/T/L 13/3/2
* O3_gp_laya vs B1_gp: **≈** — n=18, ΔTTFF=-12.83 [-26.5, 2.0], p_Holm=0.5277; FR 0.889 vs 0.5 (McNemar p_Holm=0.3516); W/T/L 11/2/5
* O3_gp_laya vs B0g_gen_random: **≈** — n=18, ΔTTFF=0.11 [-13.78, 14.28], p_Holm=1.0; FR 0.889 vs 0.778 (McNemar p_Holm=1.0); W/T/L 8/1/9
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=18, ΔTTFF=-16.11 [-36.17, 4.67], p_Holm=0.77; FR 0.722 vs 0.556 (McNemar p_Holm=1.0); W/T/L 8/5/5
* O1_gp_hcode vs B1_gp: **≈** — n=19, ΔTTFF=-0.79 [-13.42, 13.21], p_Holm=1.0; FR 0.579 vs 0.526 (McNemar p_Holm=1.0); W/T/L 8/5/6
* O1_gp_hcode vs B0g_gen_random: **≈** — n=19, ΔTTFF=10.68 [-6.11, 27.26], p_Holm=1.0; FR 0.579 vs 0.789 (McNemar p_Holm=1.0); W/T/L 7/3/9
* B1_gp vs B0g_gen_random: **≈** — n=20, ΔTTFF=12.1 [-0.8, 25.1], p_Holm=0.5277; FR 0.5 vs 0.8 (McNemar p_Holm=0.6562); W/T/L 4/3/13
* P1_gp_human vs B0g_gen_random: **≈** — n=19, ΔTTFF=-6.89 [-21.47, 7.11], p_Holm=1.0; FR 0.789 vs 0.789 (McNemar p_Holm=1.0); W/T/L 8/2/9
* O3_gp_laya vs B3_llmfals: **<** — n=10, ΔTTFF=57.3 [38.4, 73.8], p_Holm=0.0352; FR 0.9 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/9
* B1_gp vs B3_llmfals: **<** — n=10, ΔTTFF=74.9 [53.8, 91.8], p_Holm=0.0352; FR 0.5 vs 1.0 (McNemar p_Holm=0.375); W/T/L 1/0/9

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 > O1/O2 → Laya contribution; see decomposition ablations.
* Nothing beats B0g → **effect comes from the candidate generator**.

### AT6c
* P1_gp_human vs B1_gp: **≈** — n=16, ΔTTFF=-2.19 [-15.25, 8.88], p_Holm=1.0; FR 1.0 vs 0.938 (McNemar p_Holm=1.0); W/T/L 7/1/8
* O3_gp_laya vs O1_gp_hcode: **≈** — n=15, ΔTTFF=14.93 [-3.27, 31.13], p_Holm=0.6158; FR 0.867 vs 0.933 (McNemar p_Holm=1.0); W/T/L 3/1/11
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=15, ΔTTFF=-6.73 [-22.6, 9.07], p_Holm=0.4438; FR 0.867 vs 0.6 (McNemar p_Holm=0.625); W/T/L 7/3/5
* O3_gp_laya vs B1_gp: **≈** — n=15, ΔTTFF=9.8 [-3.73, 22.87], p_Holm=0.9277; FR 0.867 vs 0.933 (McNemar p_Holm=1.0); W/T/L 4/1/10
* O3_gp_laya vs B0g_gen_random: **≈** — n=15, ΔTTFF=7.4 [-7.47, 20.07], p_Holm=1.0; FR 0.867 vs 0.867 (McNemar p_Holm=1.0); W/T/L 2/2/11
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=15, ΔTTFF=1.6 [-14.73, 18.27], p_Holm=1.0; FR 0.867 vs 0.933 (McNemar p_Holm=1.0); W/T/L 6/1/8
* O1_gp_hcode vs B1_gp: **≈** — n=16, ΔTTFF=-4.25 [-21.63, 12.5], p_Holm=1.0; FR 0.938 vs 0.938 (McNemar p_Holm=1.0); W/T/L 7/2/7
* O1_gp_hcode vs B0g_gen_random: **≈** — n=16, ΔTTFF=-8.06 [-24.88, 10.0], p_Holm=1.0; FR 0.938 vs 0.875 (McNemar p_Holm=1.0); W/T/L 10/1/5
* B1_gp vs B0g_gen_random: **≈** — n=17, ΔTTFF=-6.53 [-21.24, 8.12], p_Holm=1.0; FR 0.941 vs 0.824 (McNemar p_Holm=1.0); W/T/L 7/2/8
* P1_gp_human vs B0g_gen_random: **≈** — n=16, ΔTTFF=-6.0 [-20.12, 7.06], p_Holm=1.0; FR 1.0 vs 0.875 (McNemar p_Holm=1.0); W/T/L 8/1/7
* O3_gp_laya vs B3_llmfals: **≈** — n=7, ΔTTFF=57.57 [33.71, 81.01], p_Holm=0.1406; FR 0.714 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/7
* B1_gp vs B3_llmfals: **≈** — n=7, ΔTTFF=55.43 [40.71, 71.57], p_Holm=0.1406; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/7

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC4
* P1_gp_human vs B1_gp: **≈** — n=8, ΔTTFF=-3.38 [-10.12, 0.0], p_Holm=1.0; FR 0.125 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/7/0
* O3_gp_laya vs O1_gp_hcode: **≈** — n=8, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/8/0
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=8, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/8/0
* O3_gp_laya vs B1_gp: **≈** — n=8, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/8/0
* O3_gp_laya vs B0g_gen_random: **≈** — n=8, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/8/0
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=8, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/8/0
* O1_gp_hcode vs B1_gp: **≈** — n=8, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/8/0
* O1_gp_hcode vs B0g_gen_random: **≈** — n=8, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/8/0
* B1_gp vs B0g_gen_random: **≈** — n=8, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/8/0
* P1_gp_human vs B0g_gen_random: **≈** — n=8, ΔTTFF=-3.38 [-10.12, 0.0], p_Holm=1.0; FR 0.125 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/7/0
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC5
* P1_gp_human vs B1_gp: **≈** — n=24, ΔTTFF=4.25 [-4.58, 12.88], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 4/9/11
* O3_gp_laya vs O1_gp_hcode: **≈** — n=24, ΔTTFF=0.54 [-7.21, 7.88], p_Holm=1.0; FR 0.958 vs 1.0 (McNemar p_Holm=1.0); W/T/L 9/8/7
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=24, ΔTTFF=-0.25 [-8.92, 7.71], p_Holm=1.0; FR 0.958 vs 0.958 (McNemar p_Holm=1.0); W/T/L 8/9/7
* O3_gp_laya vs B1_gp: **≈** — n=24, ΔTTFF=3.08 [-1.33, 8.04], p_Holm=1.0; FR 0.958 vs 1.0 (McNemar p_Holm=1.0); W/T/L 7/9/8
* O3_gp_laya vs B0g_gen_random: **≈** — n=24, ΔTTFF=2.71 [-2.79, 8.92], p_Holm=1.0; FR 0.958 vs 1.0 (McNemar p_Holm=1.0); W/T/L 9/9/6
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=24, ΔTTFF=-3.67 [-8.92, 0.71], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 11/8/5
* O1_gp_hcode vs B1_gp: **≈** — n=24, ΔTTFF=2.54 [-3.58, 9.54], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 7/8/9
* O1_gp_hcode vs B0g_gen_random: **≈** — n=24, ΔTTFF=2.17 [-5.25, 10.88], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 6/10/8
* B1_gp vs B0g_gen_random: **≈** — n=24, ΔTTFF=-0.38 [-6.75, 5.83], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 8/9/7
* P1_gp_human vs B0g_gen_random: **≈** — n=24, ΔTTFF=3.88 [-6.21, 14.46], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 7/8/9
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.
