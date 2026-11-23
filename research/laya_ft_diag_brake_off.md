# Diagnostic: labels batch 1 with the brake held at 0 (2026-11-22, user decision 22:22 PST)

Purpose: check whether the throttle actually moves the outputs of the batch-1 models and how the labels change
when the brake is off. **Diagnostic only**: generator sampling unchanged, batch 1 not overwritten, the diagnostic
labels are marked `purpose = 'diagnostic_brake_off'` and are not training data. Python simulator only (Simulink parity
pending). Code `experiments/laya_ft/diag_brake_off.py`; results `results/laya_ft/diag_brake_off/`
(models.json, specs.json, stats.json, labels_diag.jsonl.gz). Compared against `labels_batch1_cap8` (Q1–Q6 identical to
batch 1; Q7 capped at 8).

Setup: same 50 models, same 300-run Sobol design; throttle control points exactly as in batch 1, brake control points
all 0. Specs = the batch-1 specs (re-drawn and checked identical), evaluated unchanged, not re-tuned.

## (a) Does the throttle change the outputs?
* Structurally the throttle reaches the outputs in **50 / 50** models (graph path to speed and rpm; to gear where
  a gearbox exists). **0 models structurally inert.**
* With the brake off: **32 / 50** models show a meaningful throttle effect (rule fixed beforehand: across-run range of
  the run-mean speed ≥ 5 mph, the generator's degenerate threshold). **8 / 50** are practically inert: the outputs are
  identical in all 300 runs. 10 more have only a small effect (0.01–4.8 mph).
* **All 18 models without a meaningful effect have a cruise controller** (13 PI, 5 bang-bang); all 8 practically inert
  ones are `cruise_pi_controller`. Mechanism (generator.py): `throttle_eff = max(driver throttle, controller command)`,
  and the PI command (saturated to [0,100], integrator without anti-windup) stays at or above the driver throttle, so the
  driver throttle is masked. PI models: 9 / 22 meaningful; models without PI: 23 / 28.
* Spread of the run-mean speed across runs (min / 25 % / median / 75 % / max, mph): brake off
  0 / 0.8 / 15.5 / 30.7 / 53.2; batch 1 7.3 / 24.7 / 41.9 / 53.6 / 72.4. rpm, median: 588 (brake off) vs 1 302 (batch 1).
  In batch 1 most of the output spread came from the brake.
* Meaningful effect by input slot: interlock 8 / 18, driver input shaping 13 / 19, none 11 / 13.

## (b) Do the labels change?
| | batch 1 | brake off |
|---|---|---|
| Q1 top signal | brake 262, throttle 19 | throttle 203, all-zero 78 |
| throttle all-zero (throttle weight 0) | 136 / 281 | 78 / 281 |
| all-zero predicates | 0 | 78 (all with a constant margin; 66 of them in models without a meaningful throttle effect, 42 in the 8 inert ones) |
| Q7 (cap 8) | 2 246: lower 1 066, higher 1 180 | 1 624: lower 1 009, higher 615 |

Brake features are constant when the brake is off, so brake weights are 0 by construction. "Throttle top" is
automatic whenever any weight exists, so the informative numbers are the throttle-zero counts and Q2–Q6.
* Q2–Q6 for throttle, on the 125 predicates where throttle has weight in both runs: argmax agreement Q2 47 %, Q3 85 %,
  Q4 70 %, Q5 58 %, Q6 63 %; mean total-variation distance 0.17–0.33. Brake off: throttle Q2 shifts to the whole run
  (scale 1: 46 → 111), and Q6 shifts to mean (71 → 121), with slope 1 → 12.
* Interlock models (100 predicates): throttle top 0 → 59, throttle zero 84 → 41. In batch 1 the interlock gate
  removed the throttle almost always. With brake off it is open, and the remaining zeros come from cruise-controlled interlock
  models. Cruise PI family: throttle zero 90 → 70 of 126 (still mostly masked). Bang-bang: 39 → 8 of 106.

## Spec violation rates with brake off (reported, not re-tuned)
The batch-1 specs were tuned to 5–50 % with brake on. With brake off only **16 / 200** stay in [5 %, 50 %]. **126 are never
violated**, 44 are violated in > 50 % of runs. By template (median batch 1 → brake off): T1 G(y<c) 0.21 → 1.00 (34 / 40
above 50 %, faster without brake); T2 G(y>c) 0.27 → 0 (31 / 36 never); T3 F(y>c) 0.21 → 0 (33 / 43 never); T4 G→G
0.26 → 0 (29 / 46 never); T5 G→F 0.18 → 0 (28 / 35 never). So the batch-1 specs mostly needed braking to be violated
(or not), which matches the brake-dominated labels.

## Reading
The brake dominance in batch 1 has two causes: (1) brake sampled on its full range all the time, which also closes the
interlock gate; (2) a structural masking of the driver throttle by `max(throttle, cruise command)` in cruise models,
which is not a sampling issue. A generator or sampling change is the user's decision. Nothing was changed here.
