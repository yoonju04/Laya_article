# v6 results: GP-free direct-edit comparison U vs L0 vs L1 (AT6b, AT6c)

**Exploratory dev results.** AT6b and AT6c were used during development, with 10 seeds per spec. No equivalence or
generalisation claims are made from these 20 pairs. AT6a, AT6abc, and the reserved final-confirmation models were not
run or opened.

Pre-registration: `research/laya_v6_direct_edit_prereg.md` (commit `1e99407`).
Tables commit: `e52aaba`. Repro commit: `766f4e2`.
Code: `experiments/laya_v6/{tables,direct_edit,replay_check,score_direct_edit}.py`.
Raw logs & traces: `results/laya_v6/direct_edit/{lane1,lane2,lane3}/` (PC copy `results\laya_v6\direct_edit\`, archive
`v6_main.zip` SHA256 `3ebce2ec...65a19`). Scored outputs: `results/laya_v6/direct_edit/{scores,diagnostics}.json`.

## 1. One-line conclusions (t495u §8.1)

- **L0 vs U (original Laya vs uniform):** Original Laya (`L0`) did **not** beat uniform (`U`) — `L0` found fewer
  counterexamples (`6/20` vs `11/20`) and was slower on more matched seeds (`3` faster, `6` slower, `11` ties;
  exploratory sign-test `p = 0.508`).
- **L1 vs L0 (S1 fine-tuning vs original Laya):** `S1` fine-tuning (`L1`) did **not** improve over `L0` (`4/20` vs
  `6/20` counterexamples; `2` faster, `2` slower, `16` ties; `p = 1.000`), even though `L1` had the highest step-2
  atom-margin rate (`59.5%` vs `29.0%` for `L0` and `38.7%` for `U`).
- **Each vs A (GP baseline, v5 arm A seeds 1–10):** `A` found `14/20` (`5/10` AT6b, `9/10` AT6c) and outperformed both
  `L0` (`1` faster, `10` slower, `9` ties, `p = 0.012`) and `L1` (`1` faster, `11` slower, `8` ties, `p = 0.006`);
  `U` vs `A` was `5` faster, `9` slower, `6` ties (`p = 0.424`).

## 2. Provenance, hashes, and verification

- **Tables (all 938 rows, identical keys and option order, 0 truncated):**
  - `U` (`UNIFORM`): `results/laya_v6/direct_edit/tables/uniform_table.jsonl`, SHA256
    `1338df2218637cda199ce4484feab8c66816da83b5a0993eaf434b238d140368`.
  - `L0` (`BASE`): `results/laya_v6/direct_edit/tables/l0_base_table.jsonl`, SHA256
    `a51f1500ee328019dded3bfc87b8f02826c5cfffa68e8be2d4c2475e36fa63fb` (public `convaiinnovations/laya` subfolder
    `multilingual`, no fine-tune, PC RTX 5070 Laptop, 2026-11-24 19:22:28–19:26:39 PST).
  - `L1` (`S1`): `results/laya_v6/direct_edit/tables/s1_arch_table.jsonl`, SHA256
    `496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43` (copied unchanged from v5).
- **Baseline A reuse check:** `results/laya_v6/direct_edit/baseline_A_check.json` (`0` mismatches across all 20
  spec × seed pairs).
- **Repro check:** `AT6b` seed 1 × `{U, L0, L1}` ran first (`results/laya_v6/direct_edit/repro/`):
  - offline replay (`replay_check.py`): `identical = True` on all 3 (`100/100` rows);
  - repro vs main `lane1` (`AT6b_s1`): `identical = True` on all 3 (`100/100` rows, including `robustness` and `margins`).
- **Main run execution:** 3 PC MATLAB lanes, 2026-11-24 19:39:51–20:06:40 PST. `60/60` campaigns completed, `0` invalid
  simulations, `2` Sobol fallbacks (`AT6b L1` only).

## 3. Per-spec results (10 seeds each; failures censored at 101)

| Spec | Cond | FR/10 | Init fals | TTFF succ (mean / med) | TTFF cens101 (mean / med) | Per-seed TTFF (s1..s10) |
| --- | --- | ---: | ---: | --- | --- | --- |
| AT6b | U | 5/10 | 1 | 47.0 / 52.0 | 74.0 / 93.5 | 101, 101, 52, 101, 101, 29, **3**, 86, 65, 101 |
| AT6b | L0 | 2/10 | 1 | 20.5 / 20.5 | 84.9 / 101.0 | 101, 101, 38, 101, 101, 101, **3**, 101, 101, 101 |
| AT6b | L1 | 2/10 | 1 | 11.0 / 11.0 | 83.0 / 101.0 | 101, 101, 19, 101, 101, 101, **3**, 101, 101, 101 |
| AT6b | A (GP) | 5/10 | 1 | 44.4 / 46.0 | 72.7 / 94.5 | 70, 88, 15, 101, 101, 46, **3**, 101, 101, 101 |
| AT6c | U | 6/10 | 1 | 65.5 / 86.5 | 79.7 / 92.0 | 101, 101, **10**, 101, 87, 101, 26, 86, 92, 92 |
| AT6c | L0 | 4/10 | 1 | 32.0 / 25.5 | 73.4 / 101.0 | 101, 101, **10**, 101, 101, 101, 31, 67, 101, 20 |
| AT6c | L1 | 2/10 | 1 | 17.5 / 17.5 | 84.3 / 101.0 | 101, 101, **10**, 101, 101, 101, 25, 101, 101, 101 |
| AT6c | A (GP) | 9/10 | 1 | 52.89 / 51.0 | 57.7 / 53.5 | 45, 101, **10**, 86, 93, 43, 31, 51, 61, 56 |

Bold entries (`AT6b s7 = 3`, `AT6c s3 = 10`) are init-phase falsifications within the shared 12 Sobol points (`ties_init`).

## 4. Pairwise TTFF comparisons (censored at 101)

| Comparison | Scope | Faster | Slower | Ties (both-101, init) | Exploratory two-sided sign-test p |
| --- | --- | ---: | ---: | --- | ---: |
| **L0 vs U** | AT6b | 1 | 3 | 6 (5, 1) | 0.625 |
| **L0 vs U** | AT6c | 2 | 3 | 5 (4, 1) | 1.000 |
| **L0 vs U** | **Pooled** | **3** | **6** | **11 (9, 2)** | **0.508** |
| **L1 vs L0** | AT6b | 1 | 0 | 9 (8, 1) | 1.000 |
| **L1 vs L0** | AT6c | 1 | 2 | 7 (6, 1) | 1.000 |
| **L1 vs L0** | **Pooled** | **2** | **2** | **16 (14, 2)** | **1.000** |
| L1 vs U | Pooled | 2 | 7 | 11 (9, 2) | 0.180 |
| U vs A | Pooled | 5 | 9 | 6 (4, 2) | 0.424 |
| L0 vs A | Pooled | 1 | 10 | 9 (6, 2) | 0.012 |
| L1 vs A | Pooled | 1 | 11 | 8 (6, 2) | 0.006 |

## 5. Simulation count and time split

| Cond | Sims (AT6b / AT6c / Tot) | Sim time (s) | Search compute (s) | Campaign wall (s) | One-off Laya inference |
| --- | --- | ---: | ---: | ---: | --- |
| U | 735 / 793 / 1,528 | 1,514.8 | 3.66 | 1,539.9 | 0 s |
| L0 | 841 / 728 / 1,569 | 1,444.4 | 4.12 | 1,472.6 | 106.3 s pure inference (251 s incl. 6 model loads) |
| L1 | 822 / 835 / 1,657 | 1,541.5 | 4.82 | 1,571.7 | ~2 min wall in v5 (not separated by family) |
| A (v5) | 722 / 576 / 1,298 | 14,647.0* | 22.19 | 14,670.6* | 0 s |

*Note: v5 arm `A` ran during repeated PC sleep/offline stalls (1:29–5:49 PM PST), which inflated `sim_s` and `wall_s`;
its simulation count (`1,298`) and GP `search_s` (`22.19 s`) reflect the actual compute cost. Total MATLAB engine
startup across the 3 v6 lanes was `54.15 s` (`4` engine starts, excluded from per-campaign `wall_s`).

## 6. Edit funnel ① → ② → ③ (executed edits only, atom margins logged)

| Spec | Cond | Executed edits | ① stat moved | ② target atom margin moved (ties) | ③ spec ρ down (ties) | ①∧② | ②∧③ | ¬②∧③ | Falsified edits |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AT6b | U | 624 | 624 (100%) | 237 (38.0%, 112) | 193 (30.9%, 126) | 237 | 116 | 77 | 4 |
| AT6b | L0 | 730 | 730 (100%) | 171 (23.4%, 276) | 88 (12.1%, 300) | 171 | 54 | 34 | 1 |
| AT6b | L1 | 709 | 709 (100%) | 414 (58.4%, 62) | 243 (34.3%, 85) | 414 | 191 | 52 | 1 |
| AT6c | U | 675 | 675 (100%) | 266 (39.4%, 92) | 218 (32.3%, 91) | 266 | 129 | 89 | 5 |
| AT6c | L0 | 610 | 610 (100%) | 218 (35.7%, 113) | 118 (19.3%, 101) | 218 | 69 | 49 | 3 |
| AT6c | L1 | 717 | 717 (100%) | 435 (60.7%, 45) | 279 (38.9%, 54) | 435 | 217 | 62 | 1 |
| **Pooled** | **U** | **1,299** | **1,299 (100%)** | **503 (38.7%, 204)** | **411 (31.6%, 217)** | **503** | **245** | **166** | **9** |
| **Pooled** | **L0** | **1,340** | **1,340 (100%)** | **389 (29.0%, 389)** | **206 (15.4%, 401)** | **389** | **123** | **83** | **4** |
| **Pooled** | **L1** | **1,426** | **1,426 (100%)** | **849 (59.5%, 107)** | **522 (36.6%, 139)** | **849** | **408** | **114** | **2** |

**Why L0 and L1 both underperformed U despite opposite funnel shapes (`diagnostics.json`):**
1. **L0 over-concentrated on `throttle` with near-50/50 direction:** `L0` predicted `Q1 = throttle` (`0.949` on `p0`,
   `0.822` on `p1`), so `88.8%` (`1,190/1,340`) of `L0` edits perturbed `throttle` and only `11.2%` perturbed `brake`
   (where `p1, brake, -1` had `71%` step-2 and `54%` step-3). Meanwhile `Q7` was near uniform (`P(lower) = 0.48–0.58`),
   giving `29.0%` step-2 and `15.4%` step-3 (median best `ρ = 2.10` vs `-0.13` for `U`).
2. **L1 predicted `brake` (`87.4%`) and `Q7 = higher` (`>98%`), driving `p1` margin down locally without coordinating
   `throttle` and wasting half its edits raising `brake` on `p0`:**
   - `517/1,426` (`36.3%`) of `L1` edits were `(p1, violate, brake, -1)`: `76%` lowered `p1`, `72%` lowered `ρ`, pushing
     `brake` toward saturation (`mean best brake = 0.19` vs `0.33` for `U`). Once `brake ≈ 0`, further brake reductions
     cannot reach `vmax` without tuning `throttle` (which `L1` touched only `12.6%` of the time, and when targeting `p1`
     it *decreased* throttle `80/80` times due to `Q7 = higher`, yielding only `9%` step-2).
   - `715/1,426` (`50.1%`) of `L1` edits were `(p0, preserve, brake, +1)`: `61%` raised `p0` (step-2 passed!), **but**
     raising brake slows the vehicle and increases `p1` (`step-3 = 16%`, `0` falsifications), because near the boundary
     `ρ = max(-p0, p1) = p1`. Thus `L1` achieved the highest step-2 (`59.5%`) and step-3 (`36.6%`) rates yet stalled at
     the worst median best `ρ` (`6.23`, `p0 = 283.6`, `p1 = 6.23`).

## 7. Traced cases (from `L0`, per prereg §6.5)

- **Success case (`AT6b L0 s3`, eval 38 vs parent 19):**
  - *Question probabilities:* `p1.Q1` (`throttle: 0.822, brake: 0.178`) → `throttle`; `p1.Q2.throttle` (`2: 0.507, 8: 0.165`)
    → `8`; `p1.Q5.throttle.8` (`3: 0.329`) → `3` (`[12.5, 18.75] s`); `p1.Q6.throttle` (`min: 0.324`) → `min`;
    `p1.Q7.throttle.8.3.min` (`lower: 0.500, higher: 0.500`) → `decrease` (`-1`).
  - *Edit & input change:* `δ = 0.2379` lowered throttle knot `x[2]` (`t = 16.67 s`) from `0.505` to `0.267`, moving
    `min(throttle, [12.5, 18.75])` from `42.60` to `19.77` (step ① passed). Because `x[1]` (`0.421` at `8.33 s`) became
    a local peak instead of an interior rising knot, PCHIP slope coupling *raised* throttle on `[0, 8] s` by `+2.07`
    mean (`+3.01` max).
  - *Margins & ρ:* `p0` (`rpm` margin) moved `106.68 → 73.85` (remained `> 0`); `p1` (`speed` margin) moved
    `+0.999 → -1.051` (speed at `8.0 s`: `49.00 → 51.05`; step ② passed); `ρ` moved `+0.999 → -1.051` (falsified, step ③
    passed).
- **Failure case (`AT6b L0 s1`, eval 13 vs parent 6):**
  - *Question probabilities:* `p0.Q1` (`throttle: 0.9485`) → `throttle`; `p0.Q2.throttle` (`8: 0.224`) → `8`;
    `p0.Q5.throttle.8` (`2: 0.171`) → `2` (`[6.25, 12.5] s`); `p0.Q6.throttle` (`min: 0.282`) → `min`;
    `p0.Q7.throttle.8.2.min` (`lower: 0.531, higher: 0.469`) → `increase` (`+1`, `preserve` wants `p0` higher).
  - *Edit & input change:* `δ = 0.2559` raised throttle knot `x[1]` (`t = 8.33 s`) from `0.274` to `0.530`, moving
    `min(throttle, [6.25, 12.5])` from `27.42` to `43.14` (step ① passed).
  - *Margins & ρ:* raising throttle violated `p1` (`+12.41 → -3.90`), **but** also spiked `rpm > 3000` so `p0` dropped
    `+454.49 → -116.24` (wrong direction for `preserve`; step ② failed). Because the antecedent was violated,
    `ρ = max(-p0, p1)` jumped from `+12.41` to `+116.24` (step ③ failed).

## 8. Note on section-7 prep (no MATLAB run)

Preliminary check on existing v2 call logs (`results/laya_v6/section7_prep/v2_fill_decisiveness.json`, read-only): on
`AT6b`/`AT6c`, `0` kept calls were truncated (`resplit` handled oversized chunks), and `W`-slot probabilities in `fill.XW`
averaged near-uniform (`p_top ≈ 0.22–0.34` over 5 options, vs `0.20` uniform). Section-7 `A/B/C/D` runs are not started.
