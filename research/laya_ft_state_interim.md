# Interim (2026-11-23 ~10:40 PST): brake-state replay — one concrete case, differing-pair counts

Read-only from `results/laya_ft/state_labels_batch1/` (comparisons.jsonl.gz, state_rows.jsonl.gz); case (a) re-simulated
with the same deterministic code to get base/changed margins and the mean engine change (stored Δmargin reproduced exactly).

## (a) syn_00077 (interlock brake > 1.817, bang-bang cruise), spec S2 = predicate `G[31.25,37.5] (speed < 51.1)`, replay run 2
Brake pulse: onset 13.50 s, level 54.6, hold 8.97 s; classified braking from 13.52 s, released at 23.46 s.
Throttle-only change, same brake trajectory, same initial state:

| | while braking | after release |
|---|---|---|
| window (4 s, 0.25 s cos edges) | 14.52–18.52 s | 23.96–27.96 s |
| applied throttle Δ (after clip) | +20 peak, mean 18.70 in window, not clipped | +20 peak, mean 18.70, not clipped |
| interlock active in window | 100 % | 0 % |
| engine input Δ: max / mean over [window start, 50 s] / mean in window | 0 / 0 / 0 | 20.0 / 2.88 / 18.70 |
| speed Δ max | 0 mph | 1.76 mph |
| margin on [31.25, 37.5] base → changed (Δ) | 3.4499 → 3.4499 (0) | 3.4499 → 2.0323 (−1.418) |
| effect e = \|Δm\|/s_m·20/applied → bin | 0 → no effect | 0.143 → large |
| predicate label over all valid runs | **no effect** [1.0, 0, 0] (12 runs) | **large effect** [0.2, 0.3, 0.5] (10 runs) |

Pedal ranking while braking for the same predicate: brake [0, 0.75, 0.25] (throttle/brake/neither).

## (b) differing predicates
215 predicates have valid rows in both states (all 50 models); 63 have different braking vs after-release answers
(recheck: 63/215), spread over **23 of 50 models**.

## (c) of the 63 differing pairs, in actual training rows (token limit passed); holdout = the 6 plan-B validation models
| rows build | complete pair (both states kept) | only one state | neither | rows | of which chunked |
|---|---|---|---|---|---|
| v1 (old Goal) — train | 22 | 0 | 23 | 44 | 0 |
| v1 — holdout | 14 | 0 | 4 | 28 | 0 |
| v2 (short Goal + full-path chunks) — train | 32 | 0 | 13 | 64 | 14 |
| v2 — holdout | 18 | 0 | 0 | 36 | 0 |

Never only one state of a pair (same model/spec state length, heads ±1 token).
Correction: the "12 differing holdout pairs" reported earlier came from the first v1 build (before the MinMax `fn` fix)
and from ft_metrics breaking gold ties toward the first option. The committed answer rule breaks effect-question ties
toward the larger effect; ft_metrics now uses it (`gold_answer`). With it: v1 holdout 14, v2 holdout 18 pairs.
