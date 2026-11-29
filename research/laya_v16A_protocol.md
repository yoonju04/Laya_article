# Laya v16-A — `_thr2`: names kept, memorised answers voided (pre-registered, exploratory)

Committed before any v16-A selection simulation, LLM call or U run. Never edited after this commit; every departure goes to
`research/laya_v16A_deviations.md` (append-only) as a time-stamped (CST) [A] (procedure/infra) or [B] (anything touching
selection, data or analysis) entry with the reason. Source: 윤주 님's message t558u item 2 (2026-11-28). Conventions follow
`research/laya_v15_A_protocol.md` (v15 A); everything not stated here is as in v15 A.

## 0. Question and pre-written reading
v15 A: `_thr` (2900 rpm, 48/62 mph) gave no signal (r_LLM 0.80 vs r_U 0.81) but its memorised-answer transfer was T = 0.42,
so memorised answers still solved it; `_ren` gave a memorisation signal (r_LLM 3.1 vs r_U 1.0) that can also be read as loss of
name semantics. `_thr2` keeps every signal name and description (as AT6b/AT6c) and moves the thresholds so that the 48 v2_b3
original counterexamples (almost) no longer falsify it (T ≤ 0.1), while the requirement stays at least half as falsifiable for
quasi-random search.
**Pre-written interpretation (fixed now):**
- r_LLM ≈ r_U (operationalised as the v15 "no signal" rule: r_LLM ≤ 1.5·r_U and p ≥ 0.05) → **"이름 뜻으로 추론"**: with the
  memorised answers voided and names kept, LLM-F slows no more than U, so its speed comes from reasoning with the signal
  meanings, and the v15 `_ren` slowdown is read as loss of name semantics.
- r_LLM ≥ 2·r_U (with p < 0.05, the v15 "memorisation signal" rule) → **"답 재사용 암기"**: voiding the stored answers slows
  LLM-F although the names are kept, so it was reusing remembered answers.
- Otherwise → undetermined (reported as such, no reinterpretation).

## 1. Scope and constraints
- Specs: AT6b_thr2, AT6c_thr2 only (plus replay of the original AT6b/AT6c counterexamples for selection). Never run AT6a,
  AT6abc, AT52, AT53, CC2, CC3, CCx, Track-C, or the final confirmation model (the code refuses them).
- Form (only the two thresholds change; windows unchanged): AT6b_thr2 = `(G[0,30] (rpm < W)) -> (G[0,8] (speed < V))`,
  AT6c_thr2 = `(G[0,30] (rpm < W)) -> (G[0,20] (speed < V))`. Counterexample = ρ < 0 (ρ = 0 is not). Our robustness:
  `experiments/sf/stl_arch._at6` on the 0.01 s grid; LLM-F: RTAMTDense with `<=` exactly like its AT6b/AT6c (same value).
- Independence: LLM-F seeing its own ρ is the documented B3 LLM-Falsifier exception (as v15 A). No selection number
  (T, Sobol counts) and no outcome reaches any prompt; the LLM-F prompt contains only the spec text its runner builds. Nothing
  from v16-A reaches Laya, hints or any other prompt.
- Resources (PC): MATLAB engines in total ≤ 5; before every new MATLAB process: available RAM − 2500 MB ≥ 4096 MB and available
  commit ≥ 5000 MB; never kill MATLAB or any process not started by v16-A; a `results/laya_v16/A/PAUSE` file blocks new
  launches (running campaigns are never cut); restart adopts running children by command line.

## 2. Selection rule (sims only, no API) — fixed before any selection compute
Per spec b ∈ {AT6b (tv 8, V0 50), AT6c (tv 20, V0 65)}, W0 = 3000.
**Grid (exact):**
- W ∈ {2600, 2625, 2650, …, 2900} (step 25 rpm, 13 values).
- AT6b: V ∈ {50, 49, …, 40} (step 1 mph, 11 values). AT6c: V ∈ {65, 64, …, 52} (step 1 mph, 14 values).
  (V from the original value down to 0.8·V0.) → 143 and 182 combinations.

**(i) T — memorised-answer transfer.** The 48 v2_b3 original counterexamples = for each of AT6b and AT6c and each seed 1–24 of
`results/raw/v2_b3`, the input at LLM-F's first own ρ < 0 (same 48 inputs as v15 A0; v15 A0 found one for every seed). Each is
simulated once in our SUT (`arch.input_table` + `arch_sim_i1`, the A0 path). For a combination (W, V) of spec b:
- T_own = share of b's own 24 counterexamples with ρ_(W,V) < 0; T_all = share of all 48 (AT6b + AT6c) with ρ_(W,V) < 0, both
  scored under b's (tv, W, V). Criterion (i): **T_own ≤ 0.1 and T_all ≤ 0.1** (both; T_all alone could be looser).

**(ii) Sobol falsifiability.** 2,000 points = the first 2,000 rows of `scipy.stats.qmc.Sobol(d=10, scramble=True,
seed=1600).random_base2(m=11)` in the unit cube, mapped by `arch.input_table` (identical for AT6b and AT6c), each simulated
once. N(b, W, V) = number of points with ρ_(W,V) < 0 under b's window; N0(b) = the same count under the original spec
(3000, V0). Criterion (ii): **N(b, W, V) ≥ 0.5 · N0(b)**. If N0(b) = 0 the criterion is undefined: selection stops for b and
this is reported (no substitute rule).

**Scoring from one trace (exact, no re-simulation per combination).** Per trace on the 0.01 s linear grid:
R = max rpm on [0,30] and S_tv = max speed on [0,tv] (as `-stl_arch.G(-x, a, b)`); then ρ_(W,V) = max(R − W, V − S_tv),
which equals `_at6(v, w, tv, V, W)` (a min commutes with a constant shift). Check before use: for every simulated trace the
formula must equal `arch.robustness_from_trace` for AT6b, AT6c, AT6b_thr, AT6c_thr within 1e-9; any mismatch stops selection.

**Choice.** Eligible = (i) and (ii). Distance d(W, V) = (3000 − W)/3000 + (V0 − V)/V0 (sum of relative changes). Pick the
eligible combination with the smallest d; ties → larger W, then larger V. One combination per spec, chosen independently.
**If no combination is eligible for a spec, stop and report; the rule is not loosened.**
Compute: `experiments/laya_v16/a_select_sims.py` (PC, ≤ 3 engines, shards of the Sobol set), `experiments/laya_v16/a_select.py`
(pure, box). Outputs under `results/laya_v16/A/select/`. The selection table (all combinations: T_own, T_all, N, N/N0, d,
eligible) and the chosen thresholds are committed **before any LLM-F or U run**, in the same commit as the spec registration
(`arch.SPECS`, `stl_arch.AT_REQS`, LLM-F `archcomp/autotrans_thr2_specs.py` = `autotrans_contam_specs.py` plus the two
`_thr2` specs, default (named) descriptions; the existing contam file is not changed).

## 3. Runs
- **LLM-F:** AT6b_thr2, AT6c_thr2 × seeds 11–20 = 20 campaigns, budget 100, same code and settings as v15 A1:
  llm-falsifier @8a8ba19 + `experiments/llmfals_sf.patch`, `.venv-llmfals`, LLMGB, gpt-5-mini, reasoning high,
  `--output-time-selection 6 --include-critical-time`, same command line except the script name. Order fixed:
  AT6b_thr2 s11 → AT6c_thr2 s11 → s12 … → s20; up to 3 concurrent lanes (one engine each).
- **U (difficulty control):** the v15 A2 wrapper (v13 Stage-3 U loop unchanged, BASE spec name for Sobol-12 init / templates /
  RNG streams, only the SUT scores `_thr2`), AT6b_thr2 and AT6c_thr2 × seeds 11–20 = 20 campaigns, budget 100, 1 lane. Pre-flight:
  the v15 A2 CRN check (AT6b s18, AT6c s14 reproduce the v13 U sequence with eval spec = base) is rerun; if it fails, U is not run.
- **Originals (reused, not rerun):** LLM-F = `results/raw/v2_b3` AT6b/AT6c seeds 11–20 (the v15 A originals); U = v13 Stage 3
  U `results/laya_v13/stage3/{at6b,at6c}/campaigns.jsonl` seeds 11–20 (the v15 A originals). The protocol does not require
  rerunning them.
- **Cost cap $15 (code-enforced):** no new LLM-F campaign starts if spent + $1.2 × (running + 1) > $15; spent from logged tokens
  at $0.25/1M in, $2/1M out (output includes reasoning). Running campaigns are not cut.
- Logs as v15 A1: `results/laya_v16/A/llmf/raw/<spec>_B4_llmfals_s<seed>.evals.jsonl/.log/.done`, prompts copied to
  `results/laya_v16/A/llmf/prompts/`; U: `results/laya_v16/A/u/`. After all campaigns `import_llmfals --replay falsifying`
  re-verifies every LLM-F counterexample in our SUT (this replaces v15 A1's contam pre-flight, which needs earlier LLM-F runs of
  the same spec that do not exist for `_thr2`); TTFF = LLM-F's first own ρ < 0, which must be confirmed by the replay;
  disagreements are reported.

## 4. Judgement (identical to v15 A)
20 pairs = {AT6b, AT6c} × seeds 11–20, TTFF censored at 101, paired by seed number.
- r_LLM = median(LLM-F `_thr2` TTFF) / median(LLM-F original TTFF, v2_b3 seeds 11–20).
- r_U = median(U `_thr2` TTFF) / median(U original TTFF, v13 Stage 3 U seeds 11–20).
- Sign test: exact two-sided binomial on the 20 pairs (variant vs original LLM-F TTFF), ties dropped.
- **Memorisation signal:** r_LLM ≥ 2·r_U and p < 0.05. **No signal:** r_LLM ≤ 1.5·r_U and p ≥ 0.05. Otherwise
  **undetermined**. Fewer than 20 finished pairs → reported as incomplete with the partial numbers.
- Reading: §0. Per-spec numbers, the U sign test and the v15 `_thr`/`_ren` numbers are descriptive only.
- Analysis: `experiments/laya_v16/a_analyze.py` (box), reusing the v15 `a_analyze` functions.

## Report
Protocol hash; selection table and chosen (W, V), T_own, T_all, N/N0 per spec; launch state; spec × seed table, r_LLM, r_U,
sign test, verdict with the §0 reading, cost and calls, replay disagreements, deviations, all commit hashes.
