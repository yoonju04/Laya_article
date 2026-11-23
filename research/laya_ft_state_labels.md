# Brake-state throttle-effect labels — criteria (fixed 2026-11-22 ~23:50 PST, committed BEFORE batch aggregation)

Code: `experiments/laya_ft/state_labels.py` (`CRITERIA`, version state-v1). Existing Q1–Q7 labels (labels_batch1_v2_1,
Q7 cap 8) unchanged; these are additional rows.

**Why separate runs.** In the frozen full-label sample only 0–4 (median 1) of the 150 brake-sampled runs per batch
model contain brake → release (3-control-point PCHIP brake rarely returns below threshold). State questions therefore
use their own replay runs (Sobol seed 51000 + model seed), never mixed into the full-label sample.

**Replay design (per model).** 12 base runs: throttle = 7-cp PCHIP on [0,100] as the full-label distribution; brake =
one pulse: onset U[1,30] s, 0.5 s ramp to level U[20,80], hold U[6,12] s, 0.5 s ramp to 0, 0 to the end. Same model,
same zero initial state, same brake trajectory; four simulations per base run: base; throttle change only inside the
braking window; throttle change only inside the post-release window; brake change only inside the braking window
(pedal ranking). Both throttle windows last 4 s; change ±20 pedal units (sign + if the base window mean ≤ 50 else −),
raised-cosine edges 0.25 s; actual applied amount after clipping to [0,100] recorded.

**Brake state** from the actual brake series: braking = brake > θ; θ = the model's interlock threshold `brake_th`
(RelationalOperator `brake > brake_th`; on/off thresholds are the same, no hysteresis) if an interlock exists, else
θ = 0.5 (rule recorded per model). Post-release = after the brake last falls to ≤ θ, same run. Braking window starts 1 s
after first exceeding θ and must end before release; post-release window starts 0.5 s after release. Interlock models
record brake input and interlock active fraction (RelOp output) separately.

**Observed vs base** (answers only): driver throttle (post-shaping driver node), cruise command, final engine input,
outputs speed / rpm / gear, atomic margin change. Response window = [window start, 50 s] (covers lags/delays). Margin
= the predicate's own atomic margin on [a,b] at t = 0; samples before the window start cannot change, so the effective
margin range is [max(a, window start), b]. "Reached engine" = max |Δ engine input| > 0.2 over the response window;
"affected requirement" = effect ≥ 0.01.

**Effect and bins.** e = |Δmargin| / s_m · 20 / mean|applied|, s_m = std of the predicate's atomic margin over the 300
full-label runs. Bins: no effect e < 0.01; small 0.01 ≤ e < 0.10; large e ≥ 0.10. Option weights = fraction of valid
comparisons per bin; answer = argmax (ties → larger effect). Pedal rank (while braking): per paired base run, `neither`
if both e < 0.01, else the larger of throttle-e and brake-e; weights = fractions.

**Unmeasurable** (recorded in `unmeasurable.jsonl.gz`, excluded from training rows, never "no effect"): no valid
braking / release window; predicate window ends before the perturbation; mean applied change < 10 (clipped); brake change
leaves the braking state; fewer than 4 valid comparisons per (predicate, state).

**Questions** (input = model structure + spec + target signal + brake state; contain the literal phrases):
- "While braking, how much does changing the driver throttle change the margin of predicate P?" — no / small / large effect
- "After brake release, how much does changing the driver throttle change the margin of predicate P?" — same options
- "While braking, which pedal change moves the margin of predicate P more: the driver throttle or the brake?" —
  throttle / brake / neither
Parity: each row carries the model's Python–Simulink parity status (v2.1 parity set, Sobol parity input); the replay
inputs themselves were not re-run in Simulink.

## Batch-1 results (run after the criteria commit 71d19fe; `results/laya_ft/state_labels_batch1/`)
Post-commit fix (reporting field only, no criterion/label change): `clipped` now means "the [0,100] clip changed the
applied pulse"; it was wrongly true for every window because of the raised-cosine edges. 0 valid comparisons are clipped
(the sign rule keeps ±20 inside range). Labels and rows identical before/after the fix.

1. Valid counts (50 models; 12 base runs each): braking 2,692 / 3,420 comparisons valid (50 models); post-release
   2,106 / 3,420 (50 models); brake-only (braking) 2,692 / 3,420. Every invalid comparison is "predicate window ends
   before perturbation". Rows: state_braking 265, state_post_release 215, state_rank_braking 265 (all 50 models);
   unmeasurable (excluded, not "no effect"): 20 / 70 / 20.
2. Throttle effect by interlock / cruise (fraction of valid comparisons reaching the engine / affecting the margin):
   see `stats.json` `by_group`. Interlock models: while braking 0 % reach the engine (gate), after release 14–100 %.
   No interlock: while braking the max(driver, cmd) cruise path still passes 41–59 %; no controller 100 %.
3. Full label vs state label differ: 63 of 215 predicates with both state rows have different braking vs post-release
   answers; 10 predicates have full-sample Q1 P(throttle) < 0.05 but a "large effect" after release.
