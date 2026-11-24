# Experiment protocol — v2-final (FROZEN at the commit that adds this file, 2026-11-21 ~03:50 PST)

Supersedes v1 (`experiment_protocol_v1.md`, frozen 299b563, piloted) and the v2 draft (`experiment_protocol_v2.md`,
87e1cbe, **never used for any v2 campaign**). Basis: user brief t423u ("Research Task v2") + t418u/t420u additions.
After this freeze **no redesign from the same pilot data**; every later change is a logged deviation (§14).

## 1. Pilot-driven change list (v1 → v2; post-hoc by nature, stated as such)
| v1 pilot fact | v2 change |
|---|---|
| Fixed 1024-row Sobol pool had no violating row for AT1, AT51, AT54, CC4 → FR = 0 guaranteed for pool arms | pool abolished; fresh candidates every round (§6.1) |
| Per-candidate Laya hints ≈ noise (pool Spearman −0.09…+0.07); 1024/1024 AT calls truncated at 1024 tokens; AT51/AT54 hints identical (ρ_s 0.98–1.00) | Laya rates/fills FUNCTIONS once per spec on untruncated chunked code (§6.3); spec windows in options/questions |
| v1 digest lost arrays > 24 numbers, Stateflow initial values, non-Stateflow blocks, lines | `code_context.py` full mechanical model rendering (blocks, params, masks, lines, charts, .mat variables) |
| Human code features carried signal (AT1 ρ_s ≈ −0.5) | H-human kept as positive control P1 and as gate reference |
| AT51/AT54 robustness flat at 0.5 | flat-spec rule: counterexample-only reporting (§9.3) |
| Main comparison specs too easy/too hard | main specs AT6b, AT6c, CC5, CC4 (§3) |

## 2. Hypothesis
Laya (multiple-choice judge) reading model code, delivered to a lightweight surrogate (GP / Bayesian ridge) as
filled hint functions + importance priors, finds violations with fewer simulations than established methods.
Laya is the protagonist; generative-LLM (gpt-5-mini) features are comparison/auxiliary; Laya's contribution is always
separated from generative features (O3 vs O1/O2; §7 decomposition).

## 3. Benchmarks (ARCH-COMP FALS Instance 1, Ψ-TaLiRo/LLM-Falsifier parameterisation; identical for all arms)
AT: throttle 7 control points [0,100], brake 3 control points [0,325], T = 50 s; CC: throttle 10 + brake 10 control
points [0,1], T = 100 s; pchip interpolation, input table 0.05 s; discrete-time STL robustness on a 0.01 s grid
(`stl_arch.py`); falsified iff ρ < 0. (Instance 1/2 equivalence and bit-identity with LLM-Falsifier on AT1 verified in v1.)
* **Step A** F16 (Ψ-TaLiRo official Python example, no MATLAB): smoke only (timebox 45 min), not in the ranking.
* **Step B main**: AT6b `(G[0,30] rpm<3000) → (G[0,8] v<50)`, AT6c `(G[0,30] rpm<3000) → (G[0,20] v<65)`,
  CC5 `G[0,72] F[0,8]((G[0,5] y2−y1≥9) → (G[5,20] y5−y4≥9))`, CC4 `G[0,65] F[0,30] G[0,5] y5−y4≥8`.
  Verification (done before results, `research/benchmark_verification.md`): formulas identical to ARCH-COMP 2025 Table 2
  and to llm-falsifier `archcomp/{autotrans,cc}_all_specs.py` (non-strict ≤ there; same robustness value); feasible
  mid-difficulty in Instance 1 (ARCH-COMP 2025: e.g. Ψ-TaLiRo AT6b 9/10, AT6c 10/10, CC5 10/10 within 1500 sims).
  **Decision: AT6b/AT6c are kept (no replacement).** Replacement rule had they failed: AT6a / AT6abc, decided here.
* **Step C**: AT51, AT54 (flat; counterexample-only), AT1, CC1 (easy controls) — v1 pilot data + B3 reference;
  v2 runs on them only if time remains after §10 stage 3.
* Excluded: NN/NNx (neural-network controller, requires Deep Learning toolbox models not in our package), SC
  (steam condenser; not in our package); AFC/Step D only after a feasibility check — not tonight.
* "Better than LLM-Falsifier" and "best overall" are reported separately.

## 4. Fairness
Same SUT, spec, ranges, budget, evaluator (every attempted sim counts; duplicates count; stop at first violation),
initial design, candidate generator + seeds, seed matching, failure criterion for all surrogate arms. B3
(LLM-Falsifier) generates its own inputs (disclosed). gpt-5-mini is used for both B3 and H-code. Laya: laya 0.4.17,
Router model "multilingual" (model id laya-rl-agent), checkpoint max_len 1024.

## 5. Budget, seeds, checkpoints
Budget 100 simulations (as the LLM-Falsifier paper; ARCH-COMP uses 1500 — results are not comparable to ARCH tables).
Checkpoints B ∈ {10, 25, 50, 75, 100} (FR@B, best ρ@B from the per-evaluation logs). Initial design 12, batch 12.
Surrogate family: seeds 1–30 (run seed-major so partial results stay seed-matched). B3: as many seeds as the cost cap
($60 total gpt-5-mini this session) and time allow, target ≥ 10 per main spec; the actual count is reported.

## 6. Components
### 6.1 Candidate generator (no fixed pool; `methods_v2.candidates`)
Initial design: first 12 points of scrambled Sobol (seed 9100+seed), shared by every arm. Each round r: 192 scrambled
Sobol (seed 9200+1000·seed+r) + 64 extreme samples (rng 9400+1000·seed+r; per signal, equally likely: all-min,
all-max, random corner of control points, hold segment = contiguous control points held at min or max, rest uniform)
+ 256 trust-region samples x_best + U(−0.1, 0.1)^d clipped (rng 9300+1000·seed+r). Duplicates and already-evaluated
points removed. The source of every selected point is logged (`cand_source`); presence of extremes is checked in smoke.
### 6.2 H-code / H-spec (gpt-5-mini; `hint_functions_gen.py`, frozen by hash in this commit)
Once per (spec, variant), reasoning effort high, 8 functions f(sig)→float of the candidate input signal. code variant =
task + interface + spec text + full `code_context`; spec variant = without model source (H-spec). Prompts never contain
H-human, pilot results, simulation results or robustness. Static AST sandbox check (numpy/math only; no
open/eval/exec/getattr/dunder), validation on the v1 Sobol pool INPUTS: finite, deterministic, ≤ 20 ms/call,
non-constant; failing functions dropped. If a module has 0 valid functions, exactly one regeneration with the identical
prompt (attempt-1 files kept). Stored functions only are used during search; calls/tokens/cost logged.
### 6.3 Laya (`laya_v2.py`, question bank frozen in this commit)
(a) **Fill-in-the-blank**: 10 system-agnostic templates (`hint_lib.TEMPLATES`): first_cross_time(X,θ,W), integral(X,W),
time_above(X,θ,W), max_value(X,W), min_value(X,W), n_crossings(X,θ,W), max_rate(X,W), longest_above(X,θ,W),
time_at_max(X,W) (upper saturation), time_at_min(X,W) (lower saturation). Written by the experimenter from a generic
list of signal-temporal statistics (first passage, integral, occupation time, extrema, crossings, slope, excursion,
saturation), no system-specific value; the author had seen pilot aggregates (disclosed); not a copy of H-human (no gear,
schedule or control point notion), overlap risk: time_above(throttle, θ=shift breakpoint).
Options parsed mechanically from code/spec, positions shuffled with SLOT_SEED = 20261121 (recorded):
X = root inputs (GT set) + up to 3 other code port names; W = every temporal-operator window of the spec of length
≥ 1 s (GT set; so specs with different windows get different options) + generic distractors, ≥ 5 options;
θ = exactly one GT value + up to 2 non-GT code constants in X's range + random non-code values (6 options).
**Ground truth θ**: breakpoints of lookup-table blocks whose input line comes directly from an Inport named X
(case-insensitive) in any subsystem, inside X's open range; none → θ accuracy N/A. Accuracy per slot reported vs
chance = |GT ∩ options| / |options|. Non-input X → template not computable (dropped, logged).
(b) **Importance**: over the merged list (H-code functions + filled templates) per spec, MC importance {essential,
useful, irrelevant} and direction {more_likely, less_likely, no_effect}; importance = P(ess)+0.5P(useful).
(c) **Priors, no multiplicative weights**: v_k = importance_k / mean, clipped [0.05, 20]. GP: log ℓ_k ~ N(log(1/√v_k), 1²)
on hint dims, added to the negative log marginal likelihood (MAP-II; data override the prior as n grows), x dims flat.
Bayesian ridge: w ~ N(0, τ² diag(v)) on [F, F²] (x dims v=1), τ², σ² by evidence on a fixed log grid; Thompson batch.
(d) **No truncation**: code split into sections (≤ 1400 chars, re-split when a call reports truncation/dropped tokens/
truncated questions); per-section probabilities averaged; every call logged with usage. State = spec text + section.
### 6.4 H-human (P1; `human_features.py`): AT = v1 A1 shift-schedule distances (4); CC = leader-car model from the Car 1
chart (mean speed [0,50], [50,100], min acceleration, displacement at 100 s). Written from code only.
### 6.5 Surrogates: GP Matern-5/2 ARD + White, normalize_y, LCB μ−2σ, Kriging-believer batch 12; B2/O2 sklearn
BayesianRidge on [F,F²] + Thompson. Inputs = x (unit) + z-scored hint features (z statistics from the v1 pool inputs).

## 7. Arms (`runner_v2.METHODS`)
Main: B0_random (uniform), B0g_gen_random (random choice among generated candidates), B1_gp, B2_ridge, B3 LLM-Falsifier
(official LLMGB/MP4 prompt, gpt-5-mini, effort high, output-time selection at control-point times, critical time;
key from env), P1_gp_human, O1_gp_hcode, O2_ridge_hcode, **O3_gp_laya (proposed: Laya-filled templates + Laya
importance ARD prior; no H-code features)**, O4_gp_hcode_laya (H-code + Laya templates, Laya prior).
Pilot+gate arms: B0, B0g, B1, P1, O1, O3. Optional (not tonight): Dual Annealing, CMA-ES, TuRBO, H-piBO (§6.4 brief).

## 8. Ablations (as time allows, same init/generator/seeds/GP/acquisition/budget)
AB_fillonly_gp (Laya fill-in, no prior), AB_imponly_gp (random option values in blanks, rng SLOT_SEED+1, + Laya
importance on those), O3 = both; AB_O3_ridge; AB_hspec_gp (H-spec); AB_hshuffle_gp (Laya importances permuted over the
menu, rng 777000+seed); AB_hrandom_gp (random tanh features, same dims as O3, rng 555000+seed); AB_menu_flat_gp.
H-numeric is not implemented tonight (not defined precisely enough to freeze; reported as not run).
Contamination (time permitting): (i) renamed: identifiers in code_context replaced by meaningless tokens (sig01…,
blk01…) and spec signal names likewise → regenerate H-code, rerun Laya fill/importance, rerun O1, O3, B3; (ii)
threshold-changed: AT6b with speed threshold 50→48 and rpm 3000→2900 (spec "AT6b_thr") → H-code, O3, B3 rerun.

## 9. Stages
1. **Smoke**: F16, STL check (B3 replay agreement), generator check (extremes present), GP/Ridge fit+select, feature
   generation + Laya with 0 truncation, seed reproducibility (same seed → identical first batch).
2. **Pilot + gate**: AT6b, AT6c, budget 100, seeds 1–3, arms B0, B0g, B1, P1, O1, O3 (bug check + signal existence; no
   performance claims). **Gate** (`gate_v2.py`) on NEW candidates (150 Sobol seed 7000 + 50 extremes rng 7001 = 200
   sims per spec) for AT6b, AT6c, CC5, CC4: per family (H-human, H-code, H-laya; plus Laya score) statistic = max_k
   |Spearman(h_k, ρ)|, permutation p (2000 perms, rng 7002, same max) — **pass = |ρ| ≥ 0.3 AND p < 0.05**.
   §9.3 flat rule: a spec whose gate robustness has < 10 distinct values is FLAT → counterexample-only reporting.
   Specs where H-human fails → "test lacks discriminative power", excluded from hint-method ranking (still run/reported).
3. **Main**: specs that are not flat (gate) → 30 seeds × main arms; B3 started early in parallel on all four main specs.
4. Ablations / contamination as time allows.

## 10. Metrics and statistics
FR@B (Wilson 95 % CI), TTFF (first index with ρ < 0; censored at 101), best ρ@B; secondary: LLM calls/tokens/cost
(Laya, gpt-5-mini features, LLM-Falsifier separately), wall time, surrogate time, wall time to first violation,
invalid and duplicate rates, Laya fill-in accuracy, truncation count. Raw per-seed records kept. Paired comparisons by
seed: TTFF difference with paired bootstrap 95 % CI (10,000 resamples) and exact sign-flip permutation p; FR difference by
McNemar exact; Holm correction across the comparisons of each reference contrast family per spec. ECDF/survival of TTFF.

## 11. Interpretation rules (fixed before running)
* O3 ≈ O1/O2 → "effect comes from generative features, no additional Laya contribution".
* O3 > O1/O2 → Laya contribution; then use the §8 decomposition (fill-in only / importance only / both).
* Nothing beats B0g → "effect comes from the candidate generator".
* Specs where P1 does not beat B1 → no ranking of hint methods on that spec.
* "≈" / ">" means: Holm-adjusted p < 0.05 on TTFF (or FR) with a CI excluding 0 → ">"; otherwise "≈ (no detectable
  difference)". Unmeasured results are never filled in.

## 12. Independence and honesty
Robustness, outcomes, simulation results and H-human never reach gpt-5-mini prompts, Laya or hint functions. No oracle
or stub replaces Laya. Synthetic `--mock` runs are plumbing tests only. Losses are reported. Nothing un-run is claimed.

## 13. Frozen artefacts (sha256 prefix at this commit)
`hint_functions_gen.py`, `laya_v2.py`, `hint_lib.py` (templates, slot/GT rules), `methods_v2.py`, `runner_v2.py`,
`gate_v2.py`, `human_features.py`, `code_context.py` — hashes in `research/frozen_hashes_v2final.txt`.

## 14. Deviations / history log
1. The v2 draft (87e1cbe) was superseded **before any v2 campaign ran** (no v2 pilot/main simulation existed).
   Draft-time computations: (a) gpt-5-mini H-code/H-spec libraries for AT1, AT51, AT54, CC1, CC4 were generated at
   87e1cbe; the prompt builder is unchanged in v2-final and the regenerated prompts are byte-identical (checked), so
   they are **reused**; (b) Laya fill-in for those 5 specs ran with the draft template list (8 templates, outer-window
   GT) → **superseded**, moved to `results/superseded_draft_87e1cbe/laya_v2/`, re-run under v2-final.
   Synthetic `--mock` plumbing runs only (not results).
2. AT54 code-variant module failed validation (all 8 functions: `dict.get() takes no keyword arguments`); per §6.2 one
   regeneration is allowed (observed under the draft, rule fixed here before the retry).
3. The v2 draft header said "~03:30 PT"; its actual commit time was 03:13 PT (typo).
4. (03:42 PT, after the pilot started; bug fix, no design change) PC numpy 2.4.6 has no `np.trapz`, used by some
   stored gpt-5-mini functions (validated on the box numpy); O1 pilot campaigns crashed before any O1 result. Fix:
   `hint_lib` aliases `np.trapz = np.trapezoid` (identical numerics) when missing. Pilot lanes resumed.
5. The v2-final header time "~03:50" is approximate; the freeze commit 787eb54 was made at ~03:24 PT (box clock).
6. Laya importance came out nearly uniform (e.g. AT6b 0.58–0.61 → v_k ≈ 1 ± 0.03), i.e. the frozen prior is almost
   flat; recorded as an observation, nothing changed.
7. (04:55–04:59 PT, scheduling only; no design change) Free PC memory allowed extra lanes: second main lanes for CC4
   (seeds 30→22), AT6c (30→21) and AT6b (30→23, then 1–3) run the same runner/config; campaigns are deterministic per
   (spec, method, seed) and skipped when their `.done` exists, so the seed set, not the lane, defines the data.
8. (05:45 PT, scheduling only) Extra B3 lane on AT6b/AT6c seeds 11–20 (protocol minimum was 10 seeds per spec);
   same LLM-Falsifier settings; reported n per cell.
9. (06:27 PT, scheduling only) Third AT6c lane for seeds 1–3 (same config; skip-if-done).
10. (06:41 PT, scheduling only) CC5 main complete (30 seeds × 9 arms); third CC4 lane for seeds 1,2,3,21,20,19.
11. (07:00 PT, scheduling only) Fourth CC4 lane for seeds 18,17.
12. (07:20 PT) Interpretation-rule wording 'O3 > O1/O2' was ambiguous when O3 beats only one of them (AT6b: O3 > O2 ridge, O3 ≈ O1 GP). Reported as mixed; decomposition ablations (AB_*) launched on AT6b seeds 1–10 in results/raw/v2_ablation (scheduling, no design change).
