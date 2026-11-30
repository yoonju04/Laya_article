# Laya v18 part S — Laya start points (D2) + pipeline

Committed before any S computation (no Laya scoring, no simulation yet). Never edited after this commit; departures go to
`research/laya_v18_deviations.md` with a CST time stamp and the reason. Source: 윤주 님's v18 spec, message t567u §S.
Results only under `results/laya_v18/S/`. Earlier versions' documents and results are not modified.
**S runs only after v17 A has ended** (GPU and MATLAB).

## 0. Constraints
Specs AT6b and AT6c only; seeds **41–60** (never used before in v17/v18). Budget 100, stop at the first official ρ < 0,
TTFF censored at 101. Forbidden specs as in v18 §0. Resource rules: ≤ 5 MATLAB engines, free RAM − 2.4 GB ≥ 4 GB per new
lane, one GPU job at a time. Independence: Laya sees only the condition, the L4 model encoding and candidate input
descriptions; no robustness, simulation output or result reaches Laya.

## S0. Start-point rule (fixed)
- Per (spec, seed): a Sobol pool of **192** points in the unit input cube [0,1]^10 (7 throttle + 3 brake control points,
  as all v17 arms), `scipy.stats.qmc.Sobol(d=10, scramble=True, seed=SeedSequence([18200, spec_index, seed]))`,
  `random_base2(m=8)` first 192 points (AT6b = 0, AT6c = 1).
- The pool is ranked by **base (untrained) Laya L0** (`convaiinnovations/laya/multilingual`) in the same way as v12
  (the v10/v11 Part C **JOINT** start-point question and its pairwise, order-symmetrised scorer,
  `experiments/laya_v10/prompts.py` aggregate). Ties broken by SHA-256 of `(spec, seed, pool index)`.
- **Distance-constrained greedy:** take rank 1; then scan in rank order and add a point only if its normalised
  (Euclidean in [0,1]^10) distance to **every** already selected point is ≥ d, until 12 are chosen.
  d = the median nearest-neighbour distance of that seed's 192-point pool (not tuned).
  If fewer than 12 are chosen after a full scan, d is halved and the scan is repeated over the remaining points in rank
  order, keeping the points already chosen; repeated until 12.
- The 12 points, their ranks, d and the number of halvings are committed per (spec, seed) before any S simulation.

## S1. Base loop (fixed)
Whichever of v17 A **U** and **U-D** has more total successes on seeds 21–40 (AT6b + AT6c pooled); U on a tie.
(Computed from the finished v17 A campaigns when S starts and recorded in the S results; the rule is fixed here.)

## S2. Arms (AT6b, AT6c; seeds 41–60; budget 100)
- **Baseline:** Sobol 12-point start (the v17 A shared Sobol initial design stream for that seed) + base loop.
- **LS:** the 12 Laya start points of S0 + base loop → start-point effect.
- **LS0:** Laya's top 12 without the distance constraint + base loop → effect of the distance constraint (auxiliary).
- **LS-R3-D:** added **only if v17 A primary 1 passed** (R3-D vs U-D, v17 A protocol §A3). If it did not pass, it is
  not run (R3-D takes about 16 s per step, slower than simulating all 16 candidates).
The 12 start points are evaluations 1–12 in every arm; the base loop continues from eval 13 with the v17 parent rules.

## S3. Verdict
- **LS vs baseline:** per-campaign paired TTFF sign test (two-sided), pairs where both are 101 are dropped as ties;
  p < 0.05.
- If LS-R3-D ran: also LS-R3-D vs baseline, Holm over the 2 tests.
- **Auxiliary:** comparison with the oracle upper bound (AT6b 8.5, AT6c 2.5 sims, v11 Part B), LS0 vs LS, and the mean
  pairwise distance of the 12 start points per arm.
