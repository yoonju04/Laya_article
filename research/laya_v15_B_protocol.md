# Laya v15 part B protocol: dwell objective J for AT51/AT54 (exploratory; committed before any part-B simulation)

Status: exploratory experiment requested by 윤주 님 (v15 spec, part B; t535u/t536u). Committed before any AT54 or AT51
simulation of part B. **This file is never edited after commit.** Deviations go append-only (timestamped) to
`research/laya_v15_deviations.md` (shared with part A). New results go only under `results/laya_v15/B/`. Older docs and
results are not touched. Code: `experiments/laya_v15b/` (new), tests `experiments/tests/test_v15b.py` (new).

## 0. Common rules (from the v15 spec, section 0)
- Do not disturb the running chain (① R3-s5 arm, ② cross-spec training/scoring). No MATLAB before ①'s completion marker
  `results/gpu_chain_nov27/s1_stage3_r3s5.DONE` exists (it exists: OK 01:21:22 CST Nov 27). GPU belongs to ②: no GPU arms,
  no LLM calls, no Laya in part B.
- At most 5 MATLAB engines on the PC across parts A and B; B uses 1–2 lanes (1 engine each). Before each B lane: count
  `MATLAB.exe` processes (must stay <= 5 after launch) and require free RAM >= 8 GB + the measured per-engine need. If ②'s
  training step/s drops by more than 10% after a B lane starts, stop the newest B lane (only B's own processes).
- Never kill MATLAB or any process B did not start. Forbidden specs: AT6a, AT6abc, AT52, AT53, CC2, CC3, CCx, Track-C, and
  the final confirmation model (the runner refuses everything except AT51/AT54).
- Pre-start check done: `df89e44` lists AT51/AT54 only under §4 Excluded; 윤주 님 ruled at 11:47 CST that this does not trigger
  the stop rule (deviations entry, commit `20c53a9`).
- **Counterexample = official STL robustness rho < 0** (`experiments/sf/arch.py` + `stl_arch.py`, unchanged). rho = 0 is not one.
- Harness = the v13 Stage 3 one: AT Instance 1, throttle 7 control points in [0,100], brake 3 in [0,325], pchip, T = 50 s,
  10-D unit cube, `arch_sim_i1`.

## 1. What the requirement needs (from `stl_arch._at5`)
`AT5i = G[0,30]((not g_i and F[0.001,0.1] g_i) -> F[0.001,0.1] G[0,2.5] g_i)`, g_i = min(gear-(i-0.5), (i+0.5)-gear) on
the 0.01 s grid (gear zero-order hold). Gear is integer, so rho is +-0.5 almost everywhere (the "flat 0.5").
On the grid: an entry into gear i at index k in [1, 3010] (t = 0.01 … 30.10 s) is seen by the antecedent; the formula is
violated iff some such stay lasts <= 250 samples (dwell <= 2.50 s), because G[0,2.5] spans 251 samples and every later
start in F[0.001,0.1] is shorter. This equivalence is unit-tested against the official robustness on synthetic traces.
- min dwell `d_min` = shortest stay in gear i over qualifying entries (AT54: i = 4; AT51: i = 1, i.e. re-entries by
  downshift; the initial gear 1 at t = 0 is not an entry). A stay still in gear i at t = 50 s is right-censored at its
  observed length (flagged); such stays are >= 19.9 s and never affect the 2.5 / 3.0 s thresholds. No entry -> d_min = NaN.
- **Why 3.0 s as the feasibility bar:** rho gives no gradient. d_min < 3.0 s is an intermediate signal: it shows the input
  format can push a gear-4 stay close to the 2.5 s threshold even when no counterexample is found yet. Both counts are
  reported: d_min < 3.0 s and d_min <= 2.50 s (= rho < 0).

## 2. B0 — opt-in trajectory return (bit-identical)
`b_sut.ArchSUTTraj` subclasses `arch.ArchSUT` (arch.py is not edited): `simulate(u)` is the parent method;
`simulate(u, return_traj=True)` runs the same MATLAB call and the same `robustness_from_trace`, and adds (t, y, input
table) and gear features. Check on the PC: 5 fixed AT54 inputs (all 0.5, all 0, Sobol seed 899 points 1–3), rho from
`ArchSUT.simulate`, `ArchSUTTraj.simulate(return_traj=True)` and `ArchSUTTraj.simulate()` must be exactly equal (==), and
the dwell predicate must match rho < 0. Fail -> stop, report. (15 sims.)

## 3. B1 — AT54 Sobol 2,000 (dev stream seed 900)
`qmc.Sobol(10, scramble=True, seed=900).random_base2(11)[:2000]`, all simulated (no stop at a counterexample), 1–2 lanes
(index i % nlanes). Report: fraction with a qualifying gear-4 entry; d_min min, 1 %, 5 %, median (and histogram counts,
bins 0–2.5, 2.5–3, 3–4, 4–6, 6–10, 10–20, >= 20 s, censored separately); count d_min < 3.0 and <= 2.5; count rho < 0; rho
distribution; gmax distribution. Descriptive only.

## 4. B2 — dwell objective J (structure fixed here; parameter values fixed in the J-freeze commit)
Lower J = closer to a counterexample. Code `b_sut.J`, features `b_sut.gear_features`.
- Entry branch (some qualifying entry): `J = (min(d_min, D_CAP) - 2.5) / D_CAP` (normalised min dwell - 2.5);
  J <= 0 <=> rho < 0.
- No-entry branch: `J = 1 + delta`, delta in [0, 1], so it is always larger than any entry-branch value, plus a
  continuous distance-to-entry:
  - gray-box (default; Stateflow shift tables `upth/uptab/downth/downtab` of `sldemo_autotrans_data.mat`, linear in
    throttle; margins are maxima over t <= 30.10 s with throttle = zero-order hold of the input table):
    AT54: `delta = ((3 - gmax) + clip(-upm[gmax] / M_SCALE, 0, 1)) / 3`, upm[g] = max(speed - up_th_g(throttle)) while in gear g;
    AT51: never above gear 1: `delta = (1 + clip(-upm[1]/M_SCALE,0,1)) / 2`; else `delta = clip(-downm[2]/M_SCALE,0,1) / 2`,
    downm[2] = max(down_th_2(throttle) - speed) while in gear 2.
  - black-box fallback (no tables): AT54 `delta = ((3 - gmax) + clip(1 - vmax/V_REF, 0, 1)) / 3`; AT51 `delta = (h +
    clip(vmin2/V_REF, 0, 1)) / 2`, h = 1 if never above gear 1, vmin2 = min speed while in gear >= 2.
- The same formula (with target gear i) is used for AT51; **all parameters come from AT54 data only.**
- Parameter rule (applied to B1 data, AT54):
  - `D_CAP` = ceil to 1 s of the 95th percentile of d_min over B1 runs with an entry, clamped to [5, 20] s (10 s if < 20
    such runs).
  - `M_SCALE` = ceil to 1 mph of the 95th percentile of the positive values of -upm[gmax] over B1 no-entry runs, clamped
    to [5, 50] mph (20 mph if none).
  - `BRANCH` = gray, unless > 2 % of B1 entering runs have upm[3] < -1 mph (entered gear 4 although speed never reached
    the 3→4 table threshold, i.e. the tables do not describe the model) -> black.
  - `V_REF` = floor to 1 mph of the 5th percentile of speed at qualifying gear-4 entries in B1 (50 mph if none); used only
    by the black branch.
- Dev seeds 901–905 (AT54 only): arms U-J and GP-J (Section 6 definitions), budget 100, with the rule parameters. Tuning is
  allowed only on B1 and these dev seeds; the plan is no tuning beyond the rule. If dev reveals a code bug (feature
  mismatch with rho, J error), the fix and the dev re-run are logged in deviations. Then **J-freeze commit**:
  `experiments/laya_v15b/j_frozen.json` (`frozen: true`, values, rule inputs) + B1/dev summaries. Its commit hash is passed to
  every later run (`--j-freeze-commit`); the runner refuses AT51 without it. **No AT51 simulation before the J-freeze commit.**

## 5. Feasibility gate (after the freeze, AT54 only)
CMA-ES (`cma`, sigma0 0.2, bounds [0,1], seed 906, default population) minimising frozen J for exactly 1,000 evaluations,
x0 = lowest-J point of B1 + dev (ties -> earliest). Gate passes iff any AT54 sim of B1, dev or CMA-ES has d_min < 3.0 s.
If it fails: report "이 입력 형식에선 AT54 반례가 사실상 불가능할 수 있음", skip B3, no input-format change (suggestion only).

## 6. B3 — campaigns (only after the J freeze and a passed gate)
- Specs: AT51 (held out from J tuning; main) and AT54 (reference; J tuned on it). Seeds 1–10. Budget 100, stop at the first
  rho < 0; TTFF censored at 101. All arms share the 12 Sobol starts `methods_v2.init_design(10, seed)` (seed 9100+seed).
- Arms:
  - `R0`: `methods_v2.run_v2(..., "random")` (12 starts, then uniform random batches).
  - `U-rho`: v13 Stage 3 U loop (top-4 parent round-robin, v7 16 edit candidates, shared delta, uniform pick), parents
    ranked by rho (ties -> earliest index, stable sort). Streams 13200/13300/13400 with s_idx AT51 = 2, AT54 = 3.
  - `U-J`: identical, same random streams, parents ranked by J. Only the parent ranking differs.
  - `GP-rho`: v13 arm A (`run_v2(..., "gp")`, Matern-5/2 ARD, LCB, batch 12) on rho.
  - `GP-J`: identical surrogate/acquisition on J. Falsification always by official rho < 0 in every arm.
- Order: per lane, AT51 seeds first, then AT54; lane 0 odd seeds, lane 1 even seeds.
- **Main decision (one test):** AT51 U-J vs U-rho, per-seed paired two-sided sign test (`binomtest`, p = 0.5) on TTFF
  censored at 101; equal TTFF (incl. both censored) are ties and dropped. p < 0.05 and U-J faster ->
  "AT51에서 J 부모 순위가 ρ 부모 순위보다 첫 반례를 빨리 찾는다"; p < 0.05 and U-rho faster -> "J 부모 순위가 오히려 느리다";
  otherwise "차이 미확인" (if no untied seed: "판정 불가(모든 시드 동률)").
- Secondary, descriptive (unadjusted p reported, no verdict): AT51 GP-J vs GP-rho; AT54 U-J vs U-rho and GP-J vs GP-rho;
  per arm FR (x/10), median TTFF, best d_min; R0 as reference.
- Step 3 of t535u: an R3 (Laya) arm is considered only after B produced counterexamples, and only scheduled so it does not
  overlap the seed 1–10 R3 retraining. Not part of this protocol.
- Never run AT52/AT53 (and the other forbidden specs above).

## 7. Cost
Sims: B0 15, B1 2,000, dev <= 1,000, gate 1,000, B3 <= 10,000 (2 specs × 5 arms × 10 seeds × 100). ETAs are reported from
measured per-sim rates on the PC with 1–2 lanes.
