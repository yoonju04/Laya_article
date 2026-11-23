# Laya FT stage 1 — first synthetic label batch (labels_batch1, 2026-11-22)

**Caveat: Simulink parity has not run yet.** Every label here rests on the Python simulator of the synthetic graphs
(`experiments/laya_ft/graph.py`, Euler h = 0.01). If parity later shows a mismatch for a model, its labels are void.
39 of the 50 models are in the stratified parity set (`/workspace/laya-sim-parity/gen50`), so parity will check them directly.

## What was run
* Code: `experiments/laya_ft/label_batch.py` (driver), `label_batch_stats.py` (summary), label definition
  `laya_labels.py` (plan §2, user file + 3 changes), specs `specs.py`, renderer `questions.py`.
* Systems: synthetic corpus `laya-ft-shared/sim_corpus500`, accepted models only (382), each regenerated from its seed
  and checked byte-identical to the stored `.mdl`. System split 80/10/10 (seed 20261122): 306 / 38 / 38.
  Batch = the 39 train-split models of the parity set + 11 random train models (seed 20261123) = **50 models**.
  No AT, CC or other real / confirmation system was loaded. Robustness / margins only in label targets.
* Per model: 300 scrambled-Sobol inputs (throttle 7 + brake 3 PCHIP control points, both [0,100], 50 s; Sobol seed
  31000+seed) → Python simulation → features `[300, 2, 15, 4]` (`v4_features.map_features`) → up to 4 template specs
  (seed 41000+seed) → one `laya_labels` target per atomic predicate (seed = crc32(system|spec|predicate)).
* Reproducible: a second full run gave an identical leakage manifest (all `label_sha256` equal). 43 s on the box CPU.
* Outputs: `results/laya_ft/labels_batch1/` (labels.jsonl.gz, stats.json, splits.json, leakage/<system>.json +
  manifest.json). The 281 input NPZ files (95 MB, features + margins) are in `/workspace/laya-ft-shared/labels_batch1/npz`
  (not committed; rebuildable from the seeds).

## Counts (stats.json)
| | |
|---|---|
| models / specs / atomic predicates | 50 / 200 (4 per model) / 281 (81 preserve, 200 violate) |
| specs per template | T1 G(y<c) 40, T2 G(y>c) 36, T3 F(y>c) 43, T4 G→G 46, T5 G→F 35; 16 draws refused by the AT role-form block |
| spec violation rate | 6.3 % – 50 %, median 22 % |
| questions | **21 297**: Q1 281, Q2–Q6 562 each, **Q7 18 206 (85.5 %)** |
| Q7 lower / higher | 8 689 / 9 517 |
| Q7 per predicate | min 6, median 60, mean 64.8, max 110 (of 120 cells) |
| all-zero predicates | **0 / 281 (0 %)** |

## Patterns
* **Brake dominates.** Q1 puts brake on top in 262 / 281 predicates. With the throttle-brake interlock family
  P(brake) = 1.0 in all 100 predicates (throttle weight exactly 0): brake is sampled uniformly on [0,100], so it is
  almost always above the interlock threshold and the throttle is gated off. Across the batch the throttle has zero
  total weight in 136 / 281 predicates (brake: 3). 83 % of Q7 rows are about brake.
* Q7 direction follows the atom type as expected (sanity check): G(y<c) margins rise with brake (higher share 0.68),
  G(y>c) / F(y>c) fall (higher share 0.25 / 0.30); preserve atoms (all G<) 0.67, violate 0.46.
* Q2 (after change 1) is nearly flat: mean entropy 1.30 vs 1.39 maximum. Argmax: throttle mostly scale 1 (whole run),
  brake mostly scale 8 (eighths).
* Q6 argmax: brake → mean (212), throttle → max (191).
* Per family (24 families + vehicle_longitudinal in all): no family has all-zero predicates; Q7 per predicate ranges
  55 (throttle_brake_interlock) – 70 (driveline_compliance); higher share 0.45 (torque_converter) – 0.56. No family stands out
  beyond the brake / interlock effect.

## Problems / open items
1. **Input design skews labels toward brake** (interlock + full-range brake sampled all the time). Laya would mostly learn
   "brake". Options for the user: sample brake with mass at 0 / a smaller range, or sample "brake active" segments.
   Not changed here (input box is owned by the generator worker).
2. **Q7 volume:** about 65 Q7 questions per predicate (85 % of all questions). Many cells pass the per-cell 95 %
   permutation cutoff because window features are strongly correlated (no multiple-comparison correction in the user's
   rule; about 6 of 120 cells expected by chance per predicate). Row packing and token budget (encoding worker) and
   possibly Q7 subsampling or weighting need a decision before training.
3. The `split == 'train'` guard means calibration / held-out systems get no targets yet; evaluation needs a decision.
4. `blocklist.json` (plan §1.3) is not built yet. Enforced here instead: syn_* only, accepted by at_similarity,
   AT role-form spec block. `model_text_sha256` is empty until the encoder (exp-laya-ft-enc) is merged.
5. No all-zero predicates occurred, so change 3 is covered only by unit tests in this batch.
