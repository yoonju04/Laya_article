# Final report — LLM/Laya code hints for surrogate-based CPS falsification (v2-final)

_Generated 2026-11-21 06:08 PST by `experiments/sf/report_v2.py`; observed results only. Sections marked IN PROGRESS had not finished when this file was generated._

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
| AT6b | B0_random | 20 | 0.05 | 0.15 | 0.3 | 0.3 | 0.3 | 0.145 | 0.519 | >100 | 21.7 | 1.937 | 1.12286 | 73.2 | 0.0 |
| AT6b | B0g_gen_random | 20 | 0.05 | 0.15 | 0.35 | 0.5 | 0.8 | 0.584 | 0.919 | 75.0 | 56.3 | 3.57827 | -0.48892 | 59.6 | 0.0 |
| AT6b | B1_gp | 20 | 0.05 | 0.1 | 0.2 | 0.4 | 0.5 | 0.299 | 0.701 | 93.0 | 53.7 | 1.95552 | 0.04524 | 73.6 | 0.0 |
| AT6b | B2_ridge | 19 | 0.053 | 0.053 | 0.158 | 0.158 | 0.263 | 0.118 | 0.488 | >100 | 52.4 | 5.30291 | 4.62277 | 79.5 | 0.0 |
| AT6b | B3_llmfals | 13 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.772 | 1.0 | 4.0 | 3.8 | -5.15575 | -5.15575 | 223.4 | 0.569 |
| AT6b | O1_gp_hcode | 19 | 0.053 | 0.158 | 0.158 | 0.421 | 0.579 | 0.363 | 0.769 | 80.0 | 56.6 | 3.43075 | -0.28942 | 79.2 | 0.0 |
| AT6b | O2_ridge_hcode | 19 | 0.053 | 0.053 | 0.053 | 0.158 | 0.211 | 0.085 | 0.433 | >100 | 50.5 | 9.41572 | 5.30291 | 87.1 | 0.0 |
| AT6b | O3_gp_laya | 18 | 0.056 | 0.056 | 0.278 | 0.667 | 0.889 | 0.672 | 0.969 | 66.0 | 58.9 | 1.22679 | -1.24054 | 65.4 | 0.0 |
| AT6b | O4_gp_hcode_laya | 18 | 0.056 | 0.278 | 0.333 | 0.611 | 0.722 | 0.491 | 0.875 | 68.0 | 47.8 | 1.95107 | -0.99569 | 67.9 | 0.0 |
| AT6b | P1_gp_human | 19 | 0.053 | 0.211 | 0.526 | 0.632 | 0.789 | 0.567 | 0.915 | 50.0 | 46.2 | -0.22685 | -1.29308 | 55.4 | 0.0 |
| AT6c | B0_random | 17 | 0.0 | 0.059 | 0.118 | 0.235 | 0.353 | 0.173 | 0.587 | >100 | 57.8 | 5.6253 | 0.67167 | 80.7 | 0.0 |
| AT6c | B0g_gen_random | 17 | 0.0 | 0.176 | 0.412 | 0.706 | 0.824 | 0.59 | 0.938 | 61.0 | 52.8 | 1.6171 | -2.15084 | 56.3 | 0.0 |
| AT6c | B1_gp | 17 | 0.0 | 0.059 | 0.412 | 0.824 | 0.941 | 0.73 | 0.99 | 51.0 | 51.9 | 0.67575 | -1.65041 | 52.1 | 0.0 |
| AT6c | B2_ridge | 17 | 0.0 | 0.059 | 0.059 | 0.059 | 0.059 | 0.01 | 0.27 | >100 | 12.0 | 11.43906 | 8.07484 | 87.1 | 0.0 |
| AT6c | B3_llmfals | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.722 | 1.0 | 4.0 | 4.3 | -15.00039 | -15.00039 | 226.0 | 0.453 |
| AT6c | O1_gp_hcode | 16 | 0.0 | 0.125 | 0.562 | 0.875 | 0.938 | 0.717 | 0.989 | 46.0 | 47.4 | -0.37407 | -2.13045 | 108.2 | 0.0 |
| AT6c | O2_ridge_hcode | 15 | 0.0 | 0.067 | 0.267 | 0.533 | 0.6 | 0.357 | 0.802 | 69.0 | 52.8 | 7.14223 | -0.20439 | 145.3 | 0.0 |
| AT6c | O3_gp_laya | 15 | 0.0 | 0.133 | 0.267 | 0.6 | 0.867 | 0.621 | 0.963 | 68.0 | 59.8 | 3.81479 | -1.70635 | 69.9 | 0.0 |
| AT6c | O4_gp_hcode_laya | 15 | 0.0 | 0.267 | 0.467 | 0.8 | 0.867 | 0.621 | 0.963 | 54.0 | 44.5 | 3.12547 | -3.4849 | 114.8 | 0.0 |
| AT6c | P1_gp_human | 16 | 0.0 | 0.125 | 0.375 | 0.875 | 1.0 | 0.806 | 1.0 | 58.5 | 52.8 | 2.37564 | -2.70717 | 50.9 | 0.0 |
| CC4 | B0_random | 10 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.278 | >100 |  | 1.77436 | 1.77147 | 130.2 | 0.0 |
| CC4 | B0g_gen_random | 9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.299 | >100 |  | 1.73713 | 1.70254 | 121.7 | 0.0 |
| CC4 | B1_gp | 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.324 | >100 |  | 1.74643 | 1.67726 | 129.7 | 0.0 |
| CC4 | B2_ridge | 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.324 | >100 |  | 1.76318 | 1.7096 | 115.8 | 0.0 |
| CC4 | B3_llmfals | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 0.207 | 1.0 | 83.0 | 83.0 | 1.63971 | -0.04482 | 6521.7 | 1.301 |
| CC4 | O1_gp_hcode | 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.324 | >100 |  | 1.80601 | 1.76034 | 191.8 | 0.0 |
| CC4 | O2_ridge_hcode | 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.324 | >100 |  | 1.78421 | 1.74209 | 181.1 | 0.0 |
| CC4 | O3_gp_laya | 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.324 | >100 |  | 1.75448 | 1.73314 | 143.1 | 0.0 |
| CC4 | O4_gp_hcode_laya | 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.324 | >100 |  | 1.76943 | 1.7404 | 213.5 | 0.0 |
| CC4 | P1_gp_human | 8 | 0.0 | 0.0 | 0.0 | 0.125 | 0.125 | 0.022 | 0.471 | >100 | 74.0 | 1.77741 | 1.73442 | 143.9 | 0.0 |
| CC5 | B0_random | 24 | 0.333 | 0.667 | 0.833 | 0.875 | 1.0 | 0.862 | 1.0 | 16.5 | 26.2 | -0.9975 | -1.00178 | 32.6 | 0.0 |
| CC5 | B0g_gen_random | 24 | 0.333 | 0.625 | 0.875 | 0.958 | 1.0 | 0.862 | 1.0 | 15.5 | 23.1 | -0.99204 | -0.9975 | 28.0 | 0.0 |
| CC5 | B1_gp | 24 | 0.333 | 0.583 | 0.958 | 0.958 | 1.0 | 0.862 | 1.0 | 22.0 | 22.7 | -1.00516 | -1.00557 | 27.9 | 0.0 |
| CC5 | B2_ridge | 24 | 0.333 | 0.667 | 0.792 | 0.875 | 0.917 | 0.742 | 0.977 | 18.0 | 24.0 | -0.94842 | -0.96125 | 34.9 | 0.0 |
| CC5 | B3_llmfals | 2 | 0.0 | 0.0 | 0.5 | 1.0 | 1.0 | 0.342 | 1.0 | 45.0 | 45.0 | -0.47512 | -0.51962 | 4108.2 | 1.781 |
| CC5 | O1_gp_hcode | 24 | 0.333 | 0.625 | 0.833 | 0.958 | 1.0 | 0.862 | 1.0 | 18.0 | 25.2 | -0.95215 | -0.99985 | 34.8 | 0.0 |
| CC5 | O2_ridge_hcode | 24 | 0.333 | 0.625 | 0.833 | 0.958 | 0.958 | 0.798 | 0.993 | 15.0 | 22.8 | -0.05327 | -0.46101 | 33.1 | 0.0 |
| CC5 | O3_gp_laya | 24 | 0.333 | 0.708 | 0.833 | 0.958 | 0.958 | 0.798 | 0.993 | 17.0 | 22.5 | -0.96729 | -0.99963 | 36.3 | 0.0 |
| CC5 | O4_gp_hcode_laya | 24 | 0.333 | 0.667 | 0.917 | 1.0 | 1.0 | 0.862 | 1.0 | 15.0 | 21.6 | -0.99868 | -0.99992 | 31.6 | 0.0 |
| CC5 | P1_gp_human | 24 | 0.333 | 0.583 | 0.833 | 0.958 | 1.0 | 0.862 | 1.0 | 20.5 | 27.0 | -0.95753 | -1.00022 | 39.9 | 0.0 |


### Paired comparisons (same seeds; TTFF censored at 101; Holm within spec × reference)


| property | method | ref | n_paired | ttff_diff_mean | ttff_ci_lo | ttff_ci_hi | ttff_p_holm | wins | ties | losses | fr_m | fr_ref | fr_mcnemar_p_holm | bestrho_diff_median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | B0g_gen_random | B1_gp | 20 | -12.1 | -25.1 | 0.8 | 0.5277 | 13 | 3 | 4 | 0.8 | 0.5 | 0.6562 | -0.6818 |
| AT6b | O1_gp_hcode | B1_gp | 19 | -0.79 | -13.42 | 13.21 | 1.0 | 8 | 5 | 6 | 0.579 | 0.526 | 1.0 | 0.0392 |
| AT6b | O2_ridge_hcode | B1_gp | 19 | 14.26 | 3.58 | 26.58 | 0.226 | 2 | 9 | 8 | 0.211 | 0.526 | 0.5 | 6.1535 |
| AT6b | O3_gp_laya | B1_gp | 18 | -12.83 | -26.5 | 2.0 | 0.5277 | 11 | 2 | 5 | 0.889 | 0.5 | 0.3516 | -1.5462 |
| AT6b | O4_gp_hcode_laya | B1_gp | 18 | -13.83 | -30.56 | 2.78 | 0.5277 | 9 | 4 | 5 | 0.722 | 0.5 | 0.7188 | -0.8896 |
| AT6b | P1_gp_human | B1_gp | 19 | -18.37 | -33.16 | -4.16 | 0.226 | 9 | 3 | 7 | 0.789 | 0.526 | 0.7188 | -0.5475 |
| AT6b | B3_llmfals | B1_gp | 10 | -74.9 | -91.8 | -53.8 | 0.0352 | 9 | 0 | 1 | 1.0 | 0.5 | 0.5 | -5.5967 |
| AT6c | B0g_gen_random | B1_gp | 17 | 6.53 | -8.12 | 21.24 | 1.0 | 8 | 2 | 7 | 0.824 | 0.941 | 1.0 | 0.1095 |
| AT6c | O1_gp_hcode | B1_gp | 16 | -4.25 | -21.63 | 12.5 | 1.0 | 7 | 2 | 7 | 0.938 | 0.938 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | B1_gp | 15 | 16.53 | 5.27 | 28.33 | 0.1143 | 3 | 2 | 10 | 0.6 | 0.933 | 0.4375 | 3.5263 |
| AT6c | O3_gp_laya | B1_gp | 15 | 9.8 | -3.73 | 22.87 | 0.9277 | 4 | 1 | 10 | 0.867 | 0.933 | 1.0 | -0.3949 |
| AT6c | O4_gp_hcode_laya | B1_gp | 15 | -3.53 | -18.27 | 11.07 | 1.0 | 7 | 1 | 7 | 0.867 | 0.933 | 1.0 | -1.0299 |
| AT6c | P1_gp_human | B1_gp | 16 | -2.19 | -15.25 | 8.88 | 1.0 | 7 | 1 | 8 | 1.0 | 0.938 | 1.0 | -0.4419 |
| AT6c | B3_llmfals | B1_gp | 7 | -55.43 | -71.57 | -40.71 | 0.1094 | 7 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.291 |
| CC4 | B0g_gen_random | B1_gp | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.0673 |
| CC4 | O1_gp_hcode | B1_gp | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.0808 |
| CC4 | O2_ridge_hcode | B1_gp | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.0657 |
| CC4 | O3_gp_laya | B1_gp | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.046 |
| CC4 | O4_gp_hcode_laya | B1_gp | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.0737 |
| CC4 | P1_gp_human | B1_gp | 8 | -3.38 | -10.12 | 0.0 | 1.0 | 1 | 7 | 0 | 0.125 | 0.0 | 1.0 | 0.0756 |
| CC5 | B0g_gen_random | B1_gp | 24 | 0.38 | -5.83 | 6.75 | 1.0 | 7 | 9 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B1_gp | 24 | 2.54 | -3.58 | 9.54 | 1.0 | 7 | 8 | 9 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B1_gp | 24 | 3.33 | -3.0 | 10.83 | 1.0 | 8 | 8 | 8 | 0.958 | 1.0 | 1.0 | 0.0111 |
| CC5 | O3_gp_laya | B1_gp | 24 | 3.08 | -1.33 | 8.04 | 1.0 | 7 | 9 | 8 | 0.958 | 1.0 | 1.0 | 0.0019 |
| CC5 | O4_gp_hcode_laya | B1_gp | 24 | -1.12 | -6.21 | 3.0 | 1.0 | 9 | 10 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B1_gp | 24 | 4.25 | -4.58 | 12.88 | 1.0 | 4 | 9 | 11 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B1_gp | B0g_gen_random | 20 | 12.1 | -0.8 | 25.1 | 0.5277 | 4 | 3 | 13 | 0.5 | 0.8 | 0.6562 | 0.6818 |
| AT6b | O1_gp_hcode | B0g_gen_random | 19 | 10.68 | -6.11 | 27.26 | 1.0 | 7 | 3 | 9 | 0.579 | 0.789 | 1.0 | 0.0479 |
| AT6b | O2_ridge_hcode | B0g_gen_random | 19 | 25.74 | 10.63 | 40.84 | 0.0364 | 2 | 4 | 13 | 0.211 | 0.789 | 0.0273 | 6.4549 |
| AT6b | O3_gp_laya | B0g_gen_random | 18 | 0.11 | -13.78 | 14.28 | 1.0 | 8 | 1 | 9 | 0.889 | 0.778 | 1.0 | -0.4395 |
| AT6b | O4_gp_hcode_laya | B0g_gen_random | 18 | -0.89 | -14.67 | 13.67 | 1.0 | 9 | 2 | 7 | 0.722 | 0.778 | 1.0 | -0.0193 |
| AT6b | P1_gp_human | B0g_gen_random | 19 | -6.89 | -21.47 | 7.11 | 1.0 | 8 | 2 | 9 | 0.789 | 0.789 | 1.0 | -0.0771 |
| AT6b | B3_llmfals | B0g_gen_random | 10 | -69.2 | -85.1 | -49.4 | 0.0312 | 9 | 0 | 1 | 1.0 | 0.7 | 1.0 | -4.5756 |
| AT6c | B1_gp | B0g_gen_random | 17 | -6.53 | -21.24 | 8.12 | 1.0 | 7 | 2 | 8 | 0.941 | 0.824 | 1.0 | -0.1095 |
| AT6c | O1_gp_hcode | B0g_gen_random | 16 | -8.06 | -24.88 | 10.0 | 1.0 | 10 | 1 | 5 | 0.938 | 0.875 | 1.0 | 0.2029 |
| AT6c | O2_ridge_hcode | B0g_gen_random | 15 | 14.13 | 0.13 | 27.6 | 0.4717 | 3 | 3 | 9 | 0.6 | 0.867 | 0.875 | 2.3215 |
| AT6c | O3_gp_laya | B0g_gen_random | 15 | 7.4 | -7.47 | 20.07 | 1.0 | 2 | 2 | 11 | 0.867 | 0.867 | 1.0 | 0.4058 |
| AT6c | O4_gp_hcode_laya | B0g_gen_random | 15 | -5.93 | -17.27 | 5.47 | 1.0 | 7 | 2 | 6 | 0.867 | 0.867 | 1.0 | -0.7896 |
| AT6c | P1_gp_human | B0g_gen_random | 16 | -6.0 | -20.12 | 7.06 | 1.0 | 8 | 1 | 7 | 1.0 | 0.875 | 1.0 | -1.0591 |
| AT6c | B3_llmfals | B0g_gen_random | 7 | -61.71 | -83.57 | -37.86 | 0.125 | 7 | 0 | 0 | 1.0 | 0.714 | 1.0 | -15.1989 |
| CC4 | B1_gp | B0g_gen_random | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | -0.0673 |
| CC4 | O1_gp_hcode | B0g_gen_random | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.0415 |
| CC4 | O2_ridge_hcode | B0g_gen_random | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.0332 |
| CC4 | O3_gp_laya | B0g_gen_random | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.008 |
| CC4 | O4_gp_hcode_laya | B0g_gen_random | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | 0.0166 |
| CC4 | P1_gp_human | B0g_gen_random | 8 | -3.38 | -10.12 | 0.0 | 1.0 | 1 | 7 | 0 | 0.125 | 0.0 | 1.0 | 0.0292 |
| CC5 | B1_gp | B0g_gen_random | 24 | -0.38 | -6.75 | 5.83 | 1.0 | 8 | 9 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B0g_gen_random | 24 | 2.17 | -5.25 | 10.88 | 1.0 | 6 | 10 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B0g_gen_random | 24 | 2.96 | -4.83 | 13.0 | 1.0 | 8 | 10 | 6 | 0.958 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | B0g_gen_random | 24 | 2.71 | -2.79 | 8.92 | 1.0 | 9 | 9 | 6 | 0.958 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | B0g_gen_random | 24 | -1.5 | -6.75 | 3.88 | 1.0 | 11 | 9 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B0g_gen_random | 24 | 3.88 | -6.21 | 14.46 | 1.0 | 7 | 8 | 9 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | P1_gp_human | 19 | 6.89 | -7.11 | 21.47 | 0.8415 | 9 | 2 | 8 | 0.789 | 0.789 | 1.0 | 0.0771 |
| AT6b | B1_gp | P1_gp_human | 19 | 18.37 | 4.16 | 33.16 | 0.1695 | 7 | 3 | 9 | 0.526 | 0.789 | 1.0 | 0.5475 |
| AT6b | O1_gp_hcode | P1_gp_human | 19 | 17.58 | -2.26 | 35.79 | 0.4713 | 5 | 3 | 11 | 0.579 | 0.789 | 1.0 | 1.0144 |
| AT6b | O2_ridge_hcode | P1_gp_human | 19 | 32.63 | 17.05 | 48.05 | 0.0124 | 1 | 5 | 13 | 0.211 | 0.789 | 0.0088 | 6.1246 |
| AT6b | O3_gp_laya | P1_gp_human | 18 | 7.72 | -8.72 | 23.83 | 0.8415 | 7 | 1 | 10 | 0.889 | 0.778 | 1.0 | 0.0719 |
| AT6b | O4_gp_hcode_laya | P1_gp_human | 18 | 6.72 | -4.0 | 18.22 | 0.8415 | 6 | 5 | 7 | 0.722 | 0.778 | 1.0 | 0.4033 |
| AT6b | B3_llmfals | P1_gp_human | 10 | -52.7 | -72.4 | -32.9 | 0.0273 | 9 | 0 | 1 | 1.0 | 0.8 | 1.0 | -3.8091 |
| AT6c | B0g_gen_random | P1_gp_human | 16 | 6.0 | -7.06 | 20.12 | 1.0 | 7 | 1 | 8 | 0.875 | 1.0 | 1.0 | 1.0591 |
| AT6c | B1_gp | P1_gp_human | 16 | 2.19 | -8.88 | 15.25 | 1.0 | 8 | 1 | 7 | 0.938 | 1.0 | 1.0 | 0.4419 |
| AT6c | O1_gp_hcode | P1_gp_human | 16 | -2.06 | -15.31 | 11.38 | 1.0 | 8 | 1 | 7 | 0.938 | 1.0 | 1.0 | 0.1678 |
| AT6c | O2_ridge_hcode | P1_gp_human | 15 | 20.2 | 3.6 | 36.6 | 0.2212 | 4 | 1 | 10 | 0.6 | 1.0 | 0.2188 | 2.7865 |
| AT6c | O3_gp_laya | P1_gp_human | 15 | 13.47 | 1.87 | 26.13 | 0.2832 | 5 | 1 | 9 | 0.867 | 1.0 | 1.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | P1_gp_human | 15 | 0.13 | -14.07 | 15.6 | 1.0 | 8 | 1 | 6 | 0.867 | 1.0 | 1.0 | 0.0 |
| AT6c | B3_llmfals | P1_gp_human | 7 | -47.14 | -58.0 | -36.14 | 0.1094 | 7 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.3034 |
| CC4 | B0g_gen_random | P1_gp_human | 8 | 3.38 | 0.0 | 10.12 | 1.0 | 0 | 7 | 1 | 0.0 | 0.125 | 1.0 | -0.0292 |
| CC4 | B1_gp | P1_gp_human | 8 | 3.38 | 0.0 | 10.12 | 1.0 | 0 | 7 | 1 | 0.0 | 0.125 | 1.0 | -0.0756 |
| CC4 | O1_gp_hcode | P1_gp_human | 8 | 3.38 | 0.0 | 10.12 | 1.0 | 0 | 7 | 1 | 0.0 | 0.125 | 1.0 | 0.0185 |
| CC4 | O2_ridge_hcode | P1_gp_human | 8 | 3.38 | 0.0 | 10.12 | 1.0 | 0 | 7 | 1 | 0.0 | 0.125 | 1.0 | -0.0056 |
| CC4 | O3_gp_laya | P1_gp_human | 8 | 3.38 | 0.0 | 10.12 | 1.0 | 0 | 7 | 1 | 0.0 | 0.125 | 1.0 | -0.0282 |
| CC4 | O4_gp_hcode_laya | P1_gp_human | 8 | 3.38 | 0.0 | 10.12 | 1.0 | 0 | 7 | 1 | 0.0 | 0.125 | 1.0 | 0.0074 |
| CC5 | B0g_gen_random | P1_gp_human | 24 | -3.88 | -14.46 | 6.21 | 1.0 | 9 | 8 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | P1_gp_human | 24 | -4.25 | -12.88 | 4.58 | 1.0 | 11 | 9 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | P1_gp_human | 24 | -1.71 | -8.25 | 4.88 | 1.0 | 8 | 8 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | P1_gp_human | 24 | -0.92 | -10.0 | 7.67 | 1.0 | 9 | 8 | 7 | 0.958 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | P1_gp_human | 24 | -1.17 | -11.58 | 9.5 | 1.0 | 7 | 10 | 7 | 0.958 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | P1_gp_human | 24 | -5.38 | -12.42 | 1.38 | 1.0 | 12 | 8 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | O1_gp_hcode | 19 | -10.68 | -27.26 | 6.11 | 0.77 | 9 | 3 | 7 | 0.789 | 0.579 | 1.0 | -0.0479 |
| AT6b | B1_gp | O1_gp_hcode | 19 | 0.79 | -13.21 | 13.42 | 1.0 | 6 | 5 | 8 | 0.526 | 0.579 | 1.0 | -0.0392 |
| AT6b | O2_ridge_hcode | O1_gp_hcode | 19 | 15.05 | 5.21 | 26.37 | 0.0728 | 2 | 8 | 9 | 0.211 | 0.579 | 0.3516 | 5.7128 |
| AT6b | O3_gp_laya | O1_gp_hcode | 18 | -15.11 | -30.39 | 1.83 | 0.6377 | 12 | 2 | 4 | 0.889 | 0.556 | 0.5625 | -0.3557 |
| AT6b | O4_gp_hcode_laya | O1_gp_hcode | 18 | -16.11 | -36.17 | 4.67 | 0.77 | 8 | 5 | 5 | 0.722 | 0.556 | 1.0 | -1.2302 |
| AT6b | P1_gp_human | O1_gp_hcode | 19 | -17.58 | -35.79 | 2.26 | 0.6377 | 11 | 3 | 5 | 0.789 | 0.579 | 1.0 | -1.0144 |
| AT6b | B3_llmfals | O1_gp_hcode | 10 | -70.4 | -85.9 | -50.2 | 0.0352 | 9 | 0 | 1 | 1.0 | 0.6 | 0.875 | -3.9335 |
| AT6c | B0g_gen_random | O1_gp_hcode | 16 | 8.06 | -10.0 | 24.88 | 1.0 | 5 | 1 | 10 | 0.875 | 0.938 | 1.0 | -0.2029 |
| AT6c | B1_gp | O1_gp_hcode | 16 | 4.25 | -12.5 | 21.63 | 1.0 | 7 | 2 | 7 | 0.938 | 0.938 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | O1_gp_hcode | 15 | 21.67 | 4.27 | 38.8 | 0.2014 | 4 | 1 | 10 | 0.6 | 0.933 | 0.875 | 2.9301 |
| AT6c | O3_gp_laya | O1_gp_hcode | 15 | 14.93 | -3.27 | 31.13 | 0.6158 | 3 | 1 | 11 | 0.867 | 0.933 | 1.0 | 1.0581 |
| AT6c | O4_gp_hcode_laya | O1_gp_hcode | 15 | 1.6 | -14.73 | 18.27 | 1.0 | 6 | 1 | 8 | 0.867 | 0.933 | 1.0 | -1.4768 |
| AT6c | P1_gp_human | O1_gp_hcode | 16 | 2.06 | -11.38 | 15.31 | 1.0 | 7 | 1 | 8 | 1.0 | 0.938 | 1.0 | -0.1678 |
| AT6c | B3_llmfals | O1_gp_hcode | 7 | -51.57 | -63.86 | -39.14 | 0.1094 | 7 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.2691 |
| CC4 | B0g_gen_random | O1_gp_hcode | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | -0.0415 |
| CC4 | B1_gp | O1_gp_hcode | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | -0.0808 |
| CC4 | O2_ridge_hcode | O1_gp_hcode | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | -0.0171 |
| CC4 | O3_gp_laya | O1_gp_hcode | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | -0.0389 |
| CC4 | O4_gp_hcode_laya | O1_gp_hcode | 8 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 8 | 0 | 0.0 | 0.0 | 1.0 | -0.0257 |
| CC4 | P1_gp_human | O1_gp_hcode | 8 | -3.38 | -10.12 | 0.0 | 1.0 | 1 | 7 | 0 | 0.125 | 0.0 | 1.0 | -0.0185 |
| CC5 | B0g_gen_random | O1_gp_hcode | 24 | -2.17 | -10.88 | 5.25 | 1.0 | 8 | 10 | 6 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | O1_gp_hcode | 24 | -2.54 | -9.54 | 3.58 | 1.0 | 9 | 8 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | O1_gp_hcode | 24 | 0.79 | -8.62 | 10.67 | 1.0 | 9 | 8 | 7 | 0.958 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | O1_gp_hcode | 24 | 0.54 | -7.21 | 7.88 | 1.0 | 9 | 8 | 7 | 0.958 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | O1_gp_hcode | 24 | -3.67 | -8.92 | 0.71 | 1.0 | 11 | 8 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | O1_gp_hcode | 24 | 1.71 | -4.88 | 8.25 | 1.0 | 8 | 8 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | B3_llmfals | 10 | 69.2 | 49.4 | 85.1 | 0.0352 | 1 | 0 | 9 | 0.7 | 1.0 | 1.0 | 4.5756 |
| AT6b | B1_gp | B3_llmfals | 10 | 74.9 | 53.8 | 91.8 | 0.0352 | 1 | 0 | 9 | 0.5 | 1.0 | 0.375 | 5.5967 |
| AT6b | O1_gp_hcode | B3_llmfals | 10 | 70.4 | 50.2 | 85.9 | 0.0352 | 1 | 0 | 9 | 0.6 | 1.0 | 0.625 | 3.9335 |
| AT6b | O2_ridge_hcode | B3_llmfals | 10 | 80.9 | 59.4 | 97.1 | 0.0352 | 1 | 0 | 9 | 0.3 | 1.0 | 0.1406 | 9.519 |
| AT6b | O3_gp_laya | B3_llmfals | 10 | 57.3 | 38.4 | 73.8 | 0.0352 | 1 | 0 | 9 | 0.9 | 1.0 | 1.0 | 3.1923 |
| AT6b | O4_gp_hcode_laya | B3_llmfals | 10 | 62.3 | 41.7 | 79.9 | 0.0352 | 1 | 0 | 9 | 0.8 | 1.0 | 1.0 | 3.854 |
| AT6b | P1_gp_human | B3_llmfals | 10 | 52.7 | 32.9 | 72.4 | 0.0352 | 1 | 0 | 9 | 0.8 | 1.0 | 1.0 | 3.8091 |
| AT6c | B0g_gen_random | B3_llmfals | 7 | 61.71 | 37.86 | 83.57 | 0.1406 | 0 | 0 | 7 | 0.714 | 1.0 | 1.0 | 15.1989 |
| AT6c | B1_gp | B3_llmfals | 7 | 55.43 | 40.71 | 71.57 | 0.1406 | 0 | 0 | 7 | 1.0 | 1.0 | 1.0 | 13.291 |
| AT6c | O1_gp_hcode | B3_llmfals | 7 | 51.57 | 39.14 | 63.86 | 0.1406 | 0 | 0 | 7 | 1.0 | 1.0 | 1.0 | 13.2691 |
| AT6c | O2_ridge_hcode | B3_llmfals | 7 | 85.0 | 68.57 | 96.43 | 0.1406 | 0 | 0 | 7 | 0.286 | 1.0 | 0.4375 | 22.2241 |
| AT6c | O3_gp_laya | B3_llmfals | 7 | 57.57 | 33.71 | 81.01 | 0.1406 | 0 | 0 | 7 | 0.714 | 1.0 | 1.0 | 15.4749 |
| AT6c | O4_gp_hcode_laya | B3_llmfals | 7 | 60.86 | 39.86 | 80.86 | 0.1406 | 0 | 0 | 7 | 0.714 | 1.0 | 1.0 | 10.6639 |
| AT6c | P1_gp_human | B3_llmfals | 7 | 47.14 | 36.14 | 58.0 | 0.1406 | 0 | 0 | 7 | 1.0 | 1.0 | 1.0 | 13.3034 |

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

_IN PROGRESS (05_ablations.md)_


## LLM cost (gpt-5-mini; $0.25/1M in, $2/1M out; cap $60)


| item | campaigns/calls files | evals or calls | done | cost USD |
|---|---|---|---|---|

| hint_generation_gpt5mini | 1 | 17 | 1 | 0.394 |

| B3 AT6b | 14 | 54 | 13 | 0.623 |

| B3 AT6c | 10 | 43 | 10 | 0.453 |

| B3 CC4 | 2 | 125 | 1 | 1.907 |

| B3 CC5 | 3 | 105 | 2 | 2.065 |

| **total** | | | | **5.442** |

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
