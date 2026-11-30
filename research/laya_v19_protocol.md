# Laya v19 — Opening Laya's eyes (R7): situation input + two-step labels + direct-search states

Committed before any v19 label generation (no E2 simulation, no training, no scoring has run). Never edited after this
commit; every departure goes to `research/laya_v19_deviations.md` (append-only) with a time stamp (PST, UTC−8, the box
and PC clock zone) and the reason. Source: 윤주 님's v19 spec (message t580u), sections 0, E1–E5. Results are written
only under `results/laya_v19/`. Earlier versions' documents and results are read, never modified.

**Disclosed pre-commit work (no labels, no simulation, no scoring):** the E2 planner was dry-run on the box (it only
reads existing logs and builds inputs) and a tokenizer-only audit of the E1 texts was run at encoder levels L4, L5 and
5C, to make sure the fixed truncation ladder of E1.4 terminates. Result of that pre-check: L4 truncates all 499 planned
states, L5 truncates 413, 5C truncates 0 (max sequence 929/1024; synthetic worst case 1013/1024). The ladder below is
the one that was fixed; the audit is re-run and committed after this commit (E1 report).

## 0. Purpose, scope, common rules
- Purpose: separate two explanations of the R3 failure in v17 A: (1) R3 cannot see the current search situation;
  (2) R3 was trained on one-step-ahead labels only.
- Specs: AT6b and AT6c only. The code refuses AT6a, AT6abc, AT2, AT51, AT54, AT52, AT53, CC2, CC3, CCx, Track-C and the
  final confirmation model. Counterexample = official STL robustness ρ < 0 (ρ = 0 is not). TTFF censored at 101 in
  budget 100. Same as v17 / v18.
- Seeds (none reused for a new purpose):
  - Training states: v9 OR-BEST oracle seeds 1–5 (all states) + direct-search states extracted from the existing
    campaign logs of R3-s5 (v13, seeds 11–20) and R3-D (v17 A, seeds 21–40). These logs are reused, not rerun.
  - Validation states: v9 OR-BEST oracle seeds 6–10.
  - Online evaluation: AT6b and AT6c, **new seeds 61–80** (not used by any earlier campaign).
- Priority: v18 L (deadline 2026-12-09) > v19 > v18 S. v18 S was cancelled by the user (t578u) and does not run.
- Resources: ≤ 5 MATLAB engines in total on the PC (all users of MATLAB counted); a new lane only if available physical
  RAM − 2.4 GB ≥ 4 GB; GPU one job at a time. v19 never reduces v18 L's lanes; a v19 E2 lane yields (finishes its
  current state, then exits) whenever L has fewer running campaigns than its lane cap, jobs left, and is waiting on the
  MATLAB-count or RAM gate. Nothing is ever killed; MATLAB is never killed.
- **Independence (v19-defined exception, frozen here):** the E1 situation block deliberately gives Laya (R7 only) the
  parent's overall ρ, the per-atom minimum margins and their times, the best ρ so far, the number of edits tried on the
  parent, the list of edit types that did not improve the parent, and the steps since the last improvement. This is
  the v19 treatment by design (spec E1). Candidate (child) outcomes and grandchild outcomes are never in any input;
  they are labels only. R3 keeps its documented R3-s5 exception (`PARENT RESULT` line, v17 A §A1). No LLM is used.
- Same-data rule: interpretation rules and comparison pairs are not changed after seeing v19 data.

## E1. Situation input (fixed template)

E1.1 **R7 prompt** = `state_summary[spec]` + PARENT line + SEARCH STATE block; question; two options.
- `state_summary`: the R3 / R2 state text (English spec sentence, v13 `R2_SPEC_REPLACEMENTS`) at the encoder level fixed
  by E1.4 (the same level for every R7 input, training, validation and online).
- PARENT line: identical to R3 (`format_parent_line`: control points and delta).
- The R3 `PARENT RESULT` line (AT-specific RPM/speed wording) is **replaced** by the SEARCH STATE block.
- Question: the R3 question unchanged for R7a and R7b: `From this PARENT, which edit lowers the overall margin (rho)
  the most?` (only the labels differ between R7a and R7b).
- Options: R3 option texts unchanged (`format_edit_option`). The base option of E4 is `no edit (keep the parent as is)`.

E1.2 **SEARCH STATE block** (code `experiments/laya_v19/e1_text.py`, generated from the STL atoms of the spec formula,
no AT-specific wording; atoms parsed from `G[a,b] (signal op threshold)`):
```
\nSEARCH STATE: parent rho {ρ:.1f}. Check {k}, {signal} {op} {thr:g} on [{a:g},{b:g}]s: closest at {t:.1f}s, margin {m:+.1f}.
(one sentence per atom, in formula order) Best rho so far {best:.1f}; {n} steps since last improvement. This parent:
{n_tried} edits tried; no gain from: {list or "none"}.
```
- Per atom: margin(t) = thr − x(t) for `<`, x(t) − thr for `>`, on the 0.01 s grid restricted to [a,b]; minimum value
  and its **first** time (= v13/v14 crisis time t*; v14 `parent_crisis` uses the same definition). For AT6b/AT6c atom 1
  margin = logged p0, atom 2 = logged p1 (asserted to 1e-6 relative).
- Trajectories: v9 oracle parents from `results/laya_v14/parent_traj.npz` (0.01 s re-simulations, all 0 mismatches);
  direct-search parents are re-simulated in E2 (same `TraceSUT` path) and must reproduce the logged ρ (rel. 1e-6).
- Search record at the step whose child has eval index e (only evaluations with index < e): best ρ = min valid ρ;
  steps since last improvement = (e − 1) − (index of the first evaluation reaching the current best); edits tried =
  evaluated children of this parent; "no gain" = edit types (template ids) of those children that were invalid or had
  ρ ≥ ρ(parent), unique, ordered by template id, written `{+|-}{signal} {statistic} [{a:g},{b:g}]`.

E1.3 Token limit: state + question + 2 options ≤ 1024 Laya tokens (`max_len 1024`, `head_max_len 256`, option cap 48),
for every ordered candidate pair and every base-option pair. Checked with the exact `laya.common.build_sequence`.

E1.4 **Truncation ladder (fixed; one global level for all R7 inputs)**: take the first level with 0 truncated
sequences, 0 option collapses and 0 option cap-48 hits over all planned states (E2) **and** the synthetic worst case
(all 16 edit types listed as "no gain", 3-digit counts, 4-digit margins; `e1_worstcase.py`):
1. L4 (R3's level); 2. L5 (encoder ladder: drop block names); 3. **5C** = L5 with the CHART section reduced to its
`CHART <name>` line and its `IO ...` line (Stateflow entries and transitions dropped). If 5C still truncates, stop and
report (no improvised cut). The direct-search states are audited with a placeholder time (29.9 s) before their parent
re-simulation and re-audited with the real times before training; any truncation then is a stop-and-report.
Disclosed confound: if a level other than L4 is used, R7's model summary is shorter than R3's.
Report: one example input, max/mean sequence and state tokens, the level used.

## E2. Labels (fixed before any label simulation)

E2.1 States. One state = (parent p, the step's delta, the search record). Plan order: oracle train, direct, oracle val.
- Oracle train: all v9 OR-BEST steps of seeds 1–5 (179 states). Oracle val: seeds 6–10 (120 states).
- Direct-search states, target 200, from the 3,581 router steps of R3-s5 (20 campaigns) and R3-D (40 campaigns):
  - **Dead-end states, all included:** for each campaign and parent, scan that parent's router applications in log
    order with a counter of consecutive non-improving applications (invalid or ρ_child ≥ ρ_parent; reset on strict
    improvement). Each time the counter reaches exactly 3, that application's state is a dead-end state (the point at
    which v17 device D rule (a) would exhaust the parent). Log-observable, no new simulation.
  - The rest (200 − #dead-end) are split between the sources, ceil half R3-s5, floor half R3-D. Within a source, the
    non-dead-end states are binned by step (round 1–10, 11–20, …, 81–90); the quota is split equally over the 9 bins
    (remainder to the lowest bins), a bin short of states passes its shortfall to the next bin; within a bin, states are
    drawn uniformly without replacement with `default_rng(SeedSequence([19300, source, bin]))` over the bin's states
    sorted by (spec, seed, eval index).
  - Candidate set of a direct state = exactly the router's candidate set at that step, regenerated with
    `pc_stage3_run.generate_step_candidates(spec, seed, round, parent, taken-before-step)` (asserted: same delta, same
    count as logged `n_valid_cands`, chosen child among them).
- Oracle states: candidate set = the v9 valid candidates (child input = `apply_edit(parent, template, delta)` clipped).
- "True" dead-end (reported, used in E4): no candidate with ρ1 < ρ(parent).

E2.2 Values per candidate i (≤ 16 per state):
- ρ1_i = official ρ of child x_i = edit_i(p). **Reused** when already simulated: v9 oracle candidate records (oracle
  states) or an identical input in the same campaign log (direct states). Invalid child → candidate excluded.
- Grandchildren: 4 per valid child, from the same generator as arm U (v7 16-template menu, delta ~ U(0.1, 0.3) as
  `direct_edit.DELTA`, uniform over templates that are effective on x_i and whose input is new among {p, x_i, earlier
  grandchildren of x_i}; up to 20 delta redraws). RNG: `default_rng(SeedSequence([19200, source, spec_index, seed,
  eval_index, template_id]))` (source 0 = v9 oracle, 1 = R3-s5, 2 = R3-D; spec_index AT6b 0, AT6c 1). Precomputed on
  the box into `results/laya_v19/E2/plan.json` (hash committed) before any simulation.
- V2_i = min(ρ1_i, valid grandchild ρ's).
- Reuse check: every 10th oracle state (plan order) re-simulates its lowest-id child; mismatch > 1e-6 rel. is reported.
- Simulation path: `direct_edit.TraceSUT` (`arch.input_table` → `arch_sim_i1`, the campaign path). Identical inputs
  within a lane are simulated once.

E2.3 Labels: **R7a** prefers the lower ρ1, **R7b** the lower V2. Pairs = all unordered pairs of valid candidates of a
state; a pair is dropped from a label's training set when |Δ| < 1e-3 for that label. Each kept pair gives two rows (both
option orders, consecutive 2-row block), as R3. Reported: states (oracle / direct / dead-end), pairs, simulations,
share of pairs whose ρ1 and V2 preferences differ (among pairs kept by both).

## E3. Training (identical to R3)
- Base Laya L0 `convaiinnovations/laya` subfolder `multilingual` for both R7a and R7b.
- R3's configuration (`pc_stage2_train.py` as run for `r3_ckpt_s1_5`, `results/laya_v13/r3_train_s1_5_mb2.out`):
  epochs 4, micro_batch 2, grad_accum 16 (effective 32), encoder lr 2.5e-5, head lr 1e-4, min lr 1e-6, weight decay
  0.01, grad clip 1.0, loss `rlcd` (rl_samples 4, sigma 0.4→0.1, w_sph 0.75, w_rps 1.0), calib_frac 0,
  gradient checkpointing, seed 0, pair-preserving block shuffle. Training rows = oracle train + direct states.
- Recorded: rows, pairs, states, wall time, peak memory (R3: 42,362 rows = 21,181 pairs from 179 states, 24,040 s).
- Order: R7a, then R7b (GPU one job at a time).

## E4. Offline evaluation (validation oracle seeds 6–10, 120 states)
- Models: R3 (existing `r3_scores_s6_10.json`, same checkpoint and prompt as v13; reused, not rescored), R7a, R7b
  (E1 prompts at the E1.4 level; all ordered pairs, order-symmetrised pairwise scoring as `r3_score_server`
  `rank_step`, chunk 1).
- Metrics per model: mean true rank of the top-1 candidate under ρ1 and under V2 (average ranks for ties), top-1 hit
  and top-3 hit (true best under ρ1 and under V2), and the mean rank (both labels) on true dead-end states only.
- **Online model (fixed):** the R7 model with the lower mean V2-rank of its top-1; tie → R7b.
- **Scoring-speed rule (fixed):** for the chosen model, base-option scoring = each candidate against the base option
  `no edit (keep the parent as is)` in both orders (2 calls per candidate, 32 for 16), score = mean order-symmetrised
  probability of preferring the candidate, rank by score (SHA-256 tie-break `v19_base|{state}`). If its mean V2-rank
  is not worse than the all-pairs mean V2-rank by 0.3 or more (difference < 0.3), the online R7 arm uses base-option
  scoring; otherwise all pairs (240 for 16).

- **Addendum (user t584u, 2026-11-30 10:58 PST; auxiliary, non-decisive; existing E4 rules unchanged):** R3 is also
  scored on the 120 validation states with its own prompt (R2 spec sentence, PARENT line, R3 `PARENT RESULT` line,
  R3 question and options, same checkpoint, all ordered pairs, chunk 1) but with the model summary at the R7 level
  **5C** instead of L4, **without** the SEARCH STATE block ("R3-5C"). Reported: mean top-1 rank under ρ1 and under V2
  (and top-1/top-3 hits) for R3-5C vs R3 (L4), seeds 6–10, with the same campaign-level sign test as descriptive
  output only. Purpose: separate the summary-shortening effect from the R7 results. It enters neither the online
  model choice, the scoring-speed rule, nor any verdict. 0-truncation audit as E1.3 before scoring.

## E5. Online evaluation (AT6b, AT6c; seeds 61–80; budget 100)
- Base loop (rule of spec §E5 = v18 S1): the v17 A arm U or U-D with more successes on seeds 21–40, U on a tie. From
  the committed v17 A results (`results/laya_v17/A/analysis/a_summary.json`, commit d225042): U 28/40, U-D 27/40 ⇒
  **base loop = U** (v13 Stage-3 loop: Sobol-12 init, top-4 parent rotation, v7 16-candidate menu, delta and fallback
  streams 13200/13400; no device D).
- Arms: **U** (uniform draw, stream 13300, as v17 A U); **R3** (R3 top-1, R3-s5 prompt, `r3_ckpt_s1_5`, chunk 1, exactly
  the v17 A R3 arm); **R7** (E4 model, top-1, E1 prompt with the search record and parent atom summary computed online
  from the campaign record; the parent's atom summary from its own 0.01 s trace at evaluation time). Same seed ⇒ the
  same 12 Sobol initial points (`qmc.Sobol(10, scramble=True, seed=9100+seed).random(16)[:12]`).
- 120 campaigns (3 arms × 2 specs × 20 seeds). Logs `results/laya_v19/E5/<spec>_<arm>_s<seed>.jsonl` + `.done`;
  a campaign with `.done` is never rerun.
- **Primary (Holm, m = 2):** R7 vs U and R7 vs R3; per-campaign TTFF, paired (same spec and seed; 40 pairs each),
  exact two-sided sign test; exact TTFF ties (including both 101) excluded. A primary passes if its Holm-adjusted
  p < 0.05 **and** R7 wins more pairs than it loses; Holm p < 0.05 with R7 losing more is reported as "R7 worse".
  Report W / L / T, unadjusted p, Holm p.
- Auxiliary (descriptive): successes, mean TTFF (101 for censored), edit-type entropy (bits; campaign mean and pooled),
  same-edit-as-previous-step rate, decision time per step (router scoring s; U: t_wall increment − sim_s), wall-clock
  time per counterexample (v18 K ratio estimator: total campaign wall_s / successes), sims per counterexample.
- **Fixed in advance:** "R7 is practically better" is written only if R7's time per counterexample ≤ U's (same K
  method), regardless of the TTFF result.
- GPU: R3 and R7 arms run one scoring server at a time; U runs on MATLAB lanes under §0 resource rules.

## Execution order
1. This protocol. 2. E1 audit + example (commit). 3. E2 label generation on the PC (detached Task Scheduler job with a
heartbeat; lanes as resources allow, L first); the "S start-point ranking" GPU slot of the spec is unused (S cancelled).
4. GPU: R7a → R7b training → E4 → online model and scoring method fixed (commit). 5. E5. A report after each stage, and
a full ETA after the first hour of E2.
