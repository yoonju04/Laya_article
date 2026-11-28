# Laya v13 Results (protocol `research/laya_v13_protocol.md`, commit `059a46e`, unchanged)

Written 2026-11-26, ~10:55 PM CST. Dev specs AT6b and AT6c only; AT6a and AT6abc were never touched.
Raw outputs: `results/laya_v13/`. Analysis scripts: `experiments/laya_v13/analyze_phase1_box.py`, `analyze_r3_box.py`, `analyze_stage1_full_box.py`.
Machine-readable numbers: `phase1_box_analysis.json`, `r3_analysis.json`, `stage1_full_analysis.json`.

## 현재 위치
- Stage 1 (R1, R2) is complete on all 299 steps. Stage 2 R3 has been scored on seeds 6–10, and R4 offline is done.
- Stage 3 has arms U, A and R4-online on seeds 11–20 (AT6b and AT6c, 60 campaigns).
- **Not run yet, awaiting the user (윤주 님):** the R3 cross-spec checks, R3 retraining on seeds 1–10, and the Stage 3 R arm (see the last section).

## 판정
- **R1: FAIL.** Mean rank 7.43, campaign p = 1.0.
- **R2: FAIL.** Mean rank 6.42, campaign p = 0.508.
- **R4 (offline): FAIL.** Mean rank 7.78, campaign p = 1.0.
- **R3: PASS** on the primary range, seeds 6–10. Step-mean rank 3.275 and campaign-mean rank 2.473 are both ≤ 4.0. R3 beat U in 9 of 9 campaigns (p = 0.0039).
- **R3 vs R4:** R3 has the lower campaign mean rank in 9 of 9 campaigns, two-sided p = 0.0039.
- **Stage 3, no R arm yet:**
  - R4-online vs U: 7 faster, 8 slower, 5 ties. p_raw = 1.0, p_Holm = 1.0.
  - R4-online vs A: 9 faster, 6 slower, 5 ties. p_raw = 0.607, p_Holm = 1.0. R4-online also had fewer successes than A (13 vs 16).
  - So neither "릿지 라우팅이 무작위 편집보다 낫다" nor "릿지 라우팅이 GP를 대체할 수 있다" is supported.
  - Because R3 passed, the protocol's 4-primary Holm family applies once the R arm exists. The R4-online raw p-values (1.0 and 0.607) cannot become significant under any Holm family, so these two verdicts are final.

## 표 — Stage 1/2, seeds 6–10 (primary: 120 steps, 9 campaigns with steps)

| Router | Mean rank (step) | Mean rank (campaign) | Median | Top-1 | Top-3 | Median regret | Campaign vs U (better/worse/tie) | Campaign p | Step p | Pass |
|---|---|---|---|---|---|---|---|---|---|---|
| U | 8.358 | 8.376 | 8.5 | 0.065 | 0.195 | 227.0 | – | – | – | – |
| L0 | 7.692 | 7.471 | 8.0 | 0.117 | 0.425 | 54.96 | 6/3/0 | 0.508 | 1.0 | no |
| GP (참고) | 5.763 | 6.205 | 5.0 | 0.225 | 0.583 | 11.65 | 7/2/0 | 0.180 | 0.0032 | (ref) |
| R1 | 7.433 | 8.376 | 8.0 | 0.125 | 0.467 | 131.6 | 5/4/0 | 1.0 | 0.784 | **no** |
| R2 | 6.417 | 7.096 | 5.0 | 0.292 | 0.517 | 22.83 | 6/3/0 | 0.508 | 0.066 | **no** |
| R3 | **3.275** | **2.473** | **2.0** | **0.408** | **0.692** | **1.245** | **9/0/0** | **0.0039** | <1e-6 | **YES** |
| R4 | 7.783 | 7.440 | 7.0 | 0.042 | 0.175 | 130.4 | 5/4/0 | 1.0 | 0.055 | **no** |
| Oracle | 1 | 1 | 1 | 1 | 1 | 0 | – | – | – | – |

### Secondary — all 299 steps (seeds 1–10, 18 campaigns with steps)
The protocol says N=20 campaigns, but 2 of the 20 v9 campaigns have no router steps (they were falsified during the initial design). The effective N is therefore 18.

| Router | Mean rank (step) | Mean rank (campaign) | Median | Top-1 | Top-3 | Median regret | Campaign vs U | Campaign p | Step p | Pass |
|---|---|---|---|---|---|---|---|---|---|---|
| U | 8.413 | 8.425 | 8.5 | 0.064 | 0.192 | 165.3 | – | – | – | – |
| L0 | 7.572 | 7.340 | 8.0 | 0.130 | 0.465 | 29.20 | 13/5/0 | 0.096 | 0.954 | no |
| GP (참고) | 6.119 | 6.385 | 6.0 | 0.234 | 0.592 | 9.13 | 15/3/0 | 0.0075 | 1e-6 | (ref) |
| R1 | 7.950 | 8.244 | 9.0 | 0.144 | 0.452 | 124.3 | 11/7/0 | 0.481 | 0.247 | no |
| R2 | 6.891 | 7.126 | 6.0 | 0.244 | 0.545 | 19.13 | 14/4/0 | 0.031 | 0.524 | no (mean rank > 4) |

### R3 detail (seeds 6–10)

| Group | Steps | Mean rank | Top-1 | Top-3 | Median regret |
|---|---|---|---|---|---|
| AT6b | 65 | 2.077 | 0.492 | 0.723 | 0.081 |
| AT6c | 55 | 4.691 | 0.309 | 0.655 | 4.237 |
| Near (ρ<1) | 3 | 1.667 | 0.333 | 1.0 | – |
| Middle (1≤ρ<10) | 47 | 4.191 | 0.404 | 0.766 | – |
| Far (ρ≥10) | 70 | 2.729 | 0.414 | 0.629 | – |

- Pairwise accuracy on pairs with |Δρ| ≥ 0.01: 0.757 over 27,796 raw ordered pairs, and 0.758 over 13,884 symmetrized pairs.
- Truncation, all scoring files (R1/R2 at both seed ranges, R3): 0 truncated, 0 collapsed options, 0 options capped at 48 tokens. Max sequence lengths: R1 992, R2 1022, R3 1022 (of 1024).

### Stage 3 (seeds 11–20, AT6b + AT6c, 20 campaigns per arm, budget 100, TTFF censored at 101)

| Arm | Successes | Mean TTFF (c101) | AT6b (succ, mean) | AT6c (succ, mean) | Sims |
|---|---|---|---|---|---|
| U | 16/20 | 51.55 | 7, 61.6 | 9, 41.5 | 1,027 |
| A (GP) | 16/20 | 62.10 | 7, 69.7 | 9, 54.5 | 1,238 |
| R4-online | 13/20 | 60.95 | 6, 62.9 | 7, 59.0 | 1,212 |

Reference only (not a primary): A vs U was 6 faster, 11 slower, 3 ties, p = 0.332.

## 해석
- **Wording and result lines (R1, R2) did not make L0 a usable router.** R2's plain-English spec raised top-1 to 0.29, but the mean rank stayed far above 4.
- **R3 learned from oracle pairs on seeds 1–5 and transferred to unseen campaigns (seeds 6–10).** It ranked the true best edit first 41% of the time, with median regret 1.2.
  - It is stronger on AT6b (mean rank 2.08) than on AT6c (4.69).
  - When the RPM check decides ρ, its mean rank is 2.48; when the speed check decides, it is 4.16.
- **The ridge router (R4), offline and online, beat neither U nor GP.**
- **In Stage 3, GP (A) was not faster than random editing (U)** on these seeds.

## 사례 (R3, seeds 6–10)
- **Hit — `AT6b_s9_e19`.**
  - Parent: `T 73.6 45.4 7.0 54.9 4.0 75.5 62.1; B 98.1 63.2 198.2`, `PARENT RESULT: rho=681; RPM p0=-681 max=3681; speed p1=-12 max=62`.
  - R3 picked "decrease throttle mean over [0,25]s (delta=0.252)", which is the true best of 16 (ρ = 10.03, regret 0). It correctly saw that RPM was the binding condition.
- **Big miss — `AT6c_s6_e14`.**
  - Parent: `PARENT RESULT: rho=11; RPM p0=+311 max=2689; speed p1=+11 max=54`.
  - R3 picked "increase throttle mean over [0,12.5]s (delta=0.278)", the worst of 16 (rank 16, ρ = 985.6). The best was the same edit on [12.5,25]s (ρ = 2.45), giving regret 983.2.
  - Early throttle pushed RPM over 3000, so the RPM condition failed.
- **Stage 3 examples (R4-online):**
  - Hit, AT6b s15: falsified at eval 37, versus 55 for U, while A exhausted its budget.
  - Miss, AT6c s19: ran out of budget, stuck at ρ 16.73 from eval 50. U falsified at 44 and A at 84. Only 10 of 88 edits improved on their parent.

## 비용
- Stage 3: 3,477 MATLAB sims of the 6,000 cap for 3 arms.
- Laya scoring:
  - R1 and R2: 70,260 ordered pairs each (27,824 for seeds 6–10 plus 42,436 for seeds 1–5).
  - R3: 27,824 pairs.
- R3 training: 4 epochs over 42,362 items, 24,039.5 s (6.68 h) on an RTX 5070 Laptop (8 GB), peak allocation 6.54 GB.
- LLM API: 0.

## Deviations (recorded here, protocol unchanged)
1. **R1/R2 coverage.** The protocol puts Stage 1 on all 299 steps (N=20). R1 and R2 were first scored on seeds 6–10 only, and seeds 1–5 were scored later (GPU chain, 2026-11-26 8:33–9:12 PM CST). This document now reports both ranges. Effective N is 18 campaigns, not 20, because two campaigns have no router steps.
2. **R3 batch shape.** R3 was trained at micro_batch 2 × grad_accum 16 (effective batch 32). The protocol allows the 2×16 fallback only on a VRAM spill. The first attempt at 4×8 stopped after the optimizer-budget line, and its logs show no OOM, so the VRAM spill was never demonstrated. For context, peak allocation at micro_batch 2 was 6.54 GB on an 8.15 GB GPU.
3. **R3 training loss anomalies** (loss = laya `rlcd`, package default).
   - The logged loss is often negative or exactly 0.0000, and spikes recur up to the end. The final logged value was 8.6059 at epoch 4 step 21100.
   - Per-epoch mean loss: 1.92, 2.06, 1.73, 1.02.
   - Logged values > 5 per epoch: 59, 50, 41, 28. Values with |loss| ≤ 0.01 per epoch: 79, 123, 195, 334, so the loss sits near 0 for most of late training.
   - No held-out evaluation was run during training (calib_frac 0 by protocol). Generalization is judged only by the seeds 6–10 scoring above.
4. **Stage 3 was run before R3 was available.** The R arm is therefore pending (see below). The protocol always runs Stage 3, so U, A and R4-online did not depend on the Stage 1–2 outcome.

## Follow-ups required by the protocol after an R3 pass (NOT RUN, awaiting 윤주 님)
1. **R3 cross-spec checks:**
   - Train on AT6b seeds 1–10 (40,444 items, ~6.4 h GPU) and score on AT6c (127 steps, ~15 min).
   - Train on AT6c seeds 1–10 (29,714 items, ~4.7 h) and score on AT6b (172 steps, ~20 min).
2. **Retrain R3 on all seeds 1–10** before Stage 3 (70,158 items, ~11.1 h GPU at the measured 0.5675 s/item).
3. **Stage 3 R arm:** seeds 11–20 on AT6b and AT6c, 20 campaigns, at most 2,000 sims (cumulative ≤ 5,477 of the 8,000 cap).
   - Laya cost is 240 ordered pairs per router step, ~6.4 s/step. Expect ~1.5–3 h depending on how early campaigns falsify, plus ~1 h MATLAB.
   - Then 4 primaries with Holm: R vs U, R vs A, R4-online vs U, R4-online vs A.

---

## Appendix A — "R3-s5 탐색적 팔" (exploratory R3 arm) and the one-direction cross-spec check

Declared 2026-11-26, ~11:55 PM CST, and committed **before** anything in this appendix was run. The user (윤주 님) decided this in message t532u.
This appendix is not a protocol change. `research/laya_v13_protocol.md` is untouched. The preregistered Stage 3 R arm (R3 retrained on seeds 1–10) and the preregistered cross-spec checks remain **not run**. The user will decide on them after seeing A.1 and A.2.

### A.1 R3-s5 exploratory Stage 3 arm
- **Router:** the existing checkpoint `results\laya_v13\r3_ckpt_s1_5`, trained on seeds 1–5 only (AT6b + AT6c, 42,362 rows, micro_batch 2 × grad_accum 16, 4 epochs). It is **not** the preregistered seeds 1–10 retrain. Arm label: `R3-s5`.
- **Selection rule:** the same Stage 3 loop as U and R4-online.
  - Sobol-12 initial design, the v6 parent rotation over the 4 lowest-ρ valid points, and v7 16-candidate edits with the same delta and duplicate/ineffective filtering. The Sobol fallback stream is also the same.
  - At each step the rank-1 candidate comes from R3's order-symmetrized pairwise scoring. That is all ordered pairs, the same scorer code as Stage 1 (`pc_stage1_score.rank_step`), with SHA-256 tie-break `v13_tie|r3s5|{spec}_s{seed}_st{step}`.
  - The state text is the R2/R3 format: the English spec, the L4 model summary, the `PARENT (...)` line and the `PARENT RESULT` line with integer rounding. These are exactly the inputs R3 was trained and scored on.
  - Runtime audit: a step with any truncated pair, collapsed option or option capped at 48 tokens aborts the campaign. Such a campaign is reported, not silently fixed.
- **Campaigns:** seeds 11–20 × AT6b and AT6c, 20 campaigns, budget 100, stopping at the first ρ < 0.
  - CRN: the same 12 shared Sobol initial points per (spec, seed) as U, A and R4-online.
  - TTFF is censored at 101. Success means falsified within the budget.
- **Comparisons:** the same paired two-sided sign tests on censored TTFF (ties dropped) as for R4-online, with Holm across the Stage 3 family of 4: R3-s5 vs U, R3-s5 vs A, R4-online vs U, R4-online vs A.
  - R3-s5 vs U: R3-s5 faster with p_Holm < 0.05 → "(탐색적) R3-s5 라우팅이 무작위 편집보다 빠르다".
  - R3-s5 vs A: R3-s5 faster with p_Holm < 0.05 AND successes(R3-s5) ≥ successes(A) → "(탐색적) R3-s5 라우팅이 GP를 대체할 수 있다".
  - Successes and mean censored TTFF are reported per arm and per spec.
- **Status of verdicts:** they are **exploratory**. They do not replace or pre-empt the preregistered R arm verdicts in protocol section 4.
- **Cost cap:** ≤ 2,000 new MATLAB sims. Cumulative Stage 3 is ≤ 5,477 of the 8,000 cap.

### A.2 One-direction cross-spec check (AT6b → AT6c)
- **Training:** R3 is retrained from base L0 on the AT6b rows of seeds 1–5 only. These are the `r3_train_s1_5.jsonl` rows with `meta.spec == "AT6b"`, keeping the paired 2-row blocks; about 25,098 rows.
  - Hyperparameters are the same as R3: 4 epochs, micro_batch 2 × grad_accum 16, gradient checkpointing, package-default LR and loss, `calib_frac=0`, pair-preserving shuffle.
  - Checkpoint: `results\laya_v13\r3_ckpt_at6b_s1_5`.
- **Scoring:** the AT6c steps of seeds 6–10, 55 steps in 5 campaigns. Same scorer and R2-format inputs; tie-break tag `r3xb2c`.
- **Metrics:** the Stage 1 metrics.
  - Mean and median top-1 true rank, top-1 and top-3 hit rates, median regret.
  - Near/far split, campaign-level sign test vs U (with the step level as secondary), and pairwise accuracy (raw and symmetrized).
  - For reference, the main R3 is reported on the same 55 steps.
- **Known limitation, declared before running:** there are only 5 AT6c campaigns with steps on seeds 6–10. The smallest attainable two-sided campaign sign-test p is 0.0625, so the campaign-level p < 0.05 part of the pass rule **cannot** be met by construction. A.2 is therefore read descriptively (mean rank ≤ 4.0, step-level test) and cannot produce a PASS.
- This direction (train seeds 1–5 → score seeds 6–10) differs from the protocol's cross-spec definition (AT6b seeds 1–10 → AT6c seeds 1–10). It is exploratory as well.

### A.2 results (run 2026-11-28, 08:52–08:59 CST)

Source: `results/gpu_chain_nov27/s4_analysis.out` (`cross_b2c`), scores `results/laya_v13/r3xb2c_scores_at6c_s6_10.json`, and the scoring log `results/gpu_chain_nov27/s3_score_r3xb2c_at6c_s6_10.out` (55/55 steps in 335 s; token check clean: trunc=0, oc=0, cap48=0). These results are **descriptive only**, as declared in A.2 before the run (5 AT6c campaigns; the smallest attainable two-sided campaign sign-test p is 0.0625, so campaign-level p < 0.05 cannot be met). The analysis flag `passed` is false.

| | A.2: train AT6b seeds 1–5, score AT6c seeds 6–10 | Uniform (16 candidates) |
|---|---|---|
| Steps / campaigns | 55 / 5 | — |
| Mean rank | 6.05 | ≈ 8.5 |
| Median rank | 7 | — |
| Top-1 | 12/55 (0.218) | ≈ 0.062 |
| Top-3 | 31/55 (0.564) | ≈ 0.188 |
| Median regret | 11.71 | — |
| Campaign sign vs U | 4 better, 1 worse, 0 ties, p = 0.375 | — |
| Step sign vs U | 30 better, 24 worse, 1 tie, p = 0.497 | — |

Mean rank 6.05 is better than uniform but well above the descriptive mean-rank ≤ 4.0 bar, and worse than the main same-spec R3 mean rank of 3.28 on the Stage 1 primary range (120 steps, AT6b+AT6c, seeds 6–10; that figure is not restricted to these 55 AT6c steps). Some of what R3 learned transfers to the other spec; a large part is specific to the spec it was trained on.

---

## Appendix B — Hold on the preregistered seeds 1–10 retrain and the Stage 3 R3 arm

Recorded 2026-11-28, 13:17 CST, by decision of 윤주 님 (t555u). Prior text in this file, including the section "Follow-ups required by the protocol after an R3 pass" and Appendix A, is unchanged.

**Status: ON HOLD.** The preregistered R3 retrain on seeds 1–10, and the Stage 3 R3 arm that uses that retrain, are not run. The reason, verbatim:

> on-policy 순위 2.90, 개선 후보 존재 비율 100%→59% — 순위가 병목이 아니어서 보류

Supporting numbers are from the R3-s5 diagnosis, commit `87896e2`, `results/laya_v13/r3s5_diag/part_b_summary.txt` and part a (`part_a_tables.md`).

**Part b (on-policy rank).** 85 steps, 1,166 probe simulations, counted separately from the Stage 3 budget.

- Mean rank 2.90 (median 2; uniform-expected 7.36; oracle-trajectory 3.28).
- Top-1 0.435, top-3 0.741.
- Fraction of steps whose best-of-16 candidate improves the parent, by sample position: 1.00 / 1.00 / 0.59 / 0.65 / 0.59.
- Fraction whose chosen candidate improves the parent, by the same positions: 0.82 → 0.41.

**Part a (edit diversity, seeds 11–20, AT6b+AT6c).**

- Joint edit-candidate entropy: 1.53 bits (R3-s5) vs 3.62 bits (U). The maximum is 4 bits.
- Probability of repeating the previous step's candidate: 0.70 vs 0.07.
- Mean number of lineages among the top-4 parents: 1.28 vs 1.26. Lineage concentration is similar in both arms and does not explain the difference.

R3-s5 ranks the candidates it is given well (on-policy mean rank 2.90, close to the oracle-trajectory 3.28). What falls off is whether any of the 16 candidates still improves the parent (100% at the first router step, 59% by the third). The bottleneck is therefore candidate generation and search diversity, not the ranker, which is why the seeds 1–10 retrain and the Stage 3 R3 arm are deferred.
