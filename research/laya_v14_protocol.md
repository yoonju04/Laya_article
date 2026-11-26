# Laya v14 Pre-Registered Protocol — crisis-time information for edit routing (`t530u`)

**Goal:** "위기 시각 정보로 라우터가 편집을 더 잘 고르게 만들기" — make routers choose edits better by giving them the parent's crisis-time information.

**Commit rule:** This file is committed before any v14 scoring (R5, R6, R2-short) and is never edited afterward. Any deviation found later is recorded in `research/laya_v14_results.md`, not here.

---

## 0. Rules and order

- v13 documents and results are untouched (`research/laya_v13_*`, `results/laya_v13/*`). v14 writes only to new paths: `experiments/laya_v14/`, `results/laya_v14/`, `research/laya_v14_*`.
- Evaluation specs (`AT6a`, `AT6abc`, final-confirmation models) are never used. Only the dev specs `AT6b`, `AT6c` appear.
- v13 has priority. GPU work (R6, R2-short scoring) starts only after the v13 GPU work (R3 training and scoring, R1/R2 seed 1–5 scoring) has finished. CPU work (features, parent re-simulation if needed, R5 training and scoring, tokenizer-only prompt checks) may run immediately.
- v14 proceeds regardless of the v13 R3 result.
- Local commits only. No push.

## 1. Background

In v13, R1 (adding one line of parent result numbers to the prompt) had almost no effect, while R2 (rewriting the STL spec as English sentences) clearly raised the top-1 hit rate. The current routers do not know whether an edit's interval lies before the moment at which each condition was most at risk. v14 gives this crisis-time information to the ridge router as numbers (R5) and to Laya as sentences (R6), with an R2-short control that isolates the effect of the shorter model summary.

## 2. Data

- Same steps as v13 (`experiments/laya_v13/data_v13.py`, `results/laya_v13/v9_oracle_dataset.json`): 299 parent steps from the v9 OR-BEST records (172 AT6b, 127 AT6c; 18 campaigns with steps; seeds 6–10 = 120 steps in 9 campaigns), ≤16 valid candidates per parent (4,732 total), each with the logged true ρ, p0, p1.
  Margin conventions (as logged): `p0 = min_{t∈[0,30]} (3000 − RPM(t))`, `p1 = min_{t∈[0,T]} (vmax − speed(t))` with `(T, vmax) = (8, 50)` for AT6b and `(20, 65)` for AT6c, and `ρ = max(−p0, p1)` on the 0.01 s grid.
- **Parent output trajectories (speed, RPM, gear).** The v9 records store `*.traces.npz` only at 0.1 s (every 10th sample of the 0.01 s grid). Pre-check before this commit (no candidate outcome used): recomputing parent margins from these 0.1 s traces reproduces `p1` (max |err| 0.0011) but **not `p0`** (max |err| 81 RPM, median 6; RPM peaks during shifts fall between 0.1 s samples). Because the crisis time and margin for the RPM check must match the logged `p0`, the stored traces are treated as insufficient and **the parent inputs are re-simulated** in MATLAB (PC, `TraceSUT`-identical path: `arch.input_table` → `arch_sim_i1` → `direct_edit._grid` 0.01 s lin/zoh). Only the 121 distinct parent inputs behind the 299 steps are simulated (≤ 299 cap). Verification: re-simulated ρ, p0, p1 must match the record (|err| ≤ 1e-6·max(1,|value|)); count, wall time and any mismatches are reported. A mismatch is reported, not silently fixed.
- **Actual change interval of a candidate (no simulation).** The candidate input is reconstructed deterministically (`router_arch.apply_edit(spec, parent_u, E2.candidates(spec)[cand], delta)` clipped to [0,1]). Parent and candidate final input tables (`arch.input_table`, PCHIP, 0.05 s grid) are compared per signal; the actual change interval of the edited signal is `[first, last]` of the grid times where `|Δ| > 1%` of that signal's physical range (throttle 1.0, brake 3.25). If no sample exceeds 1%, the interval is empty (relation category `none` for both conditions).

## 3. Crisis-time features (code, deterministic, unit-tested)

Per parent, per condition c ∈ {p0: RPM < 3000 over [0,30]; p1: speed < vmax over [0,T]} (AT6b p1 = speed < 50 over [0,8]; AT6c p1 = speed < 65 over [0,20]), using the margin signal `m_p0(t) = 3000 − RPM(t)`, `m_p1(t) = vmax − speed(t)` on the 0.01 s grid restricted to the condition window:
- minimum margin (= logged p0 / p1), its time `t*` (first argmin), gear at `t*` (ZOH gear), and the slope `(m(t*+0.5) − m(t*−0.5)) / (Δt)` with both ends clipped to the condition window (linear interpolation).
- deciding condition: `p0` if `p0 < 0` (RPM recovery needed), else `p1`.

Per candidate, per condition:
- relation of the actual change interval `[s, e]` to the condition: `outside` if `s > window end` ("조건의 시간 범위 밖"); else `before` if `e < t*` ("t* 이전에 끝남"); `spans` if `s ≤ t* ≤ e` ("t*를 포함"); `after` if `s > t*` ("t* 이후에 시작"). Empty interval → `none`.
- input change before `t*`: signed sums of `Δthrottle` and `Δbrake` over grid times `t ≤ t*` (physical units × 0.05 s).

## 4. Routers

### R5 (ridge, numeric features; CPU)
- Same structure as v13 R4: two `BayesianRidge(fit_intercept=True)` models for Δp0 and Δp1, `ρ̂ = max(−(p0+Δp0̂), p1+Δp1̂)`, rank 1 = lowest ρ̂, SHA-256 tie-break (`v14_r5|{split}|{step_id}`), StandardScaler fitted on the train split only.
- Features = the 20 R4 features + section 3 features (per condition: min margin, t*, gear at t*, slope; deciding-condition indicator; per condition one-hot relation `before/spans/after/outside` (`none` = all zeros); per condition pre-t* throttle and brake change sums) + interactions: pedal × deciding condition (`is_throttle·dec_p0`, `is_throttle·dec_p1`, `is_brake·dec_p0`, `is_brake·dec_p1`) and pre-t* throttle change × gear at t* (per condition).
- Split as v13: seeds 1–5 train → seeds 6–10 score. Cross-spec AT6b(s1–10) → AT6c and AT6c(s1–10) → AT6b also reported. Eval R² (and RMSE) of both models reported for R5 (and R4 for reference).

### R6 (Laya L0, sentence features; GPU)
- Base Laya L0 (`convaiinnovations/laya/multilingual`, `max_len 1024`, `head_max_len 256`), v13 R2 format unchanged (English spec sentence, the same question `"From this PARENT, which edit lowers the overall margin (rho) the most?"`, all ordered pairs, order-symmetrized pairwise scoring, SHA-256 tie-break `v13_tie|r6|{step_id}`), with exactly two changes:
  - (a) the R2 `PARENT RESULT` line is replaced by the crisis sentence (user's example wording):
    `\nThe speed check is closest to failing at {t*_p1:.1f} s (margin {p1:+.0f}, gear {g_p1}). The RPM check is closest at {t*_p0:.1f} s (margin {p0:+.0f}, gear {g_p0}). The {speed|RPM} check currently decides rho.`
  - (b) a relation sentence is appended to each option (edit description):
    `{R2 option text} Change {s}-{e} s: {rel_speed}, {rel_rpm}.` with `rel = "before speed crisis" | "spans speed crisis" | "after speed crisis" | "outside speed window"` (same for RPM); empty interval → `{R2 option text} Change under 1% of range.`; `s`, `e` printed with at most 1 decimal (trailing `.0` dropped).
  - Wording note (pre-scoring, tokenizer-only check): Laya hard-caps every option at 48 tokens (`laya.common.build_head`, `max_length=48`); the longest R2 option is 25 tokens with `" A: "`, so the appended sentence must be ≤ 22 tokens. The user's example relation sentence alone is 43–46 tokens and would be silently cut, so the compact form above is used: it keeps the actual change interval and the relation to both conditions; the crisis times themselves are given once in the state sentence (a). Option cap48 hits must be 0.
- Numbers: integers or 1 decimal only.
- **Model-summary budget:** if any ordered pair truncates (`truncated` or `state_tokens_dropped > 0`), the model compressed-summary budget is lowered along the encoder's fixed ladder (`encode.LEVELS`: L4 → L5 = drop block names) until 0 truncated pairs. Pre-check (worst-case synthetic sentences): L4 truncates (seq 1024, ~60 state tokens dropped), L5 fits (max seq ~1017/1024). The budget used (level and header+summary token count per spec) is recorded. If L5 still truncates any pair, stop and report (no further improvised cut).
- Audit before scoring: `n_truncated = 0`, `n_option_collapsed = 0`, `n_option_capped_48 = 0` over all 299 steps × all ordered pairs; abort otherwise.

### R2-short (control; GPU)
- Exactly v13 R2 (same PARENT and PARENT RESULT lines, same options), but with the model summary at the same budget as R6 (same encoder level). Purpose: if R6 improves, separate the crisis-time information from the shorter summary.

## 5. Metrics and tests (same as v13)

- Top-1 candidate's true rank: mean and median, top-1 hit, top-3 hit, median regret (and mean).
- Rank distribution (histogram of top-1 true rank), mean rank for close (`ρ_parent < 1`) and far (`ρ_parent ≥ 10`) parents, and mean rank by deciding condition (p0 vs p1).
- Primary scoring range: seed 6–10 parents (same as R4 / R5; 120 steps, 9 campaigns). R6 and R2-short are also reported on all 299 steps (18 campaigns) as secondary.
- Tests: campaign-level two-sided paired sign test (ties dropped); step-level as secondary.
- Table rows: U, L0, GP-ref, R1, R2, R3 (if available), R4, R5, R2-short, R6, Oracle.

## 6. Verdicts (fixed in advance)

- **Pass (every router):** mean rank ≤ 4.0 (pooled step mean and campaign mean, as v13) AND campaign-level sign test vs U with p < 0.05 and the router better.
- **Secondary (campaign-level sign tests, seeds 6–10):**
  - R6 vs R2-short: R6 better and p < 0.05 → "위기 시각 문장이 Laya 선택을 개선한다".
  - R5 vs R4: R5 better and p < 0.05 → "위기 시각 특징이 릿지 선택을 개선한다".
- **If any router passes:** design Stage 2 (campaigns) with a cost estimate and report first; run only after the user confirms. Default plan: new seeds 21–30, AT6b and AT6c, arms U, A, passing router, budget 100, same structure as v13 Stage 3. If R6 passes, also estimate the GPU time (240 Laya questions per step).

## 7. Cost

- MATLAB: parent re-simulation only (121 distinct parents, cap 299). Otherwise 0.
- R5: CPU only.
- R6 and R2-short: about 70,260 Laya questions each (all 299 steps; seeds 6–10 subset included).

## 8. Report

Order "현재 위치 → 판정 → 표 → 해석 → 사례 → 비용". Cases: one parent where R6 picked the oracle's edit and one where it missed badly, with the raw sentence inputs. Results doc `research/laya_v14_results.md`, raw results under `results/laya_v14/`, local commit.
