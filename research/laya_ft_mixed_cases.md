# Mixed-case small fine-tune (user t461u): development results on the 6 holdout models (2026-11-24)
**Development result only.** The 38 reserved final-confirmation models were not evaluated
(list in `results/laya_ft/mixed_cases/selection.json`).
Pre-registration (selection R1–R3, baselines A/B/C/C_full, pass criteria P1/P2, training config): `8d5f4ff`,
before any training. Metric definitions: `c649622`. Selection, criteria and case list were not changed after
seeing the holdout results.
Predictions: `results/laya_ft/mixed_cases/pred_mixed_holdout.jsonl` and `pred_mixed_holdout_same.jsonl`.
Scores: `results/laya_ft/mixed_cases/metrics.json`.

## Opening answers (the two pre-registered criteria, and baseline C)
**(1) When the two answers should differ: no, it did not discriminate better.**
The new model got **1 of the 18 differing pairs both right**, against **6/18 for baseline A and 6/18 for
baseline C**. On the 14 tie-free differing pairs it got 1, against 6 for A and 5 for C.
The equal-weight mean of per-model success rates on the 18 is 0.056, against 0.361 for A and 0.333 for C.

**(2) When the two answers should stay the same: yes, it kept them.**
On the 7 same-answer pairs it changed its answer on **0 pairs** (criterion P2 allows at most 1) and got
**6 of 7 both right** (the same as baseline B; the miss is the one tie-same pair, where both states were
answered "no effect" and the gold is "small effect").

**(3) It did not beat baseline C** (state phrase × cruise only).
It is below C on the 18 differing pairs (1 vs 6), on after-release accuracy (8/25 vs 11/25), and on the
equal-weight per-model mean over all 25 pairs (0.294 vs 0.406).
C changes its answer on 2 of the 7 same-answer pairs; the new model changes none, so it is better than C
only on that one axis.

**Pass: no.** P1 fails (1 ≯ 6). P2 holds (0 ≤ 1). Both must hold.

The new model behaves much like baseline B ("no effect" in both states): braking is "no effect" on all
25 pairs, and after release is "no effect" on 22 of 25. Only 3 after-release answers leave "no effect"
(2 "large", 1 "small"). The one differing pair both right is syn_00434 S1 p1 (cruise, interlock, PI
anti-windup).

## Full table (6 holdout models, 25 complete pairs)

| model | 18 differing both right | 7 same: changed / both right | 14 clear-diff both right | 4 tie-only both right | after-release top-1 | per-model mean, differing / all 25 |
|---|---|---|---|---|---|---|
| A (phrase, 32-pair majority) | 6 | 7 / 0 | 6 | 0 | 7/25 | 0.361 / 0.228 |
| B (phrase, all train rows) | 0 | 0 / 6 | 0 | 0 | 7/25 | 0.000 / 0.239 |
| C (phrase × cruise) | 6 | 2 / 4 | 5 | 1 | 11/25 | 0.333 / 0.406 |
| C_full (same cells on all train rows) | 6 | 2 / 4 | 5 | 1 | 11/25 | 0.333 / 0.406 |
| Old 32-pair diagnostic Laya | 3 | 7 / 0 | 3 | 0 | 4/25 | 0.139 / 0.125 |
| **New mixed Laya** | **1** | **0 / 6** | **1** | **0** | **8/25** | **0.056 / 0.294** |

C and C_full are identical on this holdout. Soft contrast error (how far the predicted state-to-state
change is from the gold change): new model 0.424 / 0.144 (differing / same), against C 0.524 / 0.190
and the old diagnostic 0.340 / 0.301.

Per-model both-right counts for the new model (all 25 pairs): syn_00000 0/6, syn_00034 1/4, syn_00079
3/5, syn_00430 1/3, syn_00434 1/3, syn_00486 1/4. The 3/5 on syn_00079 are all same-answer "no effect"
pairs.

## Side-by-side cases (same after-release phrase, same cruise presence, different measured effect)

**With cruise.** Baseline C answers "no effect" after release for every cruise car.

| | syn_00079 S1 p0 | syn_00000 S0 p1 |
|---|---|---|
| Spec | F[25,50] (n_eng > 1610) | G[12.5,25] (velocity < 43.6) |
| Interlock / PI | no / none | yes / none |
| Gold, braking / after release | no effect / **no effect** (0.67 / 0.33 / 0) | no effect / **large effect** (0.33 / 0.17 / 0.50) |
| Baseline C | no effect | no effect |
| Old diagnostic Laya | large effect | no effect |
| **New mixed Laya** | **no effect** (1.00 / 0 / 0) — right | **small effect** (0.30 / 0.35 / 0.35) — wrong |

C and the new model both miss the "large" case. The new model's weights on syn_00000 S0 p1 are almost a
three-way split (small and large both 0.35).

**Without cruise.** Baseline C answers "large effect" after release for every no-cruise car.

| | syn_00034 S0 p0 | syn_00034 S2 p0 |
|---|---|---|
| Spec | G[12.5,25] (velocity > 0.498) | G[12.5,25] (rpm < 1190) |
| Interlock / PI | no / none | no / none |
| Gold, braking / after release | no effect / **no effect** (1 / 0 / 0) | no effect / **large effect** (0 / 0.20 / 0.80) |
| Baseline C | large effect | large effect |
| Old diagnostic Laya | small effect | small effect |
| **New mixed Laya** | **no effect** (0.71 / 0.16 / 0.13) — right | **no effect** (1 / 0 / 0) — wrong |

These two are the same car, the same G-form and the same observation window [12.5, 25] s; they differ in
the output signal and the threshold. C is wrong on the "no effect" case and right on the "large" case.
The new model does the opposite: it answers "no effect" for both, so it does not use the structure that
splits these two effects.

## Selection and training (unchanged from pre-registration)
- Train set: **74 unique pairs / 34 unique models / 148 rows**, each row once. Pair classes: 19 clear
  difference, 13 tie-only difference, 39 clear same, 3 tie-same.
- The 8 counter-example models were confirmed in the train split (cruise but "large": syn_00221, 00395,
  00432, 00462; no cruise but "no effect": syn_00016, 00288, 00396, 00414).
- vs the 32-pair diagnostic (`bd02b56`): 148 rows / 74 pairs / 34 models against 64 / 32 / 12;
  17 epochs × 37 = **629 updates** against 640; same base checkpoint, default learning rate, loss and
  seed, pair-block shuffle, no calibration slice.
- One recorded difference: after a first attempt with micro-batch 4 spilled GPU memory (8.15 GB card at
  7.86 GB, Steam also on the GPU), training used **micro-batch 2 × gradient accumulation 2**, still 4
  rows = 2 complete pairs per update. The aborted folder was kept as `ckpt_mixed_aborted_mb4`.
- Training wall time **5,467 s** (about 91 min), peak 6.5 GB, final epoch loss 0.38
  (epoch losses 1.06 → 0.38). Holdout pairs were only scored at the end; the last checkpoint was kept.
- This run was about 15× slower per update than the 32-pair diagnostic (8.7 s vs 0.59 s), even after the
  batch-size change. The cause is not fully pinned down (VRAM headroom and Steam on the GPU remain
  suspects).

## Reserved models
The 38 "heldout" models of the 382-model corpus that are not among the 50 batch-1 models stay unused
for final confirmation (`selection.json`, `reserved_final_confirmation`).
