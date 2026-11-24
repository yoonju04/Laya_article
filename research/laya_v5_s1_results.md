# v5 S1 results: 6 per-family Laya fine-tunes, per-family evaluation (2026-11-24)

**Development result only** on the 6 plan-B holdout models (`syn_00486`, `00034`, `00430`, `00434`, `00079`, `00000`;
703 holdout rows). The 38 reserved final-confirmation models stay unused. Pre-registration:
`research/laya_v5_s1_prereg.md` (`baf3ec5`, before any S1 training or result). No routing/aggregation is evaluated
here (deferred by t465u; ARCH router pre-registered separately in `research/laya_v5_arch_ab_prereg.md`).

Artifacts:
- Merged S1 holdout predictions: `results/laya_v5/s1_eval/pred_s1_merged.jsonl` (703 rows, 0 truncated)
- Full `family_eval` JSON: `results/laya_v5/s1_eval/family_eval.json`
- PC checkpoints & raw predictions (untouched): `C:\Users\omen\sil_bench\surrogate_falsif\results\laya_v5\s1\`

## 1. Per-family table (S1 vs S0 vs most-common baseline vs base Laya)

Primary per-family metric: **per-model clear top-1** (mean over the 6 holdout models on clear items, i.e., gold top-2
weights unequal). Also shown: pooled clear top-1, all-item top-1, and distance to gold (mean TV and mean KL in nats).
"Below baseline" is flagged when S1 pooled clear top-1 < most-common baseline pooled clear top-1.

| Family (n / n_clear) | Metric | Most-common baseline | Base Laya | S0 plan-B | S1 | S1 − S0 | Below baseline? |
|---|---|---:|---:|---:|---:|---:|---|
| **F1 Q1** (35 / 35) | **per-model clear top-1** | 0.944 | 0.056 | 0.944 | **0.944** | +0.000 | no |
| | pooled clear / all top-1 | 0.943 / 0.943 | 0.057 / 0.057 | 0.943 / 0.943 | 0.943 / 0.943 | +0.000 | |
| | mean TV / KL | 0.137 / 2.576 | 0.746 / 2.312 | 0.194 / 0.362 | 0.187 / 0.263 | | |
| **F2 Q2** (70 / 69) | **per-model clear top-1** | 0.198 | 0.340 | 0.221 | **0.198** | −0.023 | no (tied: 0.203) |
| | pooled clear / all top-1 | 0.203 / 0.214 | 0.333 / 0.329 | 0.232 / 0.229 | 0.203 / 0.214 | −0.029 | |
| | mean TV / KL | 0.758 / 14.361 | 0.192 / 0.124 | 0.063 / 0.038 | 0.063 / 0.038 | | |
| **F3 Q3–5** (157 / 153) | **per-model clear top-1** | 0.405 | 0.387 | 0.400 | **0.393** | −0.007 | **YES** (0.366 < 0.373) |
| | pooled clear / all top-1 | 0.373 / 0.389 | 0.386 / 0.376 | 0.366 / 0.369 | 0.366 / 0.382 | +0.000 | |
| | mean TV / KL | 0.612 / 11.837 | 0.322 / 0.441 | 0.257 / 0.364 | 0.258 / 0.365 | | |
| **F4 Q6** (70 / 69) | **per-model clear top-1** | 0.643 | 0.318 | 0.467 | **0.241** | −0.226 | **YES** (0.232 < 0.638) |
| | pooled clear / all top-1 | 0.638 / 0.629 | 0.333 / 0.329 | 0.464 / 0.457 | 0.232 / 0.243 | −0.232 | |
| | mean TV / KL | 0.652 / 12.345 | 0.255 / 0.263 | 0.115 / 0.084 | 0.119 / 0.089 | | |
| **F5 Q7** (280 / 280) | **per-model clear top-1** | 0.602 | 0.346 | 0.878 | **0.791** | −0.087 | no (0.786 > 0.611) |
| | pooled clear / all top-1 | 0.611 / 0.611 | 0.343 / 0.343 | 0.875 / 0.875 | 0.786 / 0.786 | −0.089 | |
| | mean TV / KL | 0.389 / 8.067 | 0.510 / 0.718 | 0.128 / 1.231 | 0.222 / 0.933 | | |
| **F6 state** (91 / 85) | **per-model clear top-1** | 0.582 | 0.150 | 0.645 | **0.695** | +0.050 | no (0.682 > 0.588) |
| | pooled clear / all top-1 | 0.588 / 0.549 | 0.153 / 0.187 | 0.635 / 0.593 | 0.682 / 0.637 | +0.047 | |
| | mean TV / KL | 0.455 / 8.954 | 0.682 / 1.821 | 0.330 / 0.490 | 0.343 / 0.549 | | |

### Per-question-type breakdown (clear-item per-model mean / pooled clear top-1 / all top-1 / mean TV)

| Type | Most-common baseline | Base Laya | S0 plan-B | S1 |
|---|---|---|---|---|
| Q1 (35/35) | 0.944 / 0.943 / 0.943 / 0.137 | 0.056 / 0.057 / 0.057 / 0.746 | 0.944 / 0.943 / 0.943 / 0.194 | 0.944 / 0.943 / 0.943 / 0.187 |
| Q2 (70/69) | 0.198 / 0.203 / 0.214 / 0.758 | 0.340 / 0.333 / 0.329 / 0.192 | 0.221 / 0.232 / 0.229 / 0.063 | 0.198 / 0.203 / 0.214 / 0.063 |
| Q3 (70/68) | 0.632 / 0.647 / 0.657 / 0.390 | 0.468 / 0.456 / 0.443 / 0.265 | 0.558 / 0.574 / 0.571 / 0.200 | 0.557 / 0.574 / 0.586 / 0.200 |
| Q4 (55/54) | 0.253 / 0.204 / 0.218 / 0.735 | 0.308 / 0.352 / 0.345 / 0.327 | 0.303 / 0.222 / 0.236 / 0.276 | 0.314 / 0.259 / 0.273 / 0.276 |
| Q5 (32/31) | 0.183 / 0.065 / 0.094 / 0.889 | 0.367 / 0.290 / 0.281 / 0.438 | 0.253 / 0.161 / 0.156 / 0.352 | 0.239 / 0.097 / 0.125 / 0.352 |
| Q6 (70/69) | 0.643 / 0.638 / 0.629 / 0.652 | 0.318 / 0.333 / 0.329 / 0.255 | 0.467 / 0.464 / 0.457 / 0.115 | 0.241 / 0.232 / 0.243 / 0.119 |
| Q7 (280/280) | 0.602 / 0.611 / 0.611 / 0.389 | 0.346 / 0.343 / 0.343 / 0.510 | 0.878 / 0.875 / 0.875 / 0.128 | 0.791 / 0.786 / 0.786 / 0.222 |
| `state_braking` (33/31) | 1.000 / 1.000 / 0.939 / 0.159 | 0.000 / 0.000 / 0.000 / 0.793 | 1.000 / 1.000 / 0.939 / 0.191 | 1.000 / 1.000 / 0.939 / 0.225 |
| `state_post_release` (25/22) | 0.308 / 0.318 / 0.280 / 0.604 | 0.389 / 0.364 / 0.440 / 0.504 | 0.308 / 0.318 / 0.280 / 0.508 | 0.308 / 0.318 / 0.280 / 0.451 |
| `state_rank_braking` (33/32) | 0.350 / 0.375 / 0.364 / 0.639 | 0.139 / 0.156 / 0.182 / 0.706 | 0.511 / 0.500 / 0.485 / 0.335 | 0.650 / 0.625 / 0.606 / 0.379 |

Notes on predictions:
- **F1:** predicted the brake signal on 35/35 holdout rows (`decel_cmd` 17, `brake` 18), matching S0 and baseline.
- **F2:** collapsed to `"1"` on 70/70 holdout rows (matching the most-common baseline), though mean TV is 0.063 (vs 0.758 for one-hot baseline) because gold weights are spread across scales.
- **F3:** split Q3 (`"1"` 51, `"2"` 19) and Q4 (`"1"` 44, `"2"` 11), Q5 almost all `"1"` (30/32); overall clear top-1 ties S0 (0.366) and sits slightly below the most-common baseline (0.373, **flagged**).
- **F4:** predicted `max` 38 / `min` 17 / `mean` 15, whereas the train majority is `mean`; clear top-1 drops to 0.232 vs 0.464 for S0 and 0.638 for baseline (**flagged**).
- **F5:** predicted `lower` 121 / `higher` 159; clear top-1 is 0.786 (per-model 0.791), well above baseline (0.611) and base (0.343), though 0.087 below S0 (0.878).
- **F6:** beat S0 only on `state_rank_braking` (per-model 0.650 vs 0.511; S1 predicted `"neither"` on all 33 rows), raising the family average from 0.645 to 0.695. On `state_braking` (33/33) and `state_post_release` (25/25) S1 predicted `"no effect"` every time.

## 2. F6 vs baselines A / B / C (25 complete holdout pairs)

| Model | 18 differing both right | 7 same: changed / both right | 14 clear-diff both right | after-release top-1 (25) | model-weighted both-right (differing) |
|---|---:|---|---:|---:|---:|
| A (phrase, 32-pair majority) | 6 | 7 / 0 | 6 | 7/25 | 0.361 |
| B (phrase, all train rows) | 0 | 0 / 6 | 0 | 7/25 | 0.000 |
| C (phrase × cruise) | 6 | 2 / 4 | 5 | 11/25 | 0.333 |
| base Laya | 0 | 0 / 0 | 0 | 11/25 | 0.000 |
| S0 plan-B | 0 | 0 / 6 | 0 | 7/25 | 0.000 |
| **S1 F6_state** | **0** | **0 / 6** | **0** | **7/25** | **0.000** |

**F6 criteria (from 8d5f4ff):**
- **P1 (≥ 7/18 differing pairs both right):** **FAIL** (0/18).
- **P2 (≤ 1 change on 7 same-answer pairs):** **PASS** (0 changes; 6/7 both right).
- **Overall F6 pair pass:** **no** (identical pair behaviour to S0 and baseline B: `"no effect"` on all 25 braking and all 25 post-release questions).

## 3. Training timings and slowdowns

All 6 families ran with `micro_batch = 4`, `grad_accum = 8` (no VRAM fallback needed; peak GPU memory 6.49–6.53 GB). Total `run_s1.ps1` wall time was ~3,080 s (51.3 min; finished 11:03:50 AM PST).
Reference S0 (`ft_b1_v2`): 2,895 train items, 3,771.2 s wall (**1.303 s/train-item**).

| Family | Rows (train / calib / eval) | Train wall (s) | s / train-item | Speed vs S0 | Peak VRAM (GB) | Eval wall (s) | Epoch losses (1 → 4) |
|---|---:|---:|---:|---:|---:|---:|---|
| F1_Q1 | 149 / 16 / 35 | 1,012.7 | 6.797 | **5.22× slower** | 6.52 | 1.9 | 2.064 → 0.228 → 0.139 → 0.178 |
| F2_Q2 | 279 / 31 / 70 | 147.9 | 0.530 | 2.46× faster | 6.49 | 2.6 | 0.759 → 0.691 → 0.838 → 0.978 |
| F3_Q345 | 729 / 81 / 157 | 347.1 | 0.476 | 2.74× faster | 6.53 | 7.1 | 0.957 → 0.989 → 1.012 → 1.109 |
| F4_Q6 | 282 / 31 / 70 | 146.2 | 0.518 | 2.51× faster | 6.49 | 3.2 | 1.143 → 0.901 → 0.958 → 1.113 |
| F5_Q7 | 1,063 / 118 / 280 | 1,091.7 | 1.027 | 1.27× faster | 6.49 | 10.5 | 0.605 → 0.365 → 0.386 → 0.187 |
| F6_state | 437 / 0 / 91 | 206.9 | 0.473 | 2.75× faster | 6.49 | 3.2 | 1.261 → 0.745 → 0.686 → 0.683 |
| **Total** | **2,939 / 277 / 703** | **2,952.5** | **1.005** | **1.30× faster** | — | **28.5** | — |

Observations:
- **F1_Q1 slowdown:** F1 ran at 6.80 s/train-item (5.2× slower than S0, ~14× slower per item than F2/F3/F4/F6), despite identical `micro_batch = 4` and peak 6.52 GB. Likely the same intermittent PC GPU throttling/WDDM contention seen in the mixed-case run.
- **Loss trajectories:** F1 and F5 (the two families with crisp/concentrated labels) converged cleanly (2.06→0.18 and 0.61→0.19), while F2, F3, F4 (soft multi-class distributions) showed rising epoch loss across epochs 2–4 under the 4-epoch default schedule.
