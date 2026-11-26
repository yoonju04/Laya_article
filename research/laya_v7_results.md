# Laya v7 results: why S1 direct-edit failed (three diagnostics)

Exploratory follow-up to v6 (`research/laya_v6_direct_edit_results.md`, commit 227a206), scored with the rules fixed in `research/laya_v7_protocol.md` (commit 5017863) **before any v7 simulation**. Mix ratio, candidate set, update rule, parent rule, classification and report rules were not changed after seeing results. All three experiments were run in that order. Development specs AT6b / AT6c and seeds 1–10 only; no AT6a, AT6abc or final-confirmation model was run. 10 development seeds; no equivalence or generalisation claims.

Code and tests (normalisation, identical-apart-from-F1 including replay of all 20 v6 L1 campaigns, seed reproduction, no result leakage) were committed in 5017863; the scorer in 1c42853, still before any v7 result was scored. Campaigns on the PC stamped `source_commit` 5017863. S1 table sha256 `496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43` (unchanged). U, L0, L1 and A are reused v6 / v5 logs, not re-run.

## 1. First table

TTFF is the evaluation index of the first ρ<0, censored at 101. Opportunities = seeds not falsified in the common 12 initial points (9 per spec: AT6b seed 7 and AT6c seed 3 falsify at eval 3 and 10 in every condition). Success-only TTFF is over falsifying seeds only (including init). Sign tests are exact two-sided, ties excluded, exploratory, no multiplicity correction.

| Spec | Cond | succ/10 | post-init succ/opp | TTFF succ mean / med | TTFF cens. mean / med |
|------|------|---------|--------------------|----------------------|------------------------|
| AT6b | U (reused) | 5/10 | 4/9 | 47.0 / 52.0 | 74.0 / 93.5 |
| AT6b | L0 (reused) | 2/10 | 1/9 | 20.5 / 20.5 | 84.9 / 101.0 |
| AT6b | L1 (reused) | 2/10 | 1/9 | 11.0 / 11.0 | 83.0 / 101.0 |
| AT6b | A (reused) | 5/10 | 4/9 | 44.4 / 46.0 | 72.7 / 94.5 |
| AT6b | MIXF1 | 3/10 | 2/9 | 24.67 / 23.0 | 78.1 / 101.0 |
| AT6b | FIXU1 | 4/10 | 3/9 | 41.75 / 35.5 | 77.3 / 101.0 |
| AT6b | ADAPTU | 4/10 | 3/9 | 46.25 / 50.0 | 79.1 / 101.0 |
| AT6b | ADAPTS1 | 3/10 | 2/9 | 24.67 / 23.0 | 78.1 / 101.0 |
| AT6c | U (reused) | 6/10 | 5/9 | 65.5 / 86.5 | 79.7 / 92.0 |
| AT6c | L0 (reused) | 4/10 | 3/9 | 32.0 / 25.5 | 73.4 / 101.0 |
| AT6c | L1 (reused) | 2/10 | 1/9 | 17.5 / 17.5 | 84.3 / 101.0 |
| AT6c | A (reused) | 9/10 | 8/9 | 52.89 / 51.0 | 57.7 / 53.5 |
| AT6c | MIXF1 | 5/10 | 4/9 | 55.4 / 48.0 | 78.2 / 99.5 |
| AT6c | FIXU1 | 5/10 | 4/9 | 45.4 / 48.0 | 73.2 / 91.0 |
| AT6c | ADAPTU | 5/10 | 4/9 | 40.4 / 48.0 | 70.7 / 78.5 |
| AT6c | ADAPTS1 | 4/10 | 3/9 | 45.0 / 36.5 | 78.6 / 101.0 |
| pooled | U | 11/20 | 9/18 | 57.09 / 65.0 | 76.85 / 92.0 |
| pooled | L0 | 6/20 | 4/18 | 28.17 / 25.5 | 79.15 / 101.0 |
| pooled | L1 | 4/20 | 2/18 | 14.25 / 14.5 | 83.65 / 101.0 |
| pooled | A | 14/20 | 12/18 | 49.86 / 48.5 | 65.2 / 65.5 |
| pooled | MIXF1 | 8/20 | 6/18 | 43.88 / 39.0 | 78.15 / 101.0 |
| pooled | FIXU1 | 9/20 | 7/18 | 43.78 / 48.0 | 75.25 / 101.0 |
| pooled | ADAPTU | 9/20 | 7/18 | 43.0 / 48.0 | 74.9 / 101.0 |
| pooled | ADAPTS1 | 7/20 | 5/18 | 36.29 / 25.0 | 78.35 / 101.0 |

Pre-registered same-seed comparisons (faster / slower / tie, two-sided sign-test p):

| Comparison | AT6b | AT6c | pooled |
|------------|------|------|--------|
| MIXF1 vs L1 (main, EXP1) | 1 / 1 / 8, p=1.0 | 3 / 1 / 6, p=0.625 | 4 / 2 / 14, p=0.6875 |
| MIXF1 vs U (secondary) | 2 / 3 / 5, p=1.0 | 2 / 5 / 3, p=0.4531 | 4 / 8 / 8, p=0.3877 |
| ADAPTS1 vs ADAPTU | 1 / 1 / 8, p=1.0 | 2 / 2 / 6, p=1.0 | 3 / 3 / 14, p=1.0 |
| ADAPTS1 vs L1 | 1 / 1 / 8, p=1.0 | 2 / 0 / 8, p=0.5 | 3 / 1 / 16, p=0.625 |
| ADAPTU vs FIXU1 | 1 / 1 / 8, p=1.0 | 1 / 1 / 8, p=1.0 | 2 / 2 / 16, p=1.0 |

Per-seed TTFF (101 = censored). Init falsifications in italics.

- AT6b: U 101,101,52,101,101,29,*3*,86,65,101 · L1 101,101,19,101,101,101,*3*,101,101,101 · MIXF1 48,101,23,101,101,101,*3*,101,101,101 · FIXU1 48,101,23,101,101,101,*3*,101,101,93 · ADAPTU 48,101,52,101,101,101,*3*,101,101,82 · ADAPTS1 48,101,23,101,101,101,*3*,101,101,101
- AT6c: U 101,101,*10*,101,87,101,26,86,92,92 · L1 101,101,*10*,101,101,101,25,101,101,101 · MIXF1 48,91,*10*,101,101,101,30,101,101,98 · FIXU1 48,101,*10*,101,101,101,33,101,81,55 · ADAPTU 48,56,*10*,101,101,101,33,101,101,55 · ADAPTS1 48,101,*10*,101,101,101,25,101,97,101

## 2. Three questions (one sentence each)

1. Did easing brake bias find more counterexamples? Yes, modestly: MIX-F1 found 8/20 counterexamples against L1's 4/20 (post-init 6/18 vs 2/18), with executed throttle share 30.0% against L1's 12.6% and no proposal-to-execution stage moving by more than 5 points, but the same-seed sign test was 4 faster / 2 slower / 14 ties (p=0.6875) and MIX-F1 still lagged uniform U (11/20).
2. Did S1 miss good edits, or were the tested candidates weak? Improving candidates existed for every one of the 20 parents (class C = 0); eight were class A (a good candidate existed but S1 put less mass on the improving set than the uniform share), the best candidate was a throttle edit in 16/20 parents with S1 weight typically 0.009–0.021 against uniform 1/16 = 0.0625, and four parents had a falsifying candidate in the set — so within this fixed 16-candidate diagnostic the problem was selection, not the absence of an improving edit (this is not an upper bound).
3. Did changing pedal choice from outcomes help, and was starting from S1 better than starting uniform? Feedback did not help in a detectable way: ADAPT-S1 was 7/20 vs L1 4/20 (3 / 1 / 16, p=0.625), ADAPT-U matched FIX-U1 at 9/20 (2 / 2 / 16, p=1.0), and starting from S1 was not better than starting uniform under the same feedback (ADAPT-S1 7/20 vs ADAPT-U 9/20, 3 / 3 / 14, p=1.0); the frequency-based update tended to reinforce brake, which improves more often but by less, while EXP2's best edits were usually throttle.

## 3. EXP1 pedal funnel (throttle share)

Stages: (a) mean F1 proposal probability on executed edits; (b) all sampled edit attempts; (c) attempts passing the effectiveness check; (d) simulated (executed) edits. Divergence = first stage that moves by more than 5 points from the previous one.

| Condition | (a) F1 prop. | (b) attempts | (c) effective | (d) executed | divergence | fallback |
|-----------|--------------|--------------|---------------|--------------|------------|----------|
| L1 pooled | 0.107 (n=1426) | 0.111 (1828) | 0.123 (1612) | 0.126 (1426) | none (>5 pt) | 2 |
| MIXF1 pooled | 0.304 (1322) | 0.290 (1453) | 0.300 (1349) | 0.300 (1322) | none (>5 pt) | 0 |
| U pooled | 0.500 (1299) | 0.506 (1542) | 0.508 (1456) | 0.499 (1299) | none (>5 pt) | 0 |

MIX-F1 AT6b / AT6c executed throttle shares were 0.300 and 0.299. Rejects under MIX-F1 were mostly brake (88 no-effective-change, 15 duplicate) rather than throttle (16 and 0). Improvement rate among executed MIX-F1 edits: throttle 67/396 (16.9%), brake 355/926 (38.3%) — similar to L1 (18.3% / 39.2%). Step-2 / step-3 funnel: MIX-F1 49.2% / 31.9%, between U (38.7% / 31.6%) and L1 (59.5% / 36.6%).

## 4. EXP2 same-parent candidate diagnostic

Not an upper bound and not an answer table. Parent = lowest overall ρ among the 12 common initial points that are valid and non-falsified (ties → earliest). All 20 parents had 16 distinct valid candidates (0 uneditable, 0 duplicate). 18 plans that could be built from v6 U logs were pre-committed in `results/laya_v7/exp2_plans_precommitted.json` and matched the in-run plans exactly; AT6b seed 7 and AT6c seed 3 required 9 and 2 extra init simulations first (counted in EXP2 cost). Every plan, including S1 weights and one probabilistic S1 draw, was written before that parent's candidates were simulated. EXP2 outputs were not read by EXP3.

| Spec seed | parent k, ρ | n imp / fals? | best Δρ (cand) | S1 w of best | E[Δρ] S1 / U | S1 draw Δρ | cls |
|-----------|-------------|---------------|----------------|--------------|--------------|------------|-----|
| b 1 | 5, 12.41 | 6 / no | 5.00 th,s1,slope,− | 0.009 | −23.04 / −97.92 | −30.04 | B |
| b 2 | 5, 17.10 | 8 / no | 10.72 th,s4l1,mean,+ | 0.010 | −0.07 / −0.05 | −0.77 | A |
| b 3 | 9, 1.00 | 5 / yes | 3.09 br,s2l1,mean,− | 0.186 | −54.41 / −233.50 | −0.12 | B |
| b 4 | 9, 48.66 | 6 / no | 30.33 th,s4l1,mean,+ | 0.010 | −23.87 / −95.90 | 1.42 | B |
| b 5 | 3, 26.42 | 8 / no | 13.14 th,s4l1,mean,+ | 0.010 | −0.02 / 0.44 | 0.74 | A |
| b 6 | 1, 7.10 | 6 / no | 2.88 th,s1,slope,− | 0.009 | −29.46 / −71.47 | −61.99 | B |
| b 7 | 10, 180.01 | 11 / no | 160.45 th,s4l1,mean,+ | 0.010 | 11.24 / 17.45 | −4.40 | A |
| b 8 | 3, 7.29 | 6 / no | 4.80 th,s1,slope,− | 0.009 | −104.55 / −167.94 | 0.95 | B |
| b 9 | 11, 30.81 | 7 / no | 24.89 th,s2l1,mean,+ | 0.021 | 0.12 / 1.10 | 1.78 | B |
| b 10 | 1, 35.17 | 8 / no | 31.06 th,s4l1,mean,+ | 0.010 | 0.38 / 2.48 | −1.86 | A |
| c 1 | 5, 18.75 | 5 / no | 6.90 br,s2l1,mean,− | 0.188 | −20.98 / −97.00 | −6.09 | B |
| c 2 | 5, 24.67 | 8 / no | 13.46 th,s2l1,mean,+ | 0.019 | −0.02 / 0.12 | 0.99 | A |
| c 3 | 3, 14.47 | 6 / yes | 15.41 th,s4l2,mean,+ | 0.010 | −31.06 / −135.54 | −3.78 | B |
| c 4 | 9, 28.08 | 7 / no | 15.19 th,s4l1,mean,+ | 0.009 | −24.40 / −103.48 | −2.18 | B |
| c 5 | 3, 38.51 | 8 / no | 21.22 th,s2l1,mean,+ | 0.019 | 0.16 / 1.58 | 2.18 | A |
| c 6 | 1, 11.44 | 6 / no | 2.95 th,s4l2,mean,+ | 0.010 | −26.64 / −70.50 | −57.65 | B |
| c 7 | 2, 0.67 | 5 / yes | 2.59 br,s2l1,mean,− | 0.188 | −9.46 / −41.68 | 2.59 | B |
| c 8 | 3, 14.02 | 5 / no | 4.97 br,s2l1,mean,− | 0.188 | −98.92 / −165.26 | 4.97 | B |
| c 9 | 11, 44.42 | 8 / no | 31.07 th,s2l1,mean,+ | 0.019 | 0.38 / 2.24 | 1.14 | A |
| c 10 | 1, 45.48 | 8 / yes | 46.58 th,s2l1,mean,+ | 0.019 | 0.62 / 5.03 | 0.75 | A |

Summary: any improving 20/20; any falsifying 4/20 (AT6b s3; AT6c s3, s7, s10); class A 8, B 12, C 0. Best Δρ mean 22.33, median 13.30 (AT6b s7 is an outlier: the v6 run stopped at eval 3, so the parent among the remaining init points has ρ=180). Mean expected Δρ: S1 −21.70, uniform −62.49 (S1 higher in 11/20 parents) — S1 is less catastrophic on average because it mostly avoids large harmful throttle moves, but it also under-weights the best throttle improvements. The S1 draw improved in 10/20 parents and falsified 1/20. Among improving candidates, mean positive Δρ was 21.70 for throttle (56/160, max 160.45) versus 1.96 for brake (81/160, max 16.07). Brake-lowering mean-window cells improved in 95% of parents and carry most of the S1 mass (cell weight ≈0.09–0.19); the typical best candidate is a low-weight throttle raise. Mean-window edits can move the PCHIP input well outside the window (off-window max |Δ| often tens of percent); slope-on-[0,50] edits do not.

## 5. EXP3 F1 update

Executed throttle share: FIX-U1 49.8% (F1 fixed at 1/2), ADAPT-U 37.8% (starts uniform, drifts toward brake), ADAPT-S1 19.4% (starts at S1 ≈10–13%, moves only part-way toward throttle). Final P(throttle) after the last edit, campaign mean: ADAPT-U p0 0.40–0.49 and p1 0.23–0.28; ADAPT-S1 p0 0.21–0.27 and p1 0.16. Brake still improves more often (ADAPT-U 336/783 = 42.9% vs throttle 75/475 = 15.8%), so the frequency-based rule reinforces brake even though EXP2 found larger improvements on throttle. ADAPT-S1 vs L1 gained three post-init successes (AT6b none beyond MIX-F1's pattern; AT6c seeds 9 at eval 97, and the already-L1 seed 7 at 25) and was never slower than L1 on AT6c; the paired test remains inconclusive.

## 6. Traced cases

Selection (fixed in the protocol): success = v7 post-init falsification with the smallest TTFF (ties: AT6b, lower seed, condition order MIXF1, ADAPTU, ADAPTS1, FIXU1); failure = lowest-seed censored campaign of the same condition and spec, through its largest-improvement edit.

**Success — AT6b MIX-F1 seed 3, TTFF 23.** Parent = initial point eval 10, ρ=0.999, margins p0=79.95 (RPM preserve holds), p1=0.999 (speed almost violated). Edit: atom p1 / role violate / brake / scale 1 / loc 1 / window [0, 50] s / statistic min / direction −1 (lower brake), δ=0.175; min brake 92.32 → 35.30. Child: p0=61.05 (still preserved), p1=−0.209, overall ρ=−0.209 (falsified). Note: reused L1 on the same seed and parent falsified earlier, at eval 19, with a different brake-lowering edit (p1, brake, scale 8, loc 1, mean, direction −1). The earliest v7 success is therefore not an example of easing brake bias; the MIX-F1 wins that L1 missed are AT6b seed 1 (48) and AT6c seeds 1, 2 and 10 (48, 91, 98).

**Failure — AT6b MIX-F1 seed 2, budget exhausted, best ρ=10.95.** Largest improvement: eval 15 from initial parent eval 1, ρ=563.84, margins p0=−563.84 (RPM already over 3000), p1=−4.95. Edit: atom p0 / role preserve / brake / scale 4 / loc 3 / window [25, 37.5] s / statistic mean / direction +1 (raise brake), δ=0.172; mean brake 187.76 → 241.92. Child: p0=−417.15 (RPM still over the limit, less so), p1=−4.45, overall ρ=417.15; improvement 146.69. The search repaired the broken preserve atom but never reached ρ<0.

## 7. What 10 dev seeds cannot settle

- Every pre-registered sign test has p≥0.39 and is dominated by ties (14–16 of 20 in the pooled comparisons). A two- or three-success movement is well within seed noise.
- Only AT6b and AT6c, already used in v5/v6 development, were run. Nothing here is a confirmation on held-out models.
- Only mix ratio 0.5 and only the pre-registered 16-candidate diagnostic set and the frequency-based update (constants 2 and 0.2) were tried. EXP2 is not an upper bound on “what an edit can do,” and PCHIP off-window leakage is part of the observed effect of mean-window edits.
- The ADAPT-S1 / ADAPT-U comparison cannot separate a weak initial S1 signal from a weak update rule: the rule rewards improvement frequency, which on these traces favours brake, while the largest EXP2 improvements were usually throttle.
- AT6b seed 7's EXP2 parent (ρ=180) is unlike the other 19, because the falsifying init point stopped the v6 log early.

## 8. Cost, wall time, paths, hashes

Times below are Pacific time from the PC lane logs (the machine's local clock, America/Los_Angeles).

| Block | New sims | Reused | Wall (calendar, 3 or 2 lanes) | Sum of campaign/parent wall_s |
|-------|----------|--------|-------------------------------|-------------------------------|
| EXP1 MIX-F1 (20 campaigns) | 1,551 | — | 10:03:50–10:10:11 (6.4 min, 3 lanes) | 1,003.9 s |
| EXP2 diagnostic | 320 candidates + 11 extra init = 331 | 229 already-logged init points | 10:12:19–10:14:45 (2.4 min, 2 lanes) | 271.6 s |
| EXP3 ADAPT-U / ADAPT-S1 / FIX-U1 (60) | 4,535 | — | 10:17:26–10:37:05 (19.7 min, 3 lanes) | 3,241.3 s |
| Reused U / L0 / L1 / A | 0 | 1,528 + 1,569 + 1,657 + 1,298 = 6,052 | — | — |
| **Total new** | **6,417** (EXP1+EXP3 6,086 / cap 8,000; EXP2 331 / cap 331) | 6,052 | first launch to last LANEDONE 10:03:50–10:37:05 (33.3 min, with short gaps) | — |

Invalid runs: 0. Fallbacks: 0 in EXP1, 1 in EXP3 (AT6b FIXU1 seed 6). No MATLAB process was killed; peaks were 3 lanes (EXP1, EXP3) or 2 (EXP2).

| Item | Path / hash |
|------|-------------|
| Protocol (pre-registered) | `research/laya_v7_protocol.md`, commit **5017863** |
| Code and tests | `experiments/laya_v7/`, `tests/test_laya_v7.py`, same commit; scorer **1c42853** |
| Raw EXP1 / EXP2 / EXP3 logs | `results/laya_v7/exp1/`, `exp2/`, `exp3/` (lane sub-directories; campaigns, edits, f1traj, traces, `.done`) |
| EXP2 init rows and pre-committed plans | `results/laya_v7/exp2_init_rows.json`, `exp2_plans_precommitted.json` |
| Summary tables and traces | `results/laya_v7/scores.json`, `results/laya_v7/trace_cases.json` |
| This report | `research/laya_v7_results.md` |
| S1 table (unchanged) | `results/laya_v6/direct_edit/tables/s1_arch_table.jsonl`, sha256 `496c225c…1bd3a43` |
| v6 baseline | commit 227a206, `research/laya_v6_direct_edit_results.md` |
| PC campaign stamp | `source_commit` 5017863 |
