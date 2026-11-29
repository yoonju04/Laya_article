# Laya v17 part A — Does fixing the search loop let the Laya router (R3) improve speed?

Committed before any v17 part A simulation or R3 scoring. Never edited after this commit; every departure goes to
`research/laya_v17_deviations.md` (append-only, shared by parts A–D) with a CST time stamp and the reason.
Source: 윤주 님's v17 spec (message t561u), section A. Parts B and C are separate protocols. Part D is committed
only immediately before it would run.

Exploratory. Results are written only under `results/laya_v17/`. Earlier versions' documents and results are not
modified.

## 0. Scope, constraints, frozen disclosures
- Specs: AT6b and AT6c only. The code refuses AT6a, AT6abc, AT2, AT51, AT54, AT52, AT53, CC2, CC3, CCx, Track-C
  and the final confirmation model. (AT51/AT54 belong to part B, where they are labelled "4절 사양".)
- Counterexample = official STL robustness ρ < 0 (ρ = 0 is not). TTFF is censored at 101 if no counterexample is
  found in 100 evaluations. Budget 100.
- Seeds: AT6b and AT6c **21–40** for U, U-D and R3-D (40 campaigns per arm); **21–30** for R3 (20 campaigns,
  auxiliary). These seeds have not been used for the v13 Stage-3 U / R3-s5 / v15 A U loops (those used 11–20).
  **Disclosed prior:** v2_b3 LLM-F already used AT6b/AT6c seeds 1–24. 윤주 님's v17 seed list is used as written.
- Same seed ⇒ the 12 Sobol initial points are shared across arms (common random numbers). Init is
  `qmc.Sobol(d, scramble=True, seed=9100+seed).random(16)[:12]`, the same call as `methods_v2.init_design`
  (`INIT_N = 12`). Later "next Sobol points" of this seed continue that same stream at indices 12, 13, …
- Resources: at most 5 MATLAB engines in total (shared with B–D); no new lane if free physical RAM after a new
  engine (~2.5 GB) would be below 4 GB. GPU is one job at a time (B1, then R3-D, then R3). Sleep-prevention on AC
  (STANDBYIDLE = 0) is left on. Never kill MATLAB or any process this experiment did not start (including Steam
  pid 18848 and the suspected-malware processes).
- Independence: robustness, outcomes and simulation results never enter Laya inputs or any LLM prompt, **except**
  the documented R3-s5 parent-result line reused by arms R3 and R3-D (see §A1). Part B's untrained Laya (B1) does
  not see ρ or any simulation result.
- The preregistered seeds 1–10 R3 retrain and the v13 Stage-3 R3 arm remain on hold and are not run.

## A0. Diversity device D (identical for U-D and R3-D; constants fixed here)

An **edit type** is a v7 exp-2 template: the tuple (signal, interval/window, statistic, direction), i.e. the
candidate id 0–15. The numeric delta is redrawn every step and is not part of the type.

A **parent** is one evaluated input, identified by its evaluation index in the campaign (the physical 10-d point).

**(1) Taboo list.** After a child obtained by applying edit type t to parent p is evaluated: if the child is
invalid or its official ρ is not strictly lower than the parent's official ρ, the pair (p, t) is taboo and is
never selected again in that campaign. A new evaluation of a different parent, or a different type on the same
parent, is not affected.

**(2) Exhaustion and refill.** A parent is *exhausted* and is permanently removed from the parent pool when
either (a) it has three *consecutive* non-improving applications on itself (taboo-producing or otherwise not
strictly improving ρ), or (b) it has no remaining non-taboo edit types that still produce an effective,
not-yet-evaluated child at the current delta. After any exhaustion the parent pool of 4 is refilled as the
four lowest-ρ valid evaluated points that have not been removed (ties: lower eval index). If fewer than 4
non-removed points exist, the pool is all of them. Among the current pool of k, the parent used at step s is
pool[(s-1) mod k], the same rotation as v13 Stage-3 U (`(step-1) % len(order)` on the current pool).

**(3) Fresh start.** Every time a parent is exhausted, the next unused point of that seed's Sobol stream
(seed `9100+seed`, continuing after the 12 init points) is evaluated (counts against the budget of 100) and
becomes an evaluated point, hence a candidate for the refill in (2). If the budget is exhausted by this
evaluation, the campaign ends (TTFF 101 unless that point itself has ρ < 0). If the Sobol point is a duplicate
of an already evaluated input, skip to the next distinct stream point (still at most one successful fresh-start
evaluation per exhaustion, plus skipped duplicates which are not simulated).

Device D is **not** applied to arm U or arm R3.

## A1. Selection rules
- **U:** v13 Stage-3 U unchanged (`pc_stage3_run.run_stage3_campaign`, arm `"U"`): Sobol-12 init, v6 top-4
  rotation, v7 16-candidate menu, uniform draw over effective unused candidates, the existing delta / fallback
  streams (13200 / 13300 / 13400). No taboo, no exhaustion, no fresh starts.
- **U-D:** the same candidate menu, delta stream and fallback stream as U; device D as in §A0; the candidate is
  drawn uniformly from the non-taboo effective unused candidates of the current parent. If that set is empty,
  the parent is exhausted (rule 2b) and a fresh start is taken. Stream for the uniform draw among remaining
  candidates: `13300` as in U (same seed and step index so that, when the allowed set happens to be the full
  set, the draw matches U).
- **R3:** same checkpoint and settings as the exploratory R3-s5 arm (`results/laya_v13/r3_ckpt_s1_5`,
  `pc_stage3_r3s5.py` / `r3_score_server.py`): top-1 of the 16, no device D. The R3-s5 prompt format is reused
  unchanged, including the `PARENT RESULT` line that contains the parent's ρ and atom margins, because that is
  how R3-s5 was trained and run. This is the only Laya-side exception to the independence rule, and it is
  frozen here (it is not a post-hoc deviation).
- **R3-D:** device D as in §A0. R3 ranks the (up to) 16 effective candidates with the same scorer as R3. Taboo
  types for the current parent are removed. Among the remaining candidates, take the best 3 by R3 rank (or all
  remaining if fewer than 3) and pick one uniformly with a seeded RNG: `numpy.random.Generator` from
  `numpy.random.SeedSequence([17100, spec_index, seed, step])` where `spec_index` is 0 for AT6b and 1 for AT6c.
  This stream is not used by any other arm.

## A2. Arms, order, logging
- Arms and seeds as in §0 (140 campaigns, budget 100). Same-seed init is shared; after the 12 init points the
  arms diverge.
- Launch order on MATLAB lanes (after B1, and in parallel with GPU R3-D / R3 under the resource rules):
  U (AT6b then AT6c, seeds 21–40) and U-D on the same seed grid, then GPU-bound R3-D / R3 as § execution order
  in the v17 brief (GPU: B1 → R3-D seeds 21–40 → R3 seeds 21–30).
- Logs: `results/laya_v17/A/<spec>_<arm>_s<seed>.jsonl` + `.done`, plus `campaigns.jsonl`. Each step records
  eval index, input, official ρ, parent eval index, edit type / cand id, whether the child improved the parent,
  taboo-list size, whether a parent was exhausted, whether the eval is a fresh-start Sobol point, and (R3 / R3-D)
  the rank list used. No campaign is rerun once `.done` exists.

## A3. Verdict (pre-fixed, Holm over 2)
- **Primary 1:** R3-D vs U-D (same device, router vs uniform), seeds 21–40, both specs pooled as 40 pairs
  (AT6b s and AT6c s are two pairs).
- **Primary 2:** R3-D vs U, same 40 pairs.
- Test: paired two-sided exact sign test on per-campaign TTFF. A pair in which both TTFFs equal 101 is a tie
  and is excluded from the test (as are any other exact TTFF ties). Pass a primary if its Holm-adjusted p
  (m = 2, Holm step-down on the two unadjusted p-values) is < 0.05. Report W / L / T (T includes both-101
  pairs), unadjusted p, and Holm p.
- **Auxiliary (descriptive, not a verdict):** R3 vs R3-D on seeds 21–30 (20 pairs); U vs U-D on seeds 21–40
  (40 pairs); per-arm successes (TTFF ≤ 100) and mean TTFF (using 101 for censored campaigns); edit-type
  Shannon entropy (bits, over cand ids, campaign-mean and pooled); rate of "same edit type as the previous
  step"; count of exhausted parents; number of simulations spent on fresh starts.

## A4. R3 scoring
R3 scoring may be batched for speed. Before any campaign uses a batched scorer, it is checked on a frozen
fixture of R3-s5-style (state, instruction, option list) examples that the batched scores are **bit-identical**
to `r3_score_server` (the existing method). The check and its hashes are committed under `results/laya_v17/A/`
before the first R3 or R3-D campaign. If the check fails, campaigns use the existing (unbatched) server and
the failure is recorded as a deviation.

## Execution
No part A campaign starts until this protocol is committed. GPU work of part B1 runs first (short). MATLAB
U / U-D may then run in parallel with GPU R3-D / R3 under the resource rules in §0.
