# Mixed-case small fine-tune (user t461u): STATUS = training on PC, results pending (PC offline)
Pre-registration: `8d5f4ff` (selection R1–R3, baselines A/B/C/C_full with holdout numbers, pass criteria P1/P2, 38 reserved
final-confirmation models). Contrast-match record + micro-batch option: `f5b07f9`. Nothing below is a Laya result yet.

Selection (train split only): 74 unique pairs / 34 unique models / 148 rows (each row once).
- Pair classes: clear diff 19, tie-only diff 13, clear same 39, tie-same 3.
- Rules: R1 = 32 pairs, R2 = 21, R3 = 31 (10 pairs matched more than one rule).
- Counter-examples confirmed inside the train split:
  - cruise models with a "large" after-release effect: syn_00221, 00395, 00432, 00462 (16 pairs; syn_00432 alone has 9);
  - no-cruise models with "no effect" after release: syn_00016, 00288, 00396, 00414 (5 pairs).
- Contrast matches (same signal kind + same G/F form): see `results/laya_ft/mixed_cases/contrast_matches.json`.
  - Most matches differ in interval and/or threshold.
  - 3 minority pairs (syn_00221 S2 p0 F-form, syn_00432 S0 p1 F-form, syn_00016 S3 p0 gear) have no match.

Baselines (holdout 25 pairs), pre-registered:

| baseline | differing 18 both right | same 7: answer changed | same 7: both right | clear 14 | after-release top-1 |
|---|---|---|---|---|---|
| A | 6 | 7 | 0 | 6 | 7/25 |
| B | 0 | 0 | 6 | 0 | 7/25 |
| C (= C_full) | 6 | 2 | 4 | 5 | 11/25 |

C cells: "no effect" in every cell except after release × no cruise = "large effect".
Old 32-pair diagnostic (saved predictions): 3 / 7 / 0 / 3 / 4/25.
P1 needs ≥ 7/18; P2 needs ≤ 1 answer change on the 7 same-answer pairs.

**Training-configuration differences vs the diagnostic (bd02b56):**
- 148 rows / 74 pairs / 34 models, vs 64 / 32 / 12.
- 17 epochs × 37 updates = 629 updates, vs 640.
- Micro-batch 2 × gradient accumulation 2 (same 4 rows = 2 pairs per update), vs micro-batch 4 × 1.
  The first micro-batch-4 attempt slowed ~6× (8.15 GB card at 7.86 GB with Steam also on the GPU, likely memory spilling
  into system RAM). I stopped only my own processes after ~9 min (28 steps; folder kept as ckpt_mixed_aborted_mb4).
- Everything else identical: base checkpoint, package default LR/loss/seed, pair-block shuffle, calibration off,
  eval_data = 18 differing holdout pairs (final scoring only).
