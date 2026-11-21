# Final report — LLM/Laya code hints for surrogate-based CPS falsification (v2-final)

_Generated 2026-11-21 06:53 PST by `experiments/sf/report_v2.py`; observed results only. Sections marked IN PROGRESS had not finished when this file was generated._

## Summary (IN PROGRESS — updated as campaigns finish)

See the main table and the mechanically applied interpretation below. Headline observations so far are written at the
end of the run; until then this section is intentionally empty to avoid claims ahead of data.

## Setup (details: `research/experiment_protocol.md` v2-final, frozen at 787eb54; deviations §14)

* **Benchmarks** (ARCH-COMP FALS Instance 1, LLM-Falsifier/Ψ-TaLiRo parameterisation, `research/benchmark_verification.md`):
  main AT6b, AT6c, CC5, CC4; F16 smoke only; AT1/AT51/AT54/CC1 = v1 pilot data (not re-run in v2).
* **Candidate generator** (all surrogate arms, B0g): shared 12-point Sobol initial design; per round 192 Sobol + 64
  extreme/corner/hold-segment samples + 256 trust-region samples around the incumbent; batch 12; budget 100.
* **Hint families**: H-human (P1; AT: v1 shift-schedule distances, CC: leader-car model from the Car-1 chart);
  H-code (gpt-5-mini reads the full mechanical model rendering + spec once per spec, 8 functions, sandbox-validated);
  H-spec (same without code); H-laya (10 generic templates whose blanks X/θ/W Laya fills by multiple choice from
  mechanically parsed options) + Laya importance over the merged list → GP ARD log-lengthscale prior / Bayesian-ridge
  prior variances (no multiplicative weights).
* **Arms**: B0 random, B0g random-among-generated, B1 GP, B2 BayesianRidge, B3 LLM-Falsifier (official LLMGB, gpt-5-mini,
  effort high; own inputs), P1 GP+H-human, O1 GP+H-code (CAAFE-style), O2 Ridge+H-code, **O3 GP+Laya (proposed)**, O4
  GP+H-code+Laya.
* **Laya**: laya 0.4.17, Router "multilingual" (laya-rl-agent), 1024-token checkpoint context; code split into
  sections; 0 truncated calls (audited per call).

## Gate (stage 2; new candidates, 200 sims/spec; pass = max|ρ_s| ≥ 0.3 and permutation p < 0.05)


| spec | family | n_features | max_abs_spearman | signed | best_feature | perm_p | gate_pass | flat | rho_unique | falsifying |
|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | H-human | 4 | 0.7101 | 0.7101 | df_down21 | 0.0005 | True | False | 179 | 0 |
| AT6b | H-code | 8 | 0.6567 | 0.6567 | max_throttle_0_8 | 0.0005 | True | False | 179 | 0 |
| AT6b | H-laya | 6 | 0.8555 | 0.8555 | tpl_max_value_throttle_0_30 | 0.0005 | True | False | 179 | 0 |
| AT6b | H-laya-score | 1 | 0.4513 | -0.4513 | s_laya | 0.0005 | True | False | 179 | 0 |
| AT6c | H-human | 4 | 0.7101 | 0.7101 | df_down21 | 0.0005 | True | False | 179 | 0 |
| AT6c | H-code | 8 | 0.8532 | 0.8532 | max_throttle_0_20 | 0.0005 | True | False | 179 | 0 |
| AT6c | H-laya | 8 | 0.8547 | 0.8547 | tpl_max_value_throttle_0_30 | 0.0005 | True | False | 179 | 0 |
| AT6c | H-laya-score | 1 | 0.7106 | -0.7106 | s_laya | 0.0005 | True | False | 179 | 0 |
| CC5 | H-human | 4 | 0.4941 | -0.4941 | lead_v_mean_0_50 | 0.0005 | True | False | 185 | 5 |
| CC5 | H-code | 8 | 0.5378 | -0.5378 | late_brake_energy_5_25 | 0.0005 | True | False | 185 | 5 |
| CC5 | H-laya | 10 | 0.1751 | -0.1751 | tpl_max_rate_throttle_0_72 | 0.0785 | False | False | 185 | 5 |
| CC5 | H-laya-score | 1 | 0.3087 | -0.3087 | s_laya | 0.0005 | True | False | 185 | 5 |
| CC4 | H-human | 4 | 0.5391 | -0.5391 | lead_v_mean_0_50 | 0.0005 | True | False | 186 | 0 |
| CC4 | H-code | 8 | 0.4412 | -0.4412 | mean_brake_first_30s | 0.0005 | True | False | 186 | 0 |
| CC4 | H-laya | 10 | 0.3211 | 0.3211 | tpl_longest_above_throttle_0.82_0_65 | 0.0005 | True | False | 186 | 0 |
| CC4 | H-laya-score | 1 | 0.2946 | -0.2946 | s_laya | 0.0005 | False | False | 186 | 0 |


Notes. All four main specs are non-flat (≥ 179 distinct robustness values out of 200) and H-human passes on all of
them, so none is excluded from hint-method ranking. On AT6b/AT6c the gate correlations are **positive** (more throttle →
larger robustness) because the implication's antecedent (□[0,30] rpm < 3000) dominates the robustness value:
high-throttle inputs push rpm above 3000 and make the requirement vacuously true by a large margin. A violation needs
rpm to stay below 3000 while speed exceeds 50 (65) mph within 8 (20) s, i.e. a narrow region; a strong rank correlation
therefore indicates signal for the surrogate, not that the hint points toward the violation. H-laya fails the gate on
CC5 (max|ρ_s| = 0.175, p = 0.079); the Laya score passes on AT6b, AT6c and CC5 and fails narrowly on CC4 (0.295).


## Laya fill-in accuracy vs code ground truth


| spec | slot | n_scored | n_na | accuracy | chance |
|---|---|---|---|---|---|
| AT1 | X | 10 | 0 | 0.8 | 0.4 |
| AT1 | theta | 1 | 2 | 1.0 | 0.167 |
| AT1 | W | 10 | 0 | 0.6 | 0.2 |
| AT51 | X | 10 | 0 | 0.7 | 0.4 |
| AT51 | theta | 1 | 1 | 0.0 | 0.167 |
| AT51 | W | 10 | 0 | 0.7 | 0.4 |
| AT54 | X | 10 | 0 | 0.8 | 0.4 |
| AT54 | theta | 3 | 0 | 0.0 | 0.167 |
| AT54 | W | 10 | 0 | 1.0 | 0.4 |
| AT6b | X | 10 | 0 | 0.6 | 0.4 |
| AT6b | theta | 2 | 1 | 1.0 | 0.167 |
| AT6b | W | 10 | 0 | 0.4 | 0.4 |
| AT6c | X | 10 | 0 | 0.8 | 0.4 |
| AT6c | theta | 3 | 0 | 0.0 | 0.167 |
| AT6c | W | 10 | 0 | 0.9 | 0.4 |
| CC1 | X | 10 | 0 | 1.0 | 0.4 |
| CC1 | theta | 0 | 4 |  |  |
| CC1 | W | 10 | 0 | 0.1 | 0.25 |
| CC4 | X | 10 | 0 | 1.0 | 0.4 |
| CC4 | theta | 0 | 4 |  |  |
| CC4 | W | 10 | 0 | 1.0 | 0.6 |
| CC5 | X | 10 | 0 | 1.0 | 0.4 |
| CC5 | theta | 0 | 4 |  |  |
| CC5 | W | 10 | 0 | 0.9 | 0.667 |
| ALL | X | 80 | 0 | 0.838 | 0.4 |
| ALL | theta | 10 | 16 | 0.3 | 0.167 |
| ALL | W | 80 | 0 | 0.7 | 0.415 |


## Pilot (AT6b, AT6c; seeds 1–3; budget 100)


| property | method | n | FR@25 | FR@50 | FR@100 | FR@100_lo | FR@100_hi | TTFF_median | best_rho@100_median | llm_cost_usd_est |
|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | B0_random | 3 | 0.0 | 0.0 | 0.333 | 0.061 | 0.792 | >100 | 0.99908 | 0.0 |
| AT6b | B0g_gen_random | 3 | 0.333 | 1.0 | 1.0 | 0.438 | 1.0 | 32.0 | -0.60838 | 0.0 |
| AT6b | B1_gp | 3 | 0.333 | 0.333 | 1.0 | 0.438 | 1.0 | 70.0 | -1.8204 | 0.0 |
| AT6b | O1_gp_hcode | 3 | 0.0 | 0.333 | 0.667 | 0.208 | 0.939 | 61.0 | -2.80221 | 0.0 |
| AT6b | O3_gp_laya | 3 | 0.333 | 0.333 | 1.0 | 0.438 | 1.0 | 95.0 | -0.57407 | 0.0 |
| AT6b | P1_gp_human | 3 | 0.333 | 0.667 | 1.0 | 0.438 | 1.0 | 30.0 | -1.27113 | 0.0 |
| AT6c | B0_random | 3 | 0.333 | 0.333 | 0.667 | 0.208 | 0.939 | 89.0 | -1.29865 | 0.0 |
| AT6c | B0g_gen_random | 3 | 0.333 | 0.667 | 1.0 | 0.438 | 1.0 | 41.0 | -1.41442 | 0.0 |
| AT6c | B1_gp | 3 | 0.333 | 0.667 | 0.667 | 0.208 | 0.939 | 45.0 | -1.21967 | 0.0 |
| AT6c | O1_gp_hcode | 3 | 0.333 | 1.0 | 1.0 | 0.438 | 1.0 | 37.0 | -1.29865 | 0.0 |
| AT6c | O3_gp_laya | 3 | 0.333 | 0.333 | 1.0 | 0.438 | 1.0 | 57.0 | -1.93473 | 0.0 |
| AT6c | P1_gp_human | 3 | 0.333 | 1.0 | 1.0 | 0.438 | 1.0 | 38.0 | -1.29865 | 0.0 |


## Main comparison (budget 100; checkpoints 10/25/50/75/100)


| property | method | n | FR@10 | FR@25 | FR@50 | FR@75 | FR@100 | FR@100_lo | FR@100_hi | TTFF_median | TTFF_mean_falsified | best_rho@50_median | best_rho@100_median | wall_s_mean | llm_cost_usd_est |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | B0_random | 29 | 0.069 | 0.138 | 0.241 | 0.276 | 0.345 | 0.199 | 0.527 | >100 | 37.5 | 4.62277 | 1.05614 | 75.8 | 0.0 |
| AT6b | B0g_gen_random | 28 | 0.071 | 0.179 | 0.429 | 0.607 | 0.821 | 0.644 | 0.921 | 68.0 | 50.7 | 2.78684 | -0.48892 | 55.9 | 0.0 |
| AT6b | B1_gp | 28 | 0.071 | 0.143 | 0.25 | 0.5 | 0.607 | 0.424 | 0.764 | 77.0 | 51.1 | 1.61748 | -0.33214 | 69.0 | 0.0 |
| AT6b | B2_ridge | 28 | 0.071 | 0.107 | 0.25 | 0.25 | 0.321 | 0.179 | 0.507 | >100 | 39.9 | 4.63997 | 3.85039 | 75.1 | 0.0 |
| AT6b | B3_llmfals | 15 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.796 | 1.0 | 4.0 | 4.3 | -5.15575 | -5.15575 | 256.2 | 0.753 |
| AT6b | O1_gp_hcode | 28 | 0.071 | 0.143 | 0.214 | 0.5 | 0.643 | 0.458 | 0.793 | 76.0 | 54.1 | 4.02676 | -0.88574 | 76.6 | 0.0 |
| AT6b | O2_ridge_hcode | 28 | 0.071 | 0.107 | 0.107 | 0.179 | 0.214 | 0.102 | 0.395 | >100 | 36.5 | 8.57329 | 4.63997 | 86.7 | 0.0 |
| AT6b | O3_gp_laya | 28 | 0.071 | 0.143 | 0.393 | 0.643 | 0.893 | 0.728 | 0.963 | 64.0 | 55.6 | 0.88103 | -0.96469 | 63.9 | 0.0 |
| AT6b | O4_gp_hcode_laya | 28 | 0.071 | 0.25 | 0.429 | 0.714 | 0.786 | 0.605 | 0.898 | 61.0 | 45.2 | 0.68005 | -0.88414 | 63.1 | 0.0 |
| AT6b | P1_gp_human | 28 | 0.071 | 0.214 | 0.5 | 0.714 | 0.857 | 0.685 | 0.943 | 50.5 | 47.1 | 0.20471 | -1.28211 | 54.0 | 0.0 |
| AT6c | B0_random | 27 | 0.037 | 0.148 | 0.222 | 0.296 | 0.407 | 0.245 | 0.593 | >100 | 47.9 | 5.6253 | 0.60465 | 77.0 | 0.0 |
| AT6c | B0g_gen_random | 26 | 0.038 | 0.154 | 0.346 | 0.731 | 0.885 | 0.71 | 0.96 | 62.5 | 55.9 | 1.50679 | -2.2417 | 57.4 | 0.0 |
| AT6c | B1_gp | 26 | 0.038 | 0.077 | 0.385 | 0.654 | 0.808 | 0.621 | 0.915 | 52.0 | 52.1 | 1.12304 | -1.49908 | 60.9 | 0.0 |
| AT6c | B2_ridge | 26 | 0.038 | 0.077 | 0.077 | 0.077 | 0.077 | 0.021 | 0.241 | >100 | 7.0 | 10.58907 | 7.91432 | 87.0 | 0.0 |
| AT6c | B3_llmfals | 15 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.796 | 1.0 | 5.0 | 4.7 | -15.88733 | -15.88733 | 248.6 | 0.778 |
| AT6c | O1_gp_hcode | 26 | 0.038 | 0.154 | 0.615 | 0.885 | 0.923 | 0.759 | 0.979 | 41.5 | 43.3 | -0.84968 | -2.19201 | 105.1 | 0.0 |
| AT6c | O2_ridge_hcode | 24 | 0.042 | 0.125 | 0.375 | 0.542 | 0.625 | 0.427 | 0.788 | 65.5 | 45.9 | 2.64589 | -0.32895 | 139.7 | 0.0 |
| AT6c | O3_gp_laya | 24 | 0.042 | 0.167 | 0.417 | 0.667 | 0.875 | 0.69 | 0.957 | 63.0 | 52.8 | 0.71187 | -1.31774 | 64.4 | 0.0 |
| AT6c | O4_gp_hcode_laya | 24 | 0.042 | 0.25 | 0.542 | 0.833 | 0.917 | 0.742 | 0.977 | 46.0 | 42.4 | -0.11505 | -3.61382 | 107.5 | 0.0 |
| AT6c | P1_gp_human | 26 | 0.038 | 0.115 | 0.423 | 0.846 | 0.962 | 0.811 | 0.993 | 55.0 | 50.6 | 2.16631 | -1.99047 | 52.0 | 0.0 |
| CC4 | B0_random | 13 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.228 | >100 |  | 1.77554 | 1.76976 | 134.2 | 0.0 |
| CC4 | B0g_gen_random | 13 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.228 | >100 |  | 1.73713 | 1.70254 | 125.1 | 0.0 |
| CC4 | B1_gp | 13 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.228 | >100 |  | 1.7487 | 1.69853 | 134.0 | 0.0 |
| CC4 | B2_ridge | 13 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.228 | >100 |  | 1.75931 | 1.69822 | 118.3 | 0.0 |
| CC4 | B3_llmfals | 2 | 0.0 | 0.0 | 0.0 | 0.5 | 1.0 | 0.342 | 1.0 | 72.5 | 72.5 | 1.75295 | -0.22517 | 5563.3 | 2.218 |
| CC4 | O1_gp_hcode | 12 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.243 | >100 |  | 1.80601 | 1.75525 | 194.9 | 0.0 |
| CC4 | O2_ridge_hcode | 12 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.243 | >100 |  | 1.78421 | 1.74639 | 182.3 | 0.0 |
| CC4 | O3_gp_laya | 12 | 0.0 | 0.0 | 0.0 | 0.0 | 0.083 | 0.015 | 0.354 | >100 | 78.0 | 1.74724 | 1.73213 | 141.3 | 0.0 |
| CC4 | O4_gp_hcode_laya | 12 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.243 | >100 |  | 1.75186 | 1.73685 | 211.3 | 0.0 |
| CC4 | P1_gp_human | 13 | 0.0 | 0.0 | 0.0 | 0.077 | 0.154 | 0.043 | 0.422 | >100 | 83.0 | 1.77878 | 1.74515 | 146.4 | 0.0 |
| CC5 | B0_random | 30 | 0.3 | 0.6 | 0.833 | 0.9 | 1.0 | 0.886 | 1.0 | 18.0 | 27.7 | -0.99949 | -1.00398 | 35.5 | 0.0 |
| CC5 | B0g_gen_random | 30 | 0.3 | 0.633 | 0.867 | 0.967 | 1.0 | 0.886 | 1.0 | 15.5 | 23.0 | -0.99204 | -1.00102 | 28.6 | 0.0 |
| CC5 | B1_gp | 30 | 0.3 | 0.633 | 0.967 | 0.967 | 1.0 | 0.886 | 1.0 | 18.5 | 21.4 | -1.00516 | -1.00557 | 26.8 | 0.0 |
| CC5 | B2_ridge | 30 | 0.3 | 0.667 | 0.767 | 0.9 | 0.933 | 0.787 | 0.982 | 18.0 | 25.2 | -0.90279 | -0.97714 | 35.7 | 0.0 |
| CC5 | B3_llmfals | 3 | 0.0 | 0.333 | 0.667 | 1.0 | 1.0 | 0.438 | 1.0 | 27.0 | 37.7 | -1.0 | -1.0 | 3431.7 | 2.243 |
| CC5 | O1_gp_hcode | 30 | 0.3 | 0.633 | 0.867 | 0.967 | 1.0 | 0.886 | 1.0 | 16.5 | 24.2 | -0.98042 | -1.00048 | 33.7 | 0.0 |
| CC5 | O2_ridge_hcode | 30 | 0.3 | 0.6 | 0.833 | 0.967 | 0.967 | 0.833 | 0.994 | 15.5 | 23.3 | -0.46101 | -0.90279 | 33.4 | 0.0 |
| CC5 | O3_gp_laya | 30 | 0.3 | 0.7 | 0.867 | 0.967 | 0.967 | 0.833 | 0.994 | 17.0 | 21.9 | -0.95268 | -0.9975 | 35.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | 30 | 0.3 | 0.667 | 0.933 | 1.0 | 1.0 | 0.886 | 1.0 | 15.0 | 22.2 | -0.99992 | -1.00112 | 32.7 | 0.0 |
| CC5 | P1_gp_human | 30 | 0.3 | 0.567 | 0.833 | 0.967 | 1.0 | 0.886 | 1.0 | 21.5 | 27.0 | -0.95753 | -1.00022 | 40.6 | 0.0 |


### Paired comparisons (same seeds; TTFF censored at 101; Holm within spec × reference)


| property | method | ref | n_paired | ttff_diff_mean | ttff_ci_lo | ttff_ci_hi | ttff_p_holm | wins | ties | losses | fr_m | fr_ref | fr_mcnemar_p_holm | bestrho_diff_median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | B0g_gen_random | B1_gp | 28 | -11.0 | -22.18 | 0.14 | 0.3375 | 18 | 4 | 6 | 0.821 | 0.607 | 0.438 | 0.0 |
| AT6b | O1_gp_hcode | B1_gp | 28 | 0.14 | -10.57 | 11.25 | 0.9839 | 11 | 7 | 10 | 0.643 | 0.607 | 1.0 | 0.0 |
| AT6b | O2_ridge_hcode | B1_gp | 28 | 16.5 | 6.71 | 27.43 | 0.0244 | 3 | 12 | 13 | 0.214 | 0.607 | 0.0308 | 5.0689 |
| AT6b | O3_gp_laya | B1_gp | 28 | -10.25 | -23.39 | 3.36 | 0.4611 | 16 | 3 | 9 | 0.893 | 0.607 | 0.27 | -0.1395 |
| AT6b | O4_gp_hcode_laya | B1_gp | 28 | -13.5 | -25.79 | -1.79 | 0.2457 | 13 | 6 | 9 | 0.786 | 0.607 | 0.438 | 0.0 |
| AT6b | P1_gp_human | B1_gp | 28 | -15.86 | -27.36 | -4.89 | 0.0766 | 14 | 4 | 10 | 0.857 | 0.607 | 0.27 | -0.4709 |
| AT6b | B3_llmfals | B1_gp | 15 | -73.4 | -87.67 | -56.33 | 0.0011 | 14 | 0 | 1 | 1.0 | 0.533 | 0.125 | -5.0787 |
| AT6c | B0g_gen_random | B1_gp | 26 | -0.42 | -13.12 | 12.0 | 1.0 | 13 | 3 | 10 | 0.885 | 0.808 | 1.0 | -0.0974 |
| AT6c | O1_gp_hcode | B1_gp | 26 | -13.77 | -27.77 | -0.23 | 0.4269 | 14 | 4 | 8 | 0.923 | 0.808 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | B1_gp | 24 | 7.42 | -6.96 | 20.75 | 0.9406 | 8 | 4 | 12 | 0.625 | 0.833 | 1.0 | 1.3741 |
| AT6c | O3_gp_laya | B1_gp | 24 | -0.33 | -14.88 | 13.67 | 1.0 | 9 | 3 | 12 | 0.875 | 0.833 | 1.0 | -0.2686 |
| AT6c | O4_gp_hcode_laya | B1_gp | 24 | -11.88 | -26.75 | 2.33 | 0.6988 | 11 | 2 | 11 | 0.917 | 0.833 | 1.0 | -1.2122 |
| AT6c | P1_gp_human | B1_gp | 26 | -9.0 | -21.88 | 2.62 | 0.6988 | 12 | 3 | 11 | 0.962 | 0.808 | 0.875 | -0.2035 |
| AT6c | B3_llmfals | B1_gp | 14 | -53.07 | -67.93 | -38.29 | 0.002 | 13 | 0 | 1 | 1.0 | 0.857 | 1.0 | -13.4775 |
| CC4 | B0g_gen_random | B1_gp | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 13 | 0 | 0.0 | 0.0 | 1.0 | 0.0057 |
| CC4 | O1_gp_hcode | B1_gp | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | 0.0631 |
| CC4 | O2_ridge_hcode | B1_gp | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | 0.0588 |
| CC4 | O3_gp_laya | B1_gp | 12 | -1.92 | -5.75 | 0.0 | 1.0 | 1 | 11 | 0 | 0.083 | 0.0 | 1.0 | 0.0168 |
| CC4 | O4_gp_hcode_laya | B1_gp | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | 0.0482 |
| CC4 | P1_gp_human | B1_gp | 13 | -2.77 | -7.62 | 0.0 | 1.0 | 2 | 11 | 0 | 0.154 | 0.0 | 1.0 | 0.0457 |
| CC5 | B0g_gen_random | B1_gp | 30 | 1.63 | -3.57 | 7.17 | 1.0 | 8 | 11 | 11 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B1_gp | 30 | 2.77 | -2.47 | 8.73 | 1.0 | 8 | 11 | 11 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B1_gp | 30 | 4.5 | -0.97 | 10.7 | 1.0 | 9 | 10 | 11 | 0.967 | 1.0 | 1.0 | 0.0051 |
| CC5 | O3_gp_laya | B1_gp | 30 | 3.13 | -0.53 | 7.17 | 1.0 | 7 | 13 | 10 | 0.967 | 1.0 | 1.0 | 0.0019 |
| CC5 | O4_gp_hcode_laya | B1_gp | 30 | 0.77 | -3.67 | 4.9 | 1.0 | 9 | 13 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B1_gp | 30 | 5.63 | -1.87 | 12.87 | 1.0 | 4 | 11 | 15 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B3_llmfals | B1_gp | 3 | 18.0 | -4.0 | 49.0 | 1.0 | 1 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.0131 |
| AT6b | B1_gp | B0g_gen_random | 28 | 11.0 | -0.14 | 22.18 | 0.3375 | 6 | 4 | 18 | 0.607 | 0.821 | 0.876 | 0.0 |
| AT6b | O1_gp_hcode | B0g_gen_random | 28 | 11.14 | -1.68 | 23.86 | 0.4304 | 9 | 4 | 15 | 0.643 | 0.821 | 1.0 | 0.0239 |
| AT6b | O2_ridge_hcode | B0g_gen_random | 28 | 27.5 | 13.57 | 41.04 | 0.0032 | 3 | 6 | 19 | 0.214 | 0.821 | 0.0007 | 5.8694 |
| AT6b | O3_gp_laya | B0g_gen_random | 28 | 0.75 | -13.25 | 15.29 | 1.0 | 13 | 2 | 13 | 0.893 | 0.821 | 1.0 | -0.3901 |
| AT6b | O4_gp_hcode_laya | B0g_gen_random | 28 | -2.5 | -12.25 | 7.89 | 1.0 | 14 | 3 | 11 | 0.786 | 0.821 | 1.0 | -0.0108 |
| AT6b | P1_gp_human | B0g_gen_random | 28 | -4.86 | -15.96 | 5.75 | 1.0 | 12 | 3 | 13 | 0.857 | 0.821 | 1.0 | -0.796 |
| AT6b | B3_llmfals | B0g_gen_random | 15 | -59.13 | -74.4 | -43.07 | 0.0011 | 14 | 0 | 1 | 1.0 | 0.8 | 1.0 | -4.0013 |
| AT6c | B1_gp | B0g_gen_random | 26 | 0.42 | -12.0 | 13.12 | 1.0 | 10 | 3 | 13 | 0.808 | 0.885 | 1.0 | 0.0974 |
| AT6c | O1_gp_hcode | B0g_gen_random | 26 | -13.35 | -25.96 | -0.27 | 0.3247 | 18 | 2 | 6 | 0.923 | 0.885 | 1.0 | 0.0974 |
| AT6c | O2_ridge_hcode | B0g_gen_random | 24 | 6.21 | -6.67 | 19.04 | 1.0 | 7 | 4 | 13 | 0.625 | 0.875 | 0.4922 | 2.0033 |
| AT6c | O3_gp_laya | B0g_gen_random | 24 | -1.54 | -12.33 | 8.96 | 1.0 | 8 | 4 | 12 | 0.875 | 0.875 | 1.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | B0g_gen_random | 24 | -13.08 | -21.62 | -3.96 | 0.0777 | 15 | 3 | 6 | 0.917 | 0.875 | 1.0 | -1.4844 |
| AT6c | P1_gp_human | B0g_gen_random | 26 | -8.58 | -18.92 | 1.58 | 0.5086 | 15 | 2 | 9 | 0.962 | 0.885 | 1.0 | -1.0591 |
| AT6c | B3_llmfals | B0g_gen_random | 14 | -54.64 | -70.21 | -38.86 | 0.002 | 13 | 0 | 1 | 1.0 | 0.857 | 1.0 | -14.2854 |
| CC4 | B1_gp | B0g_gen_random | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 13 | 0 | 0.0 | 0.0 | 1.0 | -0.0057 |
| CC4 | O1_gp_hcode | B0g_gen_random | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | 0.0423 |
| CC4 | O2_ridge_hcode | B0g_gen_random | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | 0.035 |
| CC4 | O3_gp_laya | B0g_gen_random | 12 | -1.92 | -5.75 | 0.0 | 1.0 | 1 | 11 | 0 | 0.083 | 0.0 | 1.0 | 0.0051 |
| CC4 | O4_gp_hcode_laya | B0g_gen_random | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | 0.0278 |
| CC4 | P1_gp_human | B0g_gen_random | 13 | -2.77 | -7.62 | 0.0 | 1.0 | 2 | 11 | 0 | 0.154 | 0.0 | 1.0 | 0.0485 |
| CC5 | B1_gp | B0g_gen_random | 30 | -1.63 | -7.17 | 3.57 | 1.0 | 11 | 11 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B0g_gen_random | 30 | 1.13 | -4.93 | 8.17 | 1.0 | 8 | 12 | 10 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B0g_gen_random | 30 | 2.87 | -4.27 | 11.2 | 1.0 | 9 | 12 | 9 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | B0g_gen_random | 30 | 1.5 | -3.13 | 6.57 | 1.0 | 12 | 11 | 7 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | B0g_gen_random | 30 | -0.87 | -5.17 | 3.43 | 1.0 | 12 | 12 | 6 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B0g_gen_random | 30 | 4.0 | -4.5 | 12.93 | 1.0 | 8 | 10 | 12 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B3_llmfals | B0g_gen_random | 3 | 15.67 | -11.0 | 50.0 | 1.0 | 1 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.0063 |
| AT6b | B0g_gen_random | P1_gp_human | 28 | 4.86 | -5.75 | 15.96 | 1.0 | 13 | 3 | 12 | 0.821 | 0.857 | 1.0 | 0.796 |
| AT6b | B1_gp | P1_gp_human | 28 | 15.86 | 4.89 | 27.36 | 0.0657 | 10 | 4 | 14 | 0.607 | 0.857 | 0.3926 | 0.4709 |
| AT6b | O1_gp_hcode | P1_gp_human | 28 | 16.0 | 2.11 | 29.68 | 0.1282 | 7 | 4 | 17 | 0.643 | 0.857 | 0.5469 | 0.9346 |
| AT6b | O2_ridge_hcode | P1_gp_human | 28 | 32.36 | 18.32 | 45.43 | 0.0012 | 2 | 6 | 20 | 0.214 | 0.857 | 0.0001 | 5.55 |
| AT6b | O3_gp_laya | P1_gp_human | 28 | 5.61 | -9.21 | 20.21 | 1.0 | 11 | 2 | 15 | 0.893 | 0.857 | 1.0 | 0.1959 |
| AT6b | O4_gp_hcode_laya | P1_gp_human | 28 | 2.36 | -5.36 | 10.46 | 1.0 | 11 | 7 | 10 | 0.786 | 0.857 | 1.0 | 0.4033 |
| AT6b | B3_llmfals | P1_gp_human | 15 | -49.13 | -65.6 | -33.27 | 0.0011 | 14 | 0 | 1 | 1.0 | 0.8 | 1.0 | -3.5517 |
| AT6c | B0g_gen_random | P1_gp_human | 26 | 8.58 | -1.58 | 18.92 | 0.6358 | 9 | 2 | 15 | 0.885 | 0.962 | 1.0 | 1.0591 |
| AT6c | B1_gp | P1_gp_human | 26 | 9.0 | -2.62 | 21.88 | 0.6978 | 11 | 3 | 12 | 0.808 | 0.962 | 0.75 | 0.2035 |
| AT6c | O1_gp_hcode | P1_gp_human | 26 | -4.77 | -14.12 | 4.69 | 1.0 | 14 | 3 | 9 | 0.923 | 0.962 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | P1_gp_human | 24 | 13.79 | -2.29 | 28.83 | 0.6228 | 7 | 3 | 14 | 0.625 | 0.958 | 0.1504 | 2.7712 |
| AT6c | O3_gp_laya | P1_gp_human | 24 | 6.04 | -6.67 | 17.5 | 1.0 | 10 | 2 | 12 | 0.875 | 0.958 | 1.0 | 0.0002 |
| AT6c | O4_gp_hcode_laya | P1_gp_human | 24 | -5.5 | -17.29 | 6.12 | 1.0 | 12 | 2 | 10 | 0.917 | 0.958 | 1.0 | 0.0 |
| AT6c | B3_llmfals | P1_gp_human | 14 | -46.07 | -55.79 | -34.93 | 0.002 | 13 | 0 | 1 | 1.0 | 1.0 | 1.0 | -12.6326 |
| CC4 | B0g_gen_random | P1_gp_human | 13 | 2.77 | 0.0 | 7.62 | 1.0 | 0 | 11 | 2 | 0.0 | 0.154 | 1.0 | -0.0485 |
| CC4 | B1_gp | P1_gp_human | 13 | 2.77 | 0.0 | 7.62 | 1.0 | 0 | 11 | 2 | 0.0 | 0.154 | 1.0 | -0.0457 |
| CC4 | O1_gp_hcode | P1_gp_human | 12 | 3.0 | 0.0 | 7.5 | 1.0 | 0 | 10 | 2 | 0.0 | 0.167 | 1.0 | -0.0015 |
| CC4 | O2_ridge_hcode | P1_gp_human | 12 | 3.0 | 0.0 | 7.5 | 1.0 | 0 | 10 | 2 | 0.0 | 0.167 | 1.0 | -0.0006 |
| CC4 | O3_gp_laya | P1_gp_human | 12 | 1.08 | -5.0 | 7.5 | 1.0 | 1 | 9 | 2 | 0.083 | 0.167 | 1.0 | -0.0339 |
| CC4 | O4_gp_hcode_laya | P1_gp_human | 12 | 3.0 | 0.0 | 7.5 | 1.0 | 0 | 10 | 2 | 0.0 | 0.167 | 1.0 | -0.0194 |
| CC5 | B0g_gen_random | P1_gp_human | 30 | -4.0 | -12.93 | 4.5 | 1.0 | 12 | 10 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | P1_gp_human | 30 | -5.63 | -12.87 | 1.87 | 1.0 | 15 | 11 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | P1_gp_human | 30 | -2.87 | -9.13 | 3.17 | 1.0 | 10 | 10 | 10 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | P1_gp_human | 30 | -1.13 | -8.53 | 5.73 | 1.0 | 12 | 10 | 8 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | P1_gp_human | 30 | -2.5 | -11.33 | 6.3 | 1.0 | 10 | 12 | 8 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | P1_gp_human | 30 | -4.87 | -11.0 | 0.93 | 1.0 | 15 | 10 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B3_llmfals | P1_gp_human | 3 | -3.33 | -32.0 | 25.0 | 1.0 | 2 | 0 | 1 | 1.0 | 1.0 | 1.0 | -0.0008 |
| AT6b | B0g_gen_random | O1_gp_hcode | 28 | -11.14 | -23.86 | 1.68 | 0.5646 | 15 | 4 | 9 | 0.821 | 0.643 | 0.6797 | -0.0239 |
| AT6b | B1_gp | O1_gp_hcode | 28 | -0.14 | -11.25 | 10.57 | 0.9839 | 10 | 7 | 11 | 0.607 | 0.643 | 1.0 | 0.0 |
| AT6b | O2_ridge_hcode | O1_gp_hcode | 28 | 16.36 | 4.71 | 27.82 | 0.0772 | 3 | 11 | 14 | 0.214 | 0.643 | 0.0165 | 4.2454 |
| AT6b | O3_gp_laya | O1_gp_hcode | 28 | -10.39 | -24.47 | 4.57 | 0.742 | 17 | 3 | 8 | 0.893 | 0.643 | 0.3271 | -0.1853 |
| AT6b | O4_gp_hcode_laya | O1_gp_hcode | 28 | -13.64 | -28.61 | 1.57 | 0.5646 | 13 | 7 | 8 | 0.786 | 0.643 | 0.6875 | -0.1124 |
| AT6b | P1_gp_human | O1_gp_hcode | 28 | -16.0 | -29.68 | -2.11 | 0.2244 | 17 | 4 | 7 | 0.857 | 0.643 | 0.4375 | -0.9346 |
| AT6b | B3_llmfals | O1_gp_hcode | 15 | -70.4 | -83.13 | -55.73 | 0.0011 | 14 | 0 | 1 | 1.0 | 0.6 | 0.25 | -3.6876 |
| AT6c | B0g_gen_random | O1_gp_hcode | 26 | 13.35 | 0.27 | 25.96 | 0.3247 | 6 | 2 | 18 | 0.885 | 0.923 | 1.0 | -0.0974 |
| AT6c | B1_gp | O1_gp_hcode | 26 | 13.77 | 0.23 | 27.77 | 0.3247 | 8 | 4 | 14 | 0.808 | 0.923 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | O1_gp_hcode | 24 | 17.38 | 0.92 | 32.75 | 0.2982 | 7 | 3 | 14 | 0.625 | 0.917 | 0.458 | 1.8697 |
| AT6c | O3_gp_laya | O1_gp_hcode | 24 | 9.62 | -5.0 | 23.33 | 0.6278 | 6 | 2 | 16 | 0.875 | 0.917 | 1.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | O1_gp_hcode | 24 | -1.92 | -15.21 | 10.83 | 0.7903 | 9 | 3 | 12 | 0.917 | 0.917 | 1.0 | -0.5613 |
| AT6c | P1_gp_human | O1_gp_hcode | 26 | 4.77 | -4.69 | 14.12 | 0.69 | 9 | 3 | 14 | 0.962 | 0.923 | 1.0 | 0.0 |
| AT6c | B3_llmfals | O1_gp_hcode | 14 | -43.79 | -54.0 | -33.36 | 0.0017 | 13 | 0 | 1 | 1.0 | 1.0 | 1.0 | -12.3178 |
| CC4 | B0g_gen_random | O1_gp_hcode | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | -0.0423 |
| CC4 | B1_gp | O1_gp_hcode | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | -0.0631 |
| CC4 | O2_ridge_hcode | O1_gp_hcode | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | -0.0022 |
| CC4 | O3_gp_laya | O1_gp_hcode | 12 | -1.92 | -5.75 | 0.0 | 1.0 | 1 | 11 | 0 | 0.083 | 0.0 | 1.0 | -0.0372 |
| CC4 | O4_gp_hcode_laya | O1_gp_hcode | 12 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 12 | 0 | 0.0 | 0.0 | 1.0 | -0.0257 |
| CC4 | P1_gp_human | O1_gp_hcode | 12 | -3.0 | -7.5 | 0.0 | 1.0 | 2 | 10 | 0 | 0.167 | 0.0 | 1.0 | 0.0015 |
| CC5 | B0g_gen_random | O1_gp_hcode | 30 | -1.13 | -8.17 | 4.93 | 1.0 | 10 | 12 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | O1_gp_hcode | 30 | -2.77 | -8.73 | 2.47 | 1.0 | 11 | 11 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | O1_gp_hcode | 30 | 1.73 | -6.7 | 10.27 | 1.0 | 11 | 10 | 9 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | O1_gp_hcode | 30 | 0.37 | -6.0 | 6.17 | 1.0 | 11 | 11 | 8 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | O1_gp_hcode | 30 | -2.0 | -6.8 | 2.6 | 1.0 | 12 | 11 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | O1_gp_hcode | 30 | 2.87 | -3.17 | 9.13 | 1.0 | 10 | 10 | 10 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B3_llmfals | O1_gp_hcode | 3 | 18.33 | -4.0 | 49.0 | 1.0 | 1 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.1394 |
| AT6b | B0g_gen_random | B3_llmfals | 15 | 59.13 | 43.07 | 74.4 | 0.0011 | 1 | 0 | 14 | 0.8 | 1.0 | 1.0 | 4.0013 |
| AT6b | B1_gp | B3_llmfals | 15 | 73.4 | 56.33 | 87.67 | 0.0011 | 1 | 0 | 14 | 0.533 | 1.0 | 0.0938 | 5.0787 |
| AT6b | O1_gp_hcode | B3_llmfals | 15 | 70.4 | 55.73 | 83.13 | 0.0011 | 1 | 0 | 14 | 0.6 | 1.0 | 0.1562 | 3.6876 |
| AT6b | O2_ridge_hcode | B3_llmfals | 15 | 86.07 | 70.47 | 96.73 | 0.0011 | 1 | 0 | 14 | 0.2 | 1.0 | 0.0044 | 5.9891 |
| AT6b | O3_gp_laya | B3_llmfals | 15 | 61.8 | 45.87 | 76.07 | 0.0011 | 1 | 0 | 14 | 0.933 | 1.0 | 1.0 | 3.185 |
| AT6b | O4_gp_hcode_laya | B3_llmfals | 15 | 53.67 | 36.93 | 70.13 | 0.0011 | 1 | 0 | 14 | 0.8 | 1.0 | 1.0 | 3.6876 |
| AT6b | P1_gp_human | B3_llmfals | 15 | 49.13 | 33.27 | 65.6 | 0.0011 | 1 | 0 | 14 | 0.8 | 1.0 | 1.0 | 3.5517 |
| AT6c | B0g_gen_random | B3_llmfals | 14 | 54.64 | 38.86 | 70.21 | 0.0022 | 1 | 0 | 13 | 0.857 | 1.0 | 1.0 | 14.2854 |
| AT6c | B1_gp | B3_llmfals | 14 | 53.07 | 38.29 | 67.93 | 0.0022 | 1 | 0 | 13 | 0.857 | 1.0 | 1.0 | 13.4775 |
| AT6c | O1_gp_hcode | B3_llmfals | 14 | 43.79 | 33.36 | 54.0 | 0.0022 | 1 | 0 | 13 | 1.0 | 1.0 | 1.0 | 12.3178 |
| AT6c | O2_ridge_hcode | B3_llmfals | 13 | 74.62 | 55.92 | 90.15 | 0.0022 | 1 | 0 | 12 | 0.385 | 1.0 | 0.0547 | 15.358 |
| AT6c | O3_gp_laya | B3_llmfals | 13 | 54.62 | 37.23 | 71.46 | 0.0022 | 1 | 0 | 12 | 0.846 | 1.0 | 1.0 | 13.9619 |
| AT6c | O4_gp_hcode_laya | B3_llmfals | 13 | 49.38 | 33.0 | 65.54 | 0.0022 | 1 | 0 | 12 | 0.846 | 1.0 | 1.0 | 11.2767 |
| AT6c | P1_gp_human | B3_llmfals | 14 | 46.07 | 34.93 | 55.79 | 0.0022 | 1 | 0 | 13 | 1.0 | 1.0 | 1.0 | 12.6326 |
| CC5 | B0g_gen_random | B3_llmfals | 3 | -15.67 | -50.0 | 11.0 | 1.0 | 2 | 0 | 1 | 1.0 | 1.0 | 1.0 | -0.0063 |
| CC5 | B1_gp | B3_llmfals | 3 | -18.0 | -49.0 | 4.0 | 1.0 | 2 | 0 | 1 | 1.0 | 1.0 | 1.0 | -0.0131 |
| CC5 | O1_gp_hcode | B3_llmfals | 3 | -18.33 | -49.0 | 4.0 | 1.0 | 2 | 0 | 1 | 1.0 | 1.0 | 1.0 | -0.1394 |
| CC5 | O2_ridge_hcode | B3_llmfals | 3 | 1.33 | -36.0 | 40.0 | 1.0 | 1 | 1 | 1 | 1.0 | 1.0 | 1.0 | -0.0069 |
| CC5 | O3_gp_laya | B3_llmfals | 3 | -17.67 | -49.0 | 5.0 | 1.0 | 2 | 0 | 1 | 1.0 | 1.0 | 1.0 | 0.9058 |
| CC5 | O4_gp_hcode_laya | B3_llmfals | 3 | -10.67 | -49.0 | 25.0 | 1.0 | 2 | 0 | 1 | 1.0 | 1.0 | 1.0 | -0.0126 |
| CC5 | P1_gp_human | B3_llmfals | 3 | 3.33 | -25.0 | 32.0 | 1.0 | 1 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.0008 |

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

_IN PROGRESS (05_ablations.md)_


## LLM cost (gpt-5-mini; $0.25/1M in, $2/1M out; cap $60)


| item | campaigns/calls files | evals or calls | done | cost USD |
|---|---|---|---|---|

| hint_generation_gpt5mini | 1 | 17 | 1 | 0.394 |

| B3 AT6b | 16 | 66 | 15 | 0.769 |

| B3 AT6c | 15 | 70 | 15 | 0.778 |

| B3 CC4 | 3 | 159 | 2 | 2.398 |

| B3 CC5 | 4 | 131 | 3 | 2.611 |

| **total** | | | | **6.951** |

Laya runs locally (no API cost): 216 scored calls, ~2.4 M tokens, ~35 min wall on the box CPU.

_IN PROGRESS (06_cost_time.md)_

## What did not run (and why)

* **Phase 6 / v1 protocol**: superseded by v2-final; not run.
* **F16 (Step A)**: smoke only — the official Ψ-TaLiRo example (psy-taliro 3.2.0 master, AeroBench) ran without
  MATLAB (10 Dual-Annealing iterations, ~2 s), but every evaluation returned the same robustness 9.059 (no
  falsification, no input sensitivity visible in 10 samples). Not investigated further (45-min timebox); F16 is not in
  the ranking. Rerun: `cd /workspace/f16smoke && . .venv/bin/activate && PYTHONPATH=aerobench-src/code python f16_smoke.py`.
* **AT1/AT51/AT54/CC1 under v2**: not re-run (time); v1 pilot numbers and B4 references remain in
  `research/final_experiment_report.md` and `results/summary.csv`.
* **H-numeric ablation**: not defined precisely enough to freeze → not run (protocol §8).
* **H-piBO, Dual Annealing, CMA-ES, TuRBO in v2**: optional, not run.
* **CARLA case study**: not tonight's scope.

## Threats to validity

* **Seed pairing.** Surrogate arms share the initial design and candidate RNG streams by seed, so they are truly paired;
  B3 (LLM-Falsifier) has its own sampler and is paired by seed index only.
* **Main seeds 1–3** run last; if they do not finish, results use the seeds that did (reported n per cell).
* **Stopping at first falsification** — campaigns end when ρ < 0, so best ρ@B is informative mainly for unfalsified runs.
* **gpt-5-mini price** is a list-price estimate from logged tokens, not an invoice.
* **Laya importance is nearly uniform** (deviation 6), so O3's prior is close to flat; O3 is mostly "template features".
* **B3 setting.** LLM-Falsifier proposes inputs from its own prompt (spec + history), which carries robustness
  feedback — by design, unlike our hint generators. It is a reference, not an ablation.
* Four specs from two models; generalisation beyond ARCH-COMP AT/CC is not tested (F16 smoke only).
