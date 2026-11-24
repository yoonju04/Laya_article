# Laya diagnostic run: can it separate the braking vs post-release pairs it was trained on? (2026-11-23)

**This is a memorization / diagnostic run, not a performance claim.** The model was trained on only the 32 differing pairs
(64 rows) and then scored on those same rows, to find out where plan B got stuck.
Code: `experiments/laya_ft/diag_pairs.py` (pairs + pre-checks), `pc/diag_train.py` (training),
`diag_pairs_metrics.py` (scoring). Results: `results/laya_ft/diag_pairs/`.

## Pairs
A pair = one condition (model, spec, predicate) whose "while braking" and "after brake release" rows were both kept for
training (rows v2) and have different gold answers under the committed rule (ties → larger effect).
- 32 train pairs (plan-B train models) and 18 holdout pairs (the 6 holdout models).
- How different are the two gold vectors? Total-variation distance:
  - train: median 0.40; 5 pairs below 0.2; 13 of 32 pairs have a tied gold vector (0.5/0.5) in one of the two states.
  - holdout: median 0.67; minimum 0.25; 4 of 18 pairs have a tie.

## Step 1: pre-checks (real tokenizer, multilingual checkpoint), before training. No mismatch found.
| check | train (64 rows) | holdout (36 rows) |
|---|---|---|
| the two rows' token ids differ | 32/32 pairs | 18/18 |
| first differing token is the state phrase (" While braking" vs " After brake release", ~token 32–39 of a ~90-token head) | yes | yes |
| everything after the phrase is identical (state + head tail) | 31/32 (*) | 18/18 |
| state phrase survives into the model input (`build_sequence`), not truncated | 64/64 | 36/36 |
| gold keys = criteria keys = internal option order = rendered option order = [no, small, large] | 64/64 | 36/36 |
| training target (`items_from_rows`) = gold vector in the same order | 64/64 | 36/36 |
| item order after `items_from_rows` keeps braking/post pairs adjacent | yes | – |

(*) syn_00395 S0 p1 is split into pieces; the 1-token-longer head made the splitter choose a slightly different state
piece. The phrase still differs.
**Scoring:**
- Gold answers use `ft_metrics.gold_answer` (ties → larger effect; checked on the 17 tied rows).
- The prediction is the model's `choice`, which equals its argmax in 100% of rows.

## Step 2: diagnostic fine-tune (PC RTX GPU; the GPU was idle before the start)
Settings were fixed and committed (`deac062`) before any result:
- base multilingual checkpoint, 40 epochs;
- micro-batch 4 (= 2 complete pairs), gradient accumulation 1, so every update sees both states of 2 pairs;
- calibration slice off (calib_frac 0; a calibration slice would pull single rows out of pairs);
- the per-epoch item shuffle is replaced by a shuffle of whole pairs;
- everything else at package defaults (rlcd loss, learning rates, no option shuffle).
The holdout pairs were passed as eval_data. They were only scored at the end; there is no checkpoint selection (the last
checkpoint is kept).

Run: 375 s, peak 6.5 GB.
- Training loss by epoch: 1.17 → 0.85 (ep 3) → 0.55 (ep 11) → plateau 0.25–0.5 (ep 40: 0.51).
- The loss does not go near zero. That is expected with soft targets: the floor is the entropy of the gold vectors, not 0.

## Step 3: results (top-1 = gold answer under the committed rule)
| model / rows | top-1 | braking | post-release | pairs both right | pairs answered differently | mean TV between the two predicted vectors |
|---|---|---|---|---|---|---|
| base @ 32 trained pairs | 0.219 | 1/32 | 13/32 | 0 | 0 | 0.029 |
| plan B @ 32 trained pairs (in its training set too) | 0.484 | 23/32 | 8/32 | 0 | 0 | 0.022 |
| **diagnostic @ 32 trained pairs** | **0.938** | 29/32 | 31/32 | **28** | **29** | **0.389** |
| base @ 18 holdout pairs | 0.306 | 0/18 | 11/18 | 0 | 0 | 0.023 |
| **diagnostic @ 18 holdout pairs** | 0.556 | 16/18 | 4/18 | **3** | **11** | 0.335 |

Answer distributions:
- Gold, train: braking no 25 / small 7; post-release large 13 / small 14 / no 5.
- Gold, holdout: braking no 17 / small 1; post-release **large 11** / small 6 / no 1.
- Diagnostic model, holdout post-release predictions: small 10 / no 6 / large 2.

**The 4 trained pairs it misses all involve a tied gold vector:**

| pair | gold braking | gold post-release |
|---|---|---|
| syn_00094 S3 p0 | 0.5 / 0.5 / 0 | 0.58 / 0.42 / 0 |
| syn_00288 S3 p0 | 0.83 / 0.17 | 0.5 / 0.5 |
| syn_00395 S0 p1 | 0.42 / 0.42 / 0.17 | 0.5 / 0.25 / 0.25 |
| syn_00396 S3 p1 | 0.5 / 0.5 / 0 | 0.33 / 0.25 / 0.42 |

- The model reproduces these split vectors (e.g. it predicts 0.5 / 0.5 for syn_00288 post-release), so the miss is only
  which side of the tie the argmax falls on.
- All 19 pairs without a tie are fitted.

Example predicted vectors (no / small / large) from the diagnostic model:
- syn_00016 S1 p0 (trained): see `metrics.json` → `examples`.
- syn_00034 S3 p0 (holdout, no interlock/cruise, S): post-release gold "large", predicted 0.18 / 0.79 / 0.02.
- syn_00000 S1 p1 (holdout, interlock+cruise): post-release gold "large", predicted 0.45 / 0.41 / 0.14.
- syn_00486 S2 p0 (holdout): post-release gold "large", predicted 0.29 / 0.35 / 0.36 (correct, barely).

## Step 4: diagnosis, which branch?
**Branch 2: it fits the trained pairs but generalizes only partly.**
- Input, labels and scoring are not the blocker:
  - the pre-checks find no mismatch;
  - with pairs kept together, the same model and data go from 0 to 28/32 pairs both right, and the two states now get
    clearly different outputs (mean TV 0.39 vs 0.02 before).
- Plan B's 0/18 therefore came from the training setup (state rows were ~5% of 3,216 mixed rows, shuffled apart, with
  priors dominating), not from the state phrase being invisible.

What does carry over to new models:
- The direction "braking → no effect": 16/18 right.
- The fact that the two states should get different answers: 11/18 pairs answered differently, vs 0 before.

What does not carry over: **how large the post-release effect is.** 15 of the 18 holdout pairs fail; 13 of those have
braking right and post-release too small (gold "large" → predicted "small" or "no").

By structure (holdout, both right / n):
- interlock 2/9, no interlock 1/9;
- cruise 2/12, no cruise 1/6;
- PI anti-windup 1/3, no PI 2/15.
- Everything is small (S/M) and unsplit.

Coverage gaps the training pairs show (evidence for what to add):
- **Interlock + state differences: only 2 of the 32 train pairs have an interlock, but 9 of the 18 holdout pairs do**
  (syn_00000 alone: 6 pairs, all predicted "no effect" after release; 5 of 6 fail).
- **"Large" after release: 13/32 in train vs 11/18 in holdout.** The model under-predicts "large" on new structures.
- PI models: 6 train pairs (masked 4, anti-windup 2) vs 3 in holdout. Too few to conclude.
- 13 of the 32 train pairs differ only because of a tie; their training signal is weak.

Suggested next step (not done):
- add differing pairs with an interlock, a "large" post-release effect, and PI variants;
- consider dropping or down-weighting tie-only pairs;
- keep pairs together in training (the pair-block shuffle).
Caveat: 18 holdout pairs from 6 models (syn_00000 alone is 6). The structure breakdown is suggestive, not significant.
