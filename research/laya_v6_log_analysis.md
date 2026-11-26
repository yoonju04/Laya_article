# T-6 Phase A: log analysis of the v5 results (no new simulation, training or inference)

Date: 2026-11-24, ~19:10 PST. Script: `experiments/laya_v6/log_analysis.py` (box, `/workspace/.venv-sil/bin/python -m
experiments.laya_v6.log_analysis`). Outputs: `results/laya_v6/log_analysis/{window_expressivity.json,
edit_funnel_summary.json, edit_funnel_rows.jsonl}`. Existing prereg/results docs were not edited. No MATLAB, no GPU,
no Laya call. AT6a / AT6abc were not run or opened.

## 0. State check

| Item | Finding |
| --- | --- |
| `/workspace/exp-laya-ft` | branch exp-laya-ft, HEAD `df422c9`, clean tree. Remote `origin` = `yoonju04/SIL_HACKATHON` (not Laya_article). Local commits b7326fe → 8886d12 → df422c9, none pushed. |
| Code between b7326fe and df422c9 | `git diff b7326fe df422c9 -- experiments` is empty: the main run used exactly the pre-registered code. |
| PC copy of the main run | `...\results\laya_v5\arch_ab_main.zip` SHA256 `CF306BC7...145FBE` = box `/workspace/laya-ft-shared/arch_ab_main.zip`. All 592 files in it are byte-identical to the committed `results/laya_v5/arch_ab/main/`. PC folder: 348 jsonl, 240 `.done`. The box has one extra jsonl, the combined `main/campaigns.jsonl` made at scoring time. |
| Laya_article (`/workspace/laya-article-main`) | Separate repo `yoonju04/Laya_article`, one commit `254b679`. It is a curated snapshot of exp-laya-ft **b7326fe**: all 4,049 shared files are byte-identical except README.md, .gitignore, .env.example and pytest.ini. Added files: FILE_LIST.md, requirements.txt, experiments/models/README.md. |
| **Authoritative source** | **exp-laya-ft df422c9**, cross-checked against the PC raw files. Laya_article is treated as an older public snapshot. |

**Discrepancies with Laya_article.**
1. It stops at b7326fe, so the S1 per-family results (8886d12), the ARCH S1 table, the pilot and the main-run results
   (df422c9, "S1 does not help") are not in it. Its README still shows our method as "pending", which remains true for
   the ARCH comparison table.
2. The README table format (10 runs; AT1/AT2/AT52/AT53) is not the v5 setup (30 seeds; AT6b/AT6c/CC4/CC5). The README
   already says the external numbers are not like-for-like.
3. The design described in the README (F6 off, about 25% S1 candidates, A = B1_gp) matches what actually ran.
4. `/workspace/handoff/*.md` were not audited line by line in this pass.

**Python–Simulink parity for the synthetic labels (status: done, with one limit).**
- v2.1 parity (`research/laya_ft_antiwindup_v2.md` §5, `results/laya_ft/parity_v2_1/parity_status.json`):
  - first3: 3/3 PASS;
  - set: 72/72 PASS, worst error 6.4e-12;
  - tolerance: 1e-6·max(1, max|y|);
  - all 50 batch-1 models (the source of the plan-B / S1 training rows) PASS, and no labels were excluded.
- The v2 export had failed (MinMax/RelOp exporter bugs). v2.1 fixed only the exporter; Python results were unchanged.
- **Limit:** each model was checked on **one** input sequence (one `_U.csv` per model, 5,001 steps), not on every
  labelled run. It shows the two simulators compute the same graph, not that every one of the ~300 label runs per model
  was re-simulated in Simulink.
- Earlier docs (`laya_ft_generator.md`, `laya_ft_labels_batch1.md`) still say "parity not yet run". Those are older
  statements; the v2.1 run replaced them.

## 1. Window expressivity (Gate inputs, 200 per spec, all valid, 0 counterexamples)

The throttle maximum was computed the same way as the original feature:
- `hint_lib.t_max(hint_lib.signals(spec, u), "throttle", W)`, using `arch.input_table`;
- W = [0,30] s or [0,25] s, both ends inclusive;
- the recomputed [0,30] s value equals the stored template `tpl_max_value_throttle_0_30` on all 200 rows.

The method matches the original: Spearman. Pearson is reported as well.

| | AT6b | AT6c |
| --- | --- | --- |
| runs where max[0,30] ≠ max[0,25] | 15/200 | 15/200 |
| mean / max gap (max30 − max25) | 0.90 / 32.25 | 0.90 / 32.25 |
| Spearman(max30, max25) / Pearson | 0.9901 / 0.9870 | 0.9901 / 0.9870 |
| **Spearman(max30, ρ)** | **+0.8555 (reproduces 0.8555)** | **+0.8547 (reproduces 0.8547)** |
| Spearman(max25, ρ) | +0.8643 | +0.8636 |
| Pearson(max30, ρ) / Pearson(max25, ρ) | 0.7740 / 0.7944 | 0.7712 / 0.7918 |
| on the 15 differing runs: Spearman max30 / max25 vs ρ | 0.789 / 0.861 | 0.779 / 0.893 |

**Plain reading.**
- S1 can only express the window 0–25 s, not 0–30 s.
- On these 200 inputs that costs nothing: the two features agree on 185/200 runs, and the 0–25 s version correlates
  slightly *better* with robustness.
- The window mismatch is therefore not a plausible reason S1 failed to help.

**Caveats.**
- AT6b and AT6c use the **same** 200 inputs (same Gate seeds), so the feature columns are identical. Their robustness
  values are nearly rank-identical (0.9997, per the v3 phase-0 doc). These are not two independent checks.
- None of the 200 runs is a counterexample (min ρ: AT6b 2.37, AT6c 0.33). Nothing here says how the features behave
  near counterexamples.
- 15 differing runs is a small subset.

## 2. Edit funnel (v5 main run, arm B, executed S1 edits only)

**Denominator.**
- 1,001 S1 edits were actually simulated; unselected candidates are not counted or imputed.
- Parents were reconstructed from each campaign log:
  - take the round-start top-4 lowest-robustness valid points, which are the editor's bases;
  - keep the base that is identical to the child outside the edited signal block;
  - require that its recomputed statistic equals the logged `stat_before` (within 1e-6).
- 973/1001 were linked. Where several bases matched with identical robustness, the robustness change is still exact,
  so the edit counts as linked.
- 28 were not linked and are excluded:
  - 25 had two or more candidate parents with different robustness;
  - 3 had no match in the top-4: CC4 ×3, likely ordering ties at round start [guess].
  - None of the 28 were counterexamples.
- The log has **no parent index** and **no per-atom margins**. Linking is a reconstruction, and step ② is only partly
  computable (see below).

**The steps.**
- ① The statistic moved in the intended direction.
- ② The target atom's margin moved in the target direction.
- ③ Full-spec robustness went down versus the parent.

| Spec | executed | linked | ① | ③ ρ down | ρ tie | ρ up | ② identifiable | ② among identifiable | counterexample per edit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AT6b | 255 | 255 | 255 (100%) | 66 (25.9%) | 66 (25.9%) | 123 (48.2%) | 1 | 0/1 | 0/255 |
| AT6c | 230 | 229 | 229 (100%) | 61 (26.6%) | 16 (7.0%) | 152 (66.4%) | 1 | 0/1 | 1/229 |
| CC4 | 456 | 429 | 429 (100%) | 119 (27.7%) | 50 (11.7%) | 260 (60.6%) | 429 | 119/429 (27.7%) | 0/429 |
| CC5 | 60 | 60 | 60 (100%) | 14 (23.3%) | 16 (26.7%) | 30 (50.0%) | 0 | — | 8/60 |
| **All** | **1001** | **973** | **973 (100%)** | **260 (26.7%)** | **148 (15.2%)** | **565 (58.1%)** | 431 | 119/431 | **9/973 (0.9%)** |

All percentages use the linked executed edits as the denominator. The 9 counterexamples here are the same 9 S1-edit
falsifications behind the earlier "9 of 72"; the per-edit rate is 9/1001 executed.

**Where step ② is identifiable, and why it is mostly not.**
- **CC4:** the spec is one atom (G F G(y5−y4≥8)), so atom margin = full robustness and ② ≡ ③.
- **AT6b/AT6c:** ρ = max(−a, b), where a = min(3000 − rpm) on [0,30] and b = min(vmax − v) on [0,tv].
  - Because v(0) = 0, b ≤ vmax. So when ρ > vmax on both parent and child, ρ = −a and the antecedent margin (p0) is
    exact. That holds for only 2 edits.
  - Otherwise you cannot tell which branch set ρ.
  - The consequent margin (p1, 373 edits) is never identifiable without the speed trace.
- **CC5:** the atoms sit inside G/F/IMP, so neither margin can be recovered from ρ.
- Traces were not saved, and re-simulating is outside Phase A.

**Where the failures happen.**
- ① passes on every executed edit by construction: the editor discards edits that move the statistic less than 1% of
  range, or the wrong way.
- The whole loss is between ① and ③: 73.3% of executed edits did **not** lower robustness (58.1% raised it, 15.2% left
  it exactly unchanged).
- **The ①→② vs ②→③ split can only be measured on CC4, where ② and ③ coincide.** There, all of the loss is ①→②: the
  input statistic moved as asked, but the atom margin went the wrong way in 72.3% of cases.
- For AT6b/AT6c/CC5 the split is not computable from the logs.
- Exact ties are common on AT6b (25.9%) and CC5 (26.7%): the edit changed the input, but not the part that sets ρ.
  For example, on AT6b ρ is often set by an rpm peak elsewhere [guess, from the formula].

**Patterns (③ rate by group, all specs, linked edits).**
- signal: AT brake 55/96 (57.3%) vs AT throttle 72/388 (18.6%); CC In1 82/200 (41.0%) vs In2 51/289 (17.6%);
- statistic: mean 30.7%, max 24.9%, slope 25.0%, min 22.6%;
- window scale: 25–28% for every scale;
- role: violate 26.0% (215/828), preserve 31.0% (45/145).
- S1's signal choice leaned heavily toward throttle on AT (388 vs 96), the less effective signal here.

**Caution in reading 26.7%.**
- The parent is always one of the 4 lowest-robustness points so far, so *any* change tends to raise ρ (regression
  toward the mean).
- There is no matched control edit (same parent, uniform choice of question answers) in the logs. 26.7% cannot be
  called good or bad yet. That control is exactly what the U arm in §3 provides.

## 3. Draft protocol (NOT run): GP-free direct-edit comparison U vs L0 vs L1

**Goal.** Isolate the probability table. The editor, inputs and budget are identical across conditions; only the
router's probability table changes.

**Conditions.**
- **U:** uniform table, every answer equally likely. `router_arch` already supports a uniform table.
- **L0:** original multilingual Laya 0.4.17 base checkpoint, no fine-tuning, same ARCH questions (938 rows, sha256
  496c225c...).
- **L1:** the S1 F1–F5 table already used in v5 (`s1_arch_table.jsonl`, same sha256; F6 off).

**Design.**
- Specs AT6b and AT6c × seeds 1–10 × 3 conditions = **60 campaigns**.
- AT6a / AT6abc are refused.
- Init: the same 12 Sobol points as v5 / v2 (seed 9100+seed). Record whether a counterexample is already in the
  initial 12; those campaigns are tied by construction and reported separately.
- After init, every simulation is one S1-router edit of a parent; no GP.
- Budget: at most 100 simulations including the init; stop at the first ρ < 0. Duplicates count. TTFF is censored at 101.
- Edit size δ ~ U(0.1, 0.3); same ≥1% effectiveness check; same `input_table`.
- No hint use from the first input: the init points are fixed and table-independent.
- Simulation results and robustness never enter Laya or the tables. No simulation-derived "answer table".
- Code goes in a new path (e.g. `experiments/laya_v6/direct_edit.py`, results in `results/laya_v6/direct_edit/`). The
  v5 S1-source check in `runner_ab` stays as it is.
- Log for every edit: parent eval index, child x, all router answers, δ, stat before/after, ρ. Also save the output
  traces (or at least per-atom margins a and b for AT), so that funnel step ② becomes computable.

**Comparisons.**
- **Primary:** L0 vs U.
- **Fine-tuning effect:** L1 vs L0.
- **Each condition vs A:** reuse the v5 arm-A (GP) records if their init and budget match (seeds 1–10 of v5 A).
- Test: paired sign test on TTFF per (spec, seed), ties dropped, plus the FR count. With 20 pairs per comparison this
  is underpowered for small effects; say so up front.

**Open decisions.**
1. **Parent update timing:**
   - (a) the parent is the current best point, updated after every simulation; or
   - (b) the v5 rule: top-4 at round start, round-robin, batch of 12.
   - (a) is the natural GP-free rule, but it differs from v5.
2. **Failed edits:** an edit that fails the ≥1% check is not simulated and is redrawn, up to N tries. Then either
   (a) fall back to a uniform draw, or (b) a random Sobol point. Failed draws must be logged and must not count as
   simulations.
3. **Ties:** if the child's ρ equals the parent's, does the parent change? Pick a rule (e.g. keep the parent) and keep
   it the same for all conditions.
4. **RNG per seed:** use one shared RNG stream per (spec, seed) for parent choice and δ in all conditions, with a
   separate table-sampling stream (common random numbers). Then U, L0 and L1 differ only in the table draws.
5. **How the L0 table is produced:**
   - run base Laya 0.4.17 (no fine-tune) on the same 938 ARCH questions on the PC GPU;
   - decide whether to use the same answer-option normalisation as S1;
   - record the checkpoint hash.
   - This needs one new inference run (Phase B approval).
6. **Is v5 arm A reusable as the GP baseline?** Only if the init design (seed 9100+seed), the evaluator and the stop
   rule are identical. They are, but v5 A ran 30 seeds with GP batches of 12. Use seeds 1–10 of A unchanged; it was
   already shown to match v2 B1_gp.
7. **Whether the U and L0 tables apply the same direction semantics for Q7** (role-adjusted, as in v5). Recommendation:
   yes, through the same router code.

**Cost estimate [guess].** At most 60 × 100 = 6,000 AT sims; in practice fewer, because of early stops. At v5's AT
pace on 4 lanes that is roughly 2–4 h, plus about 15 min for the L0 inference.

## Plain summary (for a Korean write-up)

- The repo state is clean and pushed nowhere. The PC raw results and the box copy are byte-identical. Laya_article is
  an older snapshot (b7326fe) that has no v5 results yet.
- Python–Simulink agreement on the synthetic training models is done: 72/72 pass, including all 50 models used for
  training. Each model was checked on one input trace.
- Window: S1 can only say "0–25 s", the original hint said "0–30 s". On the 200 Gate inputs they differ in 15 runs, and
  0–25 s correlates with robustness slightly better (0.864 vs 0.856). So the window gap did not cause the null result.
- Edits: S1 always moved the input statistic it meant to move (100%). But only about 1 in 4 executed edits (26.7%)
  lowered the spec robustness vs the parent; 58% raised it. Only 9 of 1,001 edits found a counterexample, 8 of them on
  the easy CC5.
- On CC4, the only spec where we can see the atom margin, the failure is entirely "input moved, but the atom margin did
  not move the right way". For the other specs the logs cannot separate the two steps; that needs saved traces.
- 26.7% is not yet comparable to anything, because the logs contain no uniform-random control. The next experiment
  (U vs L0 vs L1, GP-free) is designed to supply that control.
