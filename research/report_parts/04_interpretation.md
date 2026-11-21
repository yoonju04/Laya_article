## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)
'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).

### AT6b
* P1_gp_human vs B1_gp: **≈** — n=30, ΔTTFF=-15.63 [-26.27, -5.6], p_Holm=0.0581; FR 0.833 vs 0.6 (McNemar p_Holm=0.2617); W/T/L 15/5/10
* O3_gp_laya vs O1_gp_hcode: **≈** — n=30, ΔTTFF=-8.73 [-22.53, 5.47], p_Holm=0.69; FR 0.9 vs 0.667 (McNemar p_Holm=0.3271); W/T/L 18/3/9
* O3_gp_laya vs O2_ridge_hcode: **>** — n=30, ΔTTFF=-26.37 [-37.07, -16.23], p_Holm=0.0009; FR 0.9 vs 0.2 (McNemar p_Holm=0.0); W/T/L 22/5/3
* O3_gp_laya vs B1_gp: **≈** — n=30, ΔTTFF=-10.17 [-22.53, 2.5], p_Holm=0.4428; FR 0.9 vs 0.6 (McNemar p_Holm=0.1504); W/T/L 18/3/9
* O3_gp_laya vs B0g_gen_random: **≈** — n=30, ΔTTFF=-0.47 [-14.03, 13.27], p_Holm=0.9518; FR 0.9 vs 0.8 (McNemar p_Holm=1.0); W/T/L 15/2/13
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=30, ΔTTFF=-12.03 [-26.27, 2.2], p_Holm=0.69; FR 0.8 vs 0.667 (McNemar p_Holm=1.0); W/T/L 14/7/9
* O1_gp_hcode vs B1_gp: **≈** — n=30, ΔTTFF=-1.43 [-11.73, 9.3], p_Holm=0.8015; FR 0.667 vs 0.6 (McNemar p_Holm=0.7744); W/T/L 13/7/10
* O1_gp_hcode vs B0g_gen_random: **≈** — n=30, ΔTTFF=8.27 [-4.6, 21.5], p_Holm=0.908; FR 0.667 vs 0.8 (McNemar p_Holm=1.0); W/T/L 10/4/16
* B1_gp vs B0g_gen_random: **≈** — n=30, ΔTTFF=9.7 [-0.8, 20.5], p_Holm=0.465; FR 0.6 vs 0.8 (McNemar p_Holm=0.8978); W/T/L 7/4/19
* P1_gp_human vs B0g_gen_random: **≈** — n=30, ΔTTFF=-5.93 [-16.8, 4.47], p_Holm=0.908; FR 0.833 vs 0.8 (McNemar p_Holm=1.0); W/T/L 13/3/14
* O3_gp_laya vs B3_llmfals: **<** — n=19, ΔTTFF=58.58 [44.47, 72.11], p_Holm=0.0009; FR 0.895 vs 1.0 (McNemar p_Holm=0.5); W/T/L 1/0/18
* B1_gp vs B3_llmfals: **<** — n=19, ΔTTFF=70.53 [56.1, 83.16], p_Holm=0.0009; FR 0.579 vs 1.0 (McNemar p_Holm=0.0469); W/T/L 1/0/18

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 > O2 (ridge) only, O3 ≈ the other. Literal rule ('O3 > O1/O2') is met, so the decomposition ablations were run; but under the matched GP surrogate (O1) no Laya contribution is detected when O1 is the ≈ side — reported as **mixed / ambiguous** (rule wording 'O1/O2' did not fix this case).
* Nothing beats B0g → **effect comes from the candidate generator**.

### AT6c
* P1_gp_human vs B1_gp: **≈** — n=29, ΔTTFF=-7.31 [-18.93, 3.31], p_Holm=0.8798; FR 0.931 vs 0.828 (McNemar p_Holm=1.0); W/T/L 12/4/13
* O3_gp_laya vs O1_gp_hcode: **≈** — n=28, ΔTTFF=12.75 [-0.89, 25.07], p_Holm=0.2832; FR 0.893 vs 0.929 (McNemar p_Holm=1.0); W/T/L 6/3/19
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=28, ΔTTFF=-8.57 [-19.36, 2.82], p_Holm=0.621; FR 0.893 vs 0.607 (McNemar p_Holm=0.1289); W/T/L 14/5/9
* O3_gp_laya vs B1_gp: **≈** — n=28, ΔTTFF=-2.21 [-15.18, 10.29], p_Holm=1.0; FR 0.893 vs 0.821 (McNemar p_Holm=1.0); W/T/L 12/4/12
* O3_gp_laya vs B0g_gen_random: **≈** — n=28, ΔTTFF=-1.64 [-11.39, 7.57], p_Holm=1.0; FR 0.893 vs 0.893 (McNemar p_Holm=1.0); W/T/L 9/5/14
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=28, ΔTTFF=3.64 [-9.21, 16.5], p_Holm=0.5902; FR 0.893 vs 0.929 (McNemar p_Holm=1.0); W/T/L 9/4/15
* O1_gp_hcode vs B1_gp: **≈** — n=29, ΔTTFF=-14.0 [-27.03, -1.17], p_Holm=0.3117; FR 0.931 vs 0.828 (McNemar p_Holm=1.0); W/T/L 15/5/9
* O1_gp_hcode vs B0g_gen_random: **≈** — n=29, ΔTTFF=-12.1 [-24.79, 1.48], p_Holm=0.4233; FR 0.931 vs 0.897 (McNemar p_Holm=1.0); W/T/L 19/3/7
* B1_gp vs B0g_gen_random: **≈** — n=29, ΔTTFF=1.9 [-9.66, 13.41], p_Holm=1.0; FR 0.828 vs 0.897 (McNemar p_Holm=1.0); W/T/L 10/4/15
* P1_gp_human vs B0g_gen_random: **≈** — n=29, ΔTTFF=-5.41 [-15.97, 4.97], p_Holm=1.0; FR 0.931 vs 0.897 (McNemar p_Holm=1.0); W/T/L 15/3/11
* O3_gp_laya vs B3_llmfals: **<** — n=15, ΔTTFF=51.4 [35.73, 67.07], p_Holm=0.0011; FR 0.867 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/14
* B1_gp vs B3_llmfals: **<** — n=15, ΔTTFF=50.0 [35.2, 64.93], p_Holm=0.0011; FR 0.867 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/14

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC4
* P1_gp_human vs B1_gp: **≈** — n=17, ΔTTFF=-2.12 [-5.82, 0.0], p_Holm=1.0; FR 0.118 vs 0.0 (McNemar p_Holm=1.0); W/T/L 2/15/0
* O3_gp_laya vs O1_gp_hcode: **≈** — n=15, ΔTTFF=-1.53 [-4.6, 0.0], p_Holm=1.0; FR 0.067 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/14/0
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=15, ΔTTFF=-1.53 [-4.6, 0.0], p_Holm=1.0; FR 0.067 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/14/0
* O3_gp_laya vs B1_gp: **≈** — n=15, ΔTTFF=-1.53 [-4.6, 0.0], p_Holm=1.0; FR 0.067 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/14/0
* O3_gp_laya vs B0g_gen_random: **≈** — n=15, ΔTTFF=-1.53 [-4.6, 0.0], p_Holm=1.0; FR 0.067 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/14/0
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=15, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/15/0
* O1_gp_hcode vs B1_gp: **≈** — n=17, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/17/0
* O1_gp_hcode vs B0g_gen_random: **≈** — n=17, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/17/0
* B1_gp vs B0g_gen_random: **≈** — n=17, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/17/0
* P1_gp_human vs B0g_gen_random: **≈** — n=17, ΔTTFF=-2.12 [-5.82, 0.0], p_Holm=1.0; FR 0.118 vs 0.0 (McNemar p_Holm=1.0); W/T/L 2/15/0
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **≈** — n=2, ΔTTFF=28.5 [18.0, 39.0], p_Holm=1.0; FR 0.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/2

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
* O3_gp_laya vs B3_llmfals: **≈** — n=4, ΔTTFF=-13.75 [-37.25, 1.5], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 3/0/1
* B1_gp vs B3_llmfals: **≈** — n=4, ΔTTFF=-11.25 [-35.75, 6.5], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/0/2

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.
