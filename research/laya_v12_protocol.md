# Laya v12 Protocol — Pre-Registered Start-Point + GP and Edit-Menu Experiment

Committed **before** any v12 simulation run. This file MUST NOT be edited after runs begin.
Pre-registered spec-selection companion: `research/eval_spec_selection.md` (`df89e44`).

---

## 0. Rules
- Previous versions' documents and results (`v5`–`v11`) are preserved untouched.
- **Forbidden specs/models:** `AT6a`, `AT6abc`, and final-confirmation models are NEVER opened or run.
- **v9 Stage 2:** Remains ON HOLD (not run).
- **PC power:** PC (`DESKTOP-S045UOP`) is on AC power; check GPU/RAM before launching; never kill MATLAB or others' processes; use `.done` checkpoints for resumability.
- **New paths only:** `research/laya_v12_*`, `experiments/laya_v12/`, `results/laya_v12/`.

## 1. Research Questions
When starting from Laya-selected start points and refining with GP using observed simulation outcomes:
1. **(B vs A)** Does starting with Laya's top-3 points + GP falsify faster than standard Sobol-12 + GP?
2. **(B vs C)** If there is an effect, is it due to Laya's selection rather than the stratified 16-candidate menu itself?
3. **(D vs B)** Does adding a 64-candidate uniform edit menu (no Laya probabilities) to the GP candidate pool each round make falsification even faster?

## 2. Fixed Setup
- **Specs & Seeds:** Dev specs `AT6b`, `AT6c`; seeds `1–10` per spec (`20` campaigns per arm).
- **Simulator & Evaluator:** Identical to `v5`/`v6`/`v9`/`v11` (`arch_sim_i1`, discrete-time STL robustness on `0.01s` grid, `M1.Evaluator`). Budget `100` evaluations per campaign, stop immediately at first `rho < 0`, censor non-falsifying campaigns at `TTFF = 101`.
- **Budget accounting:** Start evaluations count toward the `100` budget (`eval_idx = 1..3` for B/C/D; `1..12` for A). Laya inference time is NOT counted against budget and is reported separately.
- **GP Configuration (identical to Arm A `v5 B1_gp`):**
  - Base candidate pool per round: `Sobol 192` (`SeedSequence` / `qmc.Sobol(10, scramble=True, seed=9200+1000*seed+rnd)`) + `extreme 64` (`default_rng(9400+1000*seed+rnd)`) + `trust-region 256` (`default_rng(9300+1000*seed+rnd)`, uniform box `L=0.2` around current lowest-`rho` valid point), excluding all previously evaluated points (`seen`).
  - Surrogate: `sklearn` `GaussianProcessRegressor` with `ConstantKernel * Matern(nu=2.5, ARD) + WhiteKernel`, `normalize_y=True`, `n_restarts_optimizer=2`, `random_state=seed`.
  - Acquisition & Batch: `LCB` with `beta = 2.0`, Kriging believer batch of `12` (`BATCH = 12`).
- **Start Menus & JOINT Rankings:**
  - Exact same `16`-candidate menus `m1..m10` and `seed -> menu_s` mapping (`results/laya_v11/menus_m1_m10.json`) and pre-computed base `L0` (`convaiinnovations/laya/multilingual`) `JOINT` rankings (`results/laya_v11/part_c_pre_matlab.json`) from v11 Part C. **Laya is NOT re-run.**
  - Deterministic start-point MATLAB results `(spec, traj_sha256)` are reused from `results/laya_v10/matlab_results.json` (`m1..m5`) and `results/laya_v11/m6_m10_matlab_results.json` (`m6..m10`), counting `1` budget evaluation per evaluated start candidate (`0` unchosen menu candidates simulated).

## 3. Experimental Arms & Implementation Details

| Arm | Start (Budget) | Per-Round Candidate Pool | Surrogate | Run Status |
| --- | --- | --- | --- | --- |
| **A** | `Sobol-12` (`1..12`, seed `9100+seed`) | `Sobol 192 + Extreme 64 + TR 256` | `M2` GP | **Reused** from `results/laya_v5/arch_ab/main/{AT6b,AT6c}/*_A_s{1..10}.jsonl` (verified identical to `v2 B1_gp`) |
| **B** | `JOINT-3` (`1..3`, top-3 from `part_c_pre_matlab.json`) | `Sobol 192 + Extreme 64 + TR 256` | `M2` GP | **New** (`20` campaigns) |
| **C** | `RAND-3` (`1..3`, uniform 3 without replacement from `m_s`) | `Sobol 192 + Extreme 64 + TR 256` | `M2` GP | **New** (`20` campaigns) |
| **D** | `JOINT-3` (`1..3`, top-3 from `part_c_pre_matlab.json`) | `Sobol 192 + Extreme 64 + TR 256` **+ up to 64 `edit_menu` candidates** | `M2` GP | **New** (`20` campaigns) |

### Pre-Committed Implementation Details
1. **`RAND-3` Seed Scheme (Arm C):**
   - For `(spec, seed)` with `s_idx = 0 if spec == "AT6b" else 1`, draw `3` distinct indices from `{0..15}` without replacement via:
     `np.random.default_rng(np.random.SeedSequence([12100, s_idx, seed])).choice(16, size=3, replace=False)`.
   - Pre-generated and committed in `results/laya_v12/rand3_pre.json` before any Arm C run.
2. **Arm D 64-Candidate Edit Menu Construction (`edit_menu`):**
   - Parents: up to `N_PARENTS = 4` valid evaluated points so far with lowest actual `robustness` (`np.argsort(y_tr)[:4]`, ordered best-first `parent_rank = 0..min(3, n_valid-1)`). In round 1 (`n_valid = 3`), there are `3` parents (`<= 48` candidates); from round 2 onward (`n_valid >= 15`), `4` parents (`<= 64` candidates).
   - Edits per parent: exact `v7` exp-2 candidate generator `experiments.laya_v7.exp2_candidates.candidates(spec)` (`16` edits = `2 signals x 4 cells x 2 directions`), uniform (no Laya probabilities).
   - Step magnitude `delta`: per `(spec, seed, rnd, parent_rank)`, one `delta ~ U(0.1, 0.3)` (`DE.DELTA`) drawn via `np.random.default_rng(np.random.SeedSequence([12200, 0 if spec == "AT6b" else 1, seed, rnd, parent_rank])).uniform(0.1, 0.3)`, shared across all `16` edits of that parent (matching `v7` exp-2's shared per-parent `delta`).
   - Validity & deduplication: apply `apply_edit` + `check_edit`; drop ineffective edits (`not chk["effective"]`, no refill); drop any candidate whose rounded key `np.round(np.clip(u, 0, 1), 12).tobytes()` is already in `seen` (evaluated) or already in the current round's base pool `(C_base)` or earlier `edit_menu` entries (`seen_c`).
   - Pool integration & source tagging: append kept `(C_edit, ["edit_menu"] * len(C_edit))` to `(C_base, src_base)` to form `C_all` passed to `M2.select_gp`. Every evaluation logs `cand_source` in `{"joint_start", "rand_start", "sobol", "extreme", "local", "edit_menu"}`, plus `edit_meta` when `cand_source == "edit_menu"`.
3. **Reference-Only Baselines (Not Re-Run):**
   - `v11` Part C `JOINT-3` (`13/20`, median `71.0`, mean `59.80`) and `SOBOL-12` (`11/20`, median `92.0`, mean `76.85`).
   - `v11` Part B `OR-BEST` oracle upper bound (pooled median `3.0`: `AT6b` `8.5`, `AT6c` `2.5`).
   - `v2` `B3_llmfals` (`AT6b` median `4.0`, `AT6c` median `5.0`).

## 4. Metrics & Diagnostics
- Success count `/20` (`/10` per spec).
- TTFF mean and median (censored at `101`, plus success-only separately).
- Per-seed paired comparisons (`faster / slower / tied`, two-sided sign test `p` dropping ties).
- Diagnostics:
  - True rank (`1–16` by actual menu `robustness`) of the 3 chosen start points in `B`/`D` (`JOINT-3`) vs `C` (`RAND-3`).
  - GP candidate source shares (`sobol`, `extreme`, `local`, `edit_menu`) across post-start picks.
  - Round of first counterexample (`0` = start, `1+` = GP round) and source of first counterexample.
- Case studies: `1` success case + `1` failure case.
- Cost: new simulations count, MATLAB sim time (`sim_s`), Laya inference time (reused from v10/v11, `0s` new), GP compute time (`acq_s`).

## 5. Pre-Committed Verdict Rules (Holm Correction Over 3 Primary Comparisons)
For the `3` primary paired comparisons (two-sided paired sign test on per-seed TTFF censored at `101`, dropping ties), apply **Holm-Bonferroni step-down correction** across the `3` raw p-values ($p_{(1)} \le p_{(2)} \le p_{(3)}$, adjusted $\tilde{p}_{(k)} = \max_{j \le k} \min(1, (4-j) p_{(j)})$):
1. **Primary 1 (`B` vs `A`):** If `B` is faster (`wins_B > wins_A`), `p_Holm < 0.05`, AND `FR(B) >= FR(A)` -> **`"Laya 시작 + GP가 기존 GP보다 빠름"`**, else not supported.
2. **Primary 2 (`B` vs `C`):** If `B` is faster (`wins_B > wins_C`) AND `p_Holm < 0.05` -> **`"효과가 Laya 선택 덕"`**, else **`"메뉴 효과와 구분 불가"`**.
3. **Primary 3 (`D` vs `B`):** If `D` is faster (`wins_D > wins_B`) AND `p_Holm < 0.05` -> **`"편집 메뉴를 GP에 주면 더 빨라짐"`**, else not supported.

All other comparisons (`D vs A`, `B vs v11 JOINT-3`, etc.) are **exploratory only**. Even if any primary verdict is positive on `AT6b`/`AT6c`, confirmatory claims require a separate protocol on unseen confirmation specs (`AT6a`, `AT6abc`, etc.) with fresh seeds `1–30`.

## 6. Cost Cap
- Maximum new simulations: `60` campaigns `x 100 = 6,000` sims (expected ~30 min across 4 PC lanes).
- Stop and report if projected cost exceeds `1.5x` (`> 9,000` sims or `> 45` min active sim time).

## 7. Report Format
`research/laya_v12_results.md` follows: `현재 위치 → 판정 → 표 → 해석 → 사례 (1 success, 1 failure) → 비용`.
