# Final report — LLM/Laya code hints for surrogate-based CPS falsification (v2-final)

_Generated 2026-11-21 05:11 PST by `experiments/sf/report_v2.py`; observed results only. Sections marked IN PROGRESS had not finished when this file was generated._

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
| AT6b | B0_random | 10 | 0.1 | 0.1 | 0.2 | 0.2 | 0.2 | 0.057 | 0.51 | >100 | 15.0 | 6.4294 | 1.28821 | 78.5 | 0.0 |
| AT6b | B0g_gen_random | 10 | 0.1 | 0.2 | 0.3 | 0.5 | 0.7 | 0.397 | 0.892 | 75.0 | 49.1 | 3.88883 | -0.48892 | 54.7 | 0.0 |
| AT6b | B1_gp | 10 | 0.1 | 0.2 | 0.4 | 0.5 | 0.5 | 0.237 | 0.763 | 84.5 | 33.6 | 1.2987 | 0.04524 | 59.2 | 0.0 |
| AT6b | B2_ridge | 10 | 0.1 | 0.1 | 0.2 | 0.2 | 0.3 | 0.108 | 0.603 | >100 | 47.0 | 6.29631 | 4.6217 | 71.9 | 0.0 |
| AT6b | B3_llmfals | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.722 | 1.0 | 3.5 | 3.6 | -4.63833 | -4.63833 | 211.5 | 0.406 |
| AT6b | O1_gp_hcode | 10 | 0.1 | 0.2 | 0.2 | 0.6 | 0.6 | 0.313 | 0.832 | 73.0 | 49.3 | 1.36479 | -1.27992 | 71.4 | 0.0 |
| AT6b | O2_ridge_hcode | 9 | 0.111 | 0.111 | 0.111 | 0.222 | 0.333 | 0.121 | 0.646 | >100 | 47.7 | 9.41572 | 5.9408 | 77.0 | 0.0 |
| AT6b | O3_gp_laya | 9 | 0.111 | 0.111 | 0.333 | 0.667 | 0.889 | 0.565 | 0.98 | 63.0 | 53.0 | 1.26656 | -1.7838 | 56.0 | 0.0 |
| AT6b | O4_gp_hcode_laya | 8 | 0.125 | 0.375 | 0.375 | 0.625 | 0.875 | 0.529 | 0.978 | 66.0 | 50.7 | 3.01039 | -1.46281 | 56.6 | 0.0 |
| AT6b | P1_gp_human | 10 | 0.1 | 0.3 | 0.7 | 0.9 | 1.0 | 0.722 | 1.0 | 40.5 | 42.6 | -1.01387 | -1.49034 | 37.8 | 0.0 |
| AT6c | B0_random | 8 | 0.0 | 0.125 | 0.125 | 0.25 | 0.375 | 0.137 | 0.694 | >100 | 53.0 | 7.24229 | 1.36702 | 76.8 | 0.0 |
| AT6c | B0g_gen_random | 7 | 0.0 | 0.143 | 0.571 | 0.571 | 0.714 | 0.359 | 0.918 | 49.0 | 45.6 | -0.41836 | -0.7415 | 52.8 | 0.0 |
| AT6c | B1_gp | 7 | 0.0 | 0.0 | 0.286 | 0.714 | 1.0 | 0.646 | 1.0 | 51.0 | 59.4 | 2.87507 | -1.1725 | 53.1 | 0.0 |
| AT6c | B2_ridge | 7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.354 | >100 |  | 11.92401 | 9.87448 | 86.0 | 0.0 |
| AT6c | B3_llmfals | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.722 | 1.0 | 4.0 | 4.3 | -15.00039 | -15.00039 | 226.0 | 0.453 |
| AT6c | O1_gp_hcode | 7 | 0.0 | 0.0 | 0.429 | 0.714 | 0.857 | 0.487 | 0.974 | 68.0 | 56.3 | 0.20542 | -1.90493 | 129.2 | 0.0 |
| AT6c | O2_ridge_hcode | 6 | 0.0 | 0.0 | 0.167 | 0.333 | 0.5 | 0.188 | 0.812 | 90.0 | 61.7 | 9.75831 | 2.16323 | 155.5 | 0.0 |
| AT6c | O3_gp_laya | 6 | 0.0 | 0.167 | 0.5 | 0.667 | 0.833 | 0.436 | 0.97 | 48.5 | 48.4 | 2.85744 | -3.67743 | 59.1 | 0.0 |
| AT6c | O4_gp_hcode_laya | 6 | 0.0 | 0.167 | 0.333 | 0.667 | 0.667 | 0.3 | 0.903 | 66.0 | 48.2 | 3.2713 | -3.14003 | 137.3 | 0.0 |
| AT6c | P1_gp_human | 7 | 0.0 | 0.0 | 0.429 | 1.0 | 1.0 | 0.646 | 1.0 | 64.0 | 53.3 | 5.24757 | -1.90493 | 48.9 | 0.0 |
| CC4 | B0_random | 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.49 | >100 |  | 1.78224 | 1.77189 | 132.6 | 0.0 |
| CC4 | B0g_gen_random | 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.49 | >100 |  | 1.79352 | 1.72534 | 119.6 | 0.0 |
| CC4 | B1_gp | 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.49 | >100 |  | 1.74643 | 1.68447 | 128.6 | 0.0 |
| CC4 | B2_ridge | 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.49 | >100 |  | 1.74446 | 1.7096 | 114.1 | 0.0 |
| CC4 | O1_gp_hcode | 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.49 | >100 |  | 1.80601 | 1.77148 | 190.8 | 0.0 |
| CC4 | O2_ridge_hcode | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.562 | >100 |  | 1.849 | 1.73923 | 171.7 | 0.0 |
| CC4 | O3_gp_laya | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.658 | >100 |  | 1.76754 | 1.74018 | 125.4 | 0.0 |
| CC4 | O4_gp_hcode_laya | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.658 | >100 |  | 1.7936 | 1.7649 | 199.4 | 0.0 |
| CC4 | P1_gp_human | 4 | 0.0 | 0.0 | 0.0 | 0.25 | 0.25 | 0.046 | 0.699 | >100 | 74.0 | 1.76836 | 1.70558 | 136.2 | 0.0 |
| CC5 | B0_random | 14 | 0.429 | 0.714 | 0.786 | 0.786 | 1.0 | 0.785 | 1.0 | 15.0 | 28.6 | -0.94561 | -0.9975 | 34.9 | 0.0 |
| CC5 | B0g_gen_random | 14 | 0.429 | 0.643 | 0.929 | 1.0 | 1.0 | 0.785 | 1.0 | 13.5 | 19.4 | -0.96743 | -0.96743 | 22.5 | 0.0 |
| CC5 | B1_gp | 14 | 0.429 | 0.714 | 0.929 | 0.929 | 1.0 | 0.785 | 1.0 | 15.0 | 23.4 | -0.9975 | -0.99967 | 28.0 | 0.0 |
| CC5 | B2_ridge | 14 | 0.429 | 0.714 | 0.857 | 0.929 | 0.929 | 0.685 | 0.987 | 19.5 | 21.9 | -0.94842 | -0.96591 | 30.1 | 0.0 |
| CC5 | B3_llmfals | 1 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 0.207 | 1.0 | 63.0 | 63.0 | 0.04977 | -0.03924 | 5964.8 | 1.257 |
| CC5 | O1_gp_hcode | 14 | 0.429 | 0.643 | 0.857 | 1.0 | 1.0 | 0.785 | 1.0 | 16.5 | 22.6 | -0.95215 | -0.9975 | 29.9 | 0.0 |
| CC5 | O2_ridge_hcode | 14 | 0.429 | 0.643 | 0.857 | 0.929 | 0.929 | 0.685 | 0.987 | 13.5 | 20.3 | -0.90279 | -0.90279 | 32.5 | 0.0 |
| CC5 | O3_gp_laya | 13 | 0.385 | 0.846 | 0.923 | 0.923 | 0.923 | 0.667 | 0.986 | 15.0 | 15.2 | -0.95853 | -0.95853 | 30.4 | 0.0 |
| CC5 | O4_gp_hcode_laya | 13 | 0.385 | 0.769 | 0.923 | 1.0 | 1.0 | 0.772 | 1.0 | 13.0 | 20.3 | -0.99605 | -0.99605 | 28.6 | 0.0 |
| CC5 | P1_gp_human | 14 | 0.429 | 0.714 | 0.857 | 0.929 | 1.0 | 0.785 | 1.0 | 15.5 | 23.7 | -0.95753 | -0.9975 | 34.7 | 0.0 |


### Paired comparisons (same seeds; TTFF censored at 101; Holm within spec × reference)


| property | method | ref | n_paired | ttff_diff_mean | ttff_ci_lo | ttff_ci_hi | ttff_p_holm | wins | ties | losses | fr_m | fr_ref | fr_mcnemar_p_holm | bestrho_diff_median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | B0g_gen_random | B1_gp | 10 | -2.6 | -17.7 | 14.7 | 1.0 | 6 | 2 | 2 | 0.7 | 0.5 | 1.0 | -0.1507 |
| AT6b | O1_gp_hcode | B1_gp | 10 | 2.7 | -15.4 | 24.9 | 1.0 | 4 | 3 | 3 | 0.6 | 0.5 | 1.0 | 0.0196 |
| AT6b | O2_ridge_hcode | B1_gp | 9 | 11.89 | -3.67 | 32.0 | 1.0 | 1 | 5 | 3 | 0.333 | 0.444 | 1.0 | 6.1535 |
| AT6b | O3_gp_laya | B1_gp | 9 | -13.0 | -27.78 | 3.11 | 1.0 | 5 | 2 | 2 | 0.889 | 0.444 | 0.875 | -1.9942 |
| AT6b | O4_gp_hcode_laya | B1_gp | 8 | -14.75 | -35.25 | 1.38 | 1.0 | 4 | 2 | 2 | 0.875 | 0.375 | 0.875 | -1.7113 |
| AT6b | P1_gp_human | B1_gp | 10 | -24.7 | -43.8 | -7.6 | 0.4375 | 6 | 1 | 3 | 1.0 | 0.5 | 0.5625 | -1.7731 |
| AT6b | B3_llmfals | B1_gp | 7 | -75.14 | -97.86 | -46.0 | 0.2812 | 6 | 0 | 1 | 1.0 | 0.286 | 0.5625 | -6.7161 |
| AT6c | B0g_gen_random | B1_gp | 7 | 2.0 | -22.29 | 27.71 | 1.0 | 4 | 1 | 2 | 0.714 | 1.0 | 1.0 | 0.9089 |
| AT6c | O1_gp_hcode | B1_gp | 7 | 3.29 | -27.86 | 32.43 | 1.0 | 3 | 0 | 4 | 0.857 | 1.0 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | B1_gp | 6 | 22.17 | 4.5 | 41.0 | 0.375 | 1 | 0 | 5 | 0.5 | 1.0 | 1.0 | 3.5747 |
| AT6c | O3_gp_laya | B1_gp | 6 | -2.0 | -22.33 | 20.33 | 1.0 | 3 | 0 | 3 | 0.833 | 1.0 | 1.0 | -2.5813 |
| AT6c | O4_gp_hcode_laya | B1_gp | 6 | 6.67 | -9.67 | 29.0 | 1.0 | 3 | 0 | 3 | 0.667 | 1.0 | 1.0 | -2.5031 |
| AT6c | P1_gp_human | B1_gp | 7 | -6.14 | -24.71 | 8.29 | 1.0 | 4 | 0 | 3 | 1.0 | 1.0 | 1.0 | -0.3607 |
| AT6c | B3_llmfals | B1_gp | 6 | -56.0 | -75.33 | -37.83 | 0.25 | 6 | 0 | 0 | 1.0 | 1.0 | 1.0 | -12.877 |
| CC4 | B0g_gen_random | B1_gp | 4 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 4 | 0 | 0.0 | 0.0 | 1.0 | 0.0673 |
| CC4 | O1_gp_hcode | B1_gp | 4 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 4 | 0 | 0.0 | 0.0 | 1.0 | 0.0808 |
| CC4 | O2_ridge_hcode | B1_gp | 3 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 3 | 0 | 0.0 | 0.0 | 1.0 | 0.0458 |
| CC4 | O3_gp_laya | B1_gp | 2 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 2 | 0 | 0.0 | 0.0 | 1.0 | 0.064 |
| CC4 | O4_gp_hcode_laya | B1_gp | 2 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 2 | 0 | 0.0 | 0.0 | 1.0 | 0.0887 |
| CC4 | P1_gp_human | B1_gp | 4 | -6.75 | -20.25 | 0.0 | 1.0 | 1 | 3 | 0 | 0.25 | 0.0 | 1.0 | 0.0264 |
| CC5 | B0g_gen_random | B1_gp | 14 | -3.93 | -11.43 | 2.36 | 1.0 | 4 | 6 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B1_gp | 14 | -0.71 | -7.43 | 6.29 | 1.0 | 4 | 6 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B1_gp | 14 | 2.71 | -5.64 | 13.5 | 1.0 | 4 | 6 | 4 | 0.929 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | B1_gp | 13 | -2.69 | -5.85 | 0.15 | 0.875 | 5 | 6 | 2 | 0.923 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | B1_gp | 13 | -4.23 | -12.23 | 1.46 | 1.0 | 7 | 5 | 1 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B1_gp | 14 | 0.36 | -13.0 | 12.93 | 1.0 | 2 | 7 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B1_gp | B0g_gen_random | 10 | 2.6 | -14.7 | 17.7 | 1.0 | 2 | 2 | 6 | 0.5 | 0.7 | 1.0 | 0.1507 |
| AT6b | O1_gp_hcode | B0g_gen_random | 10 | 5.3 | -13.8 | 28.1 | 1.0 | 5 | 2 | 3 | 0.6 | 0.7 | 1.0 | -0.3193 |
| AT6b | O2_ridge_hcode | B0g_gen_random | 9 | 14.22 | -5.56 | 35.78 | 1.0 | 1 | 3 | 5 | 0.333 | 0.667 | 1.0 | 4.4029 |
| AT6b | O3_gp_laya | B0g_gen_random | 9 | -10.67 | -28.78 | 6.11 | 1.0 | 5 | 1 | 3 | 0.889 | 0.667 | 1.0 | -0.5095 |
| AT6b | O4_gp_hcode_laya | B0g_gen_random | 8 | -8.0 | -24.62 | 7.62 | 1.0 | 5 | 1 | 2 | 0.875 | 0.75 | 1.0 | -0.8841 |
| AT6b | P1_gp_human | B0g_gen_random | 10 | -22.1 | -40.7 | -3.5 | 0.4922 | 6 | 1 | 3 | 1.0 | 0.7 | 1.0 | -1.0913 |
| AT6b | B3_llmfals | B0g_gen_random | 7 | -68.14 | -87.43 | -42.43 | 0.2812 | 6 | 0 | 1 | 1.0 | 0.714 | 1.0 | -4.0013 |
| AT6c | B1_gp | B0g_gen_random | 7 | -2.0 | -27.71 | 22.29 | 1.0 | 2 | 1 | 4 | 1.0 | 0.714 | 1.0 | -0.9089 |
| AT6c | O1_gp_hcode | B0g_gen_random | 7 | 1.29 | -29.72 | 34.29 | 1.0 | 4 | 0 | 3 | 0.857 | 0.714 | 1.0 | 0.4058 |
| AT6c | O2_ridge_hcode | B0g_gen_random | 6 | 26.5 | 11.5 | 41.5 | 0.5 | 0 | 1 | 5 | 0.5 | 0.833 | 1.0 | -0.3507 |
| AT6c | O3_gp_laya | B0g_gen_random | 6 | 2.33 | -32.33 | 32.5 | 1.0 | 1 | 0 | 5 | 0.833 | 0.833 | 1.0 | -1.997 |
| AT6c | O4_gp_hcode_laya | B0g_gen_random | 6 | 11.0 | 0.5 | 24.0 | 0.9375 | 1 | 1 | 4 | 0.667 | 0.833 | 1.0 | -4.5359 |
| AT6c | P1_gp_human | B0g_gen_random | 7 | -8.14 | -35.43 | 17.71 | 1.0 | 3 | 0 | 4 | 1.0 | 0.714 | 1.0 | -3.091 |
| AT6c | B3_llmfals | B0g_gen_random | 6 | -60.33 | -85.67 | -32.5 | 0.2812 | 6 | 0 | 0 | 1.0 | 0.667 | 1.0 | -15.7663 |
| CC4 | B1_gp | B0g_gen_random | 4 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 4 | 0 | 0.0 | 0.0 | 1.0 | -0.0673 |
| CC4 | O1_gp_hcode | B0g_gen_random | 4 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 4 | 0 | 0.0 | 0.0 | 1.0 | 0.0281 |
| CC4 | O2_ridge_hcode | B0g_gen_random | 3 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 3 | 0 | 0.0 | 0.0 | 1.0 | -0.0008 |
| CC4 | O3_gp_laya | B0g_gen_random | 2 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 2 | 0 | 0.0 | 0.0 | 1.0 | -0.0171 |
| CC4 | O4_gp_hcode_laya | B0g_gen_random | 2 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 2 | 0 | 0.0 | 0.0 | 1.0 | 0.0076 |
| CC4 | P1_gp_human | B0g_gen_random | 4 | -6.75 | -20.25 | 0.0 | 1.0 | 1 | 3 | 0 | 0.25 | 0.0 | 1.0 | -0.0196 |
| CC5 | B1_gp | B0g_gen_random | 14 | 3.93 | -2.36 | 11.43 | 1.0 | 4 | 6 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B0g_gen_random | 14 | 3.21 | -3.71 | 11.14 | 1.0 | 2 | 8 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B0g_gen_random | 14 | 6.64 | -2.57 | 20.93 | 1.0 | 4 | 7 | 3 | 0.929 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | B0g_gen_random | 13 | 1.54 | -6.23 | 11.0 | 1.0 | 6 | 5 | 2 | 0.923 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | B0g_gen_random | 13 | 0.0 | -6.15 | 7.0 | 1.0 | 6 | 5 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B0g_gen_random | 14 | 4.29 | -7.07 | 18.43 | 1.0 | 4 | 6 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | P1_gp_human | 10 | 22.1 | 3.5 | 40.7 | 0.2734 | 3 | 1 | 6 | 0.7 | 1.0 | 1.0 | 1.0913 |
| AT6b | B1_gp | P1_gp_human | 10 | 24.7 | 7.6 | 43.8 | 0.2734 | 3 | 1 | 6 | 0.5 | 1.0 | 0.375 | 1.7731 |
| AT6b | O1_gp_hcode | P1_gp_human | 10 | 27.4 | 4.6 | 49.9 | 0.2734 | 2 | 1 | 7 | 0.6 | 1.0 | 0.625 | 1.1931 |
| AT6b | O2_ridge_hcode | P1_gp_human | 9 | 40.22 | 20.11 | 59.67 | 0.0625 | 0 | 1 | 8 | 0.333 | 1.0 | 0.2188 | 6.7271 |
| AT6b | O3_gp_laya | P1_gp_human | 9 | 15.33 | -0.45 | 35.22 | 0.2734 | 1 | 1 | 7 | 0.889 | 1.0 | 1.0 | 0.1438 |
| AT6b | O4_gp_hcode_laya | P1_gp_human | 8 | 13.5 | -2.38 | 29.5 | 0.2734 | 1 | 2 | 5 | 0.875 | 1.0 | 1.0 | 0.686 |
| AT6b | B3_llmfals | P1_gp_human | 7 | -42.71 | -63.86 | -22.43 | 0.1875 | 6 | 0 | 1 | 1.0 | 1.0 | 1.0 | -2.8278 |
| AT6c | B0g_gen_random | P1_gp_human | 7 | 8.14 | -17.71 | 35.43 | 1.0 | 4 | 0 | 3 | 0.714 | 1.0 | 1.0 | 3.091 |
| AT6c | B1_gp | P1_gp_human | 7 | 6.14 | -8.29 | 24.71 | 1.0 | 3 | 0 | 4 | 1.0 | 1.0 | 1.0 | 0.3607 |
| AT6c | O1_gp_hcode | P1_gp_human | 7 | 9.43 | -12.71 | 31.71 | 1.0 | 3 | 0 | 4 | 0.857 | 1.0 | 1.0 | 1.4471 |
| AT6c | O2_ridge_hcode | P1_gp_human | 6 | 30.33 | 11.33 | 49.67 | 0.375 | 1 | 0 | 5 | 0.5 | 1.0 | 1.0 | 5.7815 |
| AT6c | O3_gp_laya | P1_gp_human | 6 | 6.17 | -16.33 | 33.17 | 1.0 | 4 | 0 | 2 | 0.833 | 1.0 | 1.0 | -0.8985 |
| AT6c | O4_gp_hcode_laya | P1_gp_human | 6 | 14.83 | -11.67 | 41.83 | 1.0 | 3 | 0 | 3 | 0.667 | 1.0 | 1.0 | 1.3693 |
| AT6c | B3_llmfals | P1_gp_human | 6 | -46.67 | -58.0 | -33.83 | 0.25 | 6 | 0 | 0 | 1.0 | 1.0 | 1.0 | -11.15 |
| CC4 | B0g_gen_random | P1_gp_human | 4 | 6.75 | 0.0 | 20.25 | 1.0 | 0 | 3 | 1 | 0.0 | 0.25 | 1.0 | 0.0196 |
| CC4 | B1_gp | P1_gp_human | 4 | 6.75 | 0.0 | 20.25 | 1.0 | 0 | 3 | 1 | 0.0 | 0.25 | 1.0 | -0.0264 |
| CC4 | O1_gp_hcode | P1_gp_human | 4 | 6.75 | 0.0 | 20.25 | 1.0 | 0 | 3 | 1 | 0.0 | 0.25 | 1.0 | 0.0767 |
| CC4 | O2_ridge_hcode | P1_gp_human | 3 | 9.0 | 0.0 | 27.0 | 1.0 | 0 | 2 | 1 | 0.0 | 0.333 | 1.0 | 0.0561 |
| CC4 | O3_gp_laya | P1_gp_human | 2 | 13.5 | 0.0 | 27.0 | 1.0 | 0 | 1 | 1 | 0.0 | 0.5 | 1.0 | 0.945 |
| CC4 | O4_gp_hcode_laya | P1_gp_human | 2 | 13.5 | 0.0 | 27.0 | 1.0 | 0 | 1 | 1 | 0.0 | 0.5 | 1.0 | 0.9697 |
| CC5 | B0g_gen_random | P1_gp_human | 14 | -4.29 | -18.43 | 7.07 | 1.0 | 4 | 6 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | P1_gp_human | 14 | -0.36 | -12.93 | 13.0 | 1.0 | 5 | 7 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | P1_gp_human | 14 | -1.07 | -9.43 | 6.86 | 1.0 | 3 | 6 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | P1_gp_human | 14 | 2.36 | -7.57 | 11.57 | 1.0 | 4 | 6 | 4 | 0.929 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | P1_gp_human | 13 | -3.08 | -18.92 | 13.62 | 1.0 | 4 | 7 | 2 | 0.923 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | P1_gp_human | 13 | -4.62 | -13.31 | 2.85 | 1.0 | 6 | 5 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | O1_gp_hcode | 10 | -5.3 | -28.1 | 13.8 | 1.0 | 3 | 2 | 5 | 0.7 | 0.6 | 1.0 | 0.3193 |
| AT6b | B1_gp | O1_gp_hcode | 10 | -2.7 | -24.9 | 15.4 | 1.0 | 3 | 3 | 4 | 0.5 | 0.6 | 1.0 | -0.0196 |
| AT6b | O2_ridge_hcode | O1_gp_hcode | 9 | 7.11 | -4.11 | 18.78 | 1.0 | 2 | 4 | 3 | 0.333 | 0.556 | 1.0 | 5.7128 |
| AT6b | O3_gp_laya | O1_gp_hcode | 9 | -17.78 | -37.56 | -0.11 | 0.9844 | 5 | 2 | 2 | 0.889 | 0.556 | 1.0 | -0.2233 |
| AT6b | O4_gp_hcode_laya | O1_gp_hcode | 8 | -16.0 | -44.76 | 6.25 | 1.0 | 2 | 4 | 2 | 0.875 | 0.625 | 1.0 | -0.2879 |
| AT6b | P1_gp_human | O1_gp_hcode | 10 | -27.4 | -49.9 | -4.6 | 0.4688 | 7 | 1 | 2 | 1.0 | 0.6 | 1.0 | -1.1931 |
| AT6b | B3_llmfals | O1_gp_hcode | 7 | -65.0 | -85.0 | -40.29 | 0.2812 | 6 | 0 | 1 | 1.0 | 0.714 | 1.0 | -3.5376 |
| AT6c | B0g_gen_random | O1_gp_hcode | 7 | -1.29 | -34.29 | 29.72 | 1.0 | 3 | 0 | 4 | 0.714 | 0.857 | 1.0 | -0.4058 |
| AT6c | B1_gp | O1_gp_hcode | 7 | -3.29 | -32.43 | 27.86 | 1.0 | 4 | 0 | 3 | 1.0 | 0.857 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | O1_gp_hcode | 6 | 19.5 | -15.17 | 52.67 | 1.0 | 2 | 0 | 4 | 0.5 | 0.833 | 1.0 | 5.1005 |
| AT6c | O3_gp_laya | O1_gp_hcode | 6 | -4.67 | -37.67 | 29.0 | 1.0 | 3 | 0 | 3 | 0.833 | 0.833 | 1.0 | -0.7121 |
| AT6c | O4_gp_hcode_laya | O1_gp_hcode | 6 | 4.0 | -33.83 | 38.67 | 1.0 | 2 | 0 | 4 | 0.667 | 0.833 | 1.0 | -2.7444 |
| AT6c | P1_gp_human | O1_gp_hcode | 7 | -9.43 | -31.71 | 12.71 | 1.0 | 4 | 0 | 3 | 1.0 | 0.857 | 1.0 | -1.4471 |
| AT6c | B3_llmfals | O1_gp_hcode | 6 | -51.5 | -66.33 | -37.83 | 0.2812 | 6 | 0 | 0 | 1.0 | 1.0 | 1.0 | -12.4651 |
| CC4 | B0g_gen_random | O1_gp_hcode | 4 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 4 | 0 | 0.0 | 0.0 | 1.0 | -0.0281 |
| CC4 | B1_gp | O1_gp_hcode | 4 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 4 | 0 | 0.0 | 0.0 | 1.0 | -0.0808 |
| CC4 | O2_ridge_hcode | O1_gp_hcode | 3 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 3 | 0 | 0.0 | 0.0 | 1.0 | -0.0498 |
| CC4 | O3_gp_laya | O1_gp_hcode | 2 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 2 | 0 | 0.0 | 0.0 | 1.0 | -0.0596 |
| CC4 | O4_gp_hcode_laya | O1_gp_hcode | 2 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 2 | 0 | 0.0 | 0.0 | 1.0 | -0.0348 |
| CC4 | P1_gp_human | O1_gp_hcode | 4 | -6.75 | -20.25 | 0.0 | 1.0 | 1 | 3 | 0 | 0.25 | 0.0 | 1.0 | -0.0767 |
| CC5 | B0g_gen_random | O1_gp_hcode | 14 | -3.21 | -11.14 | 3.71 | 1.0 | 4 | 8 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | O1_gp_hcode | 14 | 0.71 | -6.29 | 7.43 | 1.0 | 4 | 6 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | O1_gp_hcode | 14 | 3.43 | -4.93 | 15.57 | 1.0 | 5 | 6 | 3 | 0.929 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | O1_gp_hcode | 13 | -1.92 | -11.23 | 7.15 | 1.0 | 6 | 5 | 2 | 0.923 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | O1_gp_hcode | 13 | -3.46 | -7.92 | 0.85 | 1.0 | 6 | 5 | 2 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | O1_gp_hcode | 14 | 1.07 | -6.86 | 9.43 | 1.0 | 5 | 6 | 3 | 1.0 | 1.0 | 1.0 | 0.0 |
| AT6b | B0g_gen_random | B3_llmfals | 7 | 68.14 | 42.43 | 87.43 | 0.2812 | 1 | 0 | 6 | 0.714 | 1.0 | 1.0 | 4.0013 |
| AT6b | B1_gp | B3_llmfals | 7 | 75.14 | 46.0 | 97.86 | 0.2812 | 1 | 0 | 6 | 0.286 | 1.0 | 0.5625 | 6.7161 |
| AT6b | O1_gp_hcode | B3_llmfals | 7 | 65.0 | 40.29 | 85.0 | 0.2812 | 1 | 0 | 6 | 0.714 | 1.0 | 1.0 | 3.5376 |
| AT6b | O2_ridge_hcode | B3_llmfals | 7 | 74.14 | 45.43 | 95.0 | 0.2812 | 1 | 0 | 6 | 0.429 | 1.0 | 0.75 | 3.9023 |
| AT6b | O3_gp_laya | B3_llmfals | 7 | 61.57 | 38.29 | 80.71 | 0.2812 | 1 | 0 | 6 | 0.857 | 1.0 | 1.0 | 3.1996 |
| AT6b | O4_gp_hcode_laya | B3_llmfals | 7 | 58.14 | 31.86 | 81.29 | 0.2812 | 1 | 0 | 6 | 0.857 | 1.0 | 1.0 | 3.6876 |
| AT6b | P1_gp_human | B3_llmfals | 7 | 42.71 | 22.43 | 63.86 | 0.2812 | 1 | 0 | 6 | 1.0 | 1.0 | 1.0 | 2.8278 |
| AT6c | B0g_gen_random | B3_llmfals | 6 | 60.33 | 32.5 | 85.67 | 0.2812 | 0 | 0 | 6 | 0.667 | 1.0 | 1.0 | 15.7663 |
| AT6c | B1_gp | B3_llmfals | 6 | 56.0 | 37.83 | 75.33 | 0.2812 | 0 | 0 | 6 | 1.0 | 1.0 | 1.0 | 12.877 |
| AT6c | O1_gp_hcode | B3_llmfals | 6 | 51.5 | 37.83 | 66.33 | 0.2812 | 0 | 0 | 6 | 1.0 | 1.0 | 1.0 | 12.4651 |
| AT6c | O2_ridge_hcode | B3_llmfals | 5 | 80.6 | 58.0 | 96.6 | 0.2812 | 0 | 0 | 5 | 0.4 | 1.0 | 1.0 | 13.9091 |
| AT6c | O3_gp_laya | B3_llmfals | 5 | 44.4 | 21.6 | 71.8 | 0.2812 | 0 | 0 | 5 | 0.8 | 1.0 | 1.0 | 13.2691 |
| AT6c | O4_gp_hcode_laya | B3_llmfals | 5 | 62.6 | 33.2 | 91.0 | 0.2812 | 0 | 0 | 5 | 0.6 | 1.0 | 1.0 | 10.6639 |
| AT6c | P1_gp_human | B3_llmfals | 6 | 46.67 | 33.83 | 58.0 | 0.2812 | 0 | 0 | 6 | 1.0 | 1.0 | 1.0 | 11.15 |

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

_IN PROGRESS (05_ablations.md)_


## LLM cost (gpt-5-mini; $0.25/1M in, $2/1M out; cap $60)


| item | campaigns/calls files | evals or calls | done | cost USD |
|---|---|---|---|---|

| hint_generation_gpt5mini | 1 | 17 | 1 | 0.394 |

| B3 AT6b | 10 | 36 | 10 | 0.406 |

| B3 AT6c | 10 | 43 | 10 | 0.453 |

| B3 CC4 | 1 | 79 | 0 | 1.221 |

| B3 CC5 | 2 | 66 | 1 | 1.304 |

| **total** | | | | **3.779** |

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
