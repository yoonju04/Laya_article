# Laya v21 — plan DRAFT (NOT the frozen protocol)

Status: **draft only, NOT frozen** (user t601u, 2026-11-30 18:34 PST; revised per user t606u, 2026-11-30 20:00 PST).
The frozen v21 protocol is committed only after **both** v19 E4 and the category-start experiment (T-25,
`research/laya_category_init.md`) have results, and before any v21 run. The open items in §H must be decided by the user
before the freeze. This draft supersedes the t600u v21 design (v19 deviations [11]). Part A (E4 analysis rules: gate and
R7a/R7b selection on ρ1, two capture metrics, A3 direct-state validation, A4 entropy, A5 R7a-vs-R7b diagnostics) is
recorded in `research/laya_v19_deviations.md` [13]–[14] before any E4 result.

## Gate (from part A)
v21 runs only if the E4-selected R7 passes the gate judged on the one-step label ρ1 (A1–A3): capture better than R3,
and the direct-state condition (on the A3 validation set; "undetermined" → gate on A2 only).
t606u adds: if R7 fails the E4 gate, FULL's search after the start stage uses **M−R7** instead of M (§B). Which other
arms still run in that case is open item H6.

## B. Arms
- **U** — uniform over the step's effective candidates (v13/v17 U loop).
- **M−R7** — M without the R7 expert: EXP4 router over base-Laya fixed advice and uniform. *(t606u correction: the
  t601u draft line read "experts are R7 and uniform"; t606u's labels — "M vs M−R7 = R7 effect", "M−R7 vs U = base
  Laya + router hypothesis", "R7 fails ⇒ FULL uses M−R7" — all require M−R7 = M minus R7. To be confirmed, H7.)*
- **M-fixed** — the three advice rows R7, base-Laya fixed advice, uniform mixed with fixed weights 1/3 each (no update).
- **M** — EXP4 over R7, base-Laya fixed advice and uniform (weights updated online). Its first 12 evaluations are the
  campaign's initial Sobol 12 (as in U).
- **FULL** (new, t606u) — M whose first 12 evaluations are replaced by the **Laya category start**:
  - Start rule (fixed before the run): per spec, take the base-Laya category ranking from T-25 step 3 (spec, model
    summary and category descriptions only; no simulation result in the input). Top 3 categories × 4 samples = 12
    points, drawn with the T-25 category generator. Simulate one at a time in Laya rank order; stop the campaign at the
    first counterexample (TTFF = that evaluation's index, 1–12). If none of the 12 is a counterexample, evaluations
    13–100 are exactly M's loop (same router, η, τ, step RNG scheme), with the 12 start points as the initial parent
    pool in place of the Sobol 12.
  - Ordering inside the 12 (proposed, H2): category-major — rank-1 category's 4 samples, then rank-2's 4, then rank-3's
    4; within a category, samples in generator draw order (index 0–3).
  - Generator seeds (proposed, H3): new streams, unused in `experiments/**/*.py` and `research/*.md` at 2026-11-30
    19:59 PST (only stream 20600/20610 and below are in use): in-category draws
    `SeedSequence([21200, spec_idx, seed, rank, k])`, rank ∈ {1,2,3}, k ∈ {0..3}; the uniform-fallback category choice
    `SeedSequence([21210, spec_idx, seed])` (3 of 32 without replacement). Never reuse the T-25 generation seeds.
    Unused status re-checked at freeze.
  - Inclusion: FULL is in v21 only if, in the category experiment, ② (uniform category, then one point) **or** ③
    (Laya top-1 category) beats ① (one Sobol point). If ③ does not beat ②, the start rule becomes "3 of the 32
    categories chosen uniformly at random × 4" (same generator, same ordering, seed stream 21210 for the choice).
    The numeric meaning of "beats" is **not defined yet** (H1); no threshold is chosen here.
  - If R7 fails the E4 gate: FULL's search after the start stage is M−R7 instead of M.
- Optional: **R7-sample** — sample from 0.9·A_R7 + 0.1/16.
- Excluded: C-BASE, R7-argmax.

## C. Primary analysis (t606u; replaces the t601u Holm family on 2026-11-30, see changelog)
TTFF (first ρ < 0, censored at 101), paired by (spec, seed); two-sided paired sign tests (per the frozen protocol's
spec handling).
- **Primary (single test, no correction):** FULL vs U.
- **Secondary, one Holm family of 4:**
  - FULL vs M — start-stage effect;
  - M vs M−R7 — R7 effect;
  - M−R7 vs U — base Laya + router hypothesis;
  - M vs M-fixed — router adaptation effect.
- Superseded (t601u, not used): one Holm family of 4 = M vs U, M-R7 vs U, M vs M-R7, M vs M-fixed.

## D. Secondary / diagnostics
- Wall-clock time to the first counterexample.
- Per-step R7 batch-inference time.
- EXP4 weight trajectory.
- TV_t = ½ Σ |π_M,t − π_fixed,t|, computed on M's own visited parents, candidates and R7 outputs (π_fixed = the 1/3
  mixture on the same state). Preregistered: late-campaign mean TV < 0.05 ⇒ "no change in selection behavior".
- τ (R7 softmax temperature) = median of the per-state std of R7 scores on the E4 validation states, with the chosen
  scoring mode; written into the protocol as a number.
- η for M and for M−R7 chosen separately by offline replay on seeds 6–10 from {0.02, 0.05, 0.1, 0.2}. FULL uses M's η
  (or M−R7's η when R7 fails the gate).
- Seeds 6–10 and all E4 selections are development data only; performance claims only on new seeds.
- FULL start stage: counterexamples found within evaluations 1–12, per spec.

## D2. Reference comparison: LLM-F vs FULL (descriptive only, t606u)
Side-by-side table per spec (AT6b, AT6c): existing LLM-F results = `results/raw/v2_b3` (B3_llmfals, gpt-5-mini, 24 seeds
per spec; v18 K: AT6b mean TTFF 4.5, campaign wall median 281 s; AT6c 4.6, 301 s) next to FULL (20 new seeds per spec).
Columns: n, successes, TTFF median (IQR) and mean, FR@12/25/50/100, campaign wall-clock median (IQR), time per CE
(Σwall/successes). **No test**: seeds, hardware, period and run conditions differ (LLM-F wall time is API latency;
FULL's includes MATLAB and R7 inference). The v15/v16-A LLM-F variants (AT6b_thr/thr2/ren) are not used here.

## E. Campaigns and schedule
- 20 new seeds per spec, AT6b and AT6c; check they are unused before running. Budget 100.
- **Run priority when time is short (t606u):** U·FULL → M → M−R7 → M-fixed → R7-sample. v18 L takes priority over all
  v21 arms (L seeds 16–30 stay on hold per t599u until the user says to resume).
- GPU: one R7 scoring server at a time; never alongside R7b training or E4; the first-shot 12-pool analysis is pushed
  back if it would overlap v21.
- Before running: compute the expected time per arm (with R2's measured per-campaign times) and report it together with
  the v18 L deadline (Dec 8 CST). If time is short, cut from the end of the priority list (R7-sample first); otherwise
  report and wait.

### E1. Timing estimate (draft, 2026-11-30 20:00 PST)
R2's per-campaign times live on the PC (not read for this draft; the PC was not touched). Until they are available the
estimate uses measured AT6b/AT6c numbers from v18 K (`results/laya_v18/K/k_table.md`): sim ≈ 0.6–0.9 s; U campaign
wall median 34–52 s (v17 A); R3 router arm (closest analogue of an R7 arm) per-step score 6.5 s (AT6b) / 9.4 s (AT6c),
campaign wall median 322 s / 859 s. R7 per-step cost is unknown until E4 (batched inference may be much faster), so two
scenarios: d = 1 s/step (fast) and d = R3-like 6.5–9.4 s/step. Base-Laya fixed advice assumed to be a frozen lookup
(as C-BASE in v20), i.e. no GPU during the run (H8).

| Arm | Campaigns | Needs GPU (R7) | Expected wall, fast (d≈1 s) | Expected wall, R3-like | Worst case (no CE, R3-like) |
|---|---|---|---|---|---|
| U | 40 | no | ~0.6 h on 1 lane (~10–15 min on 4 lanes) | same | ~1.1 h on 1 lane |
| FULL | 40 | yes (or no if R7 fails) | ~1.2 h | ~6.5 h | ~10 h |
| M | 40 | yes | ~1.2 h | ~6.5 h | ~10 h |
| M−R7 | 40 | no | ~0.6 h on 1 lane | same | ~1.1 h |
| M-fixed | 40 | yes | ~1.2 h | ~6.5 h | ~10 h |
| R7-sample | 40 | yes | ~1.2 h | ~6.5 h | ~10 h |
| **All 6 arms** | 240 | 160 on GPU | **~5–6 h** | **~27 h** | **~42 h** |
| U·FULL only | 80 | 40 on GPU | ~1.3 h | ~6.5–7 h | ~10–11 h |

R7 arms are bounded by the single scoring server (treated as serial); U and M−R7 overlap with them on MATLAB lanes.
Battery (50 W GPU cap) can multiply GPU times by about 2–3 (R7a training ran ~3× slower on battery on Nov 30). FULL's
start stage costs 12 sims (≤ ~10 s) and no GPU (the category ranking is precomputed in T-25). Recompute with R2's
measured times and R7's measured per-step time before the freeze.

## H. Open items for the user (decide before the freeze; nothing here is chosen silently)
- **H1. "Beats" for the inclusion rule** (② or ③ vs ①; ③ vs ②): point estimate higher? 95% CI of the difference
  excludes 0? a minimum margin (e.g. ≥ x percentage points)? Judged on AT6b and AT6c only or on all 5 T-25 specs
  (AT1/AT51/AT54 included)? Per spec (FULL only on specs where it qualifies) or both specs together?
- **H2. Order of the 12 start points:** category-major (r1×4, r2×4, r3×4; proposed) or round-robin (r1, r2, r3, r1, …).
- **H3. Seed streams** 21200 (in-category draws) and 21210 (fallback category choice): OK?
- **H4. If neither ② nor ③ beats ①** (FULL excluded): the primary test FULL vs U no longer exists. Does the primary
  become M vs U, or does v21 report only the Holm family (FULL vs M dropped → family of 3)?
- **H5. FULL's parent pool after a CE-free start:** the 12 category points replace the Sobol 12 as M's initial parents
  (proposed), or M starts from the Sobol 12 anyway (then the start costs 12 extra evaluations)?
- **H6. If R7 fails the E4 gate:** the gate section says v21 does not run, but t606u says FULL then uses M−R7. Which arms
  run in that case (proposed: U, FULL(M−R7 search), M−R7; M, M-fixed, R7-sample dropped), and what happens to the
  Holm family (FULL vs M and M vs M−R7, M vs M-fixed become impossible)?
- **H7. Definition of M−R7:** confirm M−R7 = {base-Laya fixed advice, uniform} (t606u semantics), not {R7, uniform}
  (t601u draft wording).
- **H8. Base-Laya fixed advice at run time:** a frozen per-spec lookup (no GPU; assumed for timing) or live base-Laya
  scoring per state?

## Changelog
- 2026-11-30 18:34 PST — draft created from user t601u (supersedes t600u v21 design).
- 2026-11-30 20:00 PST — user t606u: arm FULL added (Laya category start, inclusion rule, uniform-category fallback,
  M−R7 search if R7 fails the gate); primary changed to FULL vs U (single two-sided sign test) and the secondary Holm
  family of 4 replaced (FULL vs M, M vs M−R7, M−R7 vs U, M vs M-fixed; the t601u family M vs U, M-R7 vs U, M vs M-R7,
  M vs M-fixed is superseded); run priority U·FULL → M → M−R7 → M-fixed → R7-sample, L first; LLM-F reference table
  (descriptive); timing estimate E1; M−R7 definition aligned to t606u (to confirm, H7); open items H1–H8. Still not
  frozen: freeze after E4 and T-25 results.
