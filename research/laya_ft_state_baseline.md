# State-phrase-only baseline, same-answer pairs, ties split out; data-expansion plan (2026-11-23, user t459u)
Metric definitions were committed before any result (`c649622`, docstring of `experiments/laya_ft/state_baseline.py`).
Results: `results/laya_ft/state_baseline/metrics.json`.
Soft labels are kept unchanged; ties only affect which single answer counts as "top-1".

## Definitions (short)
- **Pair:** a condition whose "while braking" and "after release" rows were both kept.
- **Pair classes:**
  - **clear difference:** the two top-1 answers differ and neither gold vector has a tie at the top;
  - **tie-only difference:** the top-1 answers differ only through the tie rule;
  - **clear same / tie-same:** both states have the same top-1 answer.
- **TV:** total-variation distance between predicted and gold weights (0 = identical, 1 = disjoint).
- **KL:** gold‖pred in nats. One-hot baselines get huge KL by construction, so read TV for them.
- **Contrast error:** |predicted difference between the two states − gold difference| (TV units). 0 means the model
  changes its answer between the states by exactly as much as the gold does.
- **Unnecessary change:** on same-answer pairs, the share where the model's two top-1 answers differ.

## Holdout pairs (6 holdout models, 25 complete pairs)
- Pair classes: clear difference 14, tie-only difference 4, clear same 6, tie-same 1.
- Pairs per model:
  - differing: syn_00000 6, 00034 3, 00434 3, 00486 3, 00430 2, 00079 1;
  - same-answer: syn_00079 4, 00034 1, 00430 1, 00486 1 (only 4 models).

**State-phrase baselines (answer fixed per state, structure ignored):**

| baseline | fitted on | braking | after release |
|---|---|---|---|
| A | the 32 diagnostic train pairs (braking no 25/small 7; after release small 14/large 13/no 5) | no effect | small effect |
| B | all plan-B train state rows (braking no 130/large 19/small 10; after release no 89/large 26/small 16) | no effect | no effect |

### Holdout results (pairs both right / n; rows right; pairs answered differently)
| model | 18 differing | 14 clear diff | 4 tie-only | 7 same: both right | same: unnecessary change | all 25 pairs both right |
|---|---|---|---|---|---|---|
| baseline A (diag32 majority) | **6/18**; 0.639; 18 | 6/14 | 0/4 | 0/7 | **7/7 (100%)** | 6 |
| baseline B (full-train majority) | 0/18; 0.50; 0 | 0/14 | 0/4 | 6/7 | 0/7 | 6 |
| base Laya | 0/18; 0.306; 0 | 0/14 | 0/4 | 0/7 | 0/7 | 0 |
| plan B | 0/18; 0.50; 0 | 0/14 | 0/4 | 6/7 | 0/7 | 6 |
| diagnostic (32 pairs) | 3/18; 0.556; 11 | 3/14 | 0/4 | 0/7 | **7/7 (100%)** | 3 |

### Holdout, soft closeness (mean TV per row / mean KL per row / contrast error per pair)
| model | differing 18 | clear diff 14 | tie-only 4 | same 7 |
|---|---|---|---|---|
| baseline A | 0.384 / 7.43 / 0.352 | 0.350 / 6.71 / 0.312 | 0.503 / 9.93 / 0.494 | 0.498 / 9.97 / 0.802 |
| baseline B | 0.442 / 8.65 / 0.648 | 0.482 / 9.46 / 0.688 | 0.303 / 5.78 / 0.506 | 0.218 / 4.17 / 0.198 |
| base | 0.592 / 1.31 / 0.624 | 0.577 / 1.25 / 0.663 | 0.646 / 1.49 / 0.489 | 0.809 / 2.26 / 0.184 |
| plan B | 0.403 / 0.69 / 0.634 | 0.432 / 0.78 / 0.675 | 0.304 / 0.39 / 0.492 | 0.235 / 0.33 / 0.198 |
| diagnostic | 0.350 / 0.48 / 0.340 | 0.353 / 0.51 / 0.374 | 0.338 / 0.40 / 0.223 | 0.527 / 1.08 / 0.301 |

Model-weighted view (each of the 6 models counts equally):
- On the 18 differing pairs, the mean per-model both-right rate is baseline A 0.361, diagnostic 0.139, base/plan B 0.
- Models with at least one differing pair both right: baseline A 3/6, diagnostic 3/6.

### Trained 32 pairs (in-sample; 19 clear difference, 13 tie-only, no same-answer pairs)
| model | clear diff 19: both right, TV, KL | tie-only 13: both right, TV, KL |
|---|---|---|
| baseline A | 10/19, 0.471, 8.98 | 4/13, 0.484, 9.34 |
| base | 0/19, 0.487, 0.89 | 0/13, 0.549, 1.15 |
| plan B | 0/19, 0.311, 0.42 | 0/13, 0.288, 0.40 |
| diagnostic | **19/19, 0.019, 0.004** | 9/13, 0.021, 0.007 |

On the tie-only pairs, the diagnostic model reproduces the gold weights almost exactly (TV 0.02). Its "4 misses" are
just which side of a 0.5/0.5 tie the argmax falls on, so they are not learning failures.
In the whole train split: 19 clear-difference, 13 tie-only, 95 clear-same and 4 tie-same complete pairs.

## What this means
1. **The diagnostic model did not show it reads structure.**
   - It changes its answer on every same-answer holdout pair (7/7), exactly like baseline A, which looks only at the phrase.
   - On differing pairs it gets fewer pairs both right than baseline A (3 vs 6 of 18).
   - Its 11 answer changes are what "after brake release → move away from no effect" alone would produce.
   - The cause is in the setup: the 32 training pairs were all differing pairs, so the phrase was a perfect cue in
     training.
2. **The only thing in the diagnostic model's favour is soft:**
   - On differing pairs its contrast error (0.34) and KL (0.48) are the best of all models.
   - But on same-answer pairs its contrast error is worse than plan B's (0.30 vs 0.20).
   - So this is not evidence of structure reading either.
3. **Plan B and baseline B are the same predictor:** "no effect" for both states.
   - That gives 6/7 same-answer pairs both right and 0 differing pairs.
4. **The bar for any future model on these holdout pairs:**
   - more than 6/18 differing pairs both right (baseline A);
   - **and** an unnecessary-change rate near 0 on same-answer pairs (baseline B / plan B);
   - reported per model as well as per pair.
   - With 7 same-answer pairs from 4 models, the holdout is too small; more holdout models are needed (plan below).

## Step B: data-expansion plan (NOT run; for approval)
**What exists in the 50 batch-1 models** (state labels: 215 after-release and 265 braking conditions; holdout = the 6 models):

| state | answer | conditions | models | train models (kept rows) | interlock / cruise / PI models | median "throttle reached engine" share |
|---|---|---|---|---|---|---|
| after release | large | 48 | 20 | 15 (10) | 4 / 11 / 6 | 1.0 |
| after release | small | 29 | 13 | 10 (7) | 5 / 9 / 3 | 1.0 |
| after release | none | 138 | 43 | 39 (29) | 15 / 37 / 20 | 0.42 |
| braking | large | 23 | 8 | 8 (7) | 0 / 4 / 2 | 0.9 |
| braking | none | 227 | 49 | 43 (35) | 18 / 40 / 22 | 0.0 |

**Cross-model "same state, different effect" contrasts already available** (train models, kept rows):
- After release: 10 models with a "large" condition × 29 models with a "none" condition gives 284 possible model pairs.
  6 models have both answers across different specs, which is also a useful within-model contrast.
- The mechanism matches your example:
  - in the "none" models, the throttle reaches the engine only ~42% of the time (median share), and 25 of 29 have a
    cruise controller (13 PI, 12 bang-bang): the cruise command keeps dominating;
  - in the "large" models, the throttle always reaches the engine (median share 1.0), and 6 of 10 have no cruise
    controller.
- **Risk:** that correlation is itself a shortcut ("cruise block present → none"). The counter-examples have to be in
  training: cruise models with "large" after release (4 kept train models: 3 PI, 1 bang-bang) and no-cruise models with
  "none" (4).
- Braking "large": only 7 kept train models, none with an interlock.
  That is expected, because an interlock zeroes the throttle while braking.

**Plan over the 382 accepted models.** The same exclusions apply: AT, AT variants and confirmation specs stay excluded
in code. The 50 batch-1 models are included; the holdout below is chosen before any labels are computed.
1. **Labels:**
   - full labels (needed for each predicate's normalising spread) plus state labels with the frozen generator v2.1 and the
     committed state-v1 criteria;
   - nothing changes in the criteria.
2. **Selection rules, to be committed before looking at the new labels:**
   - (a) Count distinct models first: at most **2 conditions per model per state**, with the conditions chosen by a
     deterministic hash, not by label.
   - (b) Keep all three pair types:
     - differing pairs;
     - same-answer pairs ("none/none" and "large/large"), so the phrase alone can't decide;
     - target roughly ≥40% same-answer pairs in training.
   - (c) Balance the "after release" answers across large/small/none by **model count**.
   - (d) Explicit strata:
     - cruise + large after release (counter-example);
     - no cruise + none after release (counter-example);
     - interlock models with a differing pair (in the 50 models: 18 interlock models; 4 with "large" and 5 with "small"
       after release);
     - PI masked / anti-windup.
   - (e) Ties: keep the soft labels; report tie-only pairs separately; don't count them as clear differences.
3. **Holdout:**
   - the existing 6 models plus about 30 new models, stratified by interlock × cruise × PI and picked before labels by
     hash;
   - metrics reported model-weighted, with at most 2 pairs per model in the headline numbers;
   - baselines A and B, plus the unnecessary-change rate, always reported.
4. **Training:**
   - pair-block shuffle (both states in the same micro-batch);
   - state questions alone first (as in this diagnostic), then mixed with Q1–Q7;
   - epochs fixed in advance.

**Expected volume (by proportion from the 50 models; unknown until labelled):**
- about 150 of 382 models with an after-release "large", and ~330 with "none";
- with the 2-per-model cap, roughly 600–750 state pairs before token-limit filtering;
- in v2, 156 of 215 after-release rows survived the token limit (73%).

**Compute estimate. Only partly measured, so treat as rough:**
- **Labels:**
  - full labels on the box: per-model time not recorded in batch 1 (**unknown**); I'd measure it on 10 models first;
  - state labels for 50 models took ~6 minutes by commit timestamps (≈7 s/model), so ≈40–50 min for 382.
- **Row building with the real tokenizer:** minutes.
- **Training:** plan B ran at ~0.29 s per row per epoch on the PC GPU, so ~1,500 state rows × 10 epochs ≈ 1.2 h, plus
  evaluation.

Simulink/MATLAB parity is not needed (generator frozen, parity already 72/72). If it is wanted, it uses at most 4 lanes.
