# Plan B small fine-tune — results (2026-11-23 PST)

Data: rows v2 (short Goal, full-path chunks), batch 1, synthetic only. Holdout by model: 6 models (syn_00486, 00034,
00430, 00434, 00079, 00000), 703 rows, no model in both sets. Train 3,216 rows → Laya 2,895 train + 321 calibration
items. PC DESKTOP-S045UOP RTX 5070 Laptop 8 GB (idle before start: 0 %, 2.2 GB used by others), `.venv-laya-gpu`
(torch 2.14.1+cu130, laya 0.4.17). Package defaults (4 epochs, encoder lr 2.5e-5, head lr 1e-4, loss rlcd, grad_accum 8)
except micro_batch 4 and gradient_checkpointing on. 364 optimizer updates, 3,771 s wall, peak 6.5 GB.
Base and fine-tuned both predicted on the GPU with `system_one` (0 truncations). AT never used.
The "Conflicting schema … keeping first seen definition" warnings only concern the sample `questions.json` written
next to the checkpoint (laya/train.py after training); training items and our eval use each row's own question.

## Base vs fine-tuned vs simple baselines (holdout, top-1 = predicted option equals gold answer)
| question | n | always brake | train-majority answer | base | fine-tuned | FT cross-entropy (base→FT) |
|---|---|---|---|---|---|---|
| all | 703 | – | – | 0.313 | **0.623** | 1.290 → 1.181 |
| Q1 signal | 35 | **0.943** | 0.943 (brake) | 0.057 | 0.943 | 2.578 → 0.627 |
| Q2 time scale | 70 | – | 0.214 | 0.329 | 0.229 | 1.473 → 1.386 |
| Q3 window (halves) | 70 | – | 0.657 | 0.443 | 0.571 | 0.775 → 0.693 |
| Q4 window (quarters) | 55 | – | 0.218 | 0.345 | 0.236 | 1.438 → 1.386 |
| Q5 window (eighths) | 32 | – | 0.094 | 0.281 | 0.156 | 2.189 → 2.077 |
| Q6 statistic | 70 | – | 0.629 | 0.329 | 0.457 | 1.434 → 1.255 |
| Q7 lower/higher | 280 | – | 0.611 | 0.343 | **0.875** | 0.718 → 1.231 |
| while braking | 33 | – | 0.939 (no effect) | 0.000 | 0.939 | 2.393 → 0.558 |
| after release | 25 | – | 0.280 (no effect) | 0.440 | 0.280 | 1.709 → 1.568 |
| pedal ranking (braking) | 33 | 0.364 | 0.606 (neither) | 0.182 | 0.485 | 2.638 → 0.910 |
| size S ≤55 | 241 | | | 0.328 | 0.614 | 1.391 → 0.773 |
| size M 56–65 | 462 | | | 0.305 | 0.628 | 1.237 → 1.394 |
| chunk rows | 15 | | | 0.400 | 0.467 | 1.841 → 1.841 |
| non-chunk rows | 688 | | | 0.311 | 0.626 | 1.278 → 1.167 |
(The holdout has no L / XL models: those contributed rows only through chunks, all in train.)

Braking-vs-release differing pairs (holdout, gold answers differ): **18 pairs; both right: base 0, FT 0; model gives
different answers to the two states: base 0, FT 0.** Brake-choice rate: Q1 base 0.0 → FT 1.0; ranking 0.27 → 0.21.

## How it learned (per subset)
- Q1 and while-braking: FT = the training prior (always brake / always "no effect"); equals the baselines, no
  model-specific evidence (prediction distribution: 35/35 brake, 33/33 no effect).
- After release: FT answers "no effect" for all 25 (the pooled state-question prior); gold is mostly large/small →
  worse than base (0.44 → 0.28). The two state questions differ by one phrase; the model did not separate them.
- Q7: strong gain 0.34 → 0.88 (above the 0.61 majority), predictions mixed (152 higher / 128 lower) → real signal,
  but cross-entropy rose (confident errors).
- Q3 / Q6 improved but stay at or below their majority baselines; Q2 / Q4 / Q5 fell below base.
- Pedal ranking 0.49: above always-brake (0.36), below the "neither" majority (0.61).

## Over-fitting check
Train epoch mean loss 0.804 / 0.626 / 0.622 / 0.642 (flat after epoch 2). Held-out eval loss (package, rlcd)
1.289 → 1.066, accuracy 0.295 → 0.619, ECE 0.234 → 0.097. No classic over-fit (held-out improved), but the gain is
mostly prior learning; Q7 cross-entropy rising and the flat train loss after epoch 2 indicate little further learning.
Only before/after held-out numbers exist (the package does not log per-epoch eval loss).
