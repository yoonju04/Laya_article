# v3-acqopt pre-registration

This document is committed and tagged `acqopt-pre` BEFORE any full v3 run. The only runs made beforehand were the
plumbing smoke tests listed at the end (one seed per arm on each dev spec), used solely to check that the logs are
sensible.

- **Brief:** /workspace/briefs_v3_acqopt.md (user t428u, 2026-11-21).
- **Parent decisions:** 15:30 PST.
- **Phase 0:** research/v3_acqopt_phase0.md (Case A on AT6b and AT6c).
- **Code:** `experiments/sf/acqopt_config.py` (every fixed choice), `acqopt.py` (optimiser and features),
  `runner_acqopt.py`, `acqopt_analyze.py` (statistics and figures), `acqopt_diag.py` (optimiser logs).

## Hypothesis
v2 picked the next simulation from a fixed generator pool. v3 instead optimises the GP acquisition over the whole input
box. If the hint feature h(x) is a GP input, the optimiser itself decodes the hint into inputs.

There is no πBO or AutoElicit decoder in this stage, no new LLM call, and no use of θ.

## What changes and what does not

**Unchanged from v2** (`methods_v2.py`):
- shared initial design (12 Sobol points, seed 9100+seed);
- GP: sklearn ConstantKernel × Matern-5/2 ARD + White, normalize_y, ML-II with 2 restarts;
- hyperparameters refit once per round;
- LCB = μ − 2σ, minimised, constant β = 2;
- Kriging-believer batch of 12 with frozen hyperparameters;
- the v2 candidate generator (192 Sobol + 64 extremes + 256 trust region).

**Changed: only where the minimum of LCB is searched.**
- **Starts:** 1024 scrambled Sobol points (seed 9700+1000·seed+round), plus every v2-generator candidate of that round.
- **Refinement:** the top 20 starts by LCB are refined jointly by L-BFGS-B (box [0,1]^d, maxiter 200). It uses exact
  torch gradients of the sklearn posterior: the same fitted hyperparameters and Cholesky factor, verified to 1e-14
  against `gp.predict`.
- **Safety fallback:** if the best refined LCB is worse than the best start, the best start is used. This is counted.
- **Dedup:** a point within Euclidean distance 1e-3 (unit cube) of an evaluated or already-picked point is skipped,
  and the next-ranked point is used. Refined points and all starts are ranked together by LCB.
- **Gradients:** every arm's features are differentiable, via torch PCHIP max/min or piecewise-linear interpolation.
  So L-BFGS-B is used for all arms, and the CMA-ES fallback of brief §2 is **not** triggered.

**Ridge arms (B2, O2, O3-ridge) are excluded.** Their v2 results stand.

## Hint features
Every hint feature is a function of x only: the PCHIP input table, never simulator output.
- **Continuous form:** m(x) = agg over t∈[a,b] of X(t), on the v2 grid (`linspace(0,50,1002)`, a ≤ t ≤ b). The torch
  PCHIP matches scipy to 1e-13; features match `hint_lib` to 1e-13; the gradient matches finite differences.
- **Normalisation:** z-scored with the v2 1024-row Sobol reference set (`results/pools/AT_d10_n1024.npy`).
- **GP input:** [x, z(h(x))].

**Decision 2 — aggregation by template type only** (no data used):

| templates | aggregation |
|---|---|
| min_value, time_at_min | **min** |
| first_cross_time, integral, time_above, max_value, n_crossings, max_rate, longest_above, time_at_max | **max** |

**Decision 1 — O3-cont.** Every used Laya pick (X an input signal), converted by the table above and deduplicated on
(X, W, agg). Derived mechanically from `results/laya_v2/<spec>.fill.json`; a test checks the literal table.

| spec | features |
|---|---|
| AT6b (6) | max(brake,[0,30]), max(brake,[25,50]), max(throttle,[0,25]), max(throttle,[0,30]), max(throttle,[25,50]), min(throttle,[0,25]) |
| AT6c (2) | max(throttle,[0,30]), min(throttle,[0,30]) |

Note: combining decisions 1 and 2 gives 6 and 2 features, not the 5 and 1 anticipated. This is because time_at_min
(and min_value on AT6c) maps to min on a window that also carries a max pick. Both are kept, as the decisions apply
mechanically.

**Decision 4 — O3-shuffle-cont.** Within-spec replacement of X by the other input signal (throttle ↔ brake; AT has
exactly these two inputs, and brake is among Laya's X options for every template on both specs). The window and
aggregation stay the same.
- A replaced feature that coincides with one of Laya's own O3 features is not a "wrong" hint and is dropped.
- On AT6b, 4 of the 6 swapped features coincide with Laya picks.

| spec | features |
|---|---|
| AT6b (2) | max(brake,[0,25]), min(brake,[0,25]) |
| AT6c (2) | max(brake,[0,30]), min(brake,[0,30]) |

Limitation: on AT6b the control has 2 dimensions against O3-cont's 6, so pair 3 there tests "wrong hint with fewer
dimensions". On AT6c the dimensions match (2 vs 2).

**Decision 3 — O1-cont.** The (X, W) each validated gpt-5-mini function reads, extracted statically from
`results/hint_functions/code/<spec>.py` (source only), with the same aggregation rule. A function reading two signals
gives one feature per signal. "All control points" means [0,50]. The full extraction table is
`acqopt_config.O1_EXTRACTION`. After deduplication:

| spec | features |
|---|---|
| AT6b (6) | max(throttle,[0,8]), max(brake,[0,8]), max(throttle,[0,3]), min(throttle,[0,4]) (frac_thr_below_20), max(throttle,[0,50]) (cp ratio), min(brake,[0,50]) (min_brake_cp) |
| AT6c (5) | max(throttle,[0,20]), max(brake,[0,20]), max(throttle,[0,5]), max(throttle,[0,30]), max(brake,[0,30]) |

**P1-cont.** The exact 4 v2 H-human features: mean over the throttle control points of the shift-schedule tables, via
`np.interp`. They are already continuous and piecewise linear, and are re-implemented in torch (matching v2 to 1e-14).
They get the same processing as the other arms (z-score, appended to x).
- Interpretation of "P1 is converted the same way": H-human has no (X, W) form, so it is kept as is and made
  differentiable. It is not replaced by a max/min feature.

**O3-cont uses no Laya importance prior on the lengthscales.** v2 O3 had one; the brief §3 GP specification has none,
and θ and importances are not used in this stage.

## Experiment
- **Specs:** AT6b and AT6c only. `runner_acqopt` refuses any other spec. **AT6a and AT6abc are never run.**
- **Runs:** budget 100; seeds 1–30; same seeds and shared initial design as v2.
- **New arms:** B1_cont, O1_cont, P1_cont, O3_cont, O3shuf_cont, written to `results/v3_acqopt/raw/<spec>/`.
- **Reused v2 arms (not re-run):** B0g_gen_random, B1_gp (B1-pool), O1_gp_hcode, P1_gp_human, O3_gp_laya, read from
  `results/raw/v2_main`.
- **Logged per pick:** acquisition-optimisation time; GP fit time; whether the pick improved on the pool best; the
  fraction of coordinates on the box boundary (≤1e-6 or ≥1−1e-6); fallback; dedup skips; L-BFGS-B iterations and
  warnflag.
  - Origin: refined / fallback / pool_start / sobol_start.
  - Start source: sobol_start / pool:sobol / pool:extreme / pool:local.
  - For every arm, the Laya O3 features m(x) at the picked point (diagnostic only).

## Metrics and statistics (v2 definitions)
- **FR** over 30 seeds, with Wilson CI.
- **Sims-to-violation (TTFF):** censored at 101 if not falsified (v2 `summarize_v2.ttff`). Reported as the mean
  (censored), the median, and the mean over falsified seeds.
- **Best-robustness curve:** median and IQR.
- **Pre-registered pairs, per spec:**
  1. B1-cont vs B1-pool;
  2. O3-cont vs B1-cont;
  3. O3-cont vs O3-shuffle-cont;
  4. O3-cont vs B0g;
  5. O3-cont vs P1-cont.
- **Test:** two-sided Mann-Whitney U on censored TTFF, with Vargha–Delaney A12 = P(TTFF_a < TTFF_b) + ½P(=).
  A12 > 0.5 means the first arm is faster.
- **Correction:** Holm over all 10 tests (5 pairs × 2 specs), α = 0.05.
  - "Significantly better" means p_Holm < 0.05 and A12 > 0.5.
  - "Worse" means p_Holm < 0.05 and A12 < 0.5.
  - "≈" means p_Holm ≥ 0.05.
- **Diagnostics:**
  - per-round median m(x) of chosen points;
  - fraction of rounds and picks where continuous optimisation improved on the pool best;
  - boundary fraction;
  - fallback count;
  - origin mix.

## §6 interpretation rules
Verbatim from the brief. Applied per spec; never changed after seeing results.

- B1-cont가 B1-pool보다 나쁘거나 같다: 최적화기 구현을 먼저 의심한다. 진단을 끝내기 전에는 다른 결론을 내지 않는다.
  - Operationalised: pair 1 is not "B1-cont significantly better".
- O3-cont가 B1-cont와 O3-shuffle-cont 둘 다보다 유의하게 낫다: "Laya 정보가 후보 생성에 닿으면 탐색이 빨라진다"로 보고한다.
  확증 사양(AT6a, AT6abc) 실행을 제안하되, 사용자 승인 후에만 실행한다.
- O3-cont ≈ B1-cont: Laya 정보가 GP가 100회 안에 스스로 배우는 것과 겹친다. 다음 단계 후보(AutoElicit식 방향 사전분포,
  πBO)로 보고한다.
- O3-cont ≈ O3-shuffle-cont: 차원이 늘어난 효과일 뿐이다. Laya 기여를 주장하지 않는다.
- O3-cont가 B0g를 넘지 못한다: 생성기 효과로 해석한다.
  - Operationalised: pair 4 is not "O3-cont significantly better".
- 설계를 또 바꾸고 싶어질 때: 이 문서를 고치지 말고 v4로 따로 문서화해서 사용자에게 먼저 보여 준다.

`acqopt_analyze.rules()` evaluates the rules mechanically and writes `results/v3_acqopt/rules.csv`.

## Execution notes
- **PC lanes:** the same PC working copy as the v2 lanes. The shared modules (`arch`, `stl_arch`, `hint_lib`) carry
  only additive contamination-variant entries relative to ffea5cc. AT6b and AT6c behaviour is byte-identical.
- **Source commit:** each campaign records `source_commit` = the acqopt-pre commit.
- **No new LLM calls.** No simulation result, robustness value or human feature list enters any LLM input.

## Smoke test (seed 1, every arm, both specs; real Simulink on the PC; 15:48–15:57 PST)
Plumbing check only. These runs are **not** part of the 30-seed results, and they are kept in
`results/v3_acqopt/smoke/`.

- All 10 campaigns completed, with 0 invalid simulations and no errors.
- **Acquisition-optimisation time per round** (12 picks + GP fit): B1-cont about 3 s, P1-cont 4–7 s,
  O3-shuffle 12–14 s, O3-cont 12–32 s, O1-cont 23–27 s. Wall time per campaign was 30–180 s.
- **Improved on the pool best:** 98–100 % of picks; continuous optimisation almost always finds a lower LCB than the
  best v2-pool candidate.
- **Safety fallback:** 0 triggers, as expected. L-BFGS-B starting from the best start cannot end worse. Dedup skips: 0.
- **Origin mix:** 100 % "refined". By start source, about 60 % began at a Sobol start and about 40 % at a v2-pool
  start (sobol / extreme / local).
- **Boundary fraction of picked points: 39–77 % of coordinates sit exactly on the box boundary.** For comparison, v2
  B1-pool picks had 20–22 % and v2-O5 B1_fs 9 %. This is flagged as a known risk (see Phase 0, B1_fs comparison):
  LCB with β = 2 is minimised at high-σ corners. It is a diagnostic only. The design is not changed, and it is
  reported with the results.
- **L-BFGS-B iteration limit:** reached (warnflag 1) on 41 % of picks; 3 picks ended on a line-search warning
  (warnflag 2). The joint 20-start problem uses maxiter 200, the BoTorch default. The result is still used, since it
  is ranked together with every start. Recorded, not changed.
