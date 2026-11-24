# v3-acqopt — Phase 0 (§1): facts before any code change

Branch `exp-acqopt` off `ffea5cc` (v2 FINAL). No code changed. Every answer comes from the code and data at ffea5cc,
plus v2-O5 data on `exp-surrogate-falsif` HEAD where noted. Anything inferred rather than read is marked **[guess]**.
File:line references are relative to the repo root at ffea5cc.

## Q1. Laya picks (X, W) per spec, from `results/laya_v2/<spec>.fill.json` → `instances`

A pick enters O3 only if X is a root input of the model. The rule is `computable = pk["X"] in H.input_names(spec)`
(`experiments/sf/laya_v2.py:154`), and `hint_lib.filled_templates` keeps only computable instances
(`experiments/sf/hint_lib.py:385-391`). Picks on output or internal signals were dropped in v2: they were never
featurized and never used by the GP.

Input signals: AT has throttle [0,100] and brake [0,325]; CC has throttle and brake in [0,1]
(`experiments/sf/arch.py:38-43`). Every other option (Ti, Tout, Tt, BrakeTorque, OutputTorque, Ne, rpm, Out*, y_*, …)
is an internal or output signal. Throttle is the `throttle` signal; brake is the `brake` signal.

| spec | template (hint_lib.TEMPLATES) | X | W [s] | X type | used in v2 O3? |
|---|---|---|---|---|---|
| AT6b | first_cross_time (θ 203.7) | brake | [0,30] | input | yes |
| AT6b | integral | brake | [25,50] | input | yes |
| AT6b | time_above (θ 35) | throttle | [0,25] | input | yes |
| AT6b | **max_value** | **throttle** | **[0,30]** | input | yes; gate-best, ρ_s = +0.855 |
| AT6b | min_value | BrakeTorque | [25,50] | internal/output | **no (dropped)** |
| AT6b | n_crossings (θ 25) | throttle | [25,50] | input | yes |
| AT6b | max_rate | Ti | [0,30] | internal/output | **no (dropped)** |
| AT6b | longest_above | Ti | [0,30] | internal/output | **no (dropped)** |
| AT6b | time_at_max | BrakeTorque | [25,50] | internal/output | **no (dropped)** |
| AT6b | time_at_min | throttle | [0,25] | input | yes |
| AT6c | first_cross_time (θ 33.3) | throttle | [0,30] | input | yes |
| AT6c | integral | OutputTorque | [25,50] | internal/output | **no (dropped)** |
| AT6c | time_above (θ 21) | throttle | [0,30] | input | yes |
| AT6c | **max_value** | **throttle** | **[0,30]** | input | yes; gate-best, ρ_s = +0.855 |
| AT6c | min_value | throttle | [0,30] | input | yes |
| AT6c | n_crossings | BrakeTorque | [0,30] | internal/output | **no (dropped)** |
| AT6c | max_rate | throttle | [0,30] | input | yes |
| AT6c | longest_above (θ 4) | throttle | [0,30] | input | yes |
| AT6c | time_at_max | throttle | [0,30] | input | yes |
| AT6c | time_at_min | throttle | [0,30] | input | yes |
| CC4 | all 10 templates | throttle | [0,65] (time_at_min: [0,5]) | input | yes (10/10) |
| CC5 | all 10 templates | throttle | [0,72] (longest_above: [0,50]) | input | yes (10/10) |

- **Counts.** AT6b has 6 of 10 picks on inputs: 4 on throttle and 2 on brake. AT6c has 8 of 10 picks on inputs, all
  throttle. CC4 and CC5 have 10 of 10, all throttle; no Laya pick on CC uses brake.
- **The features need only x.** Every template is a function of `sig`, which is built by `hint_lib.signals`
  (`hint_lib.py:34-41`) from `arch.input_table(spec, u)` (`arch.py:62-69`). That is the PCHIP-interpolated *input*
  table built from the control points; it contains no simulator output. The module docstring states this
  (`hint_lib.py:4-5`), and the fill records it as
  `inputs_used = "code_context + spec text only (no candidate, no simulation, no robustness)"`.
- **Answer.** All picks that were used are input signals, and h(x) is computable without simulation.

## Q2. How the 0.855 correlation was computed (`experiments/sf/gate_v2.py`, `results/gate/gate_table.csv`)

- **Data.** 200 gate simulations per spec, disjoint from every pilot or main campaign: 150 scrambled-Sobol points
  (seed 7000) plus 50 extreme samples (rng 7001) (`gate_v2.py:32-36`). All 200 were valid for AT6b and AT6c.
- **h was computed from x, not from the simulated trajectory.** In `gate_v2.analyze`, `H.feature_matrix(t, spec, U)`
  (`gate_v2.py:90-91`) evaluates the templates on `U` (the unit inputs stored in the gate jsonl), and
  `feature_matrix → signals → arch.input_table` (`hint_lib.py:360-367`, `34-41`). Robustness comes from the
  simulation, but the feature and the robustness do not share an output trajectory. The shared-trajectory inflation
  described in the brief does not apply.
- **Statistic.** For each family, the maximum over its features of |Spearman(h_k, robustness)| (`gate_v2.py:56-76`).
  The p-value comes from 2000 permutations of the robustness vector, recomputing the same maximum (family-wise),
  rng 7002.
- **Values.**
  - H-laya on AT6b: max |ρ_s| = 0.8555 over 6 features. The best feature is `tpl_max_value_throttle_0_30` with signed
    ρ = +0.8555, perm p = 0.0005.
  - H-laya on AT6c: 0.8547 over 8 features, same best feature, signed +0.8547.
  - I recomputed both on the box: 0.85545 and 0.85467.
- **Caveats.**
  1. 0.855 is the *maximum* over 6–8 features, so the point estimate is optimistically selected. The permutation p
     accounts for the selection; the reported ρ does not.
  2. The sign is **positive**: a higher max throttle on [0,30] s means higher robustness (safer). Violations lie at a
     *low* m(x).
  3. On the gate set, AT6b and AT6c robustness are almost rank-identical (Spearman(ρ_AT6b, ρ_AT6c) = 0.9997,
     recomputed). That is why both specs show the same 0.855, and why H-human shows 0.7101 on both. The two dev specs
     are therefore not independent replicates on the gate distribution. **[guess]** The antecedent term
     (max rpm − 3000 over [0,30]) dominates the implication's robustness on most gate points.
  4. CC5 H-laya scored 0.175 (perm p 0.079, gate FAIL). CC4 H-laya scored 0.321.

## Q3. How O1 and O3 used h for unsimulated candidates in v2

- **Per-round flow** (`methods_v2.run_v2`, `experiments/sf/methods_v2.py:206-232`):
  1. Generate about 512 candidates C.
  2. Featurize the training points and C together: `F_all = featurize(np.vstack([Xtr, C]))` (line 220).
  3. Fit the GP on `F_tr` and evaluate LCB on `F_c`.
  4. Pick the argmin, add a Kriging-believer pseudo-observation, and repeat 12 times (`select_gp`, lines 122-135).
- **Featurization.** `featurize(U) = [U, (H.feature_matrix(feats, spec, U) − μ_ref)/sd_ref]` (`runner_v2.py:101-104`).
  The hint features of each candidate are computed from that candidate's x alone, with no simulation. The z-score
  statistics come from the fixed 1024-row Sobol reference set `results/pools/AT_d10_n1024.npy`
  (`runner_v2.py:46-48`).
- **Features per arm.**
  - O1 (`O1_gp_hcode`): the 8 validated gpt-5-mini functions in `results/hint_functions/code/<spec>.py`. They read only
    `sig["t"]`, `sig["throttle"]` and `sig["brake"]`, as a grep confirms. Some are crude speed or rpm estimators the LLM
    wrote, computed from the inputs, e.g. AT6b `estimated_speed_8s` and AT6c `predicted_max_rpm_0_30`.
  - O3 (`O3_gp_laya`): all computable Laya templates (6 on AT6b, 8 on AT6c), plus a MAP-II prior on the hint-dimension
    log-lengthscales: N(log(1/√v_k), 1²), where v_k is the Laya importance normalised to mean 1
    (`runner_v2.py:92-111`, `146-151`; `methods_v2.py:97-112`). Importances were near-uniform.
  - P1: the 4 hand-written shift-schedule distances (`code_features.py:30-38`), x only.
- **Consequence.** h only re-ranks a pool that was generated without h. No step moves a candidate toward a better h.
  This is the "bottleneck is candidate generation" diagnosis in the brief.

## Q4. Input parameterisation (`experiments/sf/arch.py:1-6`, `38-69`)

- **AT (AT6b, AT6c).** d = **10**, in the unit cube [0,1]^10, mapped linearly to physical units (u clipped to [0,1]).
  - Throttle: 7 control points in [0,100] at `linspace(0,50,7)` = 0, 8.33, 16.67, 25, 33.33, 41.67, 50 s.
  - Brake: 3 control points in [0,325] at 0, 25, 50 s.
  - Interpolation: **PCHIP** (`scipy.interpolate.PchipInterpolator`, as in staliro), sampled on `linspace(0,50,1002)`
    (about 0.05 s) and fed to Simulink.
  - The parameterisation matches the ARCH-COMP Instance 1 / LLM-Falsifier harness.
- **CC.** d = **20**: throttle 10 and brake 10 control points, both in [0,1], over [0,100] s, PCHIP.
- **Note for §3.** PCHIP is piecewise cubic, *not* piecewise constant or linear. Its slopes use the Fritsch–Carlson
  harmonic-mean limiter, with a zero slope wherever the sign of the data changes. It does not overshoot the data.
  - m(x) = max over [0,30] of throttle is therefore a max over the four knot values in the window (u0..u3) and the
    interpolant between u3 and u4 near 30 s.
  - Numerically (2048 Sobol points), m(x) has Spearman **0.979** with max(u0..u3).
  - A differentiable version needs a torch PCHIP (piecewise smooth; kinks at the limiter switch and at the max), or the
    knot-max approximation. Either choice must be fixed before `acqopt-pre`.

## Q5. Candidate generator and acquisition (v2 as run)

- **Initial design.** The first 12 points of scrambled Sobol with seed 9100+seed, shared by every arm
  (`methods_v2.py:35-36`; `methods.py:25` INIT_N = 12).
- **Candidates per round** (`methods_v2.py:30`, `67-85`): **512** before deduplication, with a fixed 37.5 / 12.5 / 50 %
  split.

  | source | count | seed / settings |
  |---|---|---|
  | Sobol | 192 | seed 9200+1000·seed+round |
  | extremes | 64 | rng 9400+1000·seed+round; per signal, one of 4 patterns: all-min, all-max, random corner, held segment |
  | trust-region (local) | 256 | x_best + U(−0.1, 0.1)^d, clipped (L = 0.2, TuRBO-style box around the incumbent); rng 9300+1000·seed+round |

  Exact duplicates of evaluated points are removed. The module docstring (lines 6-8: "256 Sobol + 256 local sd 0.1")
  is stale. The code above is what ran, and `campaigns.jsonl` configs record `n_sobol` 192, `n_extreme` 64,
  `n_local` 256 and `tr_len` 0.2.
- **Acquisition.** **LCB = μ − β·σ, minimised, β = 2.0, constant** (no schedule) (`methods.py:27`;
  `methods_v2.py:129-131`). Batch of 12 (`methods.py:26`) with a Kriging believer: the posterior mean is appended as a
  pseudo-observation and the GP is refit with *fixed* hyperparameters (`methods_v2.py:133-134`).
- **Kernel** (`methods_v2.py:94`). `ConstantKernel(1, [1e-2, 1e2]) × Matern(ν = 2.5, ARD, ℓ init 1, bounds
  [1e-2, 1e2]) + WhiteKernel(1e-3, [1e-6, 1e-1])`, sklearn `normalize_y = True`.
  - GP inputs are raw unit x plus z-scored h.
  - Hyperparameters are fit by ML-II (L-BFGS) with `n_restarts_optimizer = 2` and `random_state = seed`. O3 adds the
    MAP-II lengthscale prior described in Q3.
- **Refit cadence.** Hyperparameters are re-fitted **once per round** (every 12 evaluations: at n = 12, 24, …, 96) and
  frozen within the batch. Budget 100 means 12 initial points plus 8 rounds, with the last round truncated at
  evaluation 100.

## Case verdict

| dev spec | strongest feature | input-only? | verdict |
|---|---|---|---|
| AT6b | max_value(throttle, [0,30]), ρ_s = +0.855 | yes; all 6 used picks are throttle or brake | **Case A** |
| AT6c | max_value(throttle, [0,30]), ρ_s = +0.855 | yes; all 8 used picks are throttle | **Case A** |

**Case A on both dev specs.** Every Laya pick that v2 actually used is an input signal, computed from the PCHIP input
table, so h(x) needs no simulation. CC4 and CC5 would also be Case A, but they are not dev specs here.

**Subtleties to settle before `acqopt-pre`** (decisions for §3; none taken here):
1. **Some Laya picks were output or internal signals.** AT6b had 4 of 10 (Ti ×2, BrakeTorque ×2) and AT6c had 2 of 10
   (OutputTorque, BrakeTorque). v2 dropped them. They stay unusable in v3, since they would need simulation. Case A
   refers to the *used* picks.
2. **Which h enters O3-cont.** §3 defines one continuous feature, m(x) = max (or min) of X on [a,b]. Laya's picks span
   10 template types. Several are step functions of x with zero gradient almost everywhere: first_cross_time,
   time_above, n_crossings, longest_above, time_at_max/min. Possible pre-registered choices:
   - (a) only the max_value pick, throttle [0,30] (the same instance on both specs);
   - (b) every used (X, W) pair converted to max (or min), deduplicated.
     - AT6b: brake [0,30], brake [25,50], throttle [0,25], throttle [0,30], throttle [25,50].
     - AT6c: throttle [0,30] only.
   - (c) keep only the templates that are naturally continuous: max, min, integral, max_rate.

   Under (b), AT6c collapses to a single feature.
3. **Max vs. min ("min for lower-bound").** The templates carry no bound direction. Laya's direction answers (v2-O5)
   were uninformative ("unrelated" was the argmax everywhere). The empirical sign is known only from gate data, which
   must not drive the design. The rule needs fixing a priori, e.g. "max for max_value, min for min_value".
4. **m(x) is nearly a function of four coordinates** (Spearman 0.979 with max(u0..u3)). The GP could learn it from x
   within about 100 evaluations. That favours the "O3-cont ≈ B1-cont" outcome.
5. **The dev specs are not independent.** AT6b and AT6c robustness are rank-identical on the gate (0.9997).
6. **Gradients.**
   - P1 features use `np.interp` over the shift tables, so they are piecewise linear and differentiable almost
     everywhere.
   - O1 features are LLM-written numpy code with loops and thresholds, e.g. `_predict_speed_gear_rpm`. They are not
     autograd-able, and some are piecewise constant.

   If the §2 CMA-ES fallback is triggered for O1, §2 requires *all* arms to use CMA-ES with the same evaluation count.
   That would replace L-BFGS-B for B1, O3 and P1 too. **This consequence should be decided before `acqopt-pre`.**

## Extra: v2-O5 `B1_fs` vs. the v3 B1-cont design (factual)

`B1_fs` code: `experiments/sf/o5.py:180-252` on `exp-surrogate-falsif` HEAD. Results are in
`results/o5/o5_summary.csv` there.

| | v2 B1-pool | v2-O5 B1_fs | v3 B1-cont (brief §2) |
|---|---|---|---|
| surrogate | GP on x, Matern-5/2 ARD + White, refit per round | same GP (`GPS` → `_make_gp`) | same as B1-pool |
| acquisition | **LCB, β = 2** | **log EI** (incumbent = best observed) | **LCB, β = 2** (unchanged) |
| starting points | n/a (argmin over 512 pool) | 256 Sobol (seed 9500+…) + 4 best evaluated points; **no** extremes, **no** trust-region pool | **1024 Sobol + all ~512 v2 pool candidates** (incl. extremes and trust-region) |
| local refinement | none | CMA-ES from the top 2 starts, σ0 0.2, pop 12, ≤ 300 evaluations each | L-BFGS-B from the top 20, box bounds |
| fallback | n/a | none (best of all evaluated starts and CMA points) | if the refined acquisition is worse than the best start, use the best start |
| batch | 12, believer | 12, believer (fixed hyperparameters) | 12, believer (as v2) |
| FR@100 AT6b / AT6c | 0.60 / 0.83 | **0.27 / 0.33** | not run |

B1_fs vs. B1-pool on AT6c: McNemar p_Holm 0.0003. On AT6b: p_Holm 0.11.

**Differences that matter.** v3 keeps LCB (B1_fs changed the acquisition to log EI). v3's starts contain the whole
pool, and the fallback guarantees that each pick's acquisition value is at least that of the best start, i.e. at
least the pool argmin B1-pool would have chosen *under the same GP*. B1_fs had no pool candidates at all. So v3 cannot
fail the way B1_fs did, by never seeing the extreme or trust-region points.

**Risk to flag.**
- The fallback protects against *optimiser* failure. It does not protect against "the acquisition optimum is a worse
  place to simulate than the pool argmin".
- In v2, B1-pool's falsifying points came from local trust-region (8 AT6b / 11 AT6c), Sobol (7 / 9) and extreme
  (1 / 1) candidates (recounted from `results/raw/v2_main`). B1-pool also chose many extreme points, and its picks had
  20–22 % of coordinates on the box boundary. B1_fs had 9 %.
- **[guess]** Part of v2's performance may come from where the pool points are (incumbent box, corners), not from
  acquisition quality. Once L-BFGS-B finds strictly better LCB values off-pool (likely high-σ regions in 10-D), B1-cont
  may drift away from those regions.
- So "B1-cont ≤ B1-pool" is a plausible outcome even with a correct optimiser. The §6 rule would then attribute it to
  an implementation bug first.
- The planned per-round logs (improved over pool best: yes/no; boundary fraction) can separate these explanations.
  Logging the source of each pick (pool-start vs. Sobol-start, refined vs. fallback) would help further. This is noted
  only; the v3 design is not changed here.
