# v6 pre-registration: GP-free direct-edit comparison U vs L0 vs L1 (AT6b, AT6c)

Status: written and committed **before** the L0 table exists and before any v6 campaign is run (user t495u §6,
authorised 2026-11-24 ~19:12 PST). These are **exploratory dev results**: AT6b and AT6c were already used during
development. 10 seeds per spec are too few for equivalence or generalisation claims, and none will be made.
AT6a and AT6abc are never run; the code refuses every spec except AT6b and AT6c.

## 1. Question

With the same editor, inputs and budget, does picking the edit (signal, window, statistic, direction) from Laya's
probabilities find the first ARCH counterexample in fewer simulations than picking it uniformly?
- **Primary: L0 vs U.** Original Laya vs uniform.
- **Secondary: L1 vs L0.** The effect of the S1 fine-tuning.
- **Practical: each condition vs A** (GP only, v5 arm A records).
- Even if L0 beats U, that alone does not show an effect of reading the system code. The code-vs-spec-only question
  is t495u §7 and is not run here.

## 2. Conditions: only the probability table differs

| Cond | Table | File (sha256) |
| --- | --- | --- |
| U | `UNIFORM`: every valid option of every question equally likely; Q7 lower/higher 0.5/0.5, so direction is 50/50 | `results/laya_v6/direct_edit/tables/uniform_table.jsonl` (`1338df22…140368`) |
| L0 | `BASE`: public Laya 0.4.17 multilingual checkpoint (`convaiinnovations/laya`, subfolder `multilingual`, no fine-tune) answers the same 938 ARCH question rows (`/workspace/laya-ft-shared/s1_arch/F*.jsonl`, the rows used for the v5 S1 table) with the same `ft_eval.py` (one question per row, probabilities as returned) | `…/tables/l0_base_table.jsonl`; sha256 recorded in a separate commit before any campaign |
| L1 | `S1`: the v5 S1 F1–F5 table, unchanged (F6 rows are present but never used) | `results/laya_v5/arch_ab/s1_arch_table.jsonl`, `496c225c…bd3a43`; copied as `…/tables/s1_arch_table.jsonl` |

- All three tables have the same 938 keys (spec, predicate, qid) and the same option order (checked by test).
  `experiments.laya_v6.tables from-preds` reproduces the S1 table byte-for-byte from its predictions; the L0 table is
  built with the same command from the base predictions.
- Every campaign verifies its table's sha256 before it starts.
- No table contains any simulation result or robustness. The S1 table's training labels came from synthetic models,
  not from ARCH. There is no simulation-derived "answer table".
- **Q7 direction mapping (same as v5):** Q7 asks whether the atom's original margin goes lower or higher when the
  feature increases.
  - violate role (the consequent): P(increase) = P(lower);
  - preserve role (the antecedent): P(increase) = P(higher);
  - direction = +1 if the direction uniform is below P(increase), else −1.

## 3. Search procedure, identical for U / L0 / L1 (`experiments/laya_v6/direct_edit.py`)

- **Init:** the same 12 scrambled-Sobol points as v2/v5 (`methods_v2.init_design`, scramble seed 9100 + seed).
  Simulated first, with no table involved. A counterexample found within these 12 is flagged `init_falsified`; such a
  campaign is identical in every condition and in A, so it is a tie by construction.
- **Rounds:** 12 simulations each, matching the v5 GP batch.
  - **Parent selection (fixed):** at round start, bases = the 4 lowest-robustness valid points so far
    (`np.argsort(y)[:4]`, identical to v5 `s1_pool`). They are refreshed once per round, not after each simulation.
  - The 4 bases are put in a random order (parent stream) and assigned to slots 0–11 round-robin, so each base gets
    3 slots, as in v5.
- **Each slot:**
  1. router draw (condition uniform over the spec's 2 atoms → Q1 signal → Q2 scale → Q3/Q4/Q5 location for that
     scale → Q6 statistic for that signal → Q7 direction);
  2. δ ~ U(0.1, 0.3);
  3. v5 `apply_edit` (one signal block, clip to [0,1]);
  4. v5 `check_edit`: the statistic is measured on the actual simulator input (PCHIP of the clipped control points,
     0.05 s sampling) and must move by at least 1% of the signal range in the intended direction;
  5. duplicates of evaluated points or of earlier slots in this round are rejected;
  6. at most 5 attempts.
- **Fallback:** if all 5 attempts fail, the slot takes the next unused point of a per-seed scrambled-Sobol fallback
  stream (scramble seed 9640 + seed), logged as `fallback_sobol`. This replaces v5's "regular GP candidate", which
  does not exist without a GP.
- All 12 candidates of a round are built before its simulations, then simulated in slot order.
- **Budget:** 100 simulations including init; stop at the first ρ < 0 (`methods.Evaluator`: invalid runs count;
  duplicates count but are never proposed by construction).
- **RNG (fixed):** separate streams, each keyed by `numpy.random.SeedSequence`, shared across U/L0/L1 (common random
  numbers):

  | Stream | Key | Use |
  | --- | --- | --- |
  | init | Sobol 9100 + seed | the 12 initial points |
  | condition / router | [9610, seed, round, slot, attempt] | 6 uniforms per attempt: condition, signal, scale, location, statistic, direction (inverse CDF over the fixed option order; all 6 drawn even when unused) |
  | edit magnitude | [9620, seed, round, slot, attempt] | δ |
  | base-parent order | [9630, seed, round] | permutation of the 4 bases |
  | fallback | Sobol 9640 + seed | fallback points |

  With identical tables the runs are identical (tested). With different tables, only the table-driven choices differ.
- **Independence rule:** robustness is used only to choose the 4 bases. It never enters a table, a Laya input or a
  router probability.
- **Seeds:** 1–10 for each of AT6b and AT6c, fixed now. 3 conditions × 2 specs × 10 seeds = 60 campaigns.

## 4. Baseline A (reused, not re-run)

v5 arm A (= v2 B1_gp; GP, LCB β = 2, Kriging-believer batch 12), seeds 1–10, `results/laya_v5/arch_ab/main/{AT6b,AT6c}/*_A_s{1..10}.jsonl`.
The match was checked in `results/laya_v6/direct_edit/baseline_A_check.json`:
- the first min(12, n) inputs equal `init_design(seed)` for all 20;
- budget 100;
- the stop rule (first ρ < 0, or 100) holds;
- same simulator wrapper (`arch.input_table` → `arch_sim_i1` → `arch.robustness_from_trace`).
- v6 recomputes ρ with the same function and asserts ρ = max(−p0, p1).
- AT6b seed 7 falsifies at simulation 3 (inside init) in A. It will tie in every comparison and is flagged.

## 5. Logged per simulation / edit

- **Each simulation:** x, ρ, AT atom margins p0 = min over [0,30] s of (3000 − RPM) and p1 = min over [0,tv] s of
  (vmax − speed), on the same 0.01 s grid as ρ; sim_s; status.
- **Each edit:**
  - parent eval index, parent ρ and parent margins;
  - the chosen (condition, role, signal, scale, location, window, statistic, direction), with the chosen option's
    probability and the full distribution of every question asked;
  - δ, the statistic before/after, the move vs eps, and the attempts used.
- **Per campaign:**
  - an attempt log (`.edits.jsonl`, including rejected attempts and reasons);
  - a 0.1 s trace of speed, RPM and gear for every simulation (`.traces.npz`);
  - times: wall, simulation (sum of sim_s), search compute (router + editor per round) and MATLAB engine start.

## 6. Reporting rules (fixed now) — `experiments/laya_v6/score_direct_edit.py`

1. **Per spec × {U, L0, L1, A}:**
   - FR/10 and the number of init-phase falsifications;
   - TTFF mean and median over successes only;
   - TTFF mean and median with failures = 101;
   - the per-seed TTFF.
2. **Pairwise per spec and pooled:** L0 vs U (primary), L1 vs L0, L1 vs U, and each of U/L0/L1 vs A. Report counts
   of faster / slower / ties, where a tie is equal TTFF, including both censored at 101. Ties that are init-phase
   falsifications or both censored are reported separately. A two-sided sign test on the non-tied pairs is reported
   as exploratory only. With at most 20 pairs no difference is called established, and no equivalence is claimed.
3. **Cost:** number of simulations; time split into Laya inference (one-off per table: U 0; L0 the measured base
   inference wall; L1 the v5 S1 ARCH inference, approximate), search compute and simulation time; total wall time.
   A's search time is the GP acquisition time logged by v5.
4. **Funnel per condition, over executed edits only:**
   - ① the statistic moved in the intended direction;
   - ② the target atom margin (from the simulated margins of child and parent) moved in the target direction:
     violate → down, preserve → up; ties are failures and are counted separately;
   - ③ full-spec ρ went below the parent's ρ (ties counted separately).
   - Also: ①∧②, ②∧③, and ③ without ②.
5. **Traced cases:** one falsifying edit and one edit that failed ②, preferring L0, then L1, then U. Each shows the
   question probabilities → chosen edit → input statistic change → atom margin change → full ρ change.
6. Favourable and unfavourable results are reported by the same rules.

## 7. Execution order

1. Commit this document, the code and the tests.
2. Run L0 inference on the PC GPU (check the GPU is free first; never touch Steam 18848 or any process not started
   here), build the L0 table, and commit it with its sha256.
3. **Repro check** on AT6b seed 1 × {U, L0, L1}, written to `results\laya_v6\direct_edit\repro`:
   - (a) offline determinism replay (`experiments/laya_v6/replay_check.py`) must give identical proposals;
   - (b) the same campaigns re-run inside the main run must give identical logs (simulator determinism).
   - If (a) fails, stop and report.
4. The 60 campaigns on at most 4 PC MATLAB lanes, with separate output dirs `results\laya_v6\direct_edit\lane{k}`.
   Use 3 lanes if free RAM would drop below about 2 GB. Never stop MATLAB processes not started here.
5. Score with `score_direct_edit.py` and commit the results. No push.
