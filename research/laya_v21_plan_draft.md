# Laya v21 — plan DRAFT (NOT the frozen protocol)

Status: **draft only, NOT frozen.** Direction changed by user t610u (2026-11-30 22:38 PST): v21 now tests whether a
router combines the answers of several **family Laya** questions well (P), not a single R7 mixed with uniform advisers
(M; superseded, §S). The frozen v21 protocol is committed only after v19 E4 (R7a alone, v19 deviations [13d]), step ①
below, and the category experiment (T-25, exploratory description only), and before any v21 run. The final judgment set
(§C) is fixed after ① and before running. Open items: §H.

## A. Prerequisites
- **E4 / gate:** judged on R7a alone (A1–A3 of v19 deviations [13]; [13d]). R7b is not trained; "one-step vs two-step
  training comparison: not evaluated". The gate now decides only whether the **R7a arm** runs (proposal, §G).
- **Fixed tables (t608u, kept):** the per-spec base-Laya **category ranking** (FULL's start, T-25 step 3) is computed
  before the run and committed with its sha256; no live scoring for it. The BASE table rule of t608u applied to M's fixed
  advice; P's family answers depend on the parent and the search state and are therefore **live** base-Laya inference
  (see H9).
- **Independence:** §F.

## B. Step ① — training-free "family Laya with state" (offline, right after E4; no new simulation)
- Model: the base checkpoint (`convaiinnovations/laya`, subfolder `multilingual`, no fine-tune) for every family.
- Input per state: same parent, same ≤ 16 candidates (the state's valid candidate set), model summary at the R7 level
  (5C, v19 E1.4, identical shortening to R7), PARENT line as R7; the v19 E1.2 **SEARCH STATE block toggled on / off**
  (the only difference between the two conditions).
- Families f (the v5/v6/v20 F1–F5 question families, re-asked with the state input): **signal** (F1, throttle/brake),
  **interval size** (F2, scale), **interval position** (F3, location given scale), **statistic** (F4), **direction**
  (F5, increase/decrease for a given cell). Question granularity (one marginal question per family = 5 calls, or the
  conditional v20 structure = 17 calls per state, or per STL atom = 34) is open item H1.
- Candidate score: `score(i) = Σ_f w_f · log A_f(i)`, `A_f(i) = p_f(v_f(i)) / Σ_j p_f(v_f(j))` over the state's
  candidates j (p_f = the family's answer probability for candidate i's value v_f(i)); in ①, w_f = 1. Families whose
  value is the same for every candidate contribute a constant (no effect).
- Metrics, on the true child ρ (ρ1 labels of E2 / A3): one-step mean rank of the top-1, normalized improvement capture,
  top-1 improvement rate (states with ≥ 1 improving candidate; no-improvement states counted separately), and the
  expected improvement rate under softmax sampling (π as in §D, temperature per H4, 5% floor).
- Auxiliary: per-family shift of the answer distribution, block on vs off (mean total-variation distance per family);
  share of states where the position family's top interval contains (or is nearest to) the parent's closest-to-violation
  time t* of the binding atom (from the block).
- Comparators: the same families with the block off (same formula), and R7a (E4 scores, reused).
- Evaluation states: E2 validation (v9 OR-BEST seeds 6–10, 120 states) + A3 (101 direct-search states). **Development
  data**: ① chooses the design; performance claims only from new v21 campaigns.
- Reported: Laya calls per step and wall time per step (block on and off), 0-truncation token audit (1024) before scoring.
- Cost: 221 states × 2 conditions × {5, 17, 34} calls ≈ 2.2k / 7.5k / 15k calls ≈ 4 / 13 / 25 min at ~0.1 s per
  call (one GPU job; after E4).

## B2. Step ② — conditional family-Laya training plan (proposal only, if needed)
Trigger: in ①, block-on families are **not** better than block-off on the true-ρ metrics (the comparison rule itself is
open item H2). Then propose (not run without approval):
- Labels per family from E2 candidate results (training states only: 179 oracle + 200 direct; no new simulation). For
  state s and family f, value v: `best_f(v) = min ρ1` over the state's candidates with v_f = v. Label = the value with the
  lowest best_f (hard) or softmax(−best_f / T_lab) (soft); values whose best differs by < 1e-3 are tied → state dropped
  for that family (as E2.3). Direction labels per cell.
- Input = the ① block-on prompt; one multi-task checkpoint for all families (one model on the 8 GB GPU) rather than one
  per family as S1 (H3).
- Size: 379 states × {5, 17} questions ≈ 1.9k–6.4k rows (R3/R7a: 42k–77k rows).
- GPU time: scaled from R3 (42,362 rows, 4 epochs, 24,040 s on AC ≈ 0.57 s per row): ≈ 0.3–1.0 h on AC, ≈ 0.6–3 h on
  battery (50 W cap). Validation on E2 val + A3 (development, as ①).
- Same independence rules (§F); seeds 6–10 / A3 are not training data.

## C. Arms and judgments (draft; final set fixed after ①, before running)
- **U** — uniform over the step's effective candidates (v13/v17 U loop).
- **P** — family router: `π(i) = 0.95 · softmax_i(score(i) / T) + 0.05 / K` (K = number of candidates), initial w_f = 1,
  weights updated after each evaluated child (§D).
- **P-fixed** — identical formula, initial weights, temperature and floor; weights never updated.
- **R7a** — R7a's scores turned into π with the same temperature rule and the same 5% floor, sampled (not argmax).
- **FULL** — category start (kept from dd8e3637), then P:
  - per spec, the top 4 categories of the fixed base-Laya category ranking, one point each (≤ 4 evaluations), simulated
    in Laya rank order (1 → 4), stop at the first counterexample (TTFF 1–4);
  - if none is a counterexample, these 4 points are the initial parent pool and no Sobol point is used; evaluations 5–100
    are P's loop;
  - point for rank r ∈ {1,2,3,4}: `SeedSequence([21200, spec_idx, seed, r])`; stream 21210 (removed fallback) unused.
- Removed: uniform adviser, M, M−R7, M-fixed (and R7-sample, which belonged to the M design).
- The **5% random floor is a starting setting; there is no evidence yet that it is sufficient** (exploration vs
  exploitation not tested).
- **Primary candidates:** P vs U; P vs R7a. **Secondary:** P vs P-fixed (router-learning effect); FULL vs P (start-stage
  effect). TTFF (first ρ < 0, censored at 101), paired by (spec, seed), two-sided paired sign tests; how many primaries
  and the Holm families are fixed after ①, before running.
- U, P, P-fixed, R7a start from the campaign's initial Sobol 12 (as v13/v17/v20); only FULL replaces them.

## D. P update rule (t610u)
After the chosen candidate i is evaluated: r = +1 if ρ_child < ρ_parent (improvement), else −1 (invalid child: no update,
as v20). For every family f:
`w_f ← max(0, w_f + η · r · (log A_f(i) − Σ_j π(j) · log A_f(j)))`.
Only families that backed i more than their own π-average get credit or blame; if all families supported i equally
relative to their averages, relative weights are unchanged. Families constant over the candidates get a zero increment.
η: open item H5 (scale issues, §H).

## D2. Reference comparison: LLM-F vs FULL (descriptive only, t606u; kept)
Side-by-side per spec (AT6b, AT6c): `results/raw/v2_b3` LLM-F (24 seeds per spec; v18 K: mean TTFF 4.5 / 4.6, campaign
wall median 281 / 301 s) next to FULL (and P): n, successes, TTFF median (IQR) and mean, FR@4/12/25/50/100, wall-clock
median (IQR), time per CE. No test (seeds, hardware, period and conditions differ).

## E. Campaigns, priority, cost
- 20 new seeds per spec, AT6b and AT6c, budget 100; checked unused before running. RNG streams for P/P-fixed sampling
  (common random numbers) and R7a sampling: proposed 21220 and 21230 (unused at 22:45 PST), fixed at freeze.
- **Priority:** v18 L > U·P·R7a > P-fixed > FULL; run everything if time allows (L seeds 16–30 on hold per t599u).
- GPU one job at a time: P / P-fixed / FULL use a base-Laya family server, R7a the R7a scoring server — run in blocks of
  arms, never two servers at once; nothing alongside R7a training or E4.

### E1. Per-step cost and total time (estimate, 2026-11-30 22:45 PST)
Known timings: sim 0.6–0.9 s; U decision 0.04 s/step; R3 pairwise 37–64 ms per scored pair (v17/v18 logs), R3 arm
6.5–9.4 s/step with all pairs; v6 base-table inference ≈ 0.11 s per family question (F5: 840 questions in 91 s, batched).
Assumed ≈ 0.05–0.1 s per family call at the 5C length (≤ 1024 tokens). Campaign model: ~60 evaluations and ~48 router
steps expected (U-like TTFF), worst case 100 evaluations / 88 router steps (FULL 96).

| Arm | Decision cost per step | GPU | Expected per campaign | 40 campaigns, expected | 40 campaigns, worst |
|---|---|---|---|---|---|
| U | 0.04 s | no | ~0.9 min | ~0.6 h on 1 lane | ~1.1 h |
| P, 5 calls | ~0.3–0.6 s | yes | ~1.2 min | ~0.8 h | ~1.4 h |
| P, 17 calls | ~1–2 s | yes | ~2 min | ~1.3 h | ~2.3 h |
| P, 34 calls | ~2–4 s | yes | ~3.2 min | ~2.1 h | ~3.8 h |
| P-fixed | = P | yes | = P | = P | = P |
| R7a, base-option (32 calls) | ~1.2–2 s | yes | ~2 min | ~1.4 h | ~2.4 h |
| R7a, all pairs (240 calls) | ~6.5–9.4 s | yes | ~10 min | ~6.6 h | ~10 h |
| FULL (≤ 4 start sims + P) | = P | yes | ≈ P (−start CEs, +≤ 8 steps) | ≈ P | ≈ P + 0.2 h |

Totals (GPU arms serial, U overlapping on MATLAB lanes):
- P at 17 calls, R7a base-option: ≈ 1.3 × 3 + 1.4 ≈ **5.3 h** expected, ≈ **9.3 h** worst.
- P at 34 calls, R7a all pairs: ≈ 2.1 × 3 + 6.6 ≈ **13 h** expected, ≈ **21 h** worst.
- P at 5 calls, R7a base-option: ≈ **3.8 h** expected, ≈ **6.6 h** worst.
- Plus ① ≈ 5–25 min; ② (if triggered) ≈ 0.3–1 h training on AC. Battery multiplies GPU times by about 2–3.
Recompute with R2's measured campaign times, the R7a scoring mode from E4, and ①'s measured calls/time before freeze.

## F. Independence check (t610u request)
The E1.2 SEARCH STATE block contains: the parent's overall ρ, per-atom minimum margins and their times, the best ρ so
far, steps since the last improvement, the number of edits tried on the parent, and the edit types that gave no gain on
it. Candidate (child) and grandchild outcomes are never in any input. All of these are inside the documented v19
exception (v19 protocol §0) — but that exception is scoped to **R7 only**. Feeding the block to base-Laya family
questions (① block-on, P, P-fixed, FULL) extends the exception's **scope**, not its content; the per-atom margins and
the no-gain list go beyond "parent ρ and best ρ" and are covered only because the v19 exception lists them. This
extension must be written into the v21 protocol (and approved) before ①; R7a in v21 uses the block exactly as in v19.
The category ranking (FULL start) uses no result at all. Block-off families see no result.

## G. Gate-failure branch — needs revision (v19 deviations [13c] was written for M)
[13c]'s arms (U, FULL with M−R7 search, M−R7) no longer exist. Proposal: since P does not use R7a, a failed E4 gate
only removes the **R7a arm**. Run U, P, P-fixed, FULL; primary P vs U; secondary Holm family of 2: P vs P-fixed, FULL vs
P. If the user agrees, record it as a new v19 deviation entry ([13e]) before E4 results are viewed.

## H. Open items and design problems (decide before freeze)
- **H1. Family question granularity:** 5 marginal calls per step (t610u's count) vs the conditional v20 structure (F3
  location given scale and signal, F5 direction per cell: 17 calls) vs per atom (34). Marginal questions make F5 the same
  for all cells and F3 ill-defined across scales.
- **H2. "Block-on beats block-off" in ①:** which metric(s), what margin/CI, AT6b and AT6c pooled or per spec.
- **H3. ② training form:** hard vs soft labels, one multi-task checkpoint vs one per family.
- **H4. Temperature without peeking:** choose T from model outputs only (no ρ), e.g. T = 1 (π ∝ Π_f A_f^{w_f}, the
  natural product of experts), or T such that the median normalized entropy of π on the dev states hits a preset target.
  "Same temperature" for R7a is not well defined (R7a scores are pairwise preference probabilities, not log
  probabilities): propose the same entropy-target rule per model, or R7a's τ rule from the M design (median per-state
  std of scores).
- **H5. η and update scale:** log A_f is unbounded (an A_f near 0 gives |log A_f| ≫ 1), so one step can zero a weight;
  propose flooring A_f (e.g. 1e-3, or the v20 sqrt/floor 1e-6 transform) and/or dividing the increment by its
  per-step std. Because Σ w_f also acts as an inverse temperature, the update changes trust *and* sharpness together, so
  P vs P-fixed confounds the two; propose renormalizing Σ w_f = 5 after each update (keeps the "equal support →
  unchanged relative weights" property). r = −1 dominates (most steps do not improve), so weights tend to shrink unless
  renormalized. η choice: from a fixed grid by replay on development states (E2 oracle validation trajectories have ρ1 for
  all candidates, so r is known for every choice), or fixed a priori; never tuned on v21 seeds.
- **H6. Family redundancy in the 16-template menu:** the menu has 4 cells per signal — (scale 2, loc 1, mean),
  (4, 1, mean), (4, 2, mean), (1, 1, slope). Statistic "slope" ⇔ scale 1 ⇔ whole window, so size, position and
  statistic are partly the same distinction and the product counts it up to three times; position varies only between
  the two scale-4 cells. The position auxiliary metric therefore has only a few distinct intervals to choose from.
- **H7. Primary set:** one primary (P vs U) or two (P vs U, P vs R7a, Holm 2); secondaries' Holm family.
- **H8. Which P variant runs:** block-on families (default), block-off, or the ② trained family Laya — decided from ①/②,
  before freeze.
- **H9. Fixed-table rule:** P/P-fixed/FULL need live base-Laya inference per step (GPU); the t608u "no live scoring"
  rule now covers only the category ranking (and a parent-free block-off variant, if chosen). Confirm.
- **H10. Gate-failure branch:** approve §G (new deviation [13e]).
- Numbers still to fix at freeze: T, η, the 20 new seeds per spec, RNG streams 21220/21230, the category-ranking hash,
  timing recomputed with measurements.

## S. Superseded designs (kept for the record; not used)
- **t600u (2026-11-30 ~18:25 PST):** R7 as a situational expert inside an EXP4 router with base-Laya fixed advice and
  uniform (v19 deviations [11]); E5 cancelled.
- **t601u (18:34 PST):** arms U, M-R7 (worded "R7 + uniform"), M-fixed (R7, base-Laya fixed advice, uniform at 1/3),
  M (EXP4 over the three, online), optional R7-sample (0.9·A_R7 + 0.1/16); excluded C-BASE, R7-argmax. One Holm family
  of 4: M vs U, M-R7 vs U, M vs M-R7, M vs M-fixed. TV_t = ½ Σ |π_M,t − π_fixed,t| (late mean < 0.05 ⇒ "no change in
  selection behavior"); τ = median per-state std of R7 scores on E4 validation states; η for M and M-R7 by offline
  replay on seeds 6–10 from {0.02, 0.05, 0.1, 0.2}.
- **t606u (20:00 PST):** FULL = M with a Laya category start (top 3 × 4 = 12, inclusion test, uniform-3-category
  fallback); primary FULL vs U; Holm 4: FULL vs M, M vs M−R7, M−R7 vs U, M vs M-fixed; priority U·FULL → M → M−R7 →
  M-fixed → R7-sample; timing for 6 arms (≈ 5–6 h fast, ≈ 27 h R3-like).
- **t608u (21:18 PST, commit dd8e3637):** FULL unconditional; start 4 points (top 4 categories × 1, seed 21200);
  M−R7 = base Laya + uniform + uniform; gate failure → U, FULL (M−R7 search), M−R7, primary FULL vs U, Holm 2 (v19 [13c]);
  BASE table and category ranking as fixed hashed tables.
- **Superseded by t610u (22:38 PST):** all M-family arms removed; the FULL start, seed 21200, the fixed category-ranking
  rule and the LLM-F reference table are carried over.

## Changelog
- 2026-11-30 18:34 PST — draft created from user t601u (supersedes t600u v21 design).
- 2026-11-30 20:00 PST — user t606u: FULL arm, primary FULL vs U, new Holm 4, priority, LLM-F reference, timing.
- 2026-11-30 21:20 PST — user t608u: FULL unconditional, 4-point start, M−R7 confirmed, gate-failure branch ([13c]),
  fixed hashed tables, H1–H8 closed.
- 2026-11-30 22:45 PST — user t610u: direction changed to family Laya + router P. New step ① (training-free family Laya
  with state, block on/off, development states, after E4), step ② (conditional training plan), arms U / P / P-fixed /
  R7a / FULL (category start + P), P update rule, 5% floor marked as unvalidated, primary candidates P vs U and P vs R7a,
  secondary P vs P-fixed and FULL vs P (fixed after ①), priority L > U·P·R7a > P-fixed > FULL, per-step cost table,
  independence check (§F), gate-failure branch flagged for revision (§G), M designs moved to §S. R7b dropped and E4 on
  R7a alone: v19 deviations [13d].
