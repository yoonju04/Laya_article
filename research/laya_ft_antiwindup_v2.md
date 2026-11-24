# Laya-FT generator v2 / v2.1: anti-windup pilot, masked variant, brake-off half, frozen relabel, Simulink parity

Date: 2026-11-22 (PST). Branch `exp-laya-ft`, local commits only. Frozen record: `experiments/laya_ft/FROZEN_GENERATOR.json`
(plan §5 / §5.1). No fine-tuning in this step.

## 1. Anti-windup pilot (16 cruise-PI models, identical v2 inputs)
`experiments/laya_ft/pilot_antiwindup.py` builds every PI model twice (masked = v1 plain integrator; anti-windup =
back-calculation `dI/dt = ki·e + kb·(sat(u) − u)`, `kb = min(ki/kp, 10)`), same 300 inputs, probes driver throttle,
cruise command and engine input `max(driver, cmd)`. Results `results/laya_ft/pilot_antiwindup/` (summary.json,
traces.png, summary.png). Fraction of brake-off time the driver throttle reaches the engine, masked → anti-windup
(speed effect = range of mean speed over driver throttle, brake off):

| model | masked | anti-windup | speed effect (mph) |
|---|---|---|---|
| 209 | 0 | 0.32 | 0 → 5.3 |
| 464 | 0 | 0.34 | 0 → 5.3 |
| 498 | 0 | 0.21 | 0 → 1.0 |
| 362 | 0.08 | 0.43 | → 8.1 |
| 489 | 0.26 | 0.54 | → 12.5 |
| 380 | 0.07 | 0.48 | → 8.8 |
| 23 | 0.01 | 0.42 | → 8.5 |
| 223 | 0.19 | 0.55 | → 13.6 |

Barely changed: 494 (0.01), 360 (0.025). Still fully masked: 373, 336, 48: the car never reaches the set speed
(refs 80.9 / 73.6 / 71.8 mph), so the command is legitimately saturated at 100 — not windup. Already-unmasked 204,
221, 395 unchanged.

## 2. Variants kept (masked structure stays)
Assignment `crc32("pi_aw|<seed>")` even → anti-windup, odd → masked (deterministic, independent of every rng draw;
anti-windup blocks consume no rng, so masked and non-PI models are byte-identical to v1). Target 50/50, decided because
both behaviours are legitimate and the label must learn to tell them apart from structure. Realised: accepted corpus
69 anti-windup / 78 masked of 147 PI models; batch 1: 13 / 9 (28 non-PI).

## 3. Brake sampling
`generator.design`: runs 0..149 brake identically 0, runs 150..299 sampled as before (exactly 150/300). Odd/even was
rejected (Sobol index parity correlated |ρ| 0.86 with a throttle control point); the first-half block has max
|ρ| ≤ 0.08 over all 60 throttle features (test `test_brake_zero_not_confounded`).

## 4. Batch-1 relabel (v2; v2.1 byte-identical)
50 models, 200 specs, 285 predicates (cap8 v1: 281). Q1 top signal brake 279 / throttle 6 (was 262 / 19). Throttle
zero-weight 72 (was 136; 25 anti-windup PI, 35 masked PI). All-zero predicates 0 (0 %). Questions 5,415; Q7 2,280
(42.1 %), lower 1,030 / higher 1,250; Q7 by signal brake 2,081 / throttle 199. Violation rate min 0.05, median 0.227,
max 0.50. Specs per template T1 32, T2 40, T3 43, T4 50, T5 35. Mean P(throttle) 0.112 → 0.085 (bang-bang 0.072,
PI anti-windup 0.051, PI masked 0.043, no controller 0.198). Full numbers: `results/laya_ft/labels_batch1_v2/stats.json`,
`compare.json`.
Open item: the brake on/off contrast (now 150 runs with no brake at all) dominates the rank-correlation labels even more;
the full-sample label answers "which pedal moves the margin over the whole sample", which is brake. Addressed by the
brake-state labels (next step).

## 5. Python–Simulink parity (v2.1)
v2 export failed (MinMax lost its 2nd input line: no `Ports` declared → `max(a,b)` = `a`; NaN from 0/0 downstream;
RelOp `OutDataTypeStr "double"` invalid in R2026b). Fixed exporter-only as v2.1 (plan §5.1); Python results unchanged.
PC DESKTOP-S045UOP, MATLAB R2026b, 1 lane, MATLAB idle beforehand, nothing killed. Tolerance per output:
max |y_py − y_sl| ≤ 1e-6 · max(1, max|y_py|).
- first3 (351 anti-windup PI, 210 masked PI, 177 bang-bang): 3/3 PASS (max abs 4.5e-13).
- set: 72 models (stratified 50 on the v2.1 corpus + 22 remaining batch models): 72/72 PASS, worst 6.4e-12 (syn_00205).
- All 50 batch-1 models PASS → no labels excluded (`results/laya_ft/parity_v2_1/label_exclusions.json`, empty).
Per-model table: `results/laya_ft/parity_v2_1/set_compare.txt`, `parity_status.json`.
