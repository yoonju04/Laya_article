# Final report — LLM/Laya code hints for surrogate-based CPS falsification (v2-final)

_Generated 2026-11-21 07:24 PST by `experiments/sf/report_v2.py`; observed results only. Sections marked IN PROGRESS had not finished when this file was generated._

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
| AT6b | B0_random | 30 | 0.067 | 0.133 | 0.233 | 0.267 | 0.333 | 0.192 | 0.512 | >100 | 37.5 | 4.75456 | 1.12286 | 76.4 | 0.0 |
| AT6b | B0g_gen_random | 30 | 0.067 | 0.167 | 0.4 | 0.567 | 0.8 | 0.627 | 0.905 | 71.0 | 52.5 | 3.57827 | -0.48892 | 58.1 | 0.0 |
| AT6b | B1_gp | 30 | 0.067 | 0.133 | 0.233 | 0.467 | 0.6 | 0.423 | 0.754 | 80.0 | 52.5 | 1.95552 | -0.33214 | 70.1 | 0.0 |
| AT6b | B2_ridge | 30 | 0.067 | 0.1 | 0.233 | 0.233 | 0.3 | 0.167 | 0.479 | >100 | 39.9 | 4.63997 | 3.85039 | 76.2 | 0.0 |
| AT6b | B3_llmfals | 20 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.839 | 1.0 | 4.0 | 4.3 | -6.04188 | -6.04188 | 261.6 | 1.017 |
| AT6b | O1_gp_hcode | 30 | 0.067 | 0.133 | 0.233 | 0.5 | 0.667 | 0.488 | 0.808 | 76.0 | 55.2 | 3.61724 | -1.07508 | 76.3 | 0.0 |
| AT6b | O2_ridge_hcode | 30 | 0.067 | 0.1 | 0.1 | 0.167 | 0.2 | 0.095 | 0.373 | >100 | 36.5 | 8.57329 | 4.63997 | 87.5 | 0.0 |
| AT6b | O3_gp_laya | 30 | 0.067 | 0.133 | 0.367 | 0.633 | 0.9 | 0.744 | 0.965 | 66.0 | 57.4 | 1.09305 | -0.96469 | 65.4 | 0.0 |
| AT6b | O4_gp_hcode_laya | 30 | 0.067 | 0.233 | 0.4 | 0.7 | 0.8 | 0.627 | 0.905 | 63.5 | 47.8 | 1.02712 | -0.99569 | 64.4 | 0.0 |
| AT6b | P1_gp_human | 30 | 0.067 | 0.2 | 0.467 | 0.7 | 0.833 | 0.664 | 0.927 | 51.5 | 47.3 | 0.47871 | -1.24379 | 55.6 | 0.0 |
| AT6c | B0_random | 30 | 0.1 | 0.2 | 0.267 | 0.333 | 0.433 | 0.274 | 0.608 | >100 | 41.4 | 5.3665 | 0.59366 | 72.6 | 0.0 |
| AT6c | B0g_gen_random | 30 | 0.1 | 0.2 | 0.4 | 0.767 | 0.9 | 0.744 | 0.965 | 61.5 | 52.4 | 1.11048 | -1.8419 | 53.6 | 0.0 |
| AT6c | B1_gp | 30 | 0.1 | 0.133 | 0.4 | 0.633 | 0.833 | 0.664 | 0.927 | 52.0 | 50.7 | 1.12304 | -1.59169 | 58.2 | 0.0 |
| AT6c | B2_ridge | 30 | 0.1 | 0.133 | 0.133 | 0.133 | 0.133 | 0.053 | 0.297 | >100 | 6.2 | 7.70649 | 6.86177 | 81.8 | 0.0 |
| AT6c | B3_llmfals | 16 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.806 | 1.0 | 5.0 | 4.6 | -15.36606 | -15.36606 | 246.8 | 0.823 |
| AT6c | O1_gp_hcode | 30 | 0.1 | 0.233 | 0.633 | 0.867 | 0.933 | 0.787 | 0.982 | 39.5 | 41.6 | -1.25916 | -2.06962 | 101.2 | 0.0 |
| AT6c | O2_ridge_hcode | 30 | 0.1 | 0.167 | 0.367 | 0.567 | 0.633 | 0.455 | 0.781 | 64.5 | 43.3 | 3.43897 | -0.38938 | 134.7 | 0.0 |
| AT6c | O3_gp_laya | 30 | 0.1 | 0.2 | 0.4 | 0.7 | 0.9 | 0.744 | 0.965 | 62.0 | 51.5 | 1.08522 | -1.50619 | 61.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | 30 | 0.1 | 0.267 | 0.5 | 0.833 | 0.9 | 0.744 | 0.965 | 48.5 | 41.7 | 0.08902 | -3.53925 | 107.4 | 0.0 |
| AT6c | P1_gp_human | 30 | 0.1 | 0.167 | 0.433 | 0.8 | 0.933 | 0.787 | 0.982 | 55.0 | 48.5 | 2.16631 | -1.88792 | 51.3 | 0.0 |
| CC4 | B0_random | 20 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.161 | >100 |  | 1.77436 | 1.769 | 131.0 | 0.0 |
| CC4 | B0g_gen_random | 19 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.168 | >100 |  | 1.75429 | 1.70373 | 121.2 | 0.0 |
| CC4 | B1_gp | 19 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.168 | >100 |  | 1.7487 | 1.70475 | 130.4 | 0.0 |
| CC4 | B2_ridge | 19 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.168 | >100 |  | 1.76706 | 1.70609 | 116.6 | 0.0 |
| CC4 | B3_llmfals | 2 | 0.0 | 0.0 | 0.0 | 0.5 | 1.0 | 0.342 | 1.0 | 72.5 | 72.5 | 1.75295 | -0.22517 | 5563.3 | 2.218 |
| CC4 | O1_gp_hcode | 17 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.184 | >100 |  | 1.80151 | 1.75398 | 191.3 | 0.0 |
| CC4 | O2_ridge_hcode | 17 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.184 | >100 |  | 1.77959 | 1.74496 | 178.7 | 0.0 |
| CC4 | O3_gp_laya | 17 | 0.0 | 0.0 | 0.0 | 0.0 | 0.059 | 0.01 | 0.27 | >100 | 78.0 | 1.74435 | 1.7284 | 137.2 | 0.0 |
| CC4 | O4_gp_hcode_laya | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.194 | >100 |  | 1.75011 | 1.73685 | 207.4 | 0.0 |
| CC4 | P1_gp_human | 18 | 0.0 | 0.0 | 0.0 | 0.056 | 0.111 | 0.031 | 0.328 | >100 | 83.0 | 1.78578 | 1.74705 | 144.2 | 0.0 |
| CC5 | B0_random | 30 | 0.3 | 0.6 | 0.833 | 0.9 | 1.0 | 0.886 | 1.0 | 18.0 | 27.7 | -0.99949 | -1.00398 | 35.5 | 0.0 |
| CC5 | B0g_gen_random | 30 | 0.3 | 0.633 | 0.867 | 0.967 | 1.0 | 0.886 | 1.0 | 15.5 | 23.0 | -0.99204 | -1.00102 | 28.6 | 0.0 |
| CC5 | B1_gp | 30 | 0.3 | 0.633 | 0.967 | 0.967 | 1.0 | 0.886 | 1.0 | 18.5 | 21.4 | -1.00516 | -1.00557 | 26.8 | 0.0 |
| CC5 | B2_ridge | 30 | 0.3 | 0.667 | 0.767 | 0.9 | 0.933 | 0.787 | 0.982 | 18.0 | 25.2 | -0.90279 | -0.97714 | 35.7 | 0.0 |
| CC5 | B3_llmfals | 4 | 0.0 | 0.5 | 0.75 | 1.0 | 1.0 | 0.51 | 1.0 | 25.0 | 33.2 | -1.0 | -1.0 | 3046.9 | 2.651 |
| CC5 | O1_gp_hcode | 30 | 0.3 | 0.633 | 0.867 | 0.967 | 1.0 | 0.886 | 1.0 | 16.5 | 24.2 | -0.98042 | -1.00048 | 33.7 | 0.0 |
| CC5 | O2_ridge_hcode | 30 | 0.3 | 0.6 | 0.833 | 0.967 | 0.967 | 0.833 | 0.994 | 15.5 | 23.3 | -0.46101 | -0.90279 | 33.4 | 0.0 |
| CC5 | O3_gp_laya | 30 | 0.3 | 0.7 | 0.867 | 0.967 | 0.967 | 0.833 | 0.994 | 17.0 | 21.9 | -0.95268 | -0.9975 | 35.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | 30 | 0.3 | 0.667 | 0.933 | 1.0 | 1.0 | 0.886 | 1.0 | 15.0 | 22.2 | -0.99992 | -1.00112 | 32.7 | 0.0 |
| CC5 | P1_gp_human | 30 | 0.3 | 0.567 | 0.833 | 0.967 | 1.0 | 0.886 | 1.0 | 21.5 | 27.0 | -0.95753 | -1.00022 | 40.6 | 0.0 |


### Paired comparisons (same seeds; TTFF censored at 101; Holm within spec × reference)


| property | method | ref | n_paired | ttff_diff_mean | ttff_ci_lo | ttff_ci_hi | ttff_p_holm | wins | ties | losses | fr_m | fr_ref | fr_mcnemar_p_holm | bestrho_diff_median |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AT6b | B0g_gen_random | B1_gp | 30 | -9.7 | -20.5 | 0.8 | 0.4428 | 19 | 4 | 7 | 0.8 | 0.6 | 0.3591 | 0.0 |
| AT6b | O1_gp_hcode | B1_gp | 30 | -1.43 | -11.73 | 9.3 | 0.8015 | 13 | 7 | 10 | 0.667 | 0.6 | 0.7744 | -0.014 |
| AT6b | O2_ridge_hcode | B1_gp | 30 | 16.2 | 6.97 | 26.57 | 0.0156 | 3 | 13 | 14 | 0.2 | 0.6 | 0.0165 | 5.0689 |
| AT6b | O3_gp_laya | B1_gp | 30 | -10.17 | -22.53 | 2.5 | 0.4428 | 18 | 3 | 9 | 0.9 | 0.6 | 0.1504 | -0.1395 |
| AT6b | O4_gp_hcode_laya | B1_gp | 30 | -13.47 | -25.03 | -2.7 | 0.1686 | 15 | 6 | 9 | 0.8 | 0.6 | 0.3281 | 0.0 |
| AT6b | P1_gp_human | B1_gp | 30 | -15.63 | -26.27 | -5.6 | 0.0581 | 15 | 5 | 10 | 0.833 | 0.6 | 0.2617 | -0.4709 |
| AT6b | B3_llmfals | B1_gp | 20 | -66.9 | -80.5 | -52.0 | 0.0005 | 18 | 0 | 2 | 1.0 | 0.6 | 0.0625 | -5.4656 |
| AT6c | B0g_gen_random | B1_gp | 30 | -1.83 | -12.9 | 9.37 | 1.0 | 15 | 5 | 10 | 0.9 | 0.833 | 1.0 | 0.0 |
| AT6c | O1_gp_hcode | B1_gp | 30 | -13.53 | -26.17 | -1.17 | 0.282 | 15 | 6 | 9 | 0.933 | 0.833 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | B1_gp | 30 | 5.37 | -6.27 | 16.13 | 1.0 | 10 | 7 | 13 | 0.633 | 0.833 | 0.7656 | 1.3741 |
| AT6c | O3_gp_laya | B1_gp | 30 | -2.67 | -14.63 | 9.1 | 1.0 | 13 | 5 | 12 | 0.9 | 0.833 | 1.0 | -0.2686 |
| AT6c | O4_gp_hcode_laya | B1_gp | 30 | -11.47 | -23.6 | 0.5 | 0.4397 | 14 | 4 | 12 | 0.9 | 0.833 | 1.0 | -0.7669 |
| AT6c | P1_gp_human | B1_gp | 30 | -7.07 | -17.83 | 3.17 | 0.8778 | 12 | 5 | 13 | 0.933 | 0.833 | 1.0 | 0.0 |
| AT6c | B3_llmfals | B1_gp | 16 | -52.69 | -67.31 | -37.69 | 0.0005 | 15 | 0 | 1 | 1.0 | 0.875 | 1.0 | -12.877 |
| CC4 | B0g_gen_random | B1_gp | 19 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 19 | 0 | 0.0 | 0.0 | 1.0 | -0.0027 |
| CC4 | O1_gp_hcode | B1_gp | 17 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 17 | 0 | 0.0 | 0.0 | 1.0 | 0.0457 |
| CC4 | O2_ridge_hcode | B1_gp | 17 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 17 | 0 | 0.0 | 0.0 | 1.0 | 0.0404 |
| CC4 | O3_gp_laya | B1_gp | 17 | -1.35 | -4.06 | 0.0 | 1.0 | 1 | 16 | 0 | 0.059 | 0.0 | 1.0 | 0.0095 |
| CC4 | O4_gp_hcode_laya | B1_gp | 16 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 16 | 0 | 0.0 | 0.0 | 1.0 | 0.0388 |
| CC4 | P1_gp_human | B1_gp | 18 | -2.0 | -5.5 | 0.0 | 1.0 | 2 | 16 | 0 | 0.111 | 0.0 | 1.0 | 0.0545 |
| CC4 | B3_llmfals | B1_gp | 2 | -28.5 | -39.0 | -18.0 | 1.0 | 2 | 0 | 0 | 1.0 | 0.0 | 1.0 | -1.9203 |
| CC5 | B0g_gen_random | B1_gp | 30 | 1.63 | -3.57 | 7.17 | 1.0 | 8 | 11 | 11 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B1_gp | 30 | 2.77 | -2.47 | 8.73 | 1.0 | 8 | 11 | 11 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B1_gp | 30 | 4.5 | -0.97 | 10.7 | 1.0 | 9 | 10 | 11 | 0.967 | 1.0 | 1.0 | 0.0051 |
| CC5 | O3_gp_laya | B1_gp | 30 | 3.13 | -0.53 | 7.17 | 1.0 | 7 | 13 | 10 | 0.967 | 1.0 | 1.0 | 0.0019 |
| CC5 | O4_gp_hcode_laya | B1_gp | 30 | 0.77 | -3.67 | 4.9 | 1.0 | 9 | 13 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B1_gp | 30 | 5.63 | -1.87 | 12.87 | 1.0 | 4 | 11 | 15 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B3_llmfals | B1_gp | 4 | 11.25 | -6.5 | 35.75 | 1.0 | 2 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.0067 |
| AT6b | B1_gp | B0g_gen_random | 30 | 9.7 | -0.8 | 20.5 | 0.465 | 7 | 4 | 19 | 0.6 | 0.8 | 0.8978 | 0.0 |
| AT6b | O1_gp_hcode | B0g_gen_random | 30 | 8.27 | -4.6 | 21.5 | 0.908 | 10 | 4 | 16 | 0.667 | 0.8 | 1.0 | 0.0 |
| AT6b | O2_ridge_hcode | B0g_gen_random | 30 | 25.9 | 12.73 | 38.97 | 0.0049 | 3 | 7 | 20 | 0.2 | 0.8 | 0.0004 | 5.4651 |
| AT6b | O3_gp_laya | B0g_gen_random | 30 | -0.47 | -14.03 | 13.27 | 0.9518 | 15 | 2 | 13 | 0.9 | 0.8 | 1.0 | -0.3901 |
| AT6b | O4_gp_hcode_laya | B0g_gen_random | 30 | -3.77 | -13.1 | 6.07 | 0.9341 | 16 | 3 | 11 | 0.8 | 0.8 | 1.0 | -0.0301 |
| AT6b | P1_gp_human | B0g_gen_random | 30 | -5.93 | -16.8 | 4.47 | 0.908 | 13 | 3 | 14 | 0.833 | 0.8 | 1.0 | -0.796 |
| AT6b | B3_llmfals | B0g_gen_random | 20 | -58.1 | -71.5 | -43.8 | 0.0005 | 18 | 0 | 2 | 1.0 | 0.8 | 0.75 | -5.6349 |
| AT6c | B1_gp | B0g_gen_random | 30 | 1.83 | -9.37 | 12.9 | 1.0 | 10 | 5 | 15 | 0.833 | 0.9 | 1.0 | 0.0 |
| AT6c | O1_gp_hcode | B0g_gen_random | 30 | -11.7 | -23.97 | 0.77 | 0.4185 | 19 | 4 | 7 | 0.933 | 0.9 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | B0g_gen_random | 30 | 7.2 | -4.57 | 18.37 | 0.9326 | 8 | 6 | 16 | 0.633 | 0.9 | 0.1504 | 2.0033 |
| AT6c | O3_gp_laya | B0g_gen_random | 30 | -0.83 | -10.17 | 8.07 | 1.0 | 9 | 6 | 15 | 0.9 | 0.9 | 1.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | B0g_gen_random | 30 | -9.63 | -17.1 | -1.93 | 0.127 | 16 | 5 | 9 | 0.9 | 0.9 | 1.0 | -0.2751 |
| AT6c | P1_gp_human | B0g_gen_random | 30 | -5.23 | -15.33 | 4.53 | 0.9701 | 15 | 4 | 11 | 0.933 | 0.9 | 1.0 | -0.7597 |
| AT6c | B3_llmfals | B0g_gen_random | 16 | -52.62 | -67.0 | -37.37 | 0.0005 | 15 | 0 | 1 | 1.0 | 0.875 | 1.0 | -13.1176 |
| CC4 | B1_gp | B0g_gen_random | 19 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 19 | 0 | 0.0 | 0.0 | 1.0 | 0.0027 |
| CC4 | O1_gp_hcode | B0g_gen_random | 17 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 17 | 0 | 0.0 | 0.0 | 1.0 | 0.0362 |
| CC4 | O2_ridge_hcode | B0g_gen_random | 17 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 17 | 0 | 0.0 | 0.0 | 1.0 | 0.0316 |
| CC4 | O3_gp_laya | B0g_gen_random | 17 | -1.35 | -4.06 | 0.0 | 1.0 | 1 | 16 | 0 | 0.059 | 0.0 | 1.0 | 0.0066 |
| CC4 | O4_gp_hcode_laya | B0g_gen_random | 16 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 16 | 0 | 0.0 | 0.0 | 1.0 | 0.0278 |
| CC4 | P1_gp_human | B0g_gen_random | 18 | -2.0 | -5.5 | 0.0 | 1.0 | 2 | 16 | 0 | 0.111 | 0.0 | 1.0 | 0.0471 |
| CC4 | B3_llmfals | B0g_gen_random | 2 | -28.5 | -39.0 | -18.0 | 1.0 | 2 | 0 | 0 | 1.0 | 0.0 | 1.0 | -1.9089 |
| CC5 | B1_gp | B0g_gen_random | 30 | -1.63 | -7.17 | 3.57 | 1.0 | 11 | 11 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | B0g_gen_random | 30 | 1.13 | -4.93 | 8.17 | 1.0 | 8 | 12 | 10 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | B0g_gen_random | 30 | 2.87 | -4.27 | 11.2 | 1.0 | 9 | 12 | 9 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | B0g_gen_random | 30 | 1.5 | -3.13 | 6.57 | 1.0 | 12 | 11 | 7 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | B0g_gen_random | 30 | -0.87 | -5.17 | 3.43 | 1.0 | 12 | 12 | 6 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | B0g_gen_random | 30 | 4.0 | -4.5 | 12.93 | 1.0 | 8 | 10 | 12 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B3_llmfals | B0g_gen_random | 4 | 5.75 | -17.5 | 34.75 | 1.0 | 2 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.1261 |
| AT6b | B0g_gen_random | P1_gp_human | 30 | 5.93 | -4.47 | 16.8 | 0.877 | 14 | 3 | 13 | 0.8 | 0.833 | 1.0 | 0.796 |
| AT6b | B1_gp | P1_gp_human | 30 | 15.63 | 5.6 | 26.27 | 0.0415 | 10 | 5 | 15 | 0.6 | 0.833 | 0.3926 | 0.4709 |
| AT6b | O1_gp_hcode | P1_gp_human | 30 | 14.2 | 1.37 | 26.83 | 0.1704 | 9 | 4 | 17 | 0.667 | 0.833 | 1.0 | 0.7886 |
| AT6b | O2_ridge_hcode | P1_gp_human | 30 | 31.83 | 18.7 | 44.57 | 0.0005 | 2 | 7 | 21 | 0.2 | 0.833 | 0.0 | 5.55 |
| AT6b | O3_gp_laya | P1_gp_human | 30 | 5.47 | -8.5 | 18.93 | 0.9161 | 12 | 2 | 16 | 0.9 | 0.833 | 1.0 | 0.1959 |
| AT6b | O4_gp_hcode_laya | P1_gp_human | 30 | 2.17 | -5.13 | 9.9 | 0.9161 | 12 | 7 | 11 | 0.8 | 0.833 | 1.0 | 0.2697 |
| AT6b | B3_llmfals | P1_gp_human | 20 | -49.75 | -63.7 | -35.9 | 0.0005 | 18 | 0 | 2 | 1.0 | 0.85 | 1.0 | -4.228 |
| AT6c | B0g_gen_random | P1_gp_human | 30 | 5.23 | -4.53 | 15.33 | 0.9701 | 11 | 4 | 15 | 0.9 | 0.933 | 1.0 | 0.7597 |
| AT6c | B1_gp | P1_gp_human | 30 | 7.07 | -3.17 | 17.83 | 0.9317 | 13 | 5 | 12 | 0.833 | 0.933 | 1.0 | 0.0 |
| AT6c | O1_gp_hcode | P1_gp_human | 30 | -6.47 | -15.43 | 2.57 | 0.9317 | 16 | 5 | 9 | 0.933 | 0.933 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | P1_gp_human | 30 | 12.43 | -1.03 | 25.5 | 0.5043 | 9 | 5 | 16 | 0.633 | 0.933 | 0.1572 | 1.8442 |
| AT6c | O3_gp_laya | P1_gp_human | 30 | 4.4 | -5.83 | 14.27 | 0.9701 | 12 | 4 | 14 | 0.9 | 0.933 | 1.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | P1_gp_human | 30 | -4.4 | -14.7 | 5.77 | 0.9701 | 14 | 4 | 12 | 0.9 | 0.933 | 1.0 | 0.0 |
| AT6c | B3_llmfals | P1_gp_human | 16 | -42.44 | -52.62 | -31.62 | 0.0005 | 15 | 0 | 1 | 1.0 | 1.0 | 1.0 | -12.327 |
| CC4 | B0g_gen_random | P1_gp_human | 18 | 2.0 | 0.0 | 5.5 | 1.0 | 0 | 16 | 2 | 0.0 | 0.111 | 1.0 | -0.0471 |
| CC4 | B1_gp | P1_gp_human | 18 | 2.0 | 0.0 | 5.5 | 1.0 | 0 | 16 | 2 | 0.0 | 0.111 | 1.0 | -0.0545 |
| CC4 | O1_gp_hcode | P1_gp_human | 17 | 2.12 | 0.0 | 5.82 | 1.0 | 0 | 15 | 2 | 0.0 | 0.118 | 1.0 | -0.0074 |
| CC4 | O2_ridge_hcode | P1_gp_human | 17 | 2.12 | 0.0 | 5.82 | 1.0 | 0 | 15 | 2 | 0.0 | 0.118 | 1.0 | -0.01 |
| CC4 | O3_gp_laya | P1_gp_human | 17 | 0.76 | -3.53 | 5.29 | 1.0 | 1 | 14 | 2 | 0.059 | 0.118 | 1.0 | -0.0527 |
| CC4 | O4_gp_hcode_laya | P1_gp_human | 16 | 2.25 | 0.0 | 6.19 | 1.0 | 0 | 14 | 2 | 0.0 | 0.125 | 1.0 | -0.0194 |
| CC4 | B3_llmfals | P1_gp_human | 2 | -28.5 | -39.0 | -18.0 | 1.0 | 2 | 0 | 0 | 1.0 | 0.0 | 1.0 | -1.9821 |
| CC5 | B0g_gen_random | P1_gp_human | 30 | -4.0 | -12.93 | 4.5 | 1.0 | 12 | 10 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | P1_gp_human | 30 | -5.63 | -12.87 | 1.87 | 1.0 | 15 | 11 | 4 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O1_gp_hcode | P1_gp_human | 30 | -2.87 | -9.13 | 3.17 | 1.0 | 10 | 10 | 10 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | P1_gp_human | 30 | -1.13 | -8.53 | 5.73 | 1.0 | 12 | 10 | 8 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | P1_gp_human | 30 | -2.5 | -11.33 | 6.3 | 1.0 | 10 | 12 | 8 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | P1_gp_human | 30 | -4.87 | -11.0 | 0.93 | 1.0 | 15 | 10 | 5 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B3_llmfals | P1_gp_human | 4 | -1.5 | -23.0 | 18.0 | 1.0 | 2 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.0003 |
| AT6b | B0g_gen_random | O1_gp_hcode | 30 | -8.27 | -21.5 | 4.6 | 0.69 | 16 | 4 | 10 | 0.8 | 0.667 | 1.0 | 0.0 |
| AT6b | B1_gp | O1_gp_hcode | 30 | 1.43 | -9.3 | 11.73 | 0.8015 | 10 | 7 | 13 | 0.6 | 0.667 | 1.0 | 0.014 |
| AT6b | O2_ridge_hcode | O1_gp_hcode | 30 | 17.63 | 6.5 | 28.6 | 0.04 | 3 | 11 | 16 | 0.2 | 0.667 | 0.0047 | 4.757 |
| AT6b | O3_gp_laya | O1_gp_hcode | 30 | -8.73 | -22.53 | 5.47 | 0.69 | 18 | 3 | 9 | 0.9 | 0.667 | 0.3271 | -0.0736 |
| AT6b | O4_gp_hcode_laya | O1_gp_hcode | 30 | -12.03 | -26.27 | 2.2 | 0.69 | 14 | 7 | 9 | 0.8 | 0.667 | 1.0 | 0.0 |
| AT6b | P1_gp_human | O1_gp_hcode | 30 | -14.2 | -26.83 | -1.37 | 0.2982 | 17 | 4 | 9 | 0.833 | 0.667 | 0.9062 | -0.7886 |
| AT6b | B3_llmfals | O1_gp_hcode | 20 | -67.65 | -80.1 | -54.0 | 0.0005 | 18 | 0 | 2 | 1.0 | 0.65 | 0.1094 | -4.1095 |
| AT6c | B0g_gen_random | O1_gp_hcode | 30 | 11.7 | -0.77 | 23.97 | 0.3348 | 7 | 4 | 19 | 0.9 | 0.933 | 1.0 | 0.0 |
| AT6c | B1_gp | O1_gp_hcode | 30 | 13.53 | 1.17 | 26.17 | 0.235 | 9 | 6 | 15 | 0.833 | 0.933 | 1.0 | 0.0 |
| AT6c | O2_ridge_hcode | O1_gp_hcode | 30 | 18.9 | 4.43 | 32.67 | 0.0963 | 8 | 5 | 17 | 0.633 | 0.933 | 0.1572 | 1.8697 |
| AT6c | O3_gp_laya | O1_gp_hcode | 30 | 10.87 | -1.7 | 22.87 | 0.3348 | 7 | 4 | 19 | 0.9 | 0.933 | 1.0 | 0.0 |
| AT6c | O4_gp_hcode_laya | O1_gp_hcode | 30 | 2.07 | -10.1 | 14.2 | 0.7502 | 10 | 5 | 15 | 0.9 | 0.933 | 1.0 | 0.0 |
| AT6c | P1_gp_human | O1_gp_hcode | 30 | 6.47 | -2.57 | 15.43 | 0.3727 | 9 | 5 | 16 | 0.933 | 0.933 | 1.0 | 0.0 |
| AT6c | B3_llmfals | O1_gp_hcode | 16 | -42.19 | -52.0 | -32.0 | 0.0004 | 15 | 0 | 1 | 1.0 | 1.0 | 1.0 | -11.8718 |
| CC4 | B0g_gen_random | O1_gp_hcode | 17 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 17 | 0 | 0.0 | 0.0 | 1.0 | -0.0362 |
| CC4 | B1_gp | O1_gp_hcode | 17 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 17 | 0 | 0.0 | 0.0 | 1.0 | -0.0457 |
| CC4 | O2_ridge_hcode | O1_gp_hcode | 17 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 17 | 0 | 0.0 | 0.0 | 1.0 | 0.0056 |
| CC4 | O3_gp_laya | O1_gp_hcode | 17 | -1.35 | -4.06 | 0.0 | 1.0 | 1 | 16 | 0 | 0.059 | 0.0 | 1.0 | -0.037 |
| CC4 | O4_gp_hcode_laya | O1_gp_hcode | 16 | 0.0 | 0.0 | 0.0 | 1.0 | 0 | 16 | 0 | 0.0 | 0.0 | 1.0 | -0.0257 |
| CC4 | P1_gp_human | O1_gp_hcode | 17 | -2.12 | -5.82 | 0.0 | 1.0 | 2 | 15 | 0 | 0.118 | 0.0 | 1.0 | 0.0074 |
| CC4 | B3_llmfals | O1_gp_hcode | 2 | -28.5 | -39.0 | -18.0 | 1.0 | 2 | 0 | 0 | 1.0 | 0.0 | 1.0 | -1.9669 |
| CC5 | B0g_gen_random | O1_gp_hcode | 30 | -1.13 | -8.17 | 4.93 | 1.0 | 10 | 12 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B1_gp | O1_gp_hcode | 30 | -2.77 | -8.73 | 2.47 | 1.0 | 11 | 11 | 8 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | O2_ridge_hcode | O1_gp_hcode | 30 | 1.73 | -6.7 | 10.27 | 1.0 | 11 | 10 | 9 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O3_gp_laya | O1_gp_hcode | 30 | 0.37 | -6.0 | 6.17 | 1.0 | 11 | 11 | 8 | 0.967 | 1.0 | 1.0 | 0.0 |
| CC5 | O4_gp_hcode_laya | O1_gp_hcode | 30 | -2.0 | -6.8 | 2.6 | 1.0 | 12 | 11 | 7 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | P1_gp_human | O1_gp_hcode | 30 | 2.87 | -3.17 | 9.13 | 1.0 | 10 | 10 | 10 | 1.0 | 1.0 | 1.0 | 0.0 |
| CC5 | B3_llmfals | O1_gp_hcode | 4 | 14.0 | -1.5 | 37.0 | 1.0 | 1 | 0 | 3 | 1.0 | 1.0 | 1.0 | 0.0713 |
| AT6b | B0g_gen_random | B3_llmfals | 20 | 58.1 | 43.8 | 71.5 | 0.0005 | 2 | 0 | 18 | 0.8 | 1.0 | 0.5 | 5.6349 |
| AT6b | B1_gp | B3_llmfals | 20 | 66.9 | 52.0 | 80.5 | 0.0005 | 2 | 0 | 18 | 0.6 | 1.0 | 0.0469 | 5.4656 |
| AT6b | O1_gp_hcode | B3_llmfals | 20 | 67.65 | 54.0 | 80.1 | 0.0005 | 2 | 0 | 18 | 0.65 | 1.0 | 0.0781 | 4.1095 |
| AT6b | O2_ridge_hcode | B3_llmfals | 20 | 79.45 | 63.7 | 92.75 | 0.0005 | 2 | 0 | 18 | 0.25 | 1.0 | 0.0005 | 6.1385 |
| AT6b | O3_gp_laya | B3_llmfals | 20 | 55.55 | 40.85 | 69.8 | 0.0005 | 2 | 0 | 18 | 0.9 | 1.0 | 0.5 | 3.5456 |
| AT6b | O4_gp_hcode_laya | B3_llmfals | 20 | 52.85 | 38.6 | 66.85 | 0.0005 | 2 | 0 | 18 | 0.8 | 1.0 | 0.5 | 5.0279 |
| AT6b | P1_gp_human | B3_llmfals | 20 | 49.75 | 35.9 | 63.7 | 0.0005 | 2 | 0 | 18 | 0.85 | 1.0 | 0.5 | 4.228 |
| AT6c | B0g_gen_random | B3_llmfals | 16 | 52.62 | 37.37 | 67.0 | 0.0005 | 1 | 0 | 15 | 0.875 | 1.0 | 1.0 | 13.1176 |
| AT6c | B1_gp | B3_llmfals | 16 | 52.69 | 37.69 | 67.31 | 0.0005 | 1 | 0 | 15 | 0.875 | 1.0 | 1.0 | 12.877 |
| AT6c | O1_gp_hcode | B3_llmfals | 16 | 42.19 | 32.0 | 52.0 | 0.0005 | 1 | 0 | 15 | 1.0 | 1.0 | 1.0 | 11.8718 |
| AT6c | O2_ridge_hcode | B3_llmfals | 16 | 68.88 | 50.94 | 85.12 | 0.0005 | 1 | 0 | 15 | 0.438 | 1.0 | 0.0273 | 15.0448 |
| AT6c | O3_gp_laya | B3_llmfals | 16 | 49.75 | 34.62 | 64.75 | 0.0005 | 1 | 0 | 15 | 0.875 | 1.0 | 1.0 | 13.6109 |
| AT6c | O4_gp_hcode_laya | B3_llmfals | 16 | 45.88 | 31.69 | 60.12 | 0.0005 | 1 | 0 | 15 | 0.875 | 1.0 | 1.0 | 11.0829 |
| AT6c | P1_gp_human | B3_llmfals | 16 | 42.44 | 31.62 | 52.62 | 0.0005 | 1 | 0 | 15 | 1.0 | 1.0 | 1.0 | 12.327 |
| CC4 | B0g_gen_random | B3_llmfals | 2 | 28.5 | 18.0 | 39.0 | 1.0 | 0 | 0 | 2 | 0.0 | 1.0 | 1.0 | 1.9089 |
| CC4 | B1_gp | B3_llmfals | 2 | 28.5 | 18.0 | 39.0 | 1.0 | 0 | 0 | 2 | 0.0 | 1.0 | 1.0 | 1.9203 |
| CC4 | O1_gp_hcode | B3_llmfals | 2 | 28.5 | 18.0 | 39.0 | 1.0 | 0 | 0 | 2 | 0.0 | 1.0 | 1.0 | 1.9669 |
| CC4 | O2_ridge_hcode | B3_llmfals | 2 | 28.5 | 18.0 | 39.0 | 1.0 | 0 | 0 | 2 | 0.0 | 1.0 | 1.0 | 1.4662 |
| CC4 | O3_gp_laya | B3_llmfals | 2 | 28.5 | 18.0 | 39.0 | 1.0 | 0 | 0 | 2 | 0.0 | 1.0 | 1.0 | 1.9723 |
| CC4 | P1_gp_human | B3_llmfals | 2 | 28.5 | 18.0 | 39.0 | 1.0 | 0 | 0 | 2 | 0.0 | 1.0 | 1.0 | 1.9821 |
| CC5 | B0g_gen_random | B3_llmfals | 4 | -5.75 | -34.75 | 17.5 | 1.0 | 2 | 0 | 2 | 1.0 | 1.0 | 1.0 | -0.1261 |
| CC5 | B1_gp | B3_llmfals | 4 | -11.25 | -35.75 | 6.5 | 1.0 | 2 | 0 | 2 | 1.0 | 1.0 | 1.0 | -0.0067 |
| CC5 | O1_gp_hcode | B3_llmfals | 4 | -14.0 | -37.0 | 1.5 | 1.0 | 3 | 0 | 1 | 1.0 | 1.0 | 1.0 | -0.0713 |
| CC5 | O2_ridge_hcode | B3_llmfals | 4 | 3.0 | -25.0 | 30.0 | 1.0 | 1 | 1 | 2 | 1.0 | 1.0 | 1.0 | -0.0342 |
| CC5 | O3_gp_laya | B3_llmfals | 4 | -13.75 | -37.25 | 1.5 | 1.0 | 3 | 0 | 1 | 1.0 | 1.0 | 1.0 | 0.3904 |
| CC5 | O4_gp_hcode_laya | B3_llmfals | 4 | -6.75 | -35.5 | 16.75 | 1.0 | 2 | 0 | 2 | 1.0 | 1.0 | 1.0 | 0.0009 |
| CC5 | P1_gp_human | B3_llmfals | 4 | 1.5 | -18.0 | 23.0 | 1.0 | 2 | 0 | 2 | 1.0 | 1.0 | 1.0 | -0.0003 |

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
* O3_gp_laya vs B3_llmfals: **<** — n=20, ΔTTFF=55.55 [40.85, 69.8], p_Holm=0.0005; FR 0.9 vs 1.0 (McNemar p_Holm=0.5); W/T/L 2/0/18
* B1_gp vs B3_llmfals: **<** — n=20, ΔTTFF=66.9 [52.0, 80.5], p_Holm=0.0005; FR 0.6 vs 1.0 (McNemar p_Holm=0.0469); W/T/L 2/0/18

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
* O3_gp_laya vs B3_llmfals: **<** — n=16, ΔTTFF=49.75 [34.62, 64.75], p_Holm=0.0005; FR 0.875 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/15
* B1_gp vs B3_llmfals: **<** — n=16, ΔTTFF=52.69 [37.69, 67.31], p_Holm=0.0005; FR 0.875 vs 1.0 (McNemar p_Holm=1.0); W/T/L 1/0/15

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 ≈ O1/O2 (or worse) → **no additional Laya contribution detected** beyond generative features.
* Nothing beats B0g → **effect comes from the candidate generator**.

### CC4
* P1_gp_human vs B1_gp: **≈** — n=18, ΔTTFF=-2.0 [-5.5, 0.0], p_Holm=1.0; FR 0.111 vs 0.0 (McNemar p_Holm=1.0); W/T/L 2/16/0
* O3_gp_laya vs O1_gp_hcode: **≈** — n=17, ΔTTFF=-1.35 [-4.06, 0.0], p_Holm=1.0; FR 0.059 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/16/0
* O3_gp_laya vs O2_ridge_hcode: **≈** — n=17, ΔTTFF=-1.35 [-4.06, 0.0], p_Holm=1.0; FR 0.059 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/16/0
* O3_gp_laya vs B1_gp: **≈** — n=17, ΔTTFF=-1.35 [-4.06, 0.0], p_Holm=1.0; FR 0.059 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/16/0
* O3_gp_laya vs B0g_gen_random: **≈** — n=17, ΔTTFF=-1.35 [-4.06, 0.0], p_Holm=1.0; FR 0.059 vs 0.0 (McNemar p_Holm=1.0); W/T/L 1/16/0
* O4_gp_hcode_laya vs O1_gp_hcode: **≈** — n=16, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/16/0
* O1_gp_hcode vs B1_gp: **≈** — n=17, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/17/0
* O1_gp_hcode vs B0g_gen_random: **≈** — n=17, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/17/0
* B1_gp vs B0g_gen_random: **≈** — n=19, ΔTTFF=0.0 [0.0, 0.0], p_Holm=1.0; FR 0.0 vs 0.0 (McNemar p_Holm=1.0); W/T/L 0/19/0
* P1_gp_human vs B0g_gen_random: **≈** — n=18, ΔTTFF=-2.0 [-5.5, 0.0], p_Holm=1.0; FR 0.111 vs 0.0 (McNemar p_Holm=1.0); W/T/L 2/16/0
* O3_gp_laya vs B3_llmfals: **≈** — n=2, ΔTTFF=28.5 [18.0, 39.0], p_Holm=1.0; FR 0.0 vs 1.0 (McNemar p_Holm=1.0); W/T/L 0/0/2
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


## Ablations / controls (AT6b; seeds as listed; same seeds as main)


| property | method | n | FR@25 | FR@50 | FR@100 | FR@100_lo | FR@100_hi | TTFF_median | best_rho@100_median |
|---|---|---|---|---|---|---|---|---|---|
| AT6b | AB_O3_ridge | 1 | 0.0 | 1.0 | 1.0 | 0.207 | 1.0 | 29.0 | -0.0688 |
| AT6b | AB_fillonly_gp | 2 | 0.5 | 0.5 | 1.0 | 0.342 | 1.0 | 46.5 | -1.02369 |
| AT6b | AB_hrandom_gp | 2 | 0.0 | 1.0 | 1.0 | 0.342 | 1.0 | 36.5 | -1.00623 |
| AT6b | AB_hshuffle_gp | 2 | 0.0 | 0.5 | 1.0 | 0.342 | 1.0 | 45.5 | -0.76849 |
| AT6b | AB_hspec_gp | 1 | 0.0 | 0.0 | 1.0 | 0.207 | 1.0 | 98.0 | -1.12341 |
| AT6b | AB_imponly_gp | 2 | 0.0 | 0.5 | 1.0 | 0.342 | 1.0 | 43.0 | -1.90642 |
| AT6b | AB_menu_flat_gp | 2 | 0.5 | 1.0 | 1.0 | 0.342 | 1.0 | 34.0 | -0.56452 |
| AT6b | B1_gp | 30 | 0.133 | 0.233 | 0.6 | 0.423 | 0.754 | 80.0 | -0.33214 |
| AT6b | O1_gp_hcode | 30 | 0.133 | 0.233 | 0.667 | 0.488 | 0.808 | 76.0 | -1.07508 |
| AT6b | O3_gp_laya | 30 | 0.133 | 0.367 | 0.9 | 0.744 | 0.965 | 66.0 | -0.96469 |
| AT6c | B1_gp | 30 | 0.133 | 0.4 | 0.833 | 0.664 | 0.927 | 52.0 | -1.59169 |
| AT6c | O1_gp_hcode | 30 | 0.233 | 0.633 | 0.933 | 0.787 | 0.982 | 39.5 | -2.06962 |
| AT6c | O3_gp_laya | 30 | 0.2 | 0.4 | 0.9 | 0.744 | 0.965 | 62.0 | -1.50619 |
| CC4 | B1_gp | 19 | 0.0 | 0.0 | 0.0 | 0.0 | 0.168 | >100 | 1.70475 |
| CC4 | O1_gp_hcode | 17 | 0.0 | 0.0 | 0.0 | 0.0 | 0.184 | >100 | 1.75398 |
| CC4 | O3_gp_laya | 17 | 0.0 | 0.0 | 0.059 | 0.01 | 0.27 | >100 | 1.7284 |
| CC5 | B1_gp | 30 | 0.633 | 0.967 | 1.0 | 0.886 | 1.0 | 18.5 | -1.00557 |
| CC5 | O1_gp_hcode | 30 | 0.633 | 0.867 | 1.0 | 0.886 | 1.0 | 16.5 | -1.00048 |
| CC5 | O3_gp_laya | 30 | 0.7 | 0.867 | 0.967 | 0.833 | 0.994 | 17.0 | -0.9975 |

_IN PROGRESS (05_ablations.md)_


## LLM cost (gpt-5-mini; $0.25/1M in, $2/1M out; cap $60)


| item | campaigns/calls files | evals or calls | done | cost USD |
|---|---|---|---|---|

| hint_generation_gpt5mini | 1 | 17 | 1 | 0.394 |

| B3 AT6b | 20 | 86 | 20 | 1.016 |

| B3 AT6c | 16 | 74 | 16 | 0.823 |

| B3 CC4 | 3 | 184 | 2 | 2.772 |

| B3 CC5 | 5 | 151 | 4 | 2.986 |

| **total** | | | | **7.992** |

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
