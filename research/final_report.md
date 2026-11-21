# Final report — LLM/Laya code hints for surrogate-based CPS falsification (v2-final)

_Generated 2026-11-21 05:42 PST by `experiments/sf/report_v2.py`; observed results only. Sections marked IN PROGRESS had not finished when this file was generated._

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
| AT6b | B0_random | 16 | 0.062 | 0.125 | 0.312 | 0.312 | 0.312 | 0.142 | 0.556 | >100 | 22.4 | 1.62771 | 0.97174 | 71.0 | 0.0 |
| AT6b | B0g_gen_random | 16 | 0.062 | 0.188 | 0.438 | 0.625 | 0.812 | 0.57 | 0.934 | 68.0 | 49.9 | 1.24285 | -0.90652 | 51.8 | 0.0 |
| AT6b | B1_gp | 16 | 0.062 | 0.125 | 0.25 | 0.438 | 0.562 | 0.332 | 0.769 | 84.0 | 51.8 | 1.6119 | -0.14484 | 67.2 | 0.0 |
| AT6b | B2_ridge | 16 | 0.062 | 0.062 | 0.188 | 0.188 | 0.312 | 0.142 | 0.556 | >100 | 52.4 | 4.98005 | 4.47182 | 75.6 | 0.0 |
| AT6b | B3_llmfals | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.722 | 1.0 | 3.5 | 3.6 | -4.63833 | -4.63833 | 211.5 | 0.406 |
| AT6b | O1_gp_hcode | 15 | 0.067 | 0.133 | 0.133 | 0.467 | 0.6 | 0.357 | 0.802 | 78.0 | 58.7 | 1.72568 | -1.04777 | 77.7 | 0.0 |
| AT6b | O2_ridge_hcode | 14 | 0.071 | 0.071 | 0.071 | 0.143 | 0.214 | 0.076 | 0.476 | >100 | 47.7 | 8.25804 | 4.98005 | 83.4 | 0.0 |
| AT6b | O3_gp_laya | 14 | 0.071 | 0.071 | 0.357 | 0.643 | 0.857 | 0.601 | 0.96 | 64.0 | 53.9 | 0.975 | -0.96469 | 60.2 | 0.0 |
| AT6b | O4_gp_hcode_laya | 14 | 0.071 | 0.286 | 0.357 | 0.643 | 0.786 | 0.524 | 0.924 | 65.0 | 48.2 | 1.32844 | -1.27992 | 62.4 | 0.0 |
| AT6b | P1_gp_human | 16 | 0.062 | 0.25 | 0.625 | 0.75 | 0.875 | 0.64 | 0.965 | 44.0 | 42.9 | -0.74464 | -1.37527 | 46.4 | 0.0 |
| AT6c | B0_random | 13 | 0.0 | 0.077 | 0.154 | 0.308 | 0.462 | 0.232 | 0.709 | >100 | 57.8 | 5.6253 | 0.58267 | 74.2 | 0.0 |
| AT6c | B0g_gen_random | 13 | 0.0 | 0.231 | 0.462 | 0.692 | 0.846 | 0.578 | 0.957 | 61.0 | 51.9 | 0.63434 | -2.61945 | 52.5 | 0.0 |
| AT6c | B1_gp | 13 | 0.0 | 0.077 | 0.385 | 0.846 | 1.0 | 0.772 | 1.0 | 51.0 | 53.0 | 0.67575 | -1.90493 | 48.8 | 0.0 |
| AT6c | B2_ridge | 13 | 0.0 | 0.077 | 0.077 | 0.077 | 0.077 | 0.014 | 0.333 | >100 | 12.0 | 11.43906 | 8.07484 | 82.8 | 0.0 |
| AT6c | B3_llmfals | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.722 | 1.0 | 4.0 | 4.3 | -15.00039 | -15.00039 | 226.0 | 0.453 |
| AT6c | O1_gp_hcode | 12 | 0.0 | 0.083 | 0.583 | 0.833 | 0.917 | 0.646 | 0.985 | 46.0 | 48.0 | -0.37407 | -1.84479 | 109.1 | 0.0 |
| AT6c | O2_ridge_hcode | 12 | 0.0 | 0.083 | 0.333 | 0.5 | 0.583 | 0.32 | 0.807 | 74.0 | 50.7 | 5.08757 | -0.15877 | 141.7 | 0.0 |
| AT6c | O3_gp_laya | 11 | 0.0 | 0.182 | 0.364 | 0.636 | 0.818 | 0.523 | 0.949 | 58.0 | 52.3 | 1.11377 | -3.47822 | 63.9 | 0.0 |
| AT6c | O4_gp_hcode_laya | 11 | 0.0 | 0.273 | 0.455 | 0.818 | 0.818 | 0.523 | 0.949 | 59.0 | 42.7 | 3.12547 | -5.07207 | 114.3 | 0.0 |
| AT6c | P1_gp_human | 13 | 0.0 | 0.154 | 0.385 | 0.846 | 1.0 | 0.772 | 1.0 | 63.0 | 52.8 | 2.46237 | -1.90493 | 49.8 | 0.0 |
| CC4 | B0_random | 7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.354 | >100 |  | 1.77554 | 1.76976 | 129.0 | 0.0 |
| CC4 | B0g_gen_random | 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.39 | >100 |  | 1.75814 | 1.71968 | 118.3 | 0.0 |
| CC4 | B1_gp | 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.39 | >100 |  | 1.75362 | 1.67726 | 128.2 | 0.0 |
| CC4 | B2_ridge | 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.39 | >100 |  | 1.75664 | 1.7096 | 111.6 | 0.0 |
| CC4 | B3_llmfals | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 0.207 | 1.0 | 83.0 | 83.0 | 1.63971 | -0.04482 | 6521.7 | 1.301 |
| CC4 | O1_gp_hcode | 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.39 | >100 |  | 1.78411 | 1.76034 | 188.1 | 0.0 |
| CC4 | O2_ridge_hcode | 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.39 | >100 |  | 1.78421 | 1.73465 | 176.9 | 0.0 |
| CC4 | O3_gp_laya | 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.39 | >100 |  | 1.74203 | 1.72716 | 141.3 | 0.0 |
| CC4 | O4_gp_hcode_laya | 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.39 | >100 |  | 1.75186 | 1.73228 | 209.7 | 0.0 |
| CC4 | P1_gp_human | 6 | 0.0 | 0.0 | 0.0 | 0.167 | 0.167 | 0.03 | 0.564 | >100 | 74.0 | 1.75893 | 1.71866 | 137.6 | 0.0 |
| CC5 | B0_random | 20 | 0.35 | 0.65 | 0.8 | 0.85 | 1.0 | 0.839 | 1.0 | 17.5 | 27.6 | -0.97144 | -0.99949 | 33.9 | 0.0 |
| CC5 | B0g_gen_random | 19 | 0.368 | 0.579 | 0.842 | 0.947 | 1.0 | 0.832 | 1.0 | 14.0 | 24.3 | -0.98802 | -0.99605 | 28.8 | 0.0 |
| CC5 | B1_gp | 19 | 0.368 | 0.632 | 0.947 | 0.947 | 1.0 | 0.832 | 1.0 | 15.0 | 23.1 | -1.00038 | -1.00562 | 27.8 | 0.0 |
| CC5 | B2_ridge | 19 | 0.368 | 0.632 | 0.789 | 0.842 | 0.895 | 0.686 | 0.971 | 21.0 | 25.1 | -0.94683 | -0.95002 | 37.5 | 0.0 |
| CC5 | B3_llmfals | 1 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 0.207 | 1.0 | 63.0 | 63.0 | 0.04977 | -0.03924 | 5964.8 | 1.257 |
| CC5 | O1_gp_hcode | 19 | 0.368 | 0.632 | 0.842 | 1.0 | 1.0 | 0.832 | 1.0 | 17.0 | 23.6 | -0.94813 | -0.99605 | 31.5 | 0.0 |
| CC5 | O2_ridge_hcode | 19 | 0.368 | 0.579 | 0.842 | 0.947 | 0.947 | 0.754 | 0.991 | 15.0 | 22.9 | -0.06326 | -0.85876 | 33.8 | 0.0 |
| CC5 | O3_gp_laya | 19 | 0.368 | 0.789 | 0.842 | 0.947 | 0.947 | 0.754 | 0.991 | 16.0 | 19.8 | -0.95853 | -0.99605 | 33.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | 19 | 0.368 | 0.684 | 0.895 | 1.0 | 1.0 | 0.832 | 1.0 | 14.0 | 21.7 | -0.99841 | -0.99895 | 31.3 | 0.0 |
| CC5 | P1_gp_human | 19 | 0.368 | 0.684 | 0.895 | 0.947 | 1.0 | 0.832 | 1.0 | 16.0 | 23.7 | -0.96822 | -0.99895 | 35.0 | 0.0 |


### Paired comparisons (same seeds; TTFF censored at 101; Holm within spec × reference)


| property | method | ref | n_paired | ttff_diff_mean | ttff_ci_lo | ttff_ci_hi | ttff_p_holm | wins | ties | losses | fr_m | fr_ref | fr_mcnemar_p_holm | bestrho_diff_median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | B0g_gen_random | B1_gp | 16 | -13.81 | -29.13 | 1.25 | 0.6841 | 11 | 2 | 3 | 0.812 | 0.562 | 1.0 | -0.1799 |
| AT6b | O1_gp_hcode | B1_gp | 15 | 4.13 | -9.6 | 19.8 | 1.0 | 6 | 3 | 6 | 0.6 | 0.6 | 1.0 | 0.0392 |
| AT6b | O2_ridge_hcode | B1_gp | 14 | 17.43 | 3.93 | 32.79 | 0.2734 | 1 | 6 | 7 | 0.214 | 0.571 | 1.0 | 6.2431 |
| AT6b | O3_gp_laya | B1_gp | 14 | -11.5 | -28.64 | 6.86 | 0.9434 | 8 | 2 | 4 | 0.857 | 0.571 | 1.0 | -1.0121 |
| AT6b | O4_gp_hcode_laya | B1_gp | 14 | -12.64 | -31.57 | 7.0 | 0.9434 | 8 | 2 | 4 | 0.786 | 0.571 | 1.0 | -1.1622 |
| AT6b | P1_gp_human | B1_gp | 16 | -23.12 | -39.31 | -7.56 | 0.1522 | 9 | 1 | 6 | 0.875 | 0.562 | 1.0 | -0.929 |
| AT6b | B3_llmfals | B1_gp | 7 | -75.14 | -97.86 | -46.0 | 0.25 | 6 | 0 | 1 | 1.0 | 0.286 | 0.5625 | -6.7161 |
| AT6c | B0g_gen_random | B1_gp | 13 | 6.46 | -8.92 | 22.23 | 1.0 | 6 | 2 | 5 | 0.846 | 1.0 | 1.0 | 0.1095 |
| AT6c | O1_gp_hcode | B1_gp | 12 | -0.58 | -19.25 | 17.5 | 1.0 | 5 | 2 | 5 | 0.917 | 1.0 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | B1_gp | 12 | 18.67 | 4.75 | 32.67 | 0.2109 | 3 | 1 | 8 | 0.583 | 1.0 | 0.4375 | 3.599 |
| AT6c | O3_gp_laya | B1_gp | 11 | 7.91 | -7.18 | 22.36 | 1.0 | 3 | 1 | 7 | 0.818 | 1.0 | 1.0 | -0.3949 |
| AT6c | O4_gp_hcode_laya | B1_gp | 11 | 0.0 | -12.73 | 14.45 | 1.0 | 5 | 1 | 5 | 0.818 | 1.0 | 1.0 | -1.0299 |
| AT6c | P1_gp_human | B1_gp | 13 | -0.15 | -12.16 | 10.0 | 1.0 | 6 | 1 | 6 | 1.0 | 1.0 | 1.0 | -0.0574 |
| AT6c | B3_llmfals | B1_gp | 7 | -55.43 | -71.57 | -40.71 | 0.1094 | 7 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.291 |
| CC4 | B0g_gen_random | B1_gp | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | 0.0673 |
| CC4 | O1_gp_hcode | B1_gp | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | 0.0808 |
| CC4 | O2_ridge_hcode | B1_gp | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | 0.0407 |
| CC4 | O3_gp_laya | B1_gp | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | 0.034 |
| CC4 | O4_gp_hcode_laya | B1_gp | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | 0.0737 |
| CC4 | P1_gp_human | B1_gp | 6 | -4.5 | -13.5 | 0.0 | 1.0 | 1 | 5 | 0 | 0.167 | 0.0 | 1.0 | 0.0545 |
| CC5 | B0g_gen_random | B1_gp | 19 | 1.26 | -6.26 | 9.16 | 1.0 | 4 | 8 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B1_gp | 19 | 0.53 | -5.21 | 5.95 | 1.0 | 5 | 7 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B1_gp | 19 | 3.95 | -3.05 | 12.21 | 1.0 | 5 | 7 | 7 | 0.947 | 1.0 | 1.0 | 0.0047 |
| CC5 | O3_gp_laya | B1_gp | 19 | 1.0 | -3.05 | 5.95 | 1.0 | 6 | 8 | 5 | 0.947 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | B1_gp | 19 | -1.32 | -7.53 | 3.47 | 1.0 | 7 | 8 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B1_gp | 19 | 0.68 | -9.47 | 10.11 | 1.0 | 4 | 8 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B1_gp | B0g_gen_random | 16 | 13.81 | -1.25 | 29.13 | 0.6841 | 3 | 2 | 11 | 0.562 | 0.812 | 1.0 | 0.1799 |
| AT6b | O1_gp_hcode | B0g_gen_random | 15 | 15.4 | -1.07 | 33.0 | 0.6841 | 5 | 2 | 8 | 0.6 | 0.8 | 1.0 | 0.0479 |
| AT6b | O2_ridge_hcode | B0g_gen_random | 14 | 29.86 | 11.64 | 48.29 | 0.0859 | 1 | 3 | 10 | 0.214 | 0.786 | 0.1719 | 6.2512 |
| AT6b | O3_gp_laya | B0g_gen_random | 14 | 0.93 | -15.93 | 18.0 | 1.0 | 6 | 1 | 7 | 0.857 | 0.786 | 1.0 | 0.195 |
| AT6b | O4_gp_hcode_laya | B0g_gen_random | 14 | -0.21 | -16.72 | 18.29 | 1.0 | 8 | 1 | 5 | 0.786 | 0.786 | 1.0 | -0.3386 |
| AT6b | P1_gp_human | B0g_gen_random | 16 | -9.31 | -26.0 | 6.94 | 0.9025 | 8 | 1 | 7 | 0.875 | 0.812 | 1.0 | -0.5431 |
| AT6b | B3_llmfals | B0g_gen_random | 7 | -68.14 | -87.43 | -42.43 | 0.2188 | 6 | 0 | 1 | 1.0 | 0.714 | 1.0 | -4.0013 |
| AT6c | B1_gp | B0g_gen_random | 13 | -6.46 | -22.23 | 8.92 | 1.0 | 5 | 2 | 6 | 1.0 | 0.846 | 1.0 | -0.1095 |
| AT6c | O1_gp_hcode | B0g_gen_random | 12 | -3.67 | -23.09 | 17.58 | 1.0 | 7 | 1 | 4 | 0.917 | 0.833 | 1.0 | 0.9654 |
| AT6c | O2_ridge_hcode | B0g_gen_random | 12 | 15.58 | 1.58 | 29.17 | 0.4648 | 2 | 3 | 7 | 0.583 | 0.833 | 1.0 | 2.8692 |
| AT6c | O3_gp_laya | B0g_gen_random | 11 | 6.55 | -12.0 | 22.91 | 1.0 | 1 | 2 | 8 | 0.818 | 0.818 | 1.0 | 0.4058 |
| AT6c | O4_gp_hcode_laya | B0g_gen_random | 11 | -1.36 | -14.0 | 11.27 | 1.0 | 4 | 2 | 5 | 0.818 | 0.818 | 1.0 | -4.1865 |
| AT6c | P1_gp_human | B0g_gen_random | 13 | -6.62 | -23.38 | 9.31 | 1.0 | 6 | 1 | 6 | 1.0 | 0.846 | 1.0 | -0.9692 |
| AT6c | B3_llmfals | B0g_gen_random | 7 | -61.71 | -83.57 | -37.86 | 0.125 | 7 | 0 | 0 | 1.0 | 0.714 | 1.0 | -15.1989 |
| CC4 | B1_gp | B0g_gen_random | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | -0.0673 |
| CC4 | O1_gp_hcode | B0g_gen_random | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | 0.0415 |
| CC4 | O2_ridge_hcode | B0g_gen_random | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | 0.0136 |
| CC4 | O3_gp_laya | B0g_gen_random | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | -0.0033 |
| CC4 | O4_gp_hcode_laya | B0g_gen_random | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | 0.0076 |
| CC4 | P1_gp_human | B0g_gen_random | 6 | -4.5 | -13.5 | 0.0 | 1.0 | 1 | 5 | 0 | 0.167 | 0.0 | 1.0 | 0.0065 |
| CC5 | B1_gp | B0g_gen_random | 19 | -1.26 | -9.16 | 6.26 | 1.0 | 7 | 8 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B0g_gen_random | 19 | -0.74 | -7.89 | 6.26 | 1.0 | 5 | 9 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B0g_gen_random | 19 | 2.68 | -6.32 | 14.16 | 1.0 | 7 | 8 | 4 | 0.947 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | B0g_gen_random | 19 | -0.26 | -5.89 | 6.58 | 1.0 | 9 | 7 | 3 | 0.947 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | B0g_gen_random | 19 | -2.58 | -8.95 | 3.26 | 1.0 | 9 | 7 | 3 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B0g_gen_random | 19 | -0.58 | -11.42 | 11.05 | 1.0 | 7 | 7 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | P1_gp_human | 16 | 9.31 | -6.94 | 26.0 | 0.6709 | 7 | 1 | 8 | 0.812 | 0.875 | 1.0 | 0.5431 |
| AT6b | B1_gp | P1_gp_human | 16 | 23.12 | 7.56 | 39.31 | 0.1183 | 6 | 1 | 9 | 0.562 | 0.875 | 1.0 | 0.929 |
| AT6b | O1_gp_hcode | P1_gp_human | 15 | 23.93 | 5.07 | 42.07 | 0.1816 | 3 | 2 | 10 | 0.6 | 0.867 | 1.0 | 0.8549 |
| AT6b | O2_ridge_hcode | P1_gp_human | 14 | 39.71 | 23.43 | 56.0 | 0.0088 | 0 | 3 | 11 | 0.214 | 0.857 | 0.0352 | 5.7682 |
| AT6b | O3_gp_laya | P1_gp_human | 14 | 10.79 | -8.29 | 29.21 | 0.6709 | 4 | 1 | 9 | 0.857 | 0.857 | 1.0 | 0.0719 |
| AT6b | O4_gp_hcode_laya | P1_gp_human | 14 | 9.64 | -4.07 | 24.22 | 0.6709 | 4 | 3 | 7 | 0.786 | 0.857 | 1.0 | 0.1585 |
| AT6b | B3_llmfals | P1_gp_human | 7 | -42.71 | -63.86 | -22.43 | 0.1816 | 6 | 0 | 1 | 1.0 | 1.0 | 1.0 | -2.8278 |
| AT6c | B0g_gen_random | P1_gp_human | 13 | 6.62 | -9.31 | 23.38 | 1.0 | 6 | 1 | 6 | 0.846 | 1.0 | 1.0 | 0.9692 |
| AT6c | B1_gp | P1_gp_human | 13 | 0.15 | -10.0 | 12.16 | 1.0 | 6 | 1 | 6 | 1.0 | 1.0 | 1.0 | 0.0574 |
| AT6c | O1_gp_hcode | P1_gp_human | 12 | 0.42 | -16.42 | 17.0 | 1.0 | 5 | 1 | 6 | 0.917 | 1.0 | 1.0 | 0.4294 |
| AT6c | O2_ridge_hcode | P1_gp_human | 12 | 19.67 | 0.33 | 37.34 | 0.4336 | 3 | 1 | 8 | 0.583 | 1.0 | 0.4375 | 5.7815 |
| AT6c | O3_gp_laya | P1_gp_human | 11 | 12.0 | -3.82 | 28.45 | 1.0 | 5 | 1 | 5 | 0.818 | 1.0 | 1.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | P1_gp_human | 11 | 4.09 | -14.36 | 23.45 | 1.0 | 5 | 1 | 5 | 0.818 | 1.0 | 1.0 | 0.0 |
| AT6c | B3_llmfals | P1_gp_human | 7 | -47.14 | -58.0 | -36.14 | 0.125 | 7 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.3034 |
| CC4 | B0g_gen_random | P1_gp_human | 6 | 4.5 | 0.0 | 13.5 | 1.0 | 0 | 5 | 1 | 0.0 | 0.167 | 1.0 | -0.0065 |
| CC4 | B1_gp | P1_gp_human | 6 | 4.5 | 0.0 | 13.5 | 1.0 | 0 | 5 | 1 | 0.0 | 0.167 | 1.0 | -0.0545 |
| CC4 | O1_gp_hcode | P1_gp_human | 6 | 4.5 | 0.0 | 13.5 | 1.0 | 0 | 5 | 1 | 0.0 | 0.167 | 1.0 | 0.0438 |
| CC4 | O2_ridge_hcode | P1_gp_human | 6 | 4.5 | 0.0 | 13.5 | 1.0 | 0 | 5 | 1 | 0.0 | 0.167 | 1.0 | 0.0106 |
| CC4 | O3_gp_laya | P1_gp_human | 6 | 4.5 | 0.0 | 13.5 | 1.0 | 0 | 5 | 1 | 0.0 | 0.167 | 1.0 | 0.0085 |
| CC4 | O4_gp_hcode_laya | P1_gp_human | 6 | 4.5 | 0.0 | 13.5 | 1.0 | 0 | 5 | 1 | 0.0 | 0.167 | 1.0 | 0.0203 |
| CC5 | B0g_gen_random | P1_gp_human | 19 | 0.58 | -11.05 | 11.42 | 1.0 | 5 | 7 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | P1_gp_human | 19 | -0.68 | -10.11 | 9.47 | 1.0 | 7 | 8 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | P1_gp_human | 19 | -0.16 | -6.79 | 6.68 | 1.0 | 5 | 7 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | P1_gp_human | 19 | 3.26 | -4.47 | 10.95 | 1.0 | 6 | 7 | 6 | 0.947 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | P1_gp_human | 19 | 0.32 | -11.21 | 12.47 | 1.0 | 5 | 9 | 5 | 0.947 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | P1_gp_human | 19 | -2.0 | -9.16 | 4.9 | 1.0 | 8 | 7 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | O1_gp_hcode | 15 | -15.4 | -33.0 | 1.07 | 0.6958 | 8 | 2 | 5 | 0.8 | 0.6 | 1.0 | -0.0479 |
| AT6b | B1_gp | O1_gp_hcode | 15 | -4.13 | -19.8 | 9.6 | 1.0 | 6 | 3 | 6 | 0.6 | 0.6 | 1.0 | -0.0392 |
| AT6b | O2_ridge_hcode | O1_gp_hcode | 14 | 15.79 | 3.57 | 30.5 | 0.2461 | 2 | 5 | 7 | 0.214 | 0.643 | 0.6328 | 5.2011 |
| AT6b | O3_gp_laya | O1_gp_hcode | 14 | -13.14 | -31.36 | 7.64 | 1.0 | 9 | 2 | 3 | 0.857 | 0.643 | 1.0 | -0.1853 |
| AT6b | O4_gp_hcode_laya | O1_gp_hcode | 14 | -14.29 | -37.86 | 10.5 | 1.0 | 6 | 4 | 4 | 0.786 | 0.643 | 1.0 | -0.2879 |
| AT6b | P1_gp_human | O1_gp_hcode | 15 | -23.93 | -42.07 | -5.07 | 0.2461 | 10 | 2 | 3 | 0.867 | 0.6 | 1.0 | -0.8549 |
| AT6b | B3_llmfals | O1_gp_hcode | 7 | -65.0 | -85.0 | -40.29 | 0.2461 | 6 | 0 | 1 | 1.0 | 0.714 | 1.0 | -3.5376 |
| AT6c | B0g_gen_random | O1_gp_hcode | 12 | 3.67 | -17.58 | 23.09 | 1.0 | 4 | 1 | 7 | 0.833 | 0.917 | 1.0 | -0.9654 |
| AT6c | B1_gp | O1_gp_hcode | 12 | 0.58 | -17.5 | 19.25 | 1.0 | 5 | 2 | 5 | 1.0 | 0.917 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | O1_gp_hcode | 12 | 19.25 | -0.17 | 37.17 | 0.5098 | 3 | 1 | 8 | 0.583 | 0.917 | 1.0 | 3.9757 |
| AT6c | O3_gp_laya | O1_gp_hcode | 11 | 8.36 | -13.64 | 28.64 | 1.0 | 3 | 1 | 7 | 0.818 | 0.909 | 1.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | O1_gp_hcode | 11 | 0.45 | -19.73 | 20.55 | 1.0 | 5 | 1 | 5 | 0.818 | 0.909 | 1.0 | -2.3146 |
| AT6c | P1_gp_human | O1_gp_hcode | 12 | -0.42 | -17.0 | 16.42 | 1.0 | 6 | 1 | 5 | 1.0 | 0.917 | 1.0 | -0.4294 |
| AT6c | B3_llmfals | O1_gp_hcode | 7 | -51.57 | -63.86 | -39.14 | 0.1094 | 7 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.2691 |
| CC4 | B0g_gen_random | O1_gp_hcode | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | -0.0415 |
| CC4 | B1_gp | O1_gp_hcode | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | -0.0808 |
| CC4 | O2_ridge_hcode | O1_gp_hcode | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | -0.0299 |
| CC4 | O3_gp_laya | O1_gp_hcode | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | -0.0467 |
| CC4 | O4_gp_hcode_laya | O1_gp_hcode | 6 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 6 | 0 | 0.0 | 0.0 | 1.0 | -0.0279 |
| CC4 | P1_gp_human | O1_gp_hcode | 6 | -4.5 | -13.5 | 0.0 | 1.0 | 1 | 5 | 0 | 0.167 | 0.0 | 1.0 | -0.0438 |
| CC5 | B0g_gen_random | O1_gp_hcode | 19 | 0.74 | -6.26 | 7.89 | 1.0 | 5 | 9 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | O1_gp_hcode | 19 | -0.53 | -5.95 | 5.21 | 1.0 | 7 | 7 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | O1_gp_hcode | 19 | 3.42 | -2.95 | 12.63 | 1.0 | 6 | 7 | 6 | 0.947 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | O1_gp_hcode | 19 | 0.47 | -6.42 | 7.11 | 1.0 | 7 | 7 | 5 | 0.947 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | O1_gp_hcode | 19 | -1.84 | -5.63 | 1.79 | 1.0 | 8 | 7 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | O1_gp_hcode | 19 | 0.16 | -6.68 | 6.79 | 1.0 | 7 | 7 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | B3_llmfals | 7 | 68.14 | 42.43 | 87.43 | 0.2812 | 1 | 0 | 6 | 0.714 | 1.0 | 1.0 | 4.0013 |
| AT6b | B1_gp | B3_llmfals | 7 | 75.14 | 46.0 | 97.86 | 0.2812 | 1 | 0 | 6 | 0.286 | 1.0 | 0.5625 | 6.7161 |
| AT6b | O1_gp_hcode | B3_llmfals | 7 | 65.0 | 40.29 | 85.0 | 0.2812 | 1 | 0 | 6 | 0.714 | 1.0 | 1.0 | 3.5376 |
| AT6b | O2_ridge_hcode | B3_llmfals | 7 | 74.14 | 45.43 | 95.0 | 0.2812 | 1 | 0 | 6 | 0.429 | 1.0 | 0.75 | 3.9023 |
| AT6b | O3_gp_laya | B3_llmfals | 7 | 61.57 | 38.29 | 80.71 | 0.2812 | 1 | 0 | 6 | 0.857 | 1.0 | 1.0 | 3.1996 |
| AT6b | O4_gp_hcode_laya | B3_llmfals | 7 | 58.14 | 31.86 | 81.29 | 0.2812 | 1 | 0 | 6 | 0.857 | 1.0 | 1.0 | 3.6876 |
| AT6b | P1_gp_human | B3_llmfals | 7 | 42.71 | 22.43 | 63.86 | 0.2812 | 1 | 0 | 6 | 1.0 | 1.0 | 1.0 | 2.8278 |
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

_IN PROGRESS (05_ablations.md)_


## LLM cost (gpt-5-mini; $0.25/1M in, $2/1M out; cap $60)


| item | campaigns/calls files | evals or calls | done | cost USD |
|---|---|---|---|---|

| hint_generation_gpt5mini | 1 | 17 | 1 | 0.394 |

| B3 AT6b | 10 | 36 | 10 | 0.406 |

| B3 AT6c | 10 | 43 | 10 | 0.453 |

| B3 CC4 | 2 | 105 | 1 | 1.603 |

| B3 CC5 | 2 | 87 | 1 | 1.726 |

| **total** | | | | **4.583** |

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
