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
* O3_gp_laya vs B3_llmfals: **<** — n=24, ΔTTFF=57.5 [44.75, 69.71], p_Holm=0.0; FR 0.917 vs 1.0 (McNemar p_Holm=0.5); W/T/L 2/0/22
* B1_gp vs B3_llmfals: **<** — n=24, ΔTTFF=69.46 [56.21, 81.33], p_Holm=0.0; FR 0.583 vs 1.0 (McNemar p_Holm=0.0117); W/T/L 2/0/22

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 > O2 (ridge) only, O3 ≈ the other. Literal rule ('O3 > O1/O2') is met, so the decomposition ablations were run; but under the matched GP surrogate (O1) no Laya contribution is detected when O1 is the ≈ side — reported as **mixed / ambiguous** (rule wording 'O1/O2' did not fix this case).
* Nothing beats B0g → **effect comes from the candidate generator**.

### AT6c
* P1_gp_human vs B1_gp: **≈** — n=30, ΔTTFF=-7.07 [-17.83, 3.17], p_Holm=0.8778; FR 0.933 vs 0.833 (McNemar p_Holm=1.0); W/T/L 12/5/13
* O3_gp_laya vs O1_gp_hcode: **≈** — n=30, ΔTTFF=10.87 [-1.7, 22.87], p_Holm=0.3348; FR 0.9 vs 0.933 (McNemar p_Holm=1.0); W/T/L 7/4/19
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=30, ΔTTFF=-8.03 [-18.67, 2.57], p_Holm=0.5098; FR 0.9 vs 0.633 (McNemar p_Holm=0.1504); W/T/L 15/6/9
* O3_gp_laya vs B1_gp: **≈** — n=30, ΔTTFF=-2.67 [-14.63, 9.1], p_Holm=1.0; FR 0.9 vs 0.833 (McNemar p_Holm=1.0); W/T/L 13/5/12
* O3_gp_laya vs B0g_gen_random: **≈** — n=30, ΔTTFF=-0.83 [-10.17, 8.07], p_Holm=1.0; FR 0.9 vs 0.9 (McNemar p_Holm=1.0); W/T/L 9/6/15
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=30, ΔTTFF=2.07 [-10.1, 14.2], p_Holm=0.7502; FR 0.9 vs 0.933 (McNemar p_Holm=1.0); W/T/L 10/5/15
* O1_gp_hcode vs B1_gp: **≈** — n=30, ΔTTFF=-13.53 [-26.17, -1.17], p_Holm=0.282; FR 0.933 vs 0.833 (McNemar p_Holm=1.0); W/T/L 15/6/9
* O1_gp_hcode vs B0g_gen_random: **≈** — n=30, ΔTTFF=-11.7 [-23.97, 0.77], p_Holm=0.4185; FR 0.933 vs 0.9 (McNemar p_Holm=1.0); W/T/L 19/4/7
* B1_gp vs B0g_gen_random: **≈** — n=30, ΔTTFF=1.83 [-9.37, 12.9], p_Holm=1.0; FR 0.833 vs 0.9 (McNemar p_Holm=1.0); W/T/L 10/5/15
* P1_gp_human vs B0g_gen_random: **≈** — n=30, ΔTTFF=-5.23 [-15.33, 4.53], p_Holm=0.9701; FR 0.933 vs 0.9 (McNemar p_Holm=1.0); W/T/L 15/4/11
* O3_gp_laya vs B3_llmfals: **<** — n=24, ΔTTFF=49.96 [37.75, 62.25], p_Holm=0.0; FR 0.875 vs 1.0 (McNemar p_Holm=1.0); W/T/L 2/0/22
* B1_gp vs B3_llmfals: **<** — n=24, ΔTTFF=55.96 [43.71, 68.04], p_Holm=0.0; FR 0.833 vs 1.0 (McNemar p_Holm=0.75); W/T/L 2/0/22

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC4
* P1_gp_human vs B1_gp: **≈** — n=30, ΔTTFF=-1.03 [-5.6, 3.43], p_Holm=1.0; FR 0.1 vs 0.033 (McNemar p_Holm=1.0); W/T/L 3/26/1
* O3_gp_laya vs O1_gp_hcode: **≈** — n=30, ΔTTFF=-0.77 [-2.3, 0.0], p_Holm=1.0; FR 0.033 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/29/0
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=30, ΔTTFF=-0.73 [-2.3, 0.1], p_Holm=1.0; FR 0.033 vs 0.033 (McNemar p_Holm=1.0); W/T/L 1/28/1
* O3_gp_laya vs B1_gp: **≈** — n=30, ΔTTFF=0.87 [-2.3, 4.9], p_Holm=1.0; FR 0.033 vs 0.033 (McNemar p_Holm=1.0); W/T/L 1/28/1
* O3_gp_laya vs B0g_gen_random: **≈** — n=30, ΔTTFF=-0.77 [-2.3, 0.0], p_Holm=1.0; FR 0.033 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/29/0
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=30, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/30/0
* O1_gp_hcode vs B1_gp: **≈** — n=30, ΔTTFF=1.63 [0.0, 4.9], p_Holm=1.0; FR 0.0 vs 0.033 (McNemar p_Holm=1.0); W/T/L 0/29/1
* O1_gp_hcode vs B0g_gen_random: **≈** — n=30, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/30/0
* B1_gp vs B0g_gen_random: **≈** — n=30, ΔTTFF=-1.63 [-4.9, 0.0], p_Holm=1.0; FR 0.033 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/29/0
* P1_gp_human vs B0g_gen_random: **≈** — n=30, ΔTTFF=-2.67 [-6.5, 0.0], p_Holm=1.0; FR 0.1 vs 0.0 (McNemar p_Holm=1.0); W/T/L 3/27/0
* O3_gp_laya vs B3_llmfals: **≈** — n=3, ΔTTFF=27.0 [18.0, 39.0], p_Holm=1.0; FR 0.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/3
* B1_gp vs B3_llmfals: **≈** — n=3, ΔTTFF=27.0 [18.0, 39.0], p_Holm=1.0; FR 0.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/3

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
* O3_gp_laya vs B3_llmfals: **≈** — n=6, ΔTTFF=2.33 [-28.83, 44.5], p_Holm=1.0; FR 0.833 vs 1.0 (McNemar p_Holm=1.0); W/T/L 4/0/2
* B1_gp vs B3_llmfals: **≈** — n=6, ΔTTFF=2.83 [-27.17, 42.02], p_Holm=1.0; FR 1.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 3/0/3

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.
