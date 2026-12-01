# Laya v21 — plan DRAFT (NOT the frozen protocol)

Status: **draft only, NOT frozen** (user t601u, 2026-11-30 18:34 PST; revised per user t606u, 2026-11-30 20:00 PST,
and t608u, 2026-11-30 21:18 PST). The frozen v21 protocol is committed only after **both** v19 E4 and the category
experiment (T-25, `research/laya_category_init.md`) have results, and before any v21 run. T-25 is exploratory
description only: its results never change FULL's rule (t608u; see §B). This draft supersedes the t600u v21 design (v19 deviations [11]). Part A (E4 analysis rules: gate and
R7a/R7b selection on ρ1, two capture metrics, A3 direct-state validation, A4 entropy, A5 R7a-vs-R7b diagnostics) is
recorded in `research/laya_v19_deviations.md` [13]–[14] before any E4 result.

## Gate (from part A)
The full v21 design (all arms) runs only if the E4-selected R7 passes the gate judged on the one-step label ρ1 (A1–A3):
capture better than R3, and the direct-state condition (on the A3 validation set; "undetermined" → gate on A2 only).
**Gate failure (t608u; replaces the earlier "v21 is skipped if the gate fails" rule; recorded before E4 as
`research/laya_v19_deviations.md` [13c]):** if R7 fails the E4 gate, v21 still runs, with **only three arms**: U, FULL
(start stage as below, search after it = M−R7) and M−R7. Analysis in that case: §C2.

## B. Arms
- **U** — uniform over the step's effective candidates (v13/v17 U loop).
- **M−R7** — M with the R7 slot replaced by uniform, keeping 3 slots: EXP4 over base-Laya fixed advice + uniform +
  uniform (confirmed by the user, t608u; the t601u wording "experts are R7 and uniform" is withdrawn).
- **M-fixed** — the three advice rows R7, base-Laya fixed advice, uniform mixed with fixed weights 1/3 each (no update).
- **M** — EXP4 over R7, base-Laya fixed advice and uniform (weights updated online). Its first 12 evaluations are the
  campaign's initial Sobol 12 (as in U).
- **FULL** (primary arm; t606u, revised t608u) — M whose initial Sobol 12 are replaced by the **Laya category start**.
  Included unconditionally; there is no inclusion test and no fallback start rule (t608u: choosing a start rule from
  counterexample rates measured on the same specs would be picking the strategy after seeing the answer). The T-25
  category experiment is exploratory description only and may change FULL only if a generator bug is found.
  - Start rule (fixed): per spec, the base-Laya category ranking (fixed table, §B2). Take the **top 4 categories, one
    point from each** (≤ 4 evaluations), drawn with the T-25 category generator; simulate them one at a time in Laya
    rank order (rank 1 → 4); stop the campaign at the first counterexample (TTFF = 1–4).
  - If none of the 4 is a counterexample, these 4 points are the initial parent pool and **no Sobol point is used**;
    evaluations 5–100 are exactly M's loop (same router, η, τ, step RNG scheme), or M−R7's loop if R7 fails the gate.
  - Generator seeds (approved, t608u): the point for rank r ∈ {1,2,3,4} is drawn with
    `SeedSequence([21200, spec_idx, seed, r])`, one draw per category. Stream **21210** was reserved for the
    now-removed uniform-category fallback and is **unused** in v21 (stays reserved; not reassigned). 21200/21210
    appear elsewhere only as a reservation note in `research/laya_category_init_protocol.md`; the T-25 generation
    streams (20700–20740) are never reused. Unused status re-checked at freeze.
- Optional: **R7-sample** — sample from 0.9·A_R7 + 0.1/16.
- Excluded: C-BASE, R7-argmax.

## B2. Fixed tables (t608u)
The base-Laya **BASE table** (M's fixed-advice row) and the **per-spec base-Laya category ranking** (T-25 step 3:
spec, model summary and category descriptions only) are computed before the run and committed with sha256 hashes; the
runner checks the hashes and does **no live Laya scoring**. Hence U and M−R7 (and FULL when R7 fails the gate) need no
GPU at run time; only arms with R7 (M, M-fixed, R7-sample, FULL with M search) use the R7 scoring server.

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

## C2. Analysis if R7 fails the E4 gate (t608u)
Arms U, FULL (M−R7 search), M−R7 only. **Primary:** FULL vs U (single two-sided paired sign test). **Secondary, Holm
family of 2:** FULL vs M−R7 (start-stage effect under M−R7), M−R7 vs U (base Laya + router hypothesis).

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
- FULL start stage: counterexamples found within evaluations 1–4, per spec (and by Laya rank).

## D2. Reference comparison: LLM-F vs FULL (descriptive only, t606u)
Side-by-side table per spec (AT6b, AT6c): existing LLM-F results = `results/raw/v2_b3` (B3_llmfals, gpt-5-mini, 24 seeds
per spec; v18 K: AT6b mean TTFF 4.5, campaign wall median 281 s; AT6c 4.6, 301 s) next to FULL (20 new seeds per spec).
Columns: n, successes, TTFF median (IQR) and mean, FR@4/12/25/50/100, campaign wall-clock median (IQR), time per CE
(Σwall/successes). **No test**: seeds, hardware, period and run conditions differ (LLM-F wall time is API latency;
FULL's includes MATLAB and R7 inference). The v15/v16-A LLM-F variants (AT6b_thr/thr2/ren) are not used here.

## E. Campaigns and schedule
- 20 new seeds per spec, AT6b and AT6c; check they are unused before running. Budget 100.
- **Run priority when time is short (t606u):** U·FULL → M → M−R7 → M-fixed → R7-sample (gate failure: U, FULL,
  M−R7 only). v18 L takes priority over all
  v21 arms (L seeds 16–30 stay on hold per t599u until the user says to resume).
- GPU: one R7 scoring server at a time; never alongside R7b training or E4; the first-shot 12-pool analysis is pushed
  back if it would overlap v21.
- Before running: compute the expected time per arm (with R2's measured per-campaign times) and report it together with
  the v18 L deadline (Dec 8 CST). If time is short, cut from the end of the priority list (R7-sample first); otherwise
  report and wait.

### E1. Timing estimate (draft, 2026-11-30 21:20 PST; 4-point start)
R2's per-campaign times live on the PC (not read for this draft). Until they are available the estimate uses measured
AT6b/AT6c numbers from v18 K (`results/laya_v18/K/k_table.md`): sim ≈ 0.6–0.9 s; U campaign wall median 34–52 s
(v17 A); R3 router arm (closest analogue of an R7 arm) per-step score 6.5 s (AT6b) / 9.4 s (AT6c), campaign wall median
322 s / 859 s. R7 per-step cost is unknown until E4, so two scenarios: d ≈ 1 s/step (fast) and d = R3-like 6.5–9.4
s/step. BASE table and category ranking are fixed lookups (§B2), so U and M−R7 use no GPU.
Effect of the 4-point start: FULL has up to 96 router steps (M: 88) and ≤ 4 start sims (≤ ~4 s); per campaign this
adds at most 8 router steps (≤ ~1–1.3 min R3-like), offset by any counterexample found in evals 1–4.

| Arm | Campaigns | GPU (R7) | Expected, fast (d≈1 s) | Expected, R3-like | Worst case (no CE, R3-like) |
|---|---|---|---|---|---|
| U | 40 | no | ~0.6 h on 1 lane (~10–15 min on 4 lanes) | same | ~1.1 h on 1 lane |
| FULL (M search) | 40 | yes | ~1.3 h | ~7 h | ~11 h |
| M | 40 | yes | ~1.2 h | ~6.5 h | ~10 h |
| M−R7 | 40 | no | ~0.6 h on 1 lane | same | ~1.1 h |
| M-fixed | 40 | yes | ~1.2 h | ~6.5 h | ~10 h |
| R7-sample | 40 | yes | ~1.2 h | ~6.5 h | ~10 h |
| **All 6 arms** | 240 | 160 on GPU | **~5–6 h** | **~27–28 h** | **~43 h** |
| U·FULL only | 80 | 40 on GPU | ~1.4 h | ~7 h | ~11 h |
| Gate failure (U, FULL/M−R7, M−R7) | 120 | none | ~2 h on 1 lane, ~0.5 h on 4 lanes | same | ~3.5 h on 1 lane, ~1 h on 4 |

R7 arms are bounded by the single scoring server (treated as serial); U and M−R7 overlap with them on MATLAB lanes.
Battery (50 W GPU cap) can multiply GPU times by about 2–3. Recompute with R2's measured times and R7's measured
per-step time before the freeze.

## H. Open items (status after t608u)
Resolved by the user t608u (21:18 PST): H1 and H4 removed (FULL unconditional, no inclusion test); H2 moot (one point
per category, Laya rank order); H3 approved (21200; 21210 now unused); H5 resolved (the 4 start points are the initial
parent pool, no Sobol); H6 resolved (gate failure → U, FULL with M−R7 search, M−R7; primary FULL vs U; Holm 2; v19
deviations [13c]); H7 confirmed (M−R7 = base Laya + uniform + uniform); H8 resolved (fixed hashed tables, no live
scoring).
Still to fix at the freeze (numbers, not design choices): τ and η from E4/offline replay; the 20 new seeds per spec
(unused check); the hashes of the BASE table and the category ranking; the timing recomputed with R2 and R7 measurements.

## Changelog
- 2026-11-30 18:34 PST — draft created from user t601u (supersedes t600u v21 design).
- 2026-11-30 20:00 PST — user t606u: arm FULL added (Laya category start, inclusion rule, uniform-category fallback,
  M−R7 search if R7 fails the gate); primary changed to FULL vs U (single two-sided sign test) and the secondary Holm
  family of 4 replaced (FULL vs M, M vs M−R7, M−R7 vs U, M vs M-fixed; the t601u family M vs U, M-R7 vs U, M vs M-R7,
  M vs M-fixed is superseded); run priority U·FULL → M → M−R7 → M-fixed → R7-sample, L first; LLM-F reference table
  (descriptive); timing estimate E1; M−R7 definition aligned to t606u (to confirm, H7); open items H1–H8. Still not
  frozen: freeze after E4 and T-25 results.
- 2026-11-30 21:20 PST — user t608u: FULL included unconditionally as the primary arm (inclusion test, "beats"
  definition and uniform-3-category fallback removed; T-25 is exploratory description only, changeable only for a
  generator bug); FULL start = top-4 categories × 1 point (≤ 4 evals, rank order, stop at CE; if none, the 4 are the
  initial parents, no Sobol); seed 21200 per rank, 21210 unused; M−R7 = base Laya + uniform + uniform (confirmed);
  gate failure → U, FULL (M−R7 search), M−R7 with primary FULL vs U and Holm 2 (v19 deviations [13c]); BASE table and
  category ranking fixed and hashed, no live scoring (U, M−R7 need no GPU); timing recomputed; H1–H8 closed.
