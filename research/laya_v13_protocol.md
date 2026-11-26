# Laya v13 Pre-Registered Protocol (`t524u` + `t522u` R4 Addendum)

**Commit rule:** This protocol is committed before running Stage 1, Stage 2, or R4, and MUST NOT be modified after runs begin.
**Scope & non-contamination rules:**
- Dev specs only: `AT6b`, `AT6c`. Held-out evaluation specs (`AT6a`, `AT6abc`, final-confirmation models) are strictly untouched.
- Earlier version docs and results (`v5`–`v12`) are untouched. `v9 Stage 2` remains on hold.
- Pre-check verified before protocol commit: all `20` `v9 OR-BEST` logs (`299` oracle steps, `528` parent rows, `4,732` valid candidate rows) contain complete `margins: {"p0": ..., "p1": ...}` with `0` missing entries.

---

## 1. Common Evaluation Protocol (Stages 1 & 2)

- **Dataset:** `299` parent steps (`172` `AT6b`, `127` `AT6c`) across `20` campaigns (`AT6b` seeds `1–10`, `AT6c` seeds `1–10`) from `v9 OR-BEST` (`results/laya_v9/lane*/*.oracle.jsonl` + `*.jsonl`), each step having `<= 16` valid candidate edits (`n_valid`, total `4,732` valid candidates) and logged true `rho`, `p0`, `p1`.
- **Rank metric:** Within each parent step, valid candidates are sorted by true `rho` ascending; ties receive average rank (`1..n_valid`). A router's top-1 choice (`top1_true_rank`) is evaluated by:
  1. Mean & median `top1_true_rank` (pooled, `AT6b`, `AT6c`).
  2. Top-1 hit rate (`top1_is_true_best`, achieving step `min_rho`).
  3. Top-3 hit rate (`top3_has_true_best`, top-3 ranked candidates contain a `min_rho` candidate).
  4. **Regret median** (and mean): `median(top1_rho - min_rho)`.
  5. **Parent-proximity split:** mean `top1_true_rank` for close parents (`parent_rho < 1`) vs far parents (`parent_rho >= 10`) (plus intermediate `1 <= parent_rho < 10` count/mean for completeness).
- **Baselines & reference lines:**
  - `U`: exact uniform expectation per step (`(n_valid + 1)/2` for rank; `n_best/n_valid` for top-1 hit; `1 - C(n_valid - n_best, min(3, n_valid)) / C(n_valid, min(3, n_valid))` for top-3 hit; `mean(rhos) - min_rho` for regret).
  - `L0`: reused verbatim from `v11` Part A (`results/laya_v11/part_a_summary.json`).
  - `GP (참고)`: Arm-A GP (`ConstantKernel * Matern(nu=2.5, ARD) + WhiteKernel`, `normalize_y=True`, `n_restarts_optimizer=2`, identical to `experiments/sf/methods_v2.py`) fitted **only** on valid rows in the campaign's budget log (`*.jsonl`) with `eval_idx < step.eval_idx` (zero out-of-budget `.oracle.jsonl` evaluations included), ranking the `n_valid` candidates by **posterior mean `mu` ascending** (deterministic tie-break).
  - `Oracle = 1` (exact step minimum).
- **Hypothesis tests:**
  - **Primary test (campaign-level):** For each campaign, compute mean `top1_true_rank` and mean `U` expected rank over that campaign's steps; run a two-sided paired sign test (`binomtest`, ties excluded) across campaigns (`N=20` in Stage 1; `N=10` in Stage 2 scoring seeds `6–10`).
  - **Secondary test (step-level):** Two-sided paired sign test across steps (`299` in Stage 1; seed `6–10` steps in Stage 2).
- **Common pass criterion (all routers R1, R2, R3, R4):**
  - Pooled mean `top1_true_rank <= 4.0` (verified on both step-mean and campaign-mean; failure of either fails) **AND** campaign-level two-sided sign test `p < 0.05` with router `< U`.

---

## 2. Stage 1: Question & State-Wording Fixes Only (No Training, Base `L0`)

Uses base `L0` (`convaiinnovations/laya/multilingual`), identical `L4` encoding, identical order-symmetrized pairwise `choice` split-scoring and SHA-256 tie-breaking (`v11_partA_tie|{step_id}` or `v13_tie|{router}|{step_id}`), changing only state/question inputs:
- **Question wording (unified for R1, R2, R3):**
  `"From this PARENT, which edit lowers the overall margin (rho) the most?"`
- **Appended `PARENT RESULT` line (zero-truncation precision rule):**
  - Pre-run tokenizer check on `L0` (`max_len=1024`, `head_max_len=256`, all `70,260` ordered pairs) showed the 2-decimal example string from `t524u` causes truncation (`3,000` truncated pairs in `R1`, `70,260` in `R2`, `max_seq > 1024`).
  - Reducing numeric precision on the added line to integer rounding (`0` decimals) yields **0 truncations across all 70,260 pairs** for both `R1` (`max_state=917`, `max_head=74`, `max_seq=992/1024`) and `R2` (`max_state=947`, `max_head=74`, `max_seq=1022/1024`), `0` option collapse, `0` cap48:
    - `R1` & `R2` exact line appended after `\nPARENT (delta=...)`:
      `\nPARENT RESULT: rho={rho:.0f}; RPM p0={p0:+.0f} max={max_rpm:.0f}; speed p1={p1:+.0f} max={max_spd:.0f}`
      where `max_rpm = 3000 - p0` (`[0,30]s`) and `max_spd = vmax - p1` (`vmax=50` on `[0,8]s` for `AT6b`, `vmax=65` on `[0,20]s` for `AT6c`).
- **`R1` (state result added):** `L4` state + `\nPARENT (...)` + `\nPARENT RESULT: ...`.
- **`R2` (state result + natural-language spec):** `R1` state with the `SPEC:` STL formula replaced by the equivalent natural-language spec:
  - `AT6b`: `"SPEC: If RPM stays below 3000 for the first 30 s, speed must stay below 50 for the first 8 s. A counterexample keeps RPM below 3000 for 30 s AND reaches speed 50 or more within 8 s."`
  - `AT6c`: `"SPEC: If RPM stays below 3000 for the first 30 s, speed must stay below 65 for the first 20 s. A counterexample keeps RPM below 3000 for 30 s AND reaches speed 65 or more within 20 s."`
- **Truncation requirement:** `n_truncated = 0`, `n_option_collapsed = 0`, `n_option_capped_48 = 0` verified before scoring; abort if violated.
- **Stage 1 transition rule:** Any router in `{R1, R2}` passing the Section 1 criterion becomes a Stage 3 candidate. Stage 2 runs regardless of Stage 1 outcome.

---

## 3. Stage 2: Supervised Oracle Training (`R3`) + Offline Ridge Router (`R4`)

### 3.1 `R3` (Fine-tuned Laya on Oracle Pairs)
- **Training data:** From `seed 1–5` (`AT6b` + `AT6c`), all valid candidate pairs `(i, j)` per step with `|rho_i - rho_j| >= 0.01`, formatted identically to `R2` (`0` truncations), both orders `(A=i, B=j -> "A" if rho_i < rho_j else "B")` and `(A=j, B=i -> ...)`.
- **Split:** Campaign-seed split (`seed 1–5` train, `seed 6–10` score; `10` scoring campaigns across `AT6b` + `AT6c`). Zero campaign overlap between train and score.
- **Model & hyperparameters (matching `S1` `pc_s1_train.py`):**
  - Base checkpoint: `convaiinnovations/laya/multilingual` (`L0`).
  - `epochs=4`, `micro_batch=4`, `grad_accum=8` (effective batch 32; `2 x 16` fallback only on VRAM spill), `gradient_checkpointing=True`, package default LR/loss/seed, `calib_frac=0.0` with pair-preserving 2-row block shuffle (`PairRandom`, preventing opposite-order pair leakage across batches/calib).
- **Auxiliary cross-spec checks:** Train on `AT6b` (seeds `1–10`) -> score on `AT6c` (seeds `1–10`, `10` campaigns), and train on `AT6c` (seeds `1–10`) -> score on `AT6b` (seeds `1–10`, `10` campaigns), evaluated with identical metrics.
- **Metrics:** All Section 1 metrics on scoring `seed 6–10` (`10` campaigns) plus pairwise accuracy (both raw ordered pairs and symmetrized pairs).

### 3.2 `R4` (Offline Bayesian Ridge Router — `t522u` Addendum)
- **Models:** Two `sklearn.linear_model.BayesianRidge(fit_intercept=True)` models:
  - `M_p0`: predicts `dp0 = p0_cand - p0_parent`.
  - `M_p1`: predicts `dp1 = p1_cand - p1_parent`.
  - Predicted robustness: `rho_hat = max(-(p0_parent + dp0_hat), p1_parent + dp1_hat)`.
  - Rank 1 = candidate with lowest `rho_hat` (deterministic SHA-256 tie-break).
- **20 features per candidate:**
  - Pedal one-hot: `is_throttle`, `is_brake` (2)
  - Scale: `scale` (`1/2/4/8`) (1)
  - Window start/end: `t_start`, `t_end` (2)
  - Statistic one-hot (`E2.candidates`): `is_stat_mean`, `is_stat_slope` (2)
  - Direction: `direction` (`+1` / `-1`) (1)
  - Magnitude: `delta` (1)
  - Parent state: `parent_rho`, `parent_p0`, `parent_p1`, `parent_max_speed` (`vmax - parent_p1`: `[0,8]s` for `AT6b`, `[0,20]s` for `AT6c`, matching `R1`/`R2` and `R4-online`), `parent_max_rpm` (`3000 - parent_p0`) (5)
  - Interactions `pedal x (rho, p0, p1)`: `is_throttle * (rho, p0, p1)` and `is_brake * (rho, p0, p1)` (6)
- **Standardization:** Mean and standard deviation (`StandardScaler`) fitted **strictly on the train split** (columns with `std == 0` kept at scale `1.0`).
- **Splits & comparison:**
  - Main split: `seed 1–5` train -> `seed 6–10` score (`AT6b` + `AT6c`, `10` campaigns), evaluated with identical Section 1 metrics and pass criterion (`mean rank <= 4.0` and campaign `p < 0.05`).
  - Cross-spec auxiliary checks: `AT6b (seeds 1–10) -> AT6c (seeds 1–10)` and `AT6c (seeds 1–10) -> AT6b (seeds 1–10)` (`10` campaigns each).
  - **`R3` vs `R4` comparison:** Campaign-level paired two-sided sign test on `seed 6–10` (`10` campaigns) comparing `R3` vs `R4` campaign mean top-1 true rank.
  - **Prior extraction for `R4-online`:** Record `(lambda_0, alpha_0)` and `(lambda_1, alpha_1)` from the `seed 1–5` trained `R4` models (`prior_var = 1 / lambda_`, `noise_var = 1 / alpha_`).

---

## 4. Stage 3: Online Evaluation (Seeds `11–20`, `AT6b` & `AT6c`)

Per `t522u`, **Stage 3 ALWAYS runs** regardless of Stage 1–2 outcomes (because `R4-online` is always tested alongside `U` and `A`; arm `R` is included **only if** at least one router in `{R1, R2, R3, R4}` passed Stage 1 or Stage 2).

- **Seeds & Specs:** New seeds `11–20` on `AT6b` and `AT6c` (`20` campaigns/arm; zero overlap with `v9` seeds `1–10`). Budget `100` evals/campaign, stopping on first `rho < 0` (`TTFF = 101` if not falsified).
- **Arms (all run fresh on PC MATLAB):**
  1. `U`: `Sobol-12` init (`methods_v2.init_design(10, seed)`, `9100+seed`) -> each step (`eval_idx = 13..100`): select parent in round-robin `(step - 1) % nb` over the current `<= 4` lowest-`rho` valid points (`np.argsort(y_tr)[:4]`, matching `v6`'s `N_BASES=4` pool), generate `v7` `16` edit candidates (`E2.candidates(spec)`, shared `delta ~ U(0.1, 0.3)` via `SeedSequence([13200, s_idx, seed, step])`), drop ineffective (`not chk["effective"]`) and duplicates against `seen` (Sobol fallback `13400+seed` if `0` valid non-dup edits remain), pick **1** edit uniformly at random (`SeedSequence([13300, s_idx, seed, step])`) and simulate (budget 1).
  2. `A`: Standard `Sobol-12` init -> `methods_v2` GP (`Sobol192 + Extreme64 + TR256`, `Matern-5/2 ARD`, `LCB beta=2`, Kriging believer batch 12).
  3. `R4-online`: Same `Sobol-12 -> v6 parent -> v7 16-candidate` loop as `U` (no GP), choosing 1 candidate per step by **Thompson sampling** over two online Bayesian linear regression models (`dp0`, `dp1`) updated **exclusively** on `(phi_obs, dp_obs)` collected from this campaign's own executed edits (no offline weights):
     - Online feature standardization (zero offline data): on each step, fit mean/std on `vstack([X_obs_raw, X_cands_raw])` (zero-std cols scaled by `1.0`, centering constant features to `0`), append bias `1.0`.
     - Fixed prior mean `0`, fixed prior precision `lambda_r4` and noise precision `alpha_r4` from Stage 2 `R4` (`seed 1–5` train):
       `Sigma_post = inv(lambda_r4 * I + alpha_r4 * X_obs^T X_obs)`, `mu_post = alpha_r4 * Sigma_post @ X_obs^T y_obs` (for `n_obs = 0`, `mu_post = 0`, `Sigma_post = (1/lambda_r4) * I`).
     - Draw `w0 ~ N(mu_post_0, Sigma_post_0)` and `w1 ~ N(mu_post_1, Sigma_post_1)` via `SeedSequence([13500, s_idx, seed, step])`, score `rho_hat = max(-(p0_parent + phi @ w0), p1_parent + phi @ w1)`, simulate `argmin rho_hat`.
  4. `R` (included **only if** >= 1 router passed Stages 1–2): Same `Sobol-12 -> v6 parent -> v7 16-candidate` loop as `U`, choosing rank-1 candidate from the passing router with lowest scoring-split mean rank (if `R3` won, retrained on all `v9` seeds `1–10` before Stage 3).
- **Primary comparisons & Holm-Bonferroni correction (paired sign tests on censored@101 TTFF, ties dropped):**
  - **If `R` exists (4 primaries, Holm across all 4):**
    1. `R vs U`: `R` faster (`p_Holm < 0.05`) -> `"고친 라우팅이 무작위 편집보다 낫다"`
    2. `R vs A`: `R` faster (`p_Holm < 0.05`) and `FR(R) >= FR(A)` -> `"라우팅이 GP를 대체할 수 있다"`
    3. `R4-online vs U`: `R4-online` faster (`p_Holm < 0.05`) -> `"릿지 라우팅이 무작위 편집보다 낫다"`
    4. `R4-online vs A`: `R4-online` faster (`p_Holm < 0.05`) and `FR(R4-online) >= FR(A)` -> `"릿지 라우팅이 GP를 대체할 수 있다"`
  - **If no router passed Stages 1–2 (2 primaries, Holm across both):**
    1. `R4-online vs U`: `R4-online` faster (`p_Holm < 0.05`) -> `"릿지 라우팅이 무작위 편집보다 낫다"` (else 무작위 편집 대비 우위 미확인)
    2. `R4-online vs A`: `R4-online` faster (`p_Holm < 0.05`) and `FR(R4-online) >= FR(A)` -> `"릿지 라우팅이 GP를 대체할 수 있다"` (else GP 대체 불가)
  - Note if `R` does not exist: also record the Stage 1–2 conclusion `"지금 정보로는 Laya 라우팅으로 편집 효과를 맞힐 수 없다"`.
- **Reference-only display (no rerun):** `v9` oracle (`seed 1–10`), `LLM-Falsifier` rerun medians (`AT6b 4, AT6c 5`).

---

## 5. Cost Cap & Reporting Format

- **Cost caps:**
  - Stages 1 & 2: `0` MATLAB sims. Stage 1: `~70,260` Laya pairs × 2 (`R1`, `R2`). Stage 2: `~35k` pairs × 2 orders (`R3` main + 2 cross-spec) + CPU `R4` & `GP (참고)`.
  - Stage 3: max `80` campaigns × `100` = `8,000` MATLAB sims (or `6,000` if 3 arms). Stop & report before running if projected Stage 3 cost > `1.5×`.
- **Report structure (`research/laya_v13_results.md`, logs under `results/laya_v13/`):**
  - After Stages 1–2 (including `R4`) and after Stage 3, report in order: **`현재 위치 → 판정 → 표 → 해석 → 사례 → 비용`**.
  - Stages 1–2 table includes one row each for: **`U`, `L0`, `GP (참고)`, `R1`, `R2`, `R3`, `R4`, `Oracle`**.
  - Case studies: 1 parent where router matched oracle's best edit, 1 parent where router missed badly.
