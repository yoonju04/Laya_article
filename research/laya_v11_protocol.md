# laya v11 — Part A (v9 Parent Edit Routing), Part B (Oracle-Start + OR-BEST Upper Bound), and Part C (Start-Point Comparison)

**Date:** 2026-11-25 15:45 PST (`America/Los_Angeles`)
**Status:** Pre-registered protocol. Committed **before** Part A scoring, **before** Part B MATLAB runs, and **before** Part C scoring/MATLAB runs.
**Scope:** Dev specs **`AT6b`** and **`AT6c`** only (`AT6a`, `AT6abc`, and reserved confirmation models strictly refused). All `v5`–`v10` files and results (including `v9` Stage 2, which stays **ON HOLD**) remain completely untouched.

---

## Original User Directives (`t508u` verbatim + `t507u` note)

> **Transparency note:** In this subagent's available context/transcript, only user message `t508u` (`pt508u`) was directly provided verbatim; `t507u` was not present in the subagent transcript, so its pre-registered Part B criterion (`median <= 5 => count-competitive (횟수 경쟁 가능)`) is recorded in the Implementation Notes below exactly as relayed in the delegated brief.

### `t508u` (verbatim)

시작점 실험은 진행하되 "메뉴 무작위 1개"와 "JOINT 상위 3개" 팔을 추가해 주세요. 편집 방식은 모든 팔에서 같게요. 그 전에 먼저, v9 오라클 기록의 부모마다 JOINT 방식 질문("지금 부모 상태에서 사양 전체를 위반하려면 이 16개 편집 중 무엇이 좋은가")으로 후보 16개를 채점해서, 1위 후보의 실제 평균 순위를 균등(8.5)과 비교해 주세요. MATLAB 없이 기존 기록만 써서 해 주시고, 질문 형식과 판정 기준은 채점 전에 커밋해 주세요. v9 2단계는 계속 보류해 주세요

---

## Implementation Notes (Pre-Registered Operational Specification)

All three parts execute sequentially in order (`Part A` -> `Part B` -> `Part C`), each gated on its pre-committed rules.

### Part A — Base `L0` `LAYA-JOINT` Edit Routing on `v9` `OR-BEST` Parents (Zero MATLAB)

1. **Source records (no new simulations):**
   - All `299` parent edit steps logged in `results/laya_v9/lane*/*.oracle.jsonl` (`172` steps from `AT6b` seeds `1–10`; `127` steps from `AT6c` seeds `1–10`), paired with each parent's input vector `x` from the corresponding `results/laya_v9/lane*/*.jsonl` (`eval_idx == parent_eval_idx`).
   - Across the `299` steps, `272` steps have `n_valid = 16` simulated candidates and `27` steps have `n_valid in {13, 14, 15}` (mean `15.85`; `0` invalid runs; uneditable/duplicate candidates are pre-filtered mechanically via `check_edit` + `ev.cache` without reading any `rho`, identical to `direct_edit.py` and `oracle_v9.py`).
2. **Independence rule (zero outcome leakage):**
   - No `robustness`, `rho`, `margins`, `violation`, or `chosen_rho` ever enters `part_a_parents.json` or any Laya prompt.
3. **Prompt format & order-symmetrized pairwise split-scoring:**
   - **Shared state (`L4` + parent control points):** identical `v10` `SPEC` header + `encode.encode(..., level=4, rename="keep", number_sig=4)` (`807–808` tokens), appended with:
     `\nPARENT (delta=<delta:.3f>): T <t0> ... <t6>; B <b0> <b1> <b2>`
     in physical units (`throttle` in `[0.0, 100.0]`, `brake` in `[0.0, 325.0]`, 1 decimal place).
   - **Question (`LAYA-JOINT`):**
     `"From the current PARENT trajectory above, which candidate edit is most likely to violate the whole SPEC?"`
   - **Candidate option description:**
     `"<increase|decrease> <signal> <statistic> over [<a:g>,<b:g>]s (delta=<delta:.3f>)"`
   - **Split-scoring:** Because `16` edit descriptions + `L4` + parent exceed `max_len = 1024` and `head_max_len = 256` (`tokens_per_option` capping), all unordered valid candidate pairs `{i, j}` on each parent are scored in both slot orders `(A=i, B=j)` and `(A=j, B=i)` using `convaiinnovations/laya` (`multilingual`, `L0`, `HF_HUB_OFFLINE=1`). Tokenization audit verifies **`n_truncated = 0`**, `n_option_collapsed = 0`, `n_option_capped_48 = 0` across every single pair.
   - **Ranking & tie-break:** Symmetrized win-rate $s(i) = \frac{1}{n_{\text{valid}}-1}\sum_{j \neq i} \frac{1}{2}(P(A \mid i, j) + P(B \mid j, i))$; ties broken by deterministic seeded key `sha256("v11_partA_tie|" + step_id)`.
4. **Evaluation metrics & pre-committed Part A verdict rule:**
   - True rank among valid simulated candidates is 1-based by lowest logged `robustness` (`average` rank on exact `rho` ties; 3/299 steps have tied min `rho`).
   - Report per spec (`AT6b`, `AT6c`) and pooled:
     1. Mean true rank of Laya's top-1 pick vs exact uniform expectation (`8.500` on the `272` full-16 steps; per-step `(n_valid + 1)/2` mean `8.426` across all `299` steps — both reported);
     2. Per-step two-sided sign test (`Laya top-1 true rank < E_unif` vs `> E_unif`, excluding exact ties; and `Laya top-1 true rank < 8.5` on full-16 steps);
     3. Hit rates: `top-1 == true best` (min `rho` in the step) and `top-3` contains `true best`.
   - **Pre-committed verdict rule:**
     `pooled mean true rank of Laya top-1 <= 6.5 AND two-sided sign test p < 0.05 (favoring Laya < uniform) => "JOINT edit routing useful"`, else `"JOINT edit routing not useful"`.

---

### Part B — Upper Bound: `ORACLE-START` + `v9` `OR-BEST` Oracle Editing (Seeds `1–10`)

1. **Menus `m1..m10` (pre-registered before any Part B simulation):**
   - `AT6b` & `AT6c`, seeds `1..10` (`20` campaigns; seed `s` uses menu `m_s`).
   - Seeds `1..5` reuse exact `v10` menus `m1..m5` (`AT6b`: `10101–10105`, `AT6c`: `10201–10205`) and their deterministic `v10` MATLAB results (counting `16` real menu sims each, marked reused from `v10`).
   - Seeds `6..10` generate `m6..m10` using the **identical `v10` `4 x 4` stratified rule** with pre-fixed seeds (`AT6b`: `10106–10110`; `AT6c`: `10206–10210`), verified for post-interpolation uniqueness and committed **before** any simulation.
2. **Procedure (`BUDGET = 100`):**
   - Evaluate all `16` candidates of `m_s` (real menu cost = `16` sims/seed, reported separately from budget).
   - Pick the candidate with lowest actual `rho` (`ORACLE-START`, seeded tie-break `STREAM_TIE = 9810`) and enter it as `eval_idx = 1` (`budget = 1`). If `rho < 0`, stop immediately at `TTFF = 1` (`0` oracle edit steps).
   - Otherwise run `v9` `OR-BEST` oracle editing (`ROUND = 12, N_BASES = 4, DELTA = (0.1, 0.3)`, `E2.candidates`, `STREAM_PAR = 9630, STREAM_MAG = 9620, STREAM_TIE = 9810, FB = 9640`) until first `rho < 0` or `budget = 100` (censor at `101` if un-falsified).
3. **Pre-committed Part B verdict rule (`t507u`):**
   - **`pooled median TTFF <= 5 => "count-competitive (횟수 경쟁 가능)"`**, else `"not count-competitive"`.
   - Report median, mean (censored at `101` and success-only), per-seed TTFF, menu oracle sims (`16` × `20` = `320`, noting `160` reused from `v10`), and post-start oracle editing sims separately.

---

### Part C — Start-Point Experiment with Identical `v6` Uniform Direct-Edit Editor (Seeds `1–10`)

1. **Common editor across all 4 arms:**
   - Exact `v6` GP-free direct-edit editor (`experiments/laya_v6/direct_edit.py`: `DirectRouter(spec, UNIFORM_table)`, `ROUND = 12, N_BASES = 4, DELTA = (0.1, 0.3), MAX_TRIES = 5`, `BUDGET = 100`, stop at first `rho < 0`, censor at `101`), with identical CRN streams per seed (`COND = 9610, MAG = 9620, PAR = 9630, FB = 9640`).
2. **Arms (`AT6b` & `AT6c`, seeds `1–10`, menus `m1..m10`):**
   - **`SOBOL-12`:** `12` Sobol init points (`M2.init_design(d, seed)`, `9100 + seed`) + `v6` `U` editor. Verified identical to existing `results/laya_v6/direct_edit/lane*/AT6*_U_s*.jsonl` logs and **reused without rerunning**.
   - **`RAND-1`:** `1` uniformly random candidate from `m_s` drawn via `np.random.default_rng(SeedSequence([11100, 0 if spec=='AT6b' else 1, seed]))` (`eval_idx = 1`) + `v6` `U` editor (`eval_idx = 2..100`).
   - **`JOINT-1`:** `LAYA-JOINT` rank-1 candidate from `m_s` (`v10` rankings for `m1..m5`; `L0` rankings for `m6..m10` scored and committed **before** any MATLAB simulation on `m6..m10`), `eval_idx = 1` + `v6` `U` editor (`eval_idx = 2..100`).
   - **`JOINT-3`:** `LAYA-JOINT` top-3 candidates from `m_s` tried sequentially (`eval_idx = 1, 2, 3`, stopping immediately if any falsifies) + `v6` `U` editor (`eval_idx = 4..100`).
3. **Pre-committed Part C comparisons (exploratory):**
   - **Primary:** `JOINT-1` vs `SOBOL-12` and `JOINT-1` vs `RAND-1` (two-sided paired sign test on `TTFF` censored at `101` across `20` campaigns; success counts `/20` pooled and `/10` per spec).
   - **Secondary:** `JOINT-3` vs `JOINT-1` (paired sign test on `TTFF` censored at `101`, success counts).
