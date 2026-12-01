# Laya v21 — plan DRAFT (NOT the frozen protocol)

Status: **draft only** (user t601u, 2026-11-30 18:34 PST). The frozen v21 protocol is committed after v19 E4 and before
any v21 run. This draft supersedes the t600u v21 design (v19 deviations [11]). Part A (E4 analysis rules: gate and
R7a/R7b selection on ρ1, two capture metrics, A3 direct-state validation, A4 entropy, A5 R7a-vs-R7b diagnostics) is
recorded in `research/laya_v19_deviations.md` [13]–[14] before any E4 result.

## Gate (from part A)
v21 runs only if the E4-selected R7 passes the gate judged on the one-step label ρ1 (A1–A3): capture better than R3,
and the direct-state condition (on the A3 validation set; "undetermined" → gate on A2 only).

## B. Arms
- **U** — uniform over the step's effective candidates (v13/v17 U loop).
- **M-R7** — EXP4 router whose experts are R7 (situational expert) and uniform.
- **M-fixed** — the three advice rows R7, base-Laya fixed advice, uniform mixed with fixed weights 1/3 each (no update).
- **M** — EXP4 over R7, base-Laya fixed advice and uniform (weights updated online).
- Optional: **R7-sample** — sample from 0.9·A_R7 + 0.1/16.
- Excluded: C-BASE, R7-argmax.

## C. Primary analysis
TTFF (first ρ < 0, censored at 101), paired by seed; two-sided paired sign tests, one Holm family of 4:
M vs U, M-R7 vs U, M vs M-R7, M vs M-fixed (per the frozen protocol's spec handling).

## D. Secondary / diagnostics
- Wall-clock time to the first counterexample.
- Per-step R7 batch-inference time.
- EXP4 weight trajectory.
- TV_t = ½ Σ |π_M,t − π_fixed,t|, computed on M's own visited parents, candidates and R7 outputs (π_fixed = the 1/3
  mixture on the same state). Preregistered: late-campaign mean TV < 0.05 ⇒ "no change in selection behavior".
- τ (R7 softmax temperature) = median of the per-state std of R7 scores on the E4 validation states, with the chosen
  scoring mode; written into the protocol as a number.
- η for M and for M-R7 chosen separately by offline replay on seeds 6–10 from {0.02, 0.05, 0.1, 0.2}.
- Seeds 6–10 and all E4 selections are development data only; performance claims only on new seeds.

## E. Campaigns and schedule
- 20 new seeds per spec, AT6b and AT6c; check they are unused before running.
- Before running: compute the expected time per arm and report it together with the v18 L deadline (Dec 8 CST; L seeds
  16–30 currently on hold by the user, t599u). If time is short, drop R7-sample first; otherwise report and wait.
