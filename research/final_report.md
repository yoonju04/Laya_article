# Final report — LLM/Laya code hints for surrogate-based CPS falsification (v2-final)

_Generated 2026-11-21 04:39 PST by `experiments/sf/report_v2.py`; observed results only. Sections marked IN PROGRESS had not finished when this file was generated._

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
| AT6b | B0_random | 6 | 0.167 | 0.167 | 0.333 | 0.333 | 0.333 | 0.097 | 0.7 | >100 | 15.0 | 4.15242 | 0.74844 | 63.6 | 0.0 |
| AT6b | B0g_gen_random | 6 | 0.167 | 0.167 | 0.167 | 0.5 | 0.833 | 0.436 | 0.97 | 75.0 | 60.6 | 3.88883 | -0.93118 | 54.8 | 0.0 |
| AT6b | B1_gp | 5 | 0.2 | 0.2 | 0.4 | 0.4 | 0.4 | 0.118 | 0.769 | >100 | 24.5 | 1.42285 | 0.16749 | 59.6 | 0.0 |
| AT6b | B2_ridge | 5 | 0.2 | 0.2 | 0.2 | 0.2 | 0.4 | 0.118 | 0.769 | >100 | 50.5 | 7.28971 | 2.69467 | 65.6 | 0.0 |
| AT6b | B3_llmfals | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.722 | 1.0 | 3.5 | 3.6 | -4.63833 | -4.63833 | 211.5 | 0.406 |
| AT6b | O1_gp_hcode | 5 | 0.2 | 0.2 | 0.2 | 0.8 | 0.8 | 0.376 | 0.964 | 70.0 | 51.8 | 1.12892 | -1.45746 | 59.1 | 0.0 |
| AT6b | O2_ridge_hcode | 5 | 0.2 | 0.2 | 0.2 | 0.4 | 0.4 | 0.118 | 0.769 | >100 | 32.0 | 7.10037 | 0.13897 | 64.4 | 0.0 |
| AT6b | O3_gp_laya | 5 | 0.2 | 0.2 | 0.2 | 0.6 | 0.8 | 0.376 | 0.964 | 73.0 | 54.8 | 2.55176 | -1.45746 | 60.1 | 0.0 |
| AT6b | O4_gp_hcode_laya | 5 | 0.2 | 0.4 | 0.4 | 0.8 | 1.0 | 0.566 | 1.0 | 62.0 | 47.6 | 3.24108 | -1.46817 | 44.7 | 0.0 |
| AT6b | P1_gp_human | 5 | 0.2 | 0.4 | 0.6 | 0.8 | 1.0 | 0.566 | 1.0 | 50.0 | 44.0 | -0.22685 | -1.62253 | 37.8 | 0.0 |
| AT6c | B0_random | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.333 | 0.061 | 0.792 | >100 | 96.0 | 9.85591 | 3.20703 | 88.8 | 0.0 |
| AT6c | B0g_gen_random | 3 | 0.0 | 0.0 | 0.333 | 0.333 | 0.667 | 0.208 | 0.939 | 93.0 | 63.0 | 3.69682 | -0.88552 | 62.0 | 0.0 |
| AT6c | B1_gp | 3 | 0.0 | 0.0 | 0.333 | 0.333 | 1.0 | 0.438 | 1.0 | 86.0 | 74.0 | 8.90643 | -1.1725 | 63.4 | 0.0 |
| AT6c | B2_ridge | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.562 | >100 |  | 11.43906 | 11.43906 | 82.7 | 0.0 |
| AT6c | B3_llmfals | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.722 | 1.0 | 4.0 | 4.3 | -15.00039 | -15.00039 | 226.0 | 0.453 |
| AT6c | O1_gp_hcode | 3 | 0.0 | 0.0 | 0.667 | 1.0 | 1.0 | 0.438 | 1.0 | 41.0 | 50.0 | -0.47968 | -2.25285 | 99.1 | 0.0 |
| AT6c | O2_ridge_hcode | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.333 | 0.061 | 0.792 | >100 | 79.0 | 19.75561 | 4.53084 | 170.5 | 0.0 |
| AT6c | O3_gp_laya | 3 | 0.0 | 0.0 | 0.667 | 0.667 | 0.667 | 0.208 | 0.939 | 45.0 | 37.5 | -0.47968 | -0.47968 | 55.9 | 0.0 |
| AT6c | O4_gp_hcode_laya | 3 | 0.0 | 0.0 | 0.0 | 0.333 | 0.333 | 0.061 | 0.792 | >100 | 73.0 | 4.33852 | 0.10569 | 184.6 | 0.0 |
| AT6c | P1_gp_human | 3 | 0.0 | 0.0 | 0.667 | 1.0 | 1.0 | 0.438 | 1.0 | 40.0 | 48.3 | -1.1725 | -1.1725 | 41.8 | 0.0 |
| CC4 | B0_random | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.658 | >100 |  | 1.80779 | 1.75427 | 130.3 | 0.0 |
| CC4 | B0g_gen_random | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.658 | >100 |  | 1.79352 | 1.75729 | 115.4 | 0.0 |
| CC4 | B1_gp | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.658 | >100 |  | 1.75615 | 1.67617 | 120.1 | 0.0 |
| CC4 | B2_ridge | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 1.73494 | 1.70609 | 111.8 | 0.0 |
| CC4 | O1_gp_hcode | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 1.8105 | 1.8105 | 182.8 | 0.0 |
| CC4 | O2_ridge_hcode | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 1.78883 | 1.73007 | 164.1 | 0.0 |
| CC4 | O3_gp_laya | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 1.73358 | 1.7284 | 127.7 | 0.0 |
| CC4 | O4_gp_hcode_laya | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 1.7449 | 1.73984 | 187.6 | 0.0 |
| CC4 | P1_gp_human | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 1.78775 | 1.7077 | 141.0 | 0.0 |
| CC5 | B0_random | 6 | 0.333 | 0.667 | 0.833 | 0.833 | 1.0 | 0.61 | 1.0 | 19.5 | 28.0 | -0.97289 | -0.99949 | 36.0 | 0.0 |
| CC5 | B0g_gen_random | 6 | 0.333 | 0.667 | 0.833 | 1.0 | 1.0 | 0.61 | 1.0 | 14.5 | 24.7 | -0.97289 | -0.97289 | 27.9 | 0.0 |
| CC5 | B1_gp | 6 | 0.333 | 0.5 | 0.833 | 0.833 | 1.0 | 0.61 | 1.0 | 22.0 | 33.2 | -0.97289 | -0.99967 | 39.0 | 0.0 |
| CC5 | B2_ridge | 6 | 0.333 | 0.5 | 0.833 | 1.0 | 1.0 | 0.61 | 1.0 | 28.5 | 30.5 | -0.94842 | -0.96591 | 33.1 | 0.0 |
| CC5 | O1_gp_hcode | 5 | 0.2 | 0.6 | 0.8 | 1.0 | 1.0 | 0.566 | 1.0 | 19.0 | 27.4 | -0.94813 | -1.00848 | 34.9 | 0.0 |
| CC5 | O2_ridge_hcode | 5 | 0.2 | 0.4 | 0.6 | 0.8 | 0.8 | 0.376 | 0.964 | 28.0 | 28.5 | -0.04328 | -0.04328 | 51.2 | 0.0 |
| CC5 | O3_gp_laya | 5 | 0.2 | 0.6 | 0.8 | 0.8 | 0.8 | 0.376 | 0.964 | 18.0 | 19.0 | -0.94683 | -0.94683 | 49.5 | 0.0 |
| CC5 | O4_gp_hcode_laya | 5 | 0.2 | 0.6 | 1.0 | 1.0 | 1.0 | 0.566 | 1.0 | 25.0 | 27.4 | -0.98553 | -0.98553 | 37.1 | 0.0 |
| CC5 | P1_gp_human | 5 | 0.2 | 0.6 | 0.8 | 1.0 | 1.0 | 0.566 | 1.0 | 16.0 | 26.4 | -0.92825 | -0.94683 | 35.9 | 0.0 |


### Paired comparisons (same seeds; TTFF censored at 101; Holm within spec × reference)


| property | method | ref | n_paired | ttff_diff_mean | ttff_ci_lo | ttff_ci_hi | ttff_p_holm | wins | ties | losses | fr_m | fr_ref | fr_mcnemar_p_holm | bestrho_diff_median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | B0g_gen_random | B1_gp | 5 | -3.4 | -24.8 | 27.4 | 1.0 | 3 | 1 | 1 | 0.8 | 0.4 | 1.0 | -1.5661 |
| AT6b | O1_gp_hcode | B1_gp | 5 | -8.8 | -24.4 | 6.4 | 1.0 | 2 | 2 | 1 | 0.8 | 0.4 | 1.0 | -1.3912 |
| AT6b | O2_ridge_hcode | B1_gp | 5 | 3.0 | 0.0 | 9.0 | 1.0 | 0 | 4 | 1 | 0.4 | 0.4 | 1.0 | 0.0 |
| AT6b | O3_gp_laya | B1_gp | 5 | -6.4 | -28.4 | 14.8 | 1.0 | 2 | 2 | 1 | 0.8 | 0.4 | 1.0 | -1.8792 |
| AT6b | O4_gp_hcode_laya | B1_gp | 5 | -22.8 | -50.24 | 3.4 | 1.0 | 3 | 1 | 1 | 1.0 | 0.4 | 1.0 | -2.6957 |
| AT6b | P1_gp_human | B1_gp | 5 | -26.4 | -57.8 | 1.0 | 1.0 | 3 | 1 | 1 | 1.0 | 0.4 | 1.0 | -2.7631 |
| AT6b | B3_llmfals | B1_gp | 5 | -66.4 | -97.8 | -26.2 | 1.0 | 4 | 0 | 1 | 1.0 | 0.4 | 1.0 | -6.7161 |
| AT6c | B0g_gen_random | B1_gp | 3 | 1.67 | -53.0 | 58.0 | 1.0 | 1 | 1 | 1 | 0.667 | 1.0 | 1.0 | 1.9079 |
| AT6c | O1_gp_hcode | B1_gp | 3 | -24.0 | -59.0 | 32.0 | 1.0 | 2 | 0 | 1 | 1.0 | 1.0 | 1.0 | -0.3949 |
| AT6c | O2_ridge_hcode | B1_gp | 3 | 19.67 | -7.0 | 58.0 | 1.0 | 1 | 0 | 2 | 0.333 | 1.0 | 1.0 | 5.7033 |
| AT6c | O3_gp_laya | B1_gp | 3 | -15.33 | -41.0 | 8.0 | 1.0 | 2 | 0 | 1 | 0.667 | 1.0 | 1.0 | -0.3949 |
| AT6c | O4_gp_hcode_laya | B1_gp | 3 | 17.67 | -13.0 | 58.0 | 1.0 | 1 | 0 | 2 | 0.333 | 1.0 | 1.0 | 3.1464 |
| AT6c | P1_gp_human | B1_gp | 3 | -25.67 | -55.0 | -3.0 | 1.0 | 3 | 0 | 0 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6c | B3_llmfals | B1_gp | 3 | -69.67 | -90.0 | -37.0 | 1.0 | 3 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.291 |
| CC4 | B0g_gen_random | B1_gp | 2 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 2 | 0 | 0.0 | 0.0 | 1.0 | 0.0811 |
| CC5 | B0g_gen_random | B1_gp | 6 | -8.5 | -24.17 | 5.33 | 1.0 | 2 | 2 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B1_gp | 5 | -10.4 | -20.8 | -1.6 | 1.0 | 3 | 1 | 1 | 1.0 | 1.0 | 1.0 | -0.0352 |
| CC5 | O2_ridge_hcode | B1_gp | 5 | 5.2 | -19.4 | 35.6 | 1.0 | 3 | 1 | 1 | 0.8 | 1.0 | 1.0 | 0.0346 |
| CC5 | O3_gp_laya | B1_gp | 5 | -2.4 | -8.2 | 2.8 | 1.0 | 2 | 2 | 1 | 0.8 | 1.0 | 1.0 | 0.0532 |
| CC5 | O4_gp_hcode_laya | B1_gp | 5 | -10.4 | -27.8 | -0.8 | 1.0 | 4 | 1 | 0 | 1.0 | 1.0 | 1.0 | -0.006 |
| CC5 | P1_gp_human | B1_gp | 5 | -11.4 | -39.6 | 10.6 | 1.0 | 2 | 2 | 1 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B1_gp | B0g_gen_random | 5 | 3.4 | -27.4 | 24.8 | 1.0 | 1 | 1 | 3 | 0.4 | 0.8 | 1.0 | 1.5661 |
| AT6b | O1_gp_hcode | B0g_gen_random | 5 | -5.4 | -25.2 | 13.6 | 1.0 | 3 | 1 | 1 | 0.8 | 0.8 | 1.0 | 0.0 |
| AT6b | O2_ridge_hcode | B0g_gen_random | 5 | 6.4 | -18.4 | 24.8 | 1.0 | 1 | 1 | 3 | 0.4 | 0.8 | 1.0 | 0.6027 |
| AT6b | O3_gp_laya | B0g_gen_random | 5 | -3.0 | -16.4 | 12.6 | 1.0 | 3 | 1 | 1 | 0.8 | 0.8 | 1.0 | 0.0 |
| AT6b | O4_gp_hcode_laya | B0g_gen_random | 5 | -19.4 | -37.2 | -2.8 | 1.0 | 4 | 1 | 0 | 1.0 | 0.8 | 1.0 | -0.6387 |
| AT6b | P1_gp_human | B0g_gen_random | 5 | -23.0 | -47.4 | 1.4 | 1.0 | 3 | 1 | 1 | 1.0 | 0.8 | 1.0 | 0.0 |
| AT6b | B3_llmfals | B0g_gen_random | 6 | -62.83 | -83.33 | -34.0 | 0.5625 | 5 | 0 | 1 | 1.0 | 0.833 | 1.0 | -3.5009 |
| AT6c | B1_gp | B0g_gen_random | 3 | -1.67 | -58.0 | 53.0 | 1.0 | 1 | 1 | 1 | 1.0 | 0.667 | 1.0 | -1.9079 |
| AT6c | O1_gp_hcode | B0g_gen_random | 3 | -25.67 | -59.0 | 8.0 | 1.0 | 2 | 0 | 1 | 1.0 | 0.667 | 1.0 | 0.4058 |
| AT6c | O2_ridge_hcode | B0g_gen_random | 3 | 18.0 | 0.0 | 46.0 | 1.0 | 0 | 1 | 2 | 0.333 | 0.667 | 1.0 | -3.5085 |
| AT6c | O3_gp_laya | B0g_gen_random | 3 | -17.0 | -71.0 | 12.0 | 1.0 | 1 | 0 | 2 | 0.667 | 0.667 | 1.0 | 0.4058 |
| AT6c | O4_gp_hcode_laya | B0g_gen_random | 3 | 16.0 | 0.0 | 40.0 | 1.0 | 0 | 1 | 2 | 0.333 | 0.667 | 1.0 | -4.1865 |
| AT6c | P1_gp_human | B0g_gen_random | 3 | -27.33 | -61.0 | 34.0 | 1.0 | 2 | 0 | 1 | 1.0 | 0.667 | 1.0 | -1.149 |
| AT6c | B3_llmfals | B0g_gen_random | 3 | -71.33 | -95.0 | -29.0 | 1.0 | 3 | 0 | 0 | 1.0 | 0.667 | 1.0 | -15.1989 |
| CC4 | B1_gp | B0g_gen_random | 2 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 2 | 0 | 0.0 | 0.0 | 1.0 | -0.0811 |
| CC5 | B1_gp | B0g_gen_random | 6 | 8.5 | -5.33 | 24.17 | 1.0 | 2 | 2 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B0g_gen_random | 5 | -0.2 | -13.4 | 9.6 | 1.0 | 1 | 2 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B0g_gen_random | 5 | 15.4 | -8.2 | 52.8 | 1.0 | 2 | 1 | 2 | 0.8 | 1.0 | 1.0 | 0.0791 |
| CC5 | O3_gp_laya | B0g_gen_random | 5 | 7.8 | -11.6 | 27.6 | 1.0 | 2 | 1 | 2 | 0.8 | 1.0 | 1.0 | 0.0139 |
| CC5 | O4_gp_hcode_laya | B0g_gen_random | 5 | -0.2 | -11.8 | 14.0 | 1.0 | 3 | 1 | 1 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B0g_gen_random | 5 | -1.2 | -22.2 | 24.4 | 1.0 | 3 | 1 | 1 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | P1_gp_human | 5 | 23.0 | -1.4 | 47.4 | 1.0 | 1 | 1 | 3 | 0.8 | 1.0 | 1.0 | 0.0 |
| AT6b | B1_gp | P1_gp_human | 5 | 26.4 | -1.0 | 57.8 | 1.0 | 1 | 1 | 3 | 0.4 | 1.0 | 1.0 | 2.7631 |
| AT6b | O1_gp_hcode | P1_gp_human | 5 | 17.6 | -10.4 | 50.8 | 1.0 | 1 | 1 | 3 | 0.8 | 1.0 | 1.0 | 1.0144 |
| AT6b | O2_ridge_hcode | P1_gp_human | 5 | 29.4 | 4.0 | 58.82 | 1.0 | 0 | 1 | 4 | 0.4 | 1.0 | 1.0 | 3.4361 |
| AT6b | O3_gp_laya | P1_gp_human | 5 | 20.0 | -8.0 | 53.8 | 1.0 | 1 | 1 | 3 | 0.8 | 1.0 | 1.0 | 0.791 |
| AT6b | O4_gp_hcode_laya | P1_gp_human | 5 | 3.6 | -13.4 | 17.8 | 1.0 | 1 | 1 | 3 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B3_llmfals | P1_gp_human | 5 | -40.0 | -68.6 | -11.0 | 1.0 | 4 | 0 | 1 | 1.0 | 1.0 | 1.0 | -2.3157 |
| AT6c | B0g_gen_random | P1_gp_human | 3 | 27.33 | -34.0 | 61.0 | 1.0 | 1 | 0 | 2 | 0.667 | 1.0 | 1.0 | 1.149 |
| AT6c | B1_gp | P1_gp_human | 3 | 25.67 | 3.0 | 55.0 | 1.0 | 0 | 0 | 3 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6c | O1_gp_hcode | P1_gp_human | 3 | 1.67 | -26.0 | 35.0 | 1.0 | 2 | 0 | 1 | 1.0 | 1.0 | 1.0 | -0.0342 |
| AT6c | O2_ridge_hcode | P1_gp_human | 3 | 45.33 | 12.0 | 63.0 | 1.0 | 0 | 0 | 3 | 0.333 | 1.0 | 1.0 | 5.7033 |
| AT6c | O3_gp_laya | P1_gp_human | 3 | 10.33 | -22.0 | 63.0 | 1.0 | 2 | 0 | 1 | 0.667 | 1.0 | 1.0 | -0.0342 |
| AT6c | O4_gp_hcode_laya | P1_gp_human | 3 | 43.33 | 6.0 | 63.0 | 1.0 | 0 | 0 | 3 | 0.333 | 1.0 | 1.0 | 3.1464 |
| AT6c | B3_llmfals | P1_gp_human | 3 | -44.0 | -63.0 | -34.0 | 1.0 | 3 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.3034 |
| CC5 | B0g_gen_random | P1_gp_human | 5 | 1.2 | -24.4 | 22.2 | 1.0 | 1 | 1 | 3 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | P1_gp_human | 5 | 11.4 | -10.6 | 39.6 | 1.0 | 1 | 2 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | P1_gp_human | 5 | 1.0 | -19.6 | 21.4 | 1.0 | 1 | 1 | 3 | 1.0 | 1.0 | 1.0 | -0.1141 |
| CC5 | O2_ridge_hcode | P1_gp_human | 5 | 16.6 | 2.2 | 31.2 | 1.0 | 1 | 1 | 3 | 0.8 | 1.0 | 1.0 | 0.0346 |
| CC5 | O3_gp_laya | P1_gp_human | 5 | 9.0 | -17.6 | 43.8 | 1.0 | 1 | 2 | 2 | 0.8 | 1.0 | 1.0 | 0.0567 |
| CC5 | O4_gp_hcode_laya | P1_gp_human | 5 | 1.0 | -12.6 | 12.6 | 1.0 | 2 | 1 | 2 | 1.0 | 1.0 | 1.0 | -0.0068 |
| AT6b | B0g_gen_random | O1_gp_hcode | 5 | 5.4 | -13.6 | 25.2 | 1.0 | 1 | 1 | 3 | 0.8 | 0.8 | 1.0 | 0.0 |
| AT6b | B1_gp | O1_gp_hcode | 5 | 8.8 | -6.4 | 24.4 | 1.0 | 1 | 2 | 2 | 0.4 | 0.8 | 1.0 | 1.3912 |
| AT6b | O2_ridge_hcode | O1_gp_hcode | 5 | 11.8 | -0.4 | 24.4 | 1.0 | 1 | 2 | 2 | 0.4 | 0.8 | 1.0 | 1.2414 |
| AT6b | O3_gp_laya | O1_gp_hcode | 5 | 2.4 | -4.8 | 10.8 | 1.0 | 1 | 2 | 2 | 0.8 | 0.8 | 1.0 | -0.1472 |
| AT6b | O4_gp_hcode_laya | O1_gp_hcode | 5 | -14.0 | -45.6 | 3.6 | 1.0 | 1 | 3 | 1 | 1.0 | 0.8 | 1.0 | 0.0 |
| AT6b | P1_gp_human | O1_gp_hcode | 5 | -17.6 | -50.8 | 10.4 | 1.0 | 3 | 1 | 1 | 1.0 | 0.8 | 1.0 | -1.0144 |
| AT6b | B3_llmfals | O1_gp_hcode | 5 | -57.6 | -83.8 | -25.2 | 1.0 | 4 | 0 | 1 | 1.0 | 0.8 | 1.0 | -3.5376 |
| AT6c | B0g_gen_random | O1_gp_hcode | 3 | 25.67 | -8.0 | 59.0 | 1.0 | 1 | 0 | 2 | 0.667 | 1.0 | 1.0 | -0.4058 |
| AT6c | B1_gp | O1_gp_hcode | 3 | 24.0 | -32.0 | 59.0 | 1.0 | 1 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.3949 |
| AT6c | O2_ridge_hcode | O1_gp_hcode | 3 | 43.67 | 26.0 | 67.0 | 1.0 | 0 | 0 | 3 | 0.333 | 1.0 | 1.0 | 10.3677 |
| AT6c | O3_gp_laya | O1_gp_hcode | 3 | 8.67 | -45.0 | 67.0 | 1.0 | 1 | 0 | 2 | 0.667 | 1.0 | 1.0 | 5.5221 |
| AT6c | O4_gp_hcode_laya | O1_gp_hcode | 3 | 41.67 | 26.0 | 67.0 | 1.0 | 0 | 0 | 3 | 0.333 | 1.0 | 1.0 | 2.3585 |
| AT6c | P1_gp_human | O1_gp_hcode | 3 | -1.67 | -35.0 | 26.0 | 1.0 | 1 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.0342 |
| AT6c | B3_llmfals | O1_gp_hcode | 3 | -45.67 | -69.0 | -31.0 | 1.0 | 3 | 0 | 0 | 1.0 | 1.0 | 1.0 | -13.2691 |
| CC5 | B0g_gen_random | O1_gp_hcode | 5 | 0.2 | -9.6 | 13.4 | 1.0 | 2 | 2 | 1 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | O1_gp_hcode | 5 | 10.4 | 1.6 | 20.8 | 1.0 | 1 | 1 | 3 | 1.0 | 1.0 | 1.0 | 0.0352 |
| CC5 | O2_ridge_hcode | O1_gp_hcode | 5 | 15.6 | -1.2 | 44.6 | 1.0 | 2 | 1 | 2 | 0.8 | 1.0 | 1.0 | 0.9652 |
| CC5 | O3_gp_laya | O1_gp_hcode | 5 | 8.0 | -0.8 | 23.4 | 1.0 | 2 | 1 | 2 | 0.8 | 1.0 | 1.0 | 0.1783 |
| CC5 | O4_gp_hcode_laya | O1_gp_hcode | 5 | 0.0 | -7.6 | 6.8 | 1.0 | 2 | 1 | 2 | 1.0 | 1.0 | 1.0 | 0.0291 |
| CC5 | P1_gp_human | O1_gp_hcode | 5 | -1.0 | -21.4 | 19.6 | 1.0 | 3 | 1 | 1 | 1.0 | 1.0 | 1.0 | 0.1141 |
| AT6b | B0g_gen_random | B3_llmfals | 6 | 62.83 | 34.0 | 83.33 | 0.5625 | 1 | 0 | 5 | 0.833 | 1.0 | 1.0 | 3.5009 |
| AT6b | B1_gp | B3_llmfals | 5 | 66.4 | 26.2 | 97.8 | 0.875 | 1 | 0 | 4 | 0.4 | 1.0 | 1.0 | 6.7161 |
| AT6b | O1_gp_hcode | B3_llmfals | 5 | 57.6 | 25.2 | 83.8 | 0.875 | 1 | 0 | 4 | 0.8 | 1.0 | 1.0 | 3.5376 |
| AT6b | O2_ridge_hcode | B3_llmfals | 5 | 69.4 | 29.2 | 97.8 | 0.875 | 1 | 0 | 4 | 0.4 | 1.0 | 1.0 | 3.6876 |
| AT6b | O3_gp_laya | B3_llmfals | 5 | 60.0 | 27.4 | 84.8 | 0.875 | 1 | 0 | 4 | 0.8 | 1.0 | 1.0 | 3.1996 |
| AT6b | O4_gp_hcode_laya | B3_llmfals | 5 | 43.6 | 16.0 | 68.0 | 0.875 | 1 | 0 | 4 | 1.0 | 1.0 | 1.0 | 2.9618 |
| AT6b | P1_gp_human | B3_llmfals | 5 | 40.0 | 11.0 | 68.6 | 0.875 | 1 | 0 | 4 | 1.0 | 1.0 | 1.0 | 2.3157 |
| AT6c | B0g_gen_random | B3_llmfals | 3 | 71.33 | 29.0 | 95.0 | 1.0 | 0 | 0 | 3 | 0.667 | 1.0 | 1.0 | 15.1989 |
| AT6c | B1_gp | B3_llmfals | 3 | 69.67 | 37.0 | 90.0 | 1.0 | 0 | 0 | 3 | 1.0 | 1.0 | 1.0 | 13.291 |
| AT6c | O1_gp_hcode | B3_llmfals | 3 | 45.67 | 31.0 | 69.0 | 1.0 | 0 | 0 | 3 | 1.0 | 1.0 | 1.0 | 13.2691 |
| AT6c | O2_ridge_hcode | B3_llmfals | 3 | 89.33 | 75.0 | 98.0 | 1.0 | 0 | 0 | 3 | 0.333 | 1.0 | 1.0 | 13.8336 |
| AT6c | O3_gp_laya | B3_llmfals | 3 | 54.33 | 24.0 | 98.0 | 1.0 | 0 | 0 | 3 | 0.667 | 1.0 | 1.0 | 13.2691 |
| AT6c | O4_gp_hcode_laya | B3_llmfals | 3 | 87.33 | 69.0 | 98.0 | 1.0 | 0 | 0 | 3 | 0.333 | 1.0 | 1.0 | 11.2767 |
| AT6c | P1_gp_human | B3_llmfals | 3 | 44.0 | 34.0 | 63.0 | 1.0 | 0 | 0 | 3 | 1.0 | 1.0 | 1.0 | 13.3034 |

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

_IN PROGRESS (05_ablations.md)_


## LLM cost (gpt-5-mini; $0.25/1M in, $2/1M out; cap $60)


| item | campaigns/calls files | evals or calls | done | cost USD |
|---|---|---|---|---|

| hint_generation_gpt5mini | 1 | 17 | 1 | 0.394 |

| B3 AT6b | 10 | 36 | 10 | 0.406 |

| B3 AT6c | 10 | 43 | 10 | 0.453 |

| B3 CC4 | 1 | 57 | 0 | 0.856 |

| B3 CC5 | 1 | 44 | 0 | 0.881 |

| **total** | | | | **2.991** |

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
