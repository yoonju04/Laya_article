# Final report — LLM/Laya code hints for surrogate-based CPS falsification (v2-final)

_Generated 2026-11-21 04:07 PST by `experiments/sf/report_v2.py`; observed results only. Sections marked IN PROGRESS had not finished when this file was generated._

_IN PROGRESS (01_summary.md)_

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
| AT6b | B0_random | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.658 | >100 |  | 9.17562 | 4.02393 | 95.2 | 0.0 |
| AT6b | B0g_gen_random | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 0.207 | 1.0 | 77.0 | 77.0 | 4.49612 | -0.46371 | 60.5 | 0.0 |
| AT6b | B1_gp | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 3.77033 | 3.77033 | 84.2 | 0.0 |
| AT6b | B2_ridge | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 16.0518 | 16.0518 | 79.4 | 0.0 |
| AT6b | B3_llmfals | 9 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.701 | 1.0 | 4.0 | 3.9 | -4.1209 | -4.1209 | 229.9 | 0.397 |
| AT6b | O1_gp_hcode | 1 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 0.207 | 1.0 | 70.0 | 70.0 | 1.72568 | -1.10239 | 63.0 | 0.0 |
| AT6b | O2_ridge_hcode | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 24.09315 | 0.13897 | 83.8 | 0.0 |
| AT6b | O3_gp_laya | 1 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 0.207 | 1.0 | 73.0 | 73.0 | 2.57911 | -0.83325 | 64.1 | 0.0 |
| AT6b | O4_gp_hcode_laya | 1 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 0.207 | 1.0 | 70.0 | 70.0 | 13.85222 | -1.10239 | 61.8 | 0.0 |
| AT6b | P1_gp_human | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 0.207 | 1.0 | 96.0 | 96.0 | 13.51006 | -3.2971 | 81.8 | 0.0 |
| AT6c | B0_random | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 22.88717 | 7.58605 | 105.7 | 0.0 |
| AT6c | B0g_gen_random | 1 | 0.0 | 0.0 | 1.0 | 1.0 | 1.0 | 0.207 | 1.0 | 33.0 | 33.0 | -0.88552 | -0.88552 | 26.4 | 0.0 |
| AT6c | B1_gp | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 0.207 | 1.0 | 86.0 | 86.0 | 14.24565 | -0.08477 | 71.8 | 0.0 |
| AT6c | B2_ridge | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.793 | >100 |  | 18.11745 | 17.03571 | 80.3 | 0.0 |
| AT6c | B3_llmfals | 9 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.701 | 1.0 | 4.0 | 4.3 | -14.11344 | -14.11344 | 230.7 | 0.414 |
| AT6c | O1_gp_hcode | 1 | 0.0 | 0.0 | 1.0 | 1.0 | 1.0 | 0.207 | 1.0 | 41.0 | 41.0 | -0.47968 | -0.47968 | 78.0 | 0.0 |
| AT6c | O2_ridge_hcode | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 0.207 | 1.0 | 79.0 | 79.0 | 19.75561 | -5.07207 | 135.3 | 0.0 |
| AT6c | O3_gp_laya | 1 | 0.0 | 0.0 | 1.0 | 1.0 | 1.0 | 0.207 | 1.0 | 45.0 | 45.0 | -0.47968 | -0.47968 | 39.9 | 0.0 |
| AT6c | P1_gp_human | 1 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 0.207 | 1.0 | 67.0 | 67.0 | 11.6728 | -0.44544 | 56.5 | 0.0 |


### Paired comparisons (same seeds; TTFF censored at 101; Holm within spec × reference)


_no rows yet_

## Interpretation (fixed rules, protocol §11; applied mechanically by `interpret_v2.py`)
'>' = Holm-adjusted p < 0.05 with CI excluding 0 (TTFF) or McNemar (FR); otherwise '≈ (no detectable difference)'. Negative ΔTTFF = method faster. B3 rows pair by seed index only (independent RNG streams).

### AT6b
* P1_gp_human vs B1_gp: **n/a** — not measured
* O3_gp_laya vs O1_gp_hcode: **n/a** — not measured
* O3_gp_laya vs O2_ridge_hcode: **n/a** — not measured
* O3_gp_laya vs B1_gp: **n/a** — not measured
* O3_gp_laya vs B0g_gen_random: **n/a** — not measured
* O4_gp_hcode_laya vs O1_gp_hcode: **n/a** — not measured
* O1_gp_hcode vs B1_gp: **n/a** — not measured
* O1_gp_hcode vs B0g_gen_random: **n/a** — not measured
* B1_gp vs B0g_gen_random: **n/a** — not measured
* P1_gp_human vs B0g_gen_random: **n/a** — not measured
* O3_gp_laya vs B3_llmfals: **n/a** — not measured
* B1_gp vs B3_llmfals: **n/a** — not measured

Rule outcomes:
* P1 does not beat B1 → **no ranking of hint methods on this spec** (test lacks power to rank hints).
* O3 vs O1/O2 not measured.
* Nothing beats B0g → **effect comes from the candidate generator**.

_IN PROGRESS (05_ablations.md)_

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

_IN PROGRESS (08_threats.md)_
