# v4 Phase 0 (brief §1) — exp-v4 @ ce5dae9 + this commit. No simulation run. Laya only (no gpt-5-mini).

Times are America/Los_Angeles (PST). Laya: laya 0.4.17, router checkpoint "multilingual" (mmBERT-base, 322M, 1024-token
context), local CPU on the box (8 cores, no GPU), no API cost. Box was shared/loaded (load avg ~8) during the runs.

## Brief/fact conflicts (please decide before v4-pre)
1. **§0 "v2 hints came from signal names, not code" is false.** v2 Laya (laya_v2.py, fill/importance/direction phases)
   received `REQUIREMENT: <spec_text>` + `CODE SECTION:` = the full mechanical text rendering of Autotrans_shift.mdl
   (code_context.py: every subsystem's blocks + numeric parameters, all signal lines, the Stateflow ShiftLogic chart,
   and the .mat workspace tables such as the 10x11 engine-torque map and shift schedules). 8578 chars (renamed: 7466),
   split into 7 (renamed 6) sections of <=1400 chars, re-split on truncation (AT6b log: 10 re-splits), averaged over
   sections -> nothing truncated. "Laya cannot read Simulink" is only true in the sense that it never saw the binary
   model; it did see a complete text export. Consequences:
   * Track B condition (ii) "spec + names + code text" is essentially what v2 already did; condition (i) "current
     method = spec + names" is NOT the v2 method. code_context.py already is a scripted exporter (blocks, lines,
     Stateflow, lookup tables) and contam.py already makes the name-hidden version with the same script; it does not
     prune (forward/backward reachability) — that part of §4 would be new.
   * §3.1 "Laya input = same as v2 (spec, signal names)" is self-contradictory. I computed the prior both ways:
     `names` = spec text only (requirement, outputs, inputs/ranges/control points; no code) and `v2ctx` = exactly the v2
     input (spec text + all code sections). **Which one defines R-Laya (and whether code-based arms belong only to the
     Track B family) must be chosen by the user.** It also decides Z7 (below).
2. §0 v3 numbers: "boundary ~69%" is B1-cont on AT6b (AT6c 67%; O3-cont 41-43%). "AT6b p=0.004 / AT6c p=0.061" are
   Holm-adjusted (raw 0.00043 / 0.0076); the brief does not say so. The other §0 facts check out (O3 0.90 vs GP 0.60
   on AT6b; name-hidden X 0/20; AT6c_thr O3 0.90->0.30; rank corr 0.9997; not better than B0g).
3. Z4: v2 ridge arms were weak and O3-ridge was only an incomplete ablation (10 / 5 seeds) — "ridge as main surrogate"
   rests on no positive v2 evidence (see Z4).

## Z1 — what Laya received in v2
Spec text (452-464 chars: STL, outer window, "violated when robustness < 0", outputs, inputs with ranges and 7/3 pchip
control points, horizon) + code_context sections as above + the question/option texts (X/W slot options from
hint_lib.slot_options, theta options, importance/direction menus). Per call one section, all questions batched.
v2 per-call input tokens (all questions summed): AT6b mean 10.3k, max 27.7k; truncation: none kept (re-split).

## Z2 — base model, limits, time, cost
mmBERT-base multilingual checkpoint, 1024 tokens per (state+question) encoding, CPU on box. v2 calls: AT6b 45 calls
mean 7.6 s / median 2.8 s (max 27 s, 20+ questions per call); AT6c 46 calls mean 7.9 s. v4 calls (6 questions):
`names` 0.75-3.2 s/call (mean 1.24), `v2ctx` 2.2-6.0 s/call (mean 3.44, load-dependent). Cost: $0 (local).
Laya is NOT installed on the PC (.venv-bench has no `laya`); the fb arms need it on the PC or a box<->PC loop (infra item).

## Z3 — n_init
12, the first 12 of a scrambled Sobol(d=10) sequence with seed 9100+seed (methods_v2.init_design), shared by all arms.

## Z4 — v2 ridge results (FR@100, median TTFF; ">100" = not reached)
| arm | AT6b | AT6c |
|---|---|---|
| B2_ridge (BayesianRidge on [F,F^2], TS), n=30 | 0.30, >100 | 0.133, >100 (all 4 hits inside the 12 init points; mean TTFF 6.2) |
| O2_ridge_hcode, n=30 | 0.20, >100 | 0.633, 64.5 |
| AB_O3_ridge (pridge, ablation) | 0.50, 82.5 (n=10) | 0.40, >100 (n=5) |
| ref B1_gp / O3_gp_laya / B0g | 0.60/80; 0.90/66; 0.80/71 | 0.833/52; 0.90/62; 0.90/61.5 |

## Z5 — feature map (experiments/sf/v4_features.py; results/v4/z5_feature_ranges.csv)
2 signals x 15 windows x 4 filters = 120 + 10 raw cps = 130 columns, identical for AT6b/AT6c (spec-independent).
On 1000 Sobol points (seed 12345): no constant feature. throttle max/min/mean in ~[0.03, 100], std 11-25;
brake in ~[0.3, 325], std 63-92; slopes throttle [-14.5, 14.3] /s (std 0.8-6), brake [-21, 21] /s (std 2.2-8.6);
48 of 8385 feature pairs have |r| > 0.99 (mostly brake: 3 knots, so its short-window max/min/mean nearly coincide).
Spec windows (0-8, 0-20, 0-30 s) straddle grid cells ([6.25,12.5], [18.75,25], [25,31.25]) — by design (§2.1).

## Z6 — Laya prior heatmaps (experiments/sf/laya_v4.py, v4_heatmap.py)
Perspectives parsed from the STL: AT6b {G[0,30](rpm<3000), G[0,8](speed<50)}, AT6c {.., G[0,20](speed<65)}; thr/ren
analogues. Q-signal options = root inputs (assumption: the brief does not say whether outputs are options).
5 option orders (seed 20261122), probabilities averaged, u = sum_p P(sig)P(win)P(filt), u_norm = u/max.
Figures: results/v4/figures/z6_laya_prior_names.png, results/v4/figures/z6_laya_prior_v2ctx.png
Data: results/v4/laya_prior/*.prior.json, *.calls.jsonl; diagnostics results/v4/z6_z7_phase0.json.

| condition | max/mean names | max/mean v2ctx | P(input1=throttle/sig01) names / v2ctx |
|---|---|---|---|
| AT6b | 4.41 | 2.99 | 0.92 / 0.73 |
| AT6c | 5.55 | 3.20 | 0.90 / 0.78 |
| AT6b_thr | 6.09 | 4.10 | 0.90 / 0.80 |
| AT6c_thr | 5.76 | 3.93 | 0.89 / 0.81 |
| AT6b_ren | 3.47 | 2.42 | 0.40 / 0.51 |
| AT6c_ren | 4.18 | 2.56 | 0.44 / 0.57 |
Spearman(map orig, thr): names 0.95/0.98, v2ctx 0.93/0.98; (orig, ren): names 0.20/0.30, v2ctx 0.55/0.69.
Observations (descriptive): the contrast comes almost entirely from Q-signal (throttle >> brake when named) and
Q-filter ("min" or "mean" first, 0.35-0.57). Q-window is near uniform: top window prob 0.09-0.17 vs 1/15 = 0.067,
with option-order SD 0.02-0.05 of the same size, and top windows often outside the perspective's own STL window
(e.g. [37.5,43.75] for G[0,8]). Name-hidden: names-mode flips to sig02 (=brake) ~0.6; v2ctx ~50/50.
Guess (not tested): the window part of the prior is mostly noise; "min throttle" as the top filter is not obviously
the falsifying direction for AT6 (needs high early throttle while keeping rpm < 3000).

## Stop conditions
(a) original-condition max cell / mean >= 2 in all four cases (names 4.41/5.55, v2ctx 2.99/3.20; also with min-max
normalisation 3.6-5.7) -> **does not fire**. Caveat: the name-hidden maps (wrong/flat signal preference) also pass
(2.4-4.2), so this threshold does not separate an informative prior from an uninformative one.
(b) Z7 Laya total time:
* `names` mode: fb arms (3 arms x 2 specs x 30 seeds = 180 campaigns, init 12, re-call at 22,32,..,92 = 8 max, 5 orders,
  1 call each) = 7200 calls ~ 2.5 h upper bound (1.2 h at the v3 mean campaign length 60.6). Prior maps 0.01 h, Track B
  offline test < 1 h. -> **< 24 h, no fallback**.
* `v2ctx` mode: 15.3 calls per ask -> 110k calls ~ 105 h (> 24 h). Fallback 1 (interval 20: 4 re-calls) -> 52.7 h,
  still > 24 h. Fallback 1+2 (2 orders) -> 21.1 h upper bound (10.5 h at mean length) -> **fires; passes only after
  both fallbacks**, and that bound is optimistic (fb summary text lengthens the header -> more re-splits; per-call time
  measured at 2.2-6 s under box load).
Sims (both modes): Track A 10 arms x 2 x 30 = 600 campaigns, <= 60,000 sims; at v3 rates (1.18 s wall/sim, 60.6 sims
per campaign) ~ 12 lane-hours (~3 h on 4 PC lanes; G-TR GP may be slower). Track B gate arms +120 campaigns; Track C
10 x 100 sims per candidate.

## Track C candidate list (prepared, not run)
Models available here: AT, CC only (no AFC/NN/SC/F16 models in experiments/models). Excluding AT6* family, specs ever
given Laya/hint arms (AT1, AT51, AT54, CC1, CC4, CC5) and pilot specs: **AT2, AT52, AT53, CC2, CC3, CCx** (STL already in
stl_arch.py; not yet in arch.SPECS). Note AT52/AT53 share the gear-template family of AT51/AT54 (seen by Laya in v2).

## Not done (deliberately)
No v4-pre content / tag, no Track B exporter changes, no campaigns: the R-Laya input-mode question (conflict 1) changes
the v4-pre config, the Track B conditions and the Z7 fallback, so it should be settled first.
