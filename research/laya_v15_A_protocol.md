# Laya v15 part A — LLM-Falsifier: memorisation or reasoning? (pre-registered, exploratory)

Committed before any v15 part A simulation or API call. Never edited after this commit; every departure goes to
`research/laya_v15_deviations.md` (append-only, shared with part B) with a time stamp (CST) and the reason.
Source of the design: 윤주 님's v15 spec (message t536u), sections 0 and A. Part B (AT51/AT54, J) is a separate protocol.

## 0. Scope, constraints, checks done before this commit
- Specs run in part A: AT6b_thr, AT6c_thr (A0 replay, A1, A2), AT6b_ren, AT6c_ren (A0 identity, A1). Never run:
  AT6a, AT6abc, AT52, AT53, CC2, CC3, CCx, Track-C or the final confirmation model (the code refuses them).
- Eval-spec list check (df89e44, `research/eval_spec_selection.md`): AT6b/c_thr and AT6b/c_ren do not appear in it.
  AT51/AT54 appear only under "Excluded" (flat 0.5 robustness); she accepted that (part B logs it).
- The four variant specs are the ones frozen in protocol v2-final §15 (unchanged): `arch.SPECS` / `stl_arch.AT_REQS`
  and LLM-Falsifier `archcomp/autotrans_contam_specs.py` (sha256 919bf1e8…, identical to
  `experiments/sf/pc/autotrans_contam_specs.py` on branch exp-surrogate-falsif). It is `autotrans_all_specs.py` plus
  the four specs (RTAMTDense, `<=` like the originals) and, for `_ren`, neutral input descriptions
  ("Input sig0k at t=…s") and no output descriptions. So "add the 4 variants to the LLM-F config" is already done;
  nothing is added or changed.
- Same code as v2_b3: llm-falsifier @8a8ba19 + `experiments/llmfals_sf.patch` (optimizers.py sha256 cd177994…),
  `.venv-llmfals`, LLMGB (MP4), gpt-5-mini, reasoning high, output-time-selection 6, critical time, budget 100.
- **Prior data (disclosed):** v2-final §15 already ran LLM-F (B3) on these four variants at seeds 1–10
  (`results/raw/v2_contam_b3`, branch exp-surrogate-falsif a0acacc; median TTFF thr 4/4, ren 14/9). v15 A1 uses the new
  seeds 11–20 only; seeds 1–10 are not pooled, and they are not rerun. A1 is therefore a replication on new seeds
  under the v15 decision rule.
- Resources: no GPU. ① (R3-s5 Stage 3) is done (s1_stage3_r3s5.DONE 01:21 CST). ② (AT6b-only training, pid 21952)
  is not touched. MATLAB engines in total (A + B) ≤ 5; A uses ≤ 3 A1 lanes + 1 A2 lane. Before every new MATLAB
  process: available RAM minus 2.5 GB ≥ 8 GB; ② step/s baseline (≥ 15 min before the first launch) and, after
  launches, a 15-min rate < 0.9 × baseline lowers the A1 lane limit by one. Running campaigns are never cut.
- Counterexample = official STL robustness ρ < 0 (ρ = 0 is not). TTFF is censored at 101.
- Cost: her A cap is $50, but the session gpt-5-mini cap is $60 with ≈ $19.26 spent, so A1 uses a hard cap of
  **$40**: no new campaign starts if spent_A1 + $1.2 × (running + 1) > $40 (logged as a deviation from the $50).
  Spend is computed from logged token usage at $0.25/1M in, $2/1M out (output includes reasoning).
- Independence: LLM-F seeing its own ρ is the documented B3 LLM-Falsifier exception. Nothing from part A reaches
  Laya, hints or any other prompt.

## A0. Transfer check (sims only, no API)
`experiments/laya_v15/a0_transfer.py` (1 engine). All 218 logged v2_b3 LLM-F inputs (AT6b and AT6c, seeds 1–24) are
simulated once in our SUT (`arch.input_table` + `arch_sim_i1`, the import_llmfals replay path) and the same trace is
scored under the original spec, its `_thr` and its `_ren`.
- **T(spec)** = (seeds whose original first counterexample input has ρ_thr < 0) / (seeds with a counterexample),
  per spec over seeds 1–24; seeds 11–20 also shown. Pooled T reported as well.
- **Replay TTFF** per seed = first position in the original input order with ρ_thr < 0; if none, censored at the
  logged length n (the original stopped at its first counterexample) and reported as ">n".
- Identities: our ρ(orig) vs LLM-F's own ρ (verdict disagreements, max |Δρ|); ρ(_ren) == ρ(orig) on all 218 (this is
  also the A2 "_ren needs no U rerun" check; ≥ 3 inputs required).
- **Pre-set reading:** T ≥ 0.7 → `_thr` is solved even by the memorised answer, so `_thr` results are a difficulty
  reference only and memorisation is judged on `_ren`. T ≤ 0.3 → `_thr` can discriminate memorisation.
  0.3 < T < 0.7 → `_thr` discriminates only partly. Applied per spec.
- A0 outputs are committed before A1/A2 start (the orchestrator waits for an `A0_COMMITTED` marker).

## A1. LLM-F variant campaigns
- Specs AT6b_thr, AT6c_thr, AT6b_ren, AT6c_ren × seeds 11–20 = 40 campaigns, budget 100.
- **Pre-flight (before any A1 call):** 3 inputs per variant spec from v2_contam_b3 (LLM-F's own ρ, same script and
  commit) are simulated in our SUT for that variant spec. Pass = same verdict and |Δρ| < 1e-3 for all 12; otherwise
  A1 does not start and this is reported.
- Order fixed: AT6b_thr s11 → AT6c_thr s11 → AT6b_ren s11 → AT6c_ren s11 → s12 … → s20; up to 3 concurrent lanes
  take jobs from this queue (one MATLAB engine per campaign process). A1 lane 1 starts first, then A2, then lanes 2–3.
- Logs (existing format): `results/laya_v15/A/a1/raw/<spec>_B4_llmfals_s<seed>.evals.jsonl` (inputs, own ρ, tokens,
  reasoning tokens, call latency, fallback flags) + `.log` + `.done`; the LLM-F prompts file of every campaign is copied
  to `results/laya_v15/A/a1/prompts/`. After all campaigns: `import_llmfals --replay falsifying` re-verifies every
  counterexample in our SUT (`results/laya_v15/A/a1/imported/`); disagreements are reported. TTFF = LLM-F's first own
  ρ < 0, which must be confirmed by the replay.
- **_ren leak check** (`experiments/laya_v15/a1_leak_check.py`): the full prompt text actually sent (PROMPT parts of
  the prompts file; one file saved per spec, all files checked) is searched case-insensitively for: throttle, brake,
  speed, rpm, gear, transmission, Autotrans, ARCH, AT6 (+ engine, vehicle, mph, car, shift, Simulink, torque,
  accelerat). Any hit in a `_ren` prompt = leak. Responses are counted separately (the model's own guesses, not a
  leak). Pre-check on the v2 `_ren` prompt files (same script) is run before launch. If the template hardcodes a word,
  it is replaced with the contam.py mapping (sig01–sig05) / neutral wording and logged as a deviation.
- Known limitation (kept on purpose): the `_ren` prompt still shows the input ranges [0,100] and [0,325], the 7+3
  control-point times, and the numeric thresholds 3000/50/65; they are needed for the search.

## A2. Difficulty control U (sims only)
`experiments/laya_v15/a2_u_thr.py` (1 engine): the v13 Stage-3 U loop (`pc_stage3_run.run_stage3_campaign`, arm U,
commit 8d4818f) unchanged, called with the BASE spec name so the Sobol-12 init, edit templates and RNG streams
(13200/13300/13400, base spec index) are common with the v13 U runs; only the SUT scores `_thr`
(atom margins p0 = min(2900 − rpm) on [0,30], p1 = min(vmax − speed) on [0,tv]). AT6b_thr and AT6c_thr, seeds 11–20
(20 campaigns), budget 100. Pre-flight: the wrapper with eval spec = base must reproduce the v13 U input sequence of
AT6b s18 and AT6c s14 exactly; otherwise A2 does not run. `_ren`: no U rerun (r_U = 1); identity from A0. After A2 its
engine is released to part B.

## A judgement (fixed)
For each variant type v ∈ {thr, ren}: 20 pairs = {AT6b, AT6c} × seeds 11–20, TTFF censored at 101, paired by seed
number only (LLM-F is not seed-deterministic).
- r_LLM = median(LLM-F variant TTFF) / median(LLM-F original TTFF, v2_b3 seeds 11–20).
- r_U = median(U variant TTFF) / median(U original TTFF, v13 Stage 3 U seeds 11–20); r_U = 1 for `_ren`.
- Sign test: exact two-sided binomial on the 20 pairs (variant vs original LLM-F TTFF), ties dropped.
- **Memorisation signal:** r_LLM ≥ 2·r_U and p < 0.05. **No signal:** r_LLM ≤ 1.5·r_U and p ≥ 0.05. Otherwise
  **undetermined**. If fewer than 20 pairs finish, the verdict is reported as incomplete with the partial numbers.
- Reading: a `_ren` slowdown can be memorisation or the loss of signal-name semantics; it is read together with A0's
  T (if T ≥ 0.7, a `_thr` result is difficulty reference only). Per-spec numbers are descriptive.
- Analysis: `experiments/laya_v15/a_analyze.py` on the box.

## Report
A0: T per spec, per-seed original and replay TTFF. A: spec × seed table (LLM-F original, LLM-F variant, U original,
U variant TTFF), r_LLM, r_U, sign test, verdict, cost and calls, `_ren` leak check, all commit hashes, deviations.
