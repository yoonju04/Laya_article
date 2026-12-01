# Laya v21 — plan DRAFT (NOT the frozen protocol)

Status: **draft only, NOT frozen.** Direction changed by user t610u (2026-11-30 22:38 PST): v21 tests whether a
router combines the answers of several **family Laya** questions well (P), not a single R7 mixed with uniform advisers
(M; superseded, §S). Revised per user t611u (22:48 PST). The frozen v21 protocol is committed only after v19 E4 (R7a
alone, v19 deviations [13d]), the step-①/② selection, and the category experiment (T-25, exploratory description
only), and before any v21 run. §F (independence extension) is protocol text, approved and committed before ①.
User t614u (2026-12-01 08:58 PST, pre-freeze, before any ①/② data): η rule (§B6) and floor confirmed (§B2); decision log
`research/laya_v21_decision_log.md` [D1].

## A. Prerequisites
- **E4 / gate:** judged on R7a alone (A1–A3 of v19 deviations [13]; [13d]; A3 must finish before E4 starts, confirmed
  t611u). R7b is not trained; "one-step vs two-step training comparison: not evaluated". The gate decides only whether
  the **R7a arm** runs (v19 deviations [13e], §G).
- **Fixed tables (t608u, kept):** the per-spec base-Laya **category ranking** (FULL's start, T-25 step 3) is computed
  before the run and committed with its sha256; no live scoring for it.
- **Live scoring (t611u, OK):** P / P-fixed / FULL re-ask the 17 family questions at every step with the current
  parent and search state (live base-Laya, or family-checkpoint, inference on the GPU).
- **Independence:** §F.

## B. Steps ① and ② — choosing v21's P (development only; no new simulation)
① is a **selection rule, not a pass/fail** (t611u). ② is trained **unconditionally** (t611u).

### B1. Family questions (17 per state, approved t611u)
- Code: `experiments/laya_v21/families.py` (question builder, value mapping, A_f, policy, update).
- Questions about the overall margin (rho) of the SPEC, wording and option sets of the v5/v6 family questions with the
  condition sentence replaced by R7's overall-rho question: F1 signal `Q1` (1); F2 size `Q2.<sig>` (2); F3 position
  `Q3.<sig>.2`, `Q4.<sig>.4` (4); F4 statistic `Q6.<sig>` (2); F5 direction `Q7.<sig>.<scale>.<loc>.<stat>` for the 4
  menu cells per signal (8). One laya `system_one(state, 17 questions)` call per state.
- State text = v19 E1 state summary at level 5C (same shortening as R7) + PARENT line (+ the v19 E1.2 SEARCH STATE
  block when "on"). Template ↔ option mapping verified against all 499 E2 states (0 mismatches).
- Token audit (box, tokenizer only, 2026-11-30 22:5x PST): 120 E2 validation states × 17 questions: block on max 915,
  block off max 768 tokens, 0 truncated, 0 option collapse; 5,180 training rows (block on): max 968, 0 truncated.
  A3 states are audited after A3 (stop and report on any truncation).

### B2. Combination rule (P and P-fixed; t610u/t611u)
- `A_f(i) = L_f(v_f(i)) / Σ_j L_f(v_f(j))` over the state's K candidates, `L = M·p` (M = the question's option count;
  scale-1 candidates have no position question, L_F3 = 1).
- **Floor on A_f (fixed in advance; confirmed by the user t614u, 2026-12-01 08:58 PST): `A_f ← 0.9·A_f + 0.1/K`**
  (mixture with uniform). It keeps
  Σ_i A_f(i) = 1, guarantees A_f ≥ 0.1/K (one family can push a candidate at most 10× below uniform), and bounds
  |log A_f(i) − log A_f(j)| ≤ log(9K + 1) ≈ 4.97 for K = 16 — so one update increment is at most ≈ 5η per family.
  Chosen without any data (pure bound argument); applies identically in ①, ② evaluation, P, P-fixed and FULL.
- `score(i) = Σ_f w_f log A_f(i)`; `π(i) = 0.95·softmax(score/T)(i) + 0.05/K`; **T = 1**; **Σ_f w_f = 5** for P and
  P-fixed (initial w_f = 1).
- **P update** after the chosen child (r = +1 improvement, −1 none; invalid → no update):
  `w_f ← max(0, w_f + η·r·(log A_f(i) − Σ_j π(j) log A_f(j)))`, then **renormalize Σ_f w_f = 5** (all zero → reset to
  1 each). Renormalization keeps the temperature fixed, so P vs P-fixed isolates the change in relative trust.
- The **5% random floor** is a starting setting; there is no evidence yet that it is sufficient.
- **Both floors apply (t614u):** the A_f floor (0.1/K, inside each family's distribution) and the separate 5% random
  exploration floor on π are distinct and both kept, in ①, ② evaluation, the η replay (§B6), P, P-fixed and FULL
  (R7a: the 5% floor only, as before).

### B3. Selection among three versions (t611u)
- Versions, each evaluated P-fixed style (w_f = 1, rules above) on the development states: **off** (base Laya, block
  off), **on** (base Laya, block on), **②** (family checkpoint, block on).
- Development states: E2 validation (v9 OR-BEST seeds 6–10, 120 states) + A3 (101 direct-search states).
- Metrics on the true child ρ1: mean true rank of the top-1; normalized improvement capture (v20 [21] definition);
  top-1 improvement rate; **expected improvement rate under sampling** Σ_i π(i)·1[ρ1_i < ρ_parent] (states with ≥ 1
  improving candidate; the others counted separately). Also per set (E2 val / A3) and per spec, descriptive.
- **Rule:** v21's P = the version with the highest expected improvement rate (pooled over all development states). If a
  simpler version is within < 1 percentage point of the best, take the simplest such, in the order off → on → ②.
- Comparator reported alongside: R7a (E4 scores) sampled with its matched temperature (B4).
- Auxiliary (reference only): per-family answer shift block on vs off (mean total variation per question type);
  share of states whose position-family top window (Q4, per signal) contains the binding atom's closest-to-violation
  time. The latter is a **reference metric only** (family overlap, §H-L1).
- Reported: Laya calls per step (17) and time per state, per version.
- **Development data only**: the final judgment comes only from new v21 campaigns.
- Code: `experiments/laya_v21/dev_states.py` (prompt texts only; A3 after A3_DONE), `pc_family_score.py` (GPU scorer),
  `dev_eval.py` (metrics, selection, τ matching; mock-tested on synthetic data only).
- Cost: 221 states × 3 versions × 1 call of 17 questions ≈ 663 calls ≈ 2–10 min GPU (after E4).

### B4. R7a temperature (t611u)
τ for R7a = the value at which R7a's mean selection entropy (π = 0.95·softmax(score/τ) + 0.05/K) on the development
states equals the **selected** P-fixed version's mean entropy; bisection on log τ; uses model outputs only (no ρ).
Frozen into the protocol as a number before any v21 run.

### B5. Step ② — family checkpoint (trained unconditionally; GPU ≈ 0.3–1 h on AC)
- One model for all family questions, **soft labels**, base L0 `convaiinnovations/laya`/multilingual.
- Labels (`experiments/laya_v21/family_labels.py`, rule fixed before the distribution was computed): E2 **training**
  states only (179 oracle + 200 direct); per state the candidates' rho1 → normalized ranks r_i ∈ [0, 1]; per question the
  candidates it speaks about grouped by option value; best(v) = min r_i; label only if ≥ 2 values present and their best
  ρ1 differ by ≥ 1e-3; target p(v) ∝ exp(−best(v)/0.1) over present values, absent options 0. Q3.<sig>.2 never gets a
  label (the menu has only window 1 at scale 2).
- Label distribution (computed on E2 training labels only; `results/laya_v21/labels/label_dist.md`): no question type
  has one value above 80% (largest: F4 statistic "mean" 70.0%; by signal, Q4 throttle window 2 75.5%), so **no
  re-weighting** is applied (the rule — weights 1/(n_values·share), as integer replication capped at 10 — stays in the
  code for the record).
- Training rows: 5,180 (one question per row; sha256 27c23205…; built by `family_labels.py --write-train`, not
  committed, 11 MB). Format checked with `laya.train.items_from_rows` (0 skipped).
- Config: `experiments/laya_v21/pc_family_train.py` = R3/R7a's `pc_stage2_train.py` config (epochs 4, micro_batch 2,
  grad_accum 16, lr 2.5e-5 / 1e-4, min 1e-6, wd 0.01, clip 1.0, loss rlcd, gradient checkpointing, calib_frac 0, seed 0)
  without the A/B pair shuffle and pair assertion (rows are single questions). Estimated ≈ 0.8 h on AC (R3: 0.57 s per
  row over 4 epochs), ≈ 1.6–2.5 h on battery. Runs after E4 (GPU one job at a time).
- Evaluated on E2 validation + A3 only (B3).

### B6. η for P (user t614u, 2026-12-01 08:58 PST; fixed before any ①/② data)
- **Order:** first B3 selects P's version (rule unchanged). Only then, with **that selected version's** scores, an offline
  replay over η ∈ {0.02, 0.05, 0.1, 0.2} on the development states: E2 validation (+ A3, once A3 has finished).
- **Replay:** trajectories = E2 validation per (spec, seed), A3 per (source, spec, seed), states in evaluation order;
  each starts from w_f = 1 (Σ = 5). At each state π comes from the current w (B2: floor 0.1/K and 5% random floor);
  the expected improvement Σ_i π(i)·1[ρ1_i < ρ_parent] is recorded on states with ≥ 1 improving candidate; then
  i ~ π (inverse CDF of one uniform, common random numbers across η: `SeedSequence([21240, traj_idx, rep])`,
  200 replicates; stream 21240 is dev-replay only and unused before), r = +1 if ρ1_i < ρ_parent else −1, invalid child
  → no update, B2 update + renormalization. The logged parents are kept (off-policy replay; P's own path is not
  simulated) — a limitation, development only.
- **Choice:** the η with the highest pooled expected improvement rate under sampling. **If max − min over the four values
  is < 1 percentage point, η = 0.1.** η = 0 (= P-fixed) is reported as a reference row only, not selectable.
- **Development only:** replay results are marked dev-only (`dev_only: true`, `results/laya_v21/dev/eta_replay.json`);
  the chosen η is frozen into the protocol as a number; never tuned on v21 seeds. Code: `dev_eval.eta_replay`
  (runs right after selection in `dev_eval.py`; mock-tested on synthetic data only; η = 0 row reproduces P-fixed's
  B3 value).

## C. Arms and judgments
- **U** — uniform over the step's effective candidates (v13/v17 U loop).
- **P** — the B3-selected family version, combination and update as B2 (η: §B6).
- **P-fixed** — identical to P (formula, w_f = 1 with Σ = 5, T = 1, floor 0.1/K, 5% floor), weights never updated.
- **R7a** — R7a's scores → π with the B4 temperature and the same 5% floor, sampled (not argmax).
- **FULL** — category start, then P:
  - per spec, the top 4 categories of the fixed base-Laya category ranking, one point each (≤ 4 evaluations), simulated
    in Laya rank order (1 → 4), stop at the first counterexample (TTFF 1–4);
  - if none is a counterexample, these 4 points are the initial parent pool and no Sobol point is used; evaluations 5–100
    are P's loop;
  - point for rank r ∈ {1,2,3,4}: `SeedSequence([21200, spec_idx, seed, r])`; stream 21210 (removed fallback) unused.
- Removed: uniform adviser, M, M−R7, M-fixed, R7-sample.
- **Primary (Holm family of 2, t611u):** P vs U; P vs R7a. **Secondary:** P vs P-fixed (router-learning effect); FULL
  vs P (start-stage effect). TTFF (first ρ < 0, censored at 101), paired by (spec, seed), two-sided paired sign tests.
- **If R7a fails the E4 gate** (v19 deviations [13e]): drop R7a only; run U, P, P-fixed, FULL; primary P vs U;
  secondary Holm family of 2: P vs P-fixed, FULL vs P.
- U, P, P-fixed, R7a start from the campaign's initial Sobol 12 (as v13/v17/v20); only FULL replaces them.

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

Totals with **17 calls** (t611u; the 5- and 34-call rows are kept for reference only), GPU arms serial, U overlapping on
MATLAB lanes:
- R7a base-option scoring: P 1.3 + P-fixed 1.3 + FULL 1.3 + R7a 1.4 ≈ **5.3 h** expected, ≈ **9.3 h** worst.
- R7a all-pairs scoring: 1.3 × 3 + 6.6 ≈ **10.5 h** expected, ≈ **17 h** worst.
- Before v21: ① ≈ 2–10 min (3 versions × 221 states), ② training ≈ 0.8 h on AC (unconditional). Battery multiplies GPU
  times by about 2–3. Note the 17 questions share one state encoding per call (one `system_one`), so 17 heads may cost
  less than 17 separate calls; ① measures it.
Recompute with R2's measured campaign times, the R7a scoring mode from E4, and ①'s measured calls/time before freeze.

## F. Independence — extension of the v19 exception (protocol text; approved by the user t611u, 22:48 PST)
The v19 E1 situation exception (v19 protocol §0) is extended in **scope** to the base-Laya family questions and the
family checkpoint of v21 (① block-on, ② training and evaluation, P, P-fixed, FULL). Its **content is unchanged**: the
v19 E1.2 SEARCH STATE block, verbatim — the parent's overall ρ, per-atom minimum margins and their first times, the best
ρ so far, steps since the last improvement, edits tried on the parent, and the edit types that gave no gain on it. The
per-atom margins and the no-gain list go beyond "parent ρ and best ρ"; they are allowed only because the v19 exception
lists them. Candidate (child) and grandchild outcomes never enter any input: they are labels (②, E2 training states
only) and evaluation targets (①, development states) only. R7a in v21 uses the block exactly as in v19. The category
ranking (FULL start) and block-off prompts use no result. Scorer and prompt files contain no candidate ρ
(`dev_states.py`, `pc_family_score.py`); only `dev_eval.py` and `family_labels.py` read ρ1, for metrics and labels.

## G. Gate-failure branch (resolved, t611u)
Recorded as v19 deviations [13e] (2026-11-30 22:56 PST, before E4); [13c] is marked superseded. See §C.

## H. Open items, limitations
Resolved by t611u: 17 calls per state (H1); ① is a selection rule (H2); ② form = one model, soft labels (H3); T = 1 for
P/P-fixed and R7a's τ by entropy matching (H4); floor + Σw = 5 renormalization (H5, floor value proposed in B2); primary
set (H7); P variant chosen by B3 (H8); live scoring OK (H9); gate failure [13e] (H10).
- **Resolved t614u (2026-12-01 08:58 PST):** η for P by the §B6 replay rule (after B3; < 1 pp spread → 0.1); floor
  0.1/K confirmed (B2), kept together with the 5% random floor. Decision log [D1].
- Numbers to fix at freeze: τ (B4), η, the 20 new seeds per spec, RNG streams 21220/21230, the category-ranking hash,
  the ② training-file and checkpoint hashes, timing recomputed with measurements.
- **L1 (limitation, recorded per t611u): family overlap in the 16-template menu.** The menu has 4 cells per signal —
  (scale 2, loc 1, mean), (4, 1, mean), (4, 2, mean), (1, 1, slope). Statistic "slope" ⇔ scale 1 ⇔ whole window, so
  size, position and statistic partly encode the same distinction and the product counts it up to three times; position
  varies only between the two scale-4 cells (Q3 is constant within scale 2 and gets no ② label). The "near violation
  time" ratio is a reference metric only.
- **L2:** ② labels come from one-step ρ1 ranks of 379 states; absent options get zero target mass (never used by the
  menu, irrelevant to A_f).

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
- 2026-11-30 22:58 PST — user t611u: 17 calls per state; ① = selection rule among off / on / ② (highest expected
  improvement rate, < 1 pp → simpler, off → on → ②), dev only; ② trained unconditionally (one model, soft labels, E2
  training states; label distribution reported, no value > 80%, no re-weighting); floor A_f ← 0.9·A_f + 0.1/K and
  Σ w_f = 5 (P and P-fixed), T = 1; R7a τ by entropy matching; family overlap as limitation L1; live scoring OK;
  independence extension written as protocol text (§F); primary Holm 2 (P vs U, P vs R7a), secondary P vs P-fixed,
  FULL vs P; gate failure → v19 [13e] (supersedes [13c]); code for ①/② prepared (not run).
- 2026-12-01 09:00 PST — user t614u (pre-freeze, before any ①/② data): η rule §B6 (B3 first, then replay of the selected
  version over {0.02, 0.05, 0.1, 0.2} on E2 validation + A3, expected improvement under sampling, spread < 1 pp → 0.1,
  dev only; stream 21240, 200 replicates); A_f floor 0.1/K confirmed, both floors kept (B2); `dev_eval.eta_replay`
  added; decision log [D1].
