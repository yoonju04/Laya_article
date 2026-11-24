# v5 S1 pre-registration: 6 per-family Laya fine-tunes, PER-FAMILY evaluation only (2026-11-24, user t463u/t464u/t465u)
Committed before any S1 training or result.
- Routing/aggregation is **out of scope** (t465u): it will be designed after the six models' individual results are seen.
  An early draft is parked outside the repo, unused (`/workspace/laya-ft-shared/UNUSED_routing_draft_t465u/`).
- Order of work: when the PC is back, the paused mixed-case comparison (T-1, pre-registered `8d5f4ff`) finishes first;
  S1 starts only after that.

## Setup
**Data:** the existing plan-B rows v2 split, unchanged (`experiments/laya_v5/s1_prepare.py`):
- train 3,216 rows; holdout = the same 6 models (syn_00486, 00034, 00430, 00434, 00079, 00000), 703 rows;
- the 38 reserved final-confirmation models (8d5f4ff) stay unused.

**Families** (each train row in exactly one family):

| family | question types | train rows | holdout rows |
|---|---|---|---|
| F1 | Q1 | 165 | 35 |
| F2 | Q2 | 310 | 70 |
| F3 | Q3, Q4, Q5 | 810 | 157 |
| F4 | Q6 | 313 | 70 |
| F5 | Q7 | 1,181 | 280 |
| F6 | state_braking, state_post_release, state_rank_braking | 437 (131 complete braking/post pairs + 175 single rows) | 91 |

**Training:** S0 = the plan-B checkpoint (`4427e48`; one shared fine-tune on all 3,216 rows). Each S1 family uses the
same configuration (`experiments/laya_v5/pc_s1_train.py`):
- base multilingual checkpoint, 4 epochs;
- 32 rows per optimizer update (micro-batch 4 × gradient accumulation 8);
- package default learning rates (encoder 2.5e-5, head 1e-4), loss rlcd, seed 0, calibration slice 10% (max 400);
- gradient checkpointing; eval_data = the family's holdout rows (curves only, no checkpoint selection).

**Total-update split rule:** every row is seen the same number of times as in S0 (4 epochs, 32 rows per update). Each
family's update count therefore follows its row count:

| | S0 | F1 | F2 | F3 | F4 | F5 | F6 | S1 total |
|---|---|---|---|---|---|---|---|---|
| updates | 364 | 20 | 36 | 92 | 36 | 136 | 56 | **376** |

The 12-update gap comes from rounding per family and from F6's calibration slice of 0 (437 vs ~393 training items).

**F6 (state family) differences:**
- no calibration slice, because it would split pairs;
- rows written in 2-row blocks: complete (braking, post-release) pairs of the same condition, then the remaining single
  rows two by two;
- the per-epoch shuffle moves whole blocks (as in diag `bd02b56`), so both rows of a pair share a micro-batch.
- S0 had neither.

**VRAM fallback:** if GPU memory spills (as in the mixed-case run), use micro-batch 2 × accumulation 16 (still 32 rows per
update) for that family, and record it.

**Inference:** each family checkpoint answers only its family's holdout rows (`ft_eval.py`, `system_one`, one question per
row). Predictions are merged into val order (`s1_merge.py`; round trip checked identical with S0 predictions).

## Metrics (`experiments/laya_v5/family_eval.py`)
Per question type and pooled per family:
- **top-1** against the gold answer (committed tie rule), on all items and on **clear** items (gold top-2 weights not
  equal);
- closeness to the gold weights: mean TV and mean KL(gold‖pred);
- **per-model equal weighting:** the mean over the 6 models of per-model clear-item top-1. This is the **primary per-family
  number**.
- **Most-common baseline per type**, fixed from the train gold answers: Q1 brake input (role), Q2 "1", Q3 "1", Q4 "1",
  Q5 "1", Q6 "mean", Q7 "higher", state_braking "no effect", state_post_release "no effect", state_rank_braking "brake".
- **F6 also:** baselines A/B/C on the 25 complete holdout pairs with the 8d5f4ff protocol (18 differing pairs both right,
  same-answer pairs changed / both right, 14 clear differences, after-release top-1, model-weighted).

## Comparison and criteria (per family; no combined/routing claim)
For each family F1–F6:
- (a) **S1 vs S0:** difference in the equal-weight per-model clear top-1, plus pooled clear top-1, TV and KL.
  "Better" = higher per-model clear top-1.
- (b) **Baseline check:** S1 is flagged "below most-common baseline" if its pooled clear top-1 is under that family's
  baseline (pooled over the family's types, baseline answers as above).
- (c) **F6:** the dev pass criteria of 8d5f4ff:
  - P1 = more than max(A, C) differing pairs both right, i.e. ≥ 7/18 (both A and C get 6);
  - P2 = at most 1 answer change on the 7 same-answer pairs, with same-pair both-right always reported.
- Reported per family. No family result changes selection, configuration or criteria. These are development results on
  the 6 holdout models.

## S0 reference (already computable; plan-B and base predictions, no S1 involved)
Per-model clear top-1 (pooled clear top-1):

| family | most-common baseline | base Laya | S0 plan-B |
|---|---|---|---|
| F1 Q1 | 0.944 (0.943) | 0.056 (0.057) | 0.944 (0.943) |
| F2 Q2 | 0.198 (0.203) | 0.340 (0.333) | 0.221 (0.232) |
| F3 Q3–5 | 0.405 (0.373) | 0.387 (0.386) | 0.400 (0.366) |
| F4 Q6 | 0.643 (0.638) | 0.318 (0.333) | 0.467 (0.464) |
| F5 Q7 | 0.602 (0.611) | 0.346 (0.343) | 0.878 (0.875) |
| F6 state | 0.582 (0.588) | 0.150 (0.153) | 0.645 (0.635) |

F6 pairs:

| | 18 differing both right | same 7: changed / both right | after-release top-1 |
|---|---|---|---|
| A | 6 | 7 / 0 | 7/25 |
| B | 0 | 0 / 6 | 7/25 |
| C | 6 | 2 / 4 | 11/25 |
| base | 0 | 0 / 0 | 11/25 |
| S0 | 0 | 0 / 6 | 7/25 |

Full numbers: `results/laya_v5/s1_prereg/S0_base_reference_family_eval.json`.

## Time estimate
- S0 took 3,771 s for 2,895 items × 4 epochs. S1 has ~2,940 items × 4 epochs plus 6 model loads and 6 holdout evaluations.
- **About 70–80 min at normal GPU speed.** If the slow GPU mode seen in the mixed-case run persists (~6× slower), it could
  take several hours.
