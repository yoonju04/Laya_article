# Laya v13 — R3-s5 on-policy rank probe (exploratory diagnosis, protocol written BEFORE any probe simulation)

Date: 2026-11-27 (CST), requested by 윤주 님 (t553u). Status: **exploratory / descriptive only**. No hypothesis test, no
change to any v13 verdict, nothing flows back into Laya prompts, hints or training. Old docs/results are untouched; new
outputs live under `results/laya_v13/r3s5_diag/`.

## Purpose
In v13 stage 2 the R3 router (fine-tuned Laya) ranked the 16 edit candidates well on **oracle trajectories**
(seeds 6–10, mean true rank of its top-1 = **3.28**, campaign sign p = 0.0039). In the exploratory Stage 3 arm R3-s5
(`results/laya_v13/stage3_r3s5`, seeds 11–20, AT6b+AT6c) it was *not* faster than uniform random edits (10/20 vs 16/20
successes, all Holm p = 1.0). The probe asks one question: **on the states R3-s5 itself visited (its own on-policy
trajectories), how good is the rank of the edit it chose among the candidates it was offered?** If the on-policy mean
rank is near 3.28, the ranking skill transfers and the shortfall must come from elsewhere (repetition, lineage
concentration, budget); if it is near the uniform expectation (≈ 8.5 of 16), the oracle-trajectory skill does not carry
over to the states R3 itself creates.

## Part a (no simulation; done first, separate script `analyze_r3s5_diag_a.py`)
Per campaign for R3-s5 and U (same seeds/specs, `results/laya_v13/stage3`): outcome/TTFF, last best ρ for failures,
distribution + Shannon entropy (bits) of the chosen edit's signal / segment (window) / statistic / direction and of the
joint candidate id, and lineage concentration of the top-4 parents (root = the Sobol init eval a parent descends from via
`parent_eval_idx`).

## Part b — sampling
* Population: the 20 R3-s5 campaigns (AT6b s11–20, AT6c s11–20). A "step" is a logged R-selection (`cand_source = "R"`,
  `round` = 1…n). Campaigns falsified inside the 12-point Sobol init (AT6b s20, AT6c s14, AT6c s20) have **0** steps and
  contribute nothing, so 17 campaigns are probed (declared now, before the run).
* Per campaign, 5 evenly spaced steps: 1-based positions `unique(round(linspace(1, n_steps, 5)))` (campaigns with
  n_steps < 5 use all their steps). Deterministic, no randomness, chosen from step counts only (not from ρ or outcome).
* Expected size: 85 steps, ≈ 1,170 candidate simulations (upper bound 20 × 5 × 16 = 1,600).

## Part b — candidate regeneration (candidates are NOT stored in the logs)
Each logged step row carries `parent_eval_idx`, `delta` and `edit`. The 16 candidates are regenerated with the same code
used in the run, `pc_stage3_run.generate_step_candidates(spec, seed, round, parent_u, taken)`, where `parent_u` = logged
`x` of `parent_eval_idx` and `taken` = set of rounded `x` of every eval logged before the step (the Evaluator cache at
that moment). The generator is deterministic (delta from `DE._rng(13200, spec, seed, round)`, template list from
`exp2_candidates`). **Verification already done (no sim):** for all 996 logged R3-s5 steps the regenerated set has the
logged `n_valid_cands`, the logged `delta`, contains the chosen cand id, the chosen candidate's `u` equals the logged
`x` of the step's eval bit-for-bit, and R3's logged top-1 local index equals the chosen candidate's local index.
Code: `experiments/laya_v13/r3s5_candidates.py`.

## Part b — simulation and metric
* Simulate **every** regenerated candidate of each sampled step on the same Simulink SUT (`DE.TraceSUT`, PC MATLAB, one
  engine), including the one R3 chose (its fresh ρ is compared with the logged ρ as a determinism check; ρ is
  deterministic, no noise).
* Metric: **actual rank of R3's chosen edit by simulated ρ among the K valid candidates of that step** (ascending ρ,
  rank 1 = lowest ρ = closest to/over violation; ties get the average rank, same `avg_ranks_asc` as v13 stage 2). Invalid
  simulations are dropped from the ranking (K = number of valid sims).
* Report: mean and median rank (unweighted over steps, and mean of per-campaign means), distribution (rank histogram,
  top-1 / top-3 hit rates), per-step-position breakdown (position 1..5 of the sample), per spec, and the uniform-random
  expectation computed from the same candidate sets (`uniform_step_expectations`). Compared descriptively with the
  oracle-trajectory mean rank **3.28** (v13 stage 2, seeds 6–10); no p-value is used for a verdict (the 17 campaigns are
  one fixed sample, steps within a campaign are dependent).
* Extra descriptive quantities: regret (chosen ρ − min ρ), whether the chosen child improved on its parent
  (ρ_child < ρ_parent), and how often the best-of-16 would have improved on the parent.

## Budget bookkeeping
Probe simulations are counted **separately** and never charged to Stage 3: the Stage 3 cumulative count stays
**4,681 / 8,000**. Probe sims are recorded in `results/laya_v13/r3s5_diag/part_b_sims.jsonl` (one row per sim).

## Compute constraints (윤주 님)
No GPU. One MATLAB engine total for this probe; start only when the number of processes named exactly `MATLAB` on the PC
is < 2 (v15 A uses 1) and free RAM − 2 GB ≥ 8 GB; otherwise poll every ~10 min (up to ~3 h). If the ② cross-spec training
step time degrades noticeably (> ~0.3 s/step), pause and report. Other jobs' MATLAB processes, the v15 orchestrator and ②
are never touched.

## Independence
This is a diagnostic of an already finished exploratory arm. The probe's ρ values are used only to score R3's past
choices; they never reach Laya prompts, hints, router inputs or any future selection rule.
