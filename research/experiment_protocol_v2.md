> **SUPERSEDED DRAFT (never used for any v2 run).** Frozen at 87e1cbe before the user brief t423u; superseded by `research/experiment_protocol.md` (v2-final) before any v2 campaign ran. Kept for the record.

# Experiment protocol v2 (FROZEN at the commit that adds this file; written 2026-11-21 ~03:30 PT)

**Status: frozen before any v2 hint generation, Laya call or v2 campaign has run.** Every v2 result must be produced
by the code at (or a later commit that changes only result files after) the commit that adds this file. Any later change
to a frozen item is logged in §10 as a deviation, with its reason.

## 0. Why v2 exists — changed AFTER the pilot (explicitly post-hoc)

Protocol v1 (`research/experiment_protocol.md`, frozen at 299b563) was piloted (budget 48, seeds 1–3). The pilot
exposed two design defects, so v2 is a **post-pilot redesign**, not a pre-registered protocol in the strict sense. Its
results can only be read as a second pilot; confirmatory claims need Phase 6 under this frozen v2.

1. **Fixed candidate pool (v1 §4.1).** All pool-based arms chose among the same 1024 Sobol rows, and for AT1, AT51,
   AT54 and CC4 none of these rows falsifies (pool oracle: 0 violating rows), so FR = 0 was guaranteed for every pool
   arm regardless of the surrogate. v2 draws **fresh candidates every round** from one generator shared by all
   surrogate arms (§3).
2. **The v1 Laya hint pipeline was buggy/uninformative** (diagnosed in the pilot and by the user):
   * *truncation*: the AT state (requirement + candidate + digest) was 1319–1372 tokens against Laya's 1024-token
     context; 1024/1024 AT calls were truncated (input_tokens = 3,145,728 = 1024 calls × 3 questions × 1024);
   * *per-candidate querying*: 1024 calls × 3 questions per spec (1.7–3.1 s each), i.e. asking a classifier to
     "simulate" the plant in its head for each input;
   * *spec-insensitivity*: generic questions did not contain the spec's window/threshold; AT51 vs AT54 hints had
     Spearman 0.98–1.00 with each other; hint–robustness Spearman on the pool was |ρ_s| ≤ 0.09 (A1 hand features: −0.51 to
     −0.55 on AT1);
   * the v1 digest also lost information (arrays cut at 24 numbers, Stateflow initial values never extracted,
     non-Stateflow blocks and signal lines absent).
   v2 uses Laya **once per spec, to rate/fill FUNCTIONS, never candidates** (§5), on an untruncated, chunked code
   rendering (`experiments/sf/code_context.py`).

## 1. Hypothesis (unchanged in substance)
LLM-derived source-code knowledge, delivered as hint features to lightweight surrogates (GP, Bayesian ridge), finds
violations in fewer simulations than the same surrogates without hints, than generic LLM-written features, and than
existing falsifiers, under identical simulation budgets.

## 2. Benchmarks, SUT, metrics (unchanged from v1)
ARCH-COMP FALS Instance 1, Ψ-TaLiRo/LLM-Falsifier parameterisation (`experiments/sf/arch.py`); specs AT1, AT51, AT54,
CC1, CC4; discrete-time STL robustness on a 0.01 s grid; falsified iff ρ < 0; every attempted simulation (also
invalid or duplicate) counts against the budget; campaigns stop at the first violation.
Metrics: FR (Wilson 95 % CI), TTFF (right-censored at budget + 1), best ρ, wall/sim/acquisition time, LLM tokens and
estimated cost. Paired comparisons by seed; bootstrap CIs (10,000 resamples) for TTFF / best-ρ differences.

## 3. Candidate generation (NEW; identical for every surrogate arm) — `experiments/sf/methods_v2.py`
* Initial design: first 12 points of a scrambled Sobol sequence (scipy `qmc.Sobol`, scramble seed 9100 + seed),
  shared by **every** arm including random search, TuRBO-1 (first trust region seeded with it) and CMA-ES (x0 = best of it).
* Each round r ≥ 1: 256 fresh scrambled-Sobol points (scramble seed 9200 + 1000·seed + r) + 256 local Gaussian
  perturbations (sd 0.1 per unit coordinate, clipped to [0,1]): 64 around each of the 4 best valid points so far
  (rng 9300 + 1000·seed + r). Already evaluated points are removed. Batch of 12 per round.
* B0 random: uniform random batches of 12 after the shared initial design (rng seed + 1000).
* TuRBO-1 / CMA-ES generate their own candidates by design (as in v1).

## 4. Hint function library — gpt-5-mini, generative (Step A) — `experiments/sf/hint_functions_gen.py`
* Once per (spec, variant); model `gpt-5-mini`, reasoning effort high; key from the process env only.
* variant **code**: prompt = task + input interface + spec text (`hint_lib.spec_text`: exact STL formula, outer window,
  violation rule, outputs, input ranges/parameterisation) + the full `code_context` of the model.
  variant **spec**: same prompt without any model source (CAAFE-style spec-only control).
* Asks for exactly 8 functions `f(sig) -> float` of the candidate input signal (the same pchip input table the
  simulator receives); numpy/math only.
* **No robustness, simulation output, verdict or pilot result is in any prompt.**
* Saved under `results/hint_functions/<variant>/`: prompt, raw API response, extracted `.py`, `validation.json`,
  `usage.jsonl` (tokens, $0.25/M input + $2/M output estimate).
* Validation (inputs only, on the 1024-row v1 Sobol pool inputs): static AST check (only numpy/math imports; no
  open/eval/exec/getattr/dunder), finite on every row, deterministic (two passes identical), mean ≤ 20 ms per call,
  non-constant. Failing functions are dropped and listed. The library is committed once; it is not regenerated.

## 5. Laya (Step B) — `experiments/sf/laya_v2.py` (laya 0.4.17, Router model "multilingual")
### 5.0 Calls
State of every call = `REQUIREMENT: <spec_text>` + one section of `code_context`. Sections are cut at line boundaries
(start 1400 chars); a call whose usage reports any truncation, dropped state token or truncated question is discarded
and its section split in two (logged as `resplit`). Context = the checkpoint's trained `max_len` = 1024 (not
extended). For each question, option probabilities are **averaged over sections with equal weight**; the argmax of the
mean is the answer. Every call (section, usage, latency, probabilities) is logged in `results/laya_v2/<spec>.calls.jsonl`.
Every question text contains the exact STL formula and its outer window. Laya never sees a candidate input,
robustness value, simulation output or pilot result.

### 5.1 Generic TEMPLATE hint functions (fill-in-the-blank) — `hint_lib.TEMPLATES`
Eight system-agnostic templates, each a function of one input signal X, an optional level θ and a time window W:
1. `first_cross_time(X, θ, W)` time from the window start until X first reaches θ (window length if never)
2. `integral(X, W)` time integral of X over W
3. `time_above(X, θ, W)` total time X > θ in W
4. `max_value(X, W)`   5. `min_value(X, W)`
6. `n_crossings(X, θ, W)` number of crossings of level θ in W
7. `max_rate(X, W)` max |dX/dt| in W
8. `longest_above(X, θ, W)` longest contiguous run of X > θ in W

*How they were written:* by the agent, from a generic list of standard signal-temporal summary statistics
(first-passage time, integral, occupation time, extrema, level crossings, max slope, longest excursion), with no
system-specific value in them, before any v2 run and without consulting pilot data files. Disclosure: the author had
seen the pilot's aggregate results (all arms at FR = 0 on AT1/AT51/AT54/CC4; A1 hand features correlate on AT1).
They do **not** copy A1: A1 = signed distance between throttle control points and specific shift-schedule
thresholds of named gear pairs, computed per control point; no template references a gear, a schedule or a control
point. Overlap risk disclosed: `time_above(throttle, θ, W)` with θ a shift breakpoint is conceptually related.

### 5.2 Slot options and ground truth (defined here, before running) — `hint_lib.slot_options`
Options are built mechanically from `code_context` and the spec; option order is shuffled with
`numpy.random.default_rng([SLOT_SEED=20261121, sum(ord(c) for c in spec+template+X)])` (recorded in every output).
* **X** (asked per template): options = every root input of the benchmark (AT: throttle, brake; CC: throttle, brake)
  + up to 3 other port names occurring in the code (Inport/Outport names that are not root inputs) as distractors.
  **GT** = the set of root inputs (only inputs are computable features). Chance = #root inputs / #options.
  A template whose X answer is not a root input is *not computable* and dropped from the menu (logged).
* **W** (asked per template): options = the GT window + up to 4 generic distractors from
  {[0,T], [0,T/2], [T/2,T], [a,(a+b)/2], [(a+b)/2,b], [0,T/4]} (deduplicated, first 5).
  **GT** = the interval of the first (outermost) temporal operator of the spec formula (AT1 [0,20], AT51/AT54 [0,30],
  CC1 [0,100], CC4 [0,65]). Chance = 1/#options.
* **θ** (asked per θ-template after X is chosen): **GT** set G(X) = breakpoints (RowIndex / InputValues /
  BreakpointsForDimension1) of every lookup-table block whose input line comes directly from an Inport block named X
  (case-insensitive), in any subsystem, restricted to the open range of X. Options = exactly one value drawn from G(X)
  (seeded) + up to 2 code constants inside X's range that are not in G(X) + random non-code values in the range, 6 in
  total. Chance = 1/6. If G(X) is empty (e.g. brake on AT; both CC inputs) θ accuracy is **N/A** (reported as such),
  and the picked option is still used to build the feature.
  Known approximation of the GT rule: no tracing through intermediate blocks or subsystem boundaries.
* Laya's accuracy per slot (X, θ, W) is reported separately against GT, next to the chance level, per spec and pooled.

### 5.3 Menu and importance rating (selection) — `hint_lib.menu`, `laya_v2.phase_importance`
Menu(spec) = validated gpt-5-mini **code**-variant functions + computable filled templates (fixed order). Per spec,
per menu item, two questions (description of the function in the question, with the spec formula and window):
importance {essential, useful, irrelevant} and direction {more_likely, less_likely, no_effect}.
importance_k = P(essential) + 0.5·P(useful); direction_k = P(more_likely) − P(less_likely).
Prior strength v_k = importance_k / mean(importance), clipped to [0.05, 20].
* GP: ARD prior on the hint dims, log ℓ_k ~ N(log(1/√v_k), 1²), added to the negative log marginal likelihood (MAP-II
  in sklearn's L-BFGS-B); x dims have no prior. (Inputs: x in unit coordinates + z-scored hint features; z-score
  statistics from the v1 Sobol pool inputs.)
* Bayesian ridge (O1): features [F, F²]; prior w ~ N(0, τ²·diag(v)), v = 1 for x dims, v_k for both terms of hint k;
  τ², σ² by evidence maximisation on a log grid (τ² ∈ 10^[−4,1], 11 values; σ² ∈ 10^[−3,0.5], 8 values) on
  standardised y; Thompson-sampling batch of 12.
* The Laya-weighted score s(u) = Σ_k importance_k · direction_k · z_k(u) is used only in the diagnostic (§7).
* The AT51 and AT54 importance vectors are compared and the difference reported (v1 defect check).

## 6. Arms (v2 ids; all except B4 run in the v2 pilot)
| id | role | surrogate | features | prior |
|---|---|---|---|---|
| B0_random | baseline | – | – | – |
| B1_gp | no hint | GP | x | – |
| B2_ridge | no hint | BayesianRidge | x | – |
| B3a_turbo1 / B3b_cmaes | existing optimisers | – | – | – |
| B4_llmfals | existing LLM falsifier | (LLM-Falsifier, gpt-5-mini, effort high) | – | – |
| A1_gp_hand | human hints | GP | x + 4 hand features (AT only; CC: none = B1, not run) | – |
| O3c_gp_gen_code | CAAFE-style, generative LLM features, unweighted, code-reading | GP | x + gpt-5-mini code functions | – |
| O3s_gp_gen_spec | CAAFE-style, generative LLM features, unweighted, spec-only | GP | x + gpt-5-mini spec functions | – |
| **O2_gp_laya** | **ours: Laya fill-in + selection** | GP | x + menu | Laya ARD prior |
| O1_ridge_laya | ours, ridge | Bayesian LR | x + menu | Laya prior variances |
| A3_gp_laya_perm | control: permuted Laya | GP | x + menu | importances permuted (rng 777000+seed) |
| A6_gp_menu_random | control: random selection among generated candidates | GP | x + random ⌈M/2⌉ menu items (rng 888000+seed) | – |
| A7_gp_menu_flat | control: menu without Laya | GP | x + menu | – |

B4 is **not re-run** in v2: it does not use the candidate generator; its v1-pilot campaigns (same SUT, budget 48,
seeds 1–3, replay-verified, 0 disagreements over all evaluations) are the B4 reference. Its initial design differs
from the shared Sobol design (it generates its own); this is disclosed in every table.
Key contrasts: O2 vs B1 (hints vs none), O2 vs O3c (Laya fill-in+selection vs CAAFE-style), O3c vs O3s (code vs
spec only), O2 vs A3 / A6 / A7 (does Laya's weighting content matter), O2 vs A1 (vs human hints), O2/O1 vs B3/B4.

## 7. Diagnostic before the pilot (POST-HOC, labelled as such) — `experiments/sf/diagnostic_v2.py`
On the existing 1024-row pool ground truth (`results/oracle/`), Spearman correlation with ρ of: (a) the v1 Laya hints,
(b) the Laya-weighted score s(u), (c) every O3 feature (code and spec variants), (d) the A1 hand features, (e) the
filled templates. Reported per spec (max |ρ_s|, median |ρ_s|, #|ρ_s| ≥ 0.3). It is not used to change any arm.

## 8. v2 pilot
Budget 48 (12 initial + 3 rounds × 12), seeds 1–3, specs AT1, AT51, AT54, CC1, CC4, all arms of §6 except B4.
Outputs: `results/raw/pilot_v2/`, `results/summary_v2.csv`, report section in `research/final_experiment_report.md`.
Phase 6 is **not** started by this protocol step.

## 9. Independence, honesty, cost
Robustness values, outcomes and simulation results never reach Laya, gpt-5-mini prompts or hint functions. No oracle
or stub replaces Laya. Synthetic tests (`--mock`) are plumbing checks only and never reported as results. All LLM and
Laya calls are logged with tokens/latency; gpt-5-mini cost is estimated at $0.25/M input and $2/M output tokens;
Laya runs locally (cost = wall time).

## 10. Deviations log
(none yet)
