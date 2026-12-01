# Laya category-based first input — protocol (탐색적 분석 / exploratory), FROZEN

Written 2026-11-30 20:10 PST (box clock), after step 1 and before any step-2 simulation, step-3 Laya call or step-4
number. User instruction t605u (2026-11-30, PST). This replaces the earlier category-prompt idea; no existing
protocol or result is modified. L keeps priority (if L is resumed, its jobs come before these lanes). Changes after this
commit go, timestamped in PST, to `research/laya_category_init_deviations.md`; this file is never edited.

**Question.** With the same generator, does a first counterexample come more often from the category that base Laya
picks after reading only the spec?

**Comparison (all from one simulation set).**
1. one Sobol point;
2. one of the 32 categories chosen uniformly, then one point inside it (= mean of the 32 per-category CE rates);
3. one point from Laya's top-1 category, same generator.

(2) better than (1) is the contribution of the category generator; (3) must beat (2) for Laya's choice to add value.
Results are numbers only, no verdicts. How to build the first 12 evaluations from the ranking is out of scope here.

## 1. Categories (step 1, done)

Code: `experiments/laya_cat/categories.py` (final version **v2**). They are defined from the AT input format only
(`experiments/sf/arch.py`: throttle 7 control points in [0,100], brake 3 control points in [0,325], `np.linspace(0, 50,
n)`, PCHIP, T = 50 s). No counterexample, campaign result, robustness value or spec was consulted.

- 32 = 8 throttle × 4 brake, labels as given. Category index c = 4·throttle_index + brake_index.
- Sample i of category c on stream s: `rng = default_rng(SeedSequence([s, c, i]))`; throttle values are drawn first,
  then brake values.
- Unit vector u = throttle/100 (7) followed by brake/325 (3).

| factor | shape | rule (physical units) |
|---|---|---|
| throttle | 일정 낮음 constant low | L~U[0,30]; every knot L+U[-3,3], clipped to [0,30] |
| throttle | 일정 중간 constant mid | L~U[35,65]; every knot L+U[-3,3], clipped to [35,65] |
| throttle | 일정 높음 constant high | L~U[70,100]; every knot L+U[-3,3], clipped to [70,100] |
| throttle | 점점 증가 ramp up | s~U[0,30], e~U[70,100]; knot k = s+(e-s)k/6+U[-3,3], clipped to [0,100], sorted ascending |
| throttle | 점점 감소 ramp down | s~U[70,100], e~U[0,30]; same, sorted descending |
| throttle | 초반만 높음 high only early | H~U[70,100], L~U[0,30]; knots 0–1 (0, 8.3 s) H+U[-3,3] in [70,100]; knots 2–6 L+U[-3,3] in [0,30] |
| throttle | 후반만 높음 high only late | knots 5–6 (41.7, 50 s) high; knots 0–4 low (same draws) |
| throttle | 가운데만 높음 high only middle | knots 2–4 (16.7–33.3 s) high; knots 0–1, 5–6 low (same draws) |
| brake | 꺼짐 off | all 3 knots 0 |
| brake | 초반만 early only | b~U[120,325]; knots (0, 25, 50 s) = (b, 0, 0) |
| brake | 후반만 late only | b~U[120,325]; knots = (0, 0, b) |
| brake | 계속 약하게 weak throughout | W~U[40,100]; every knot W+U[-5,5], clipped to [40,100] |

The one-line descriptions use the edit-menu vocabulary of the Laya input notation: signal with range, menu scale-4
windows, mean/max/min/slope, physical units. They are in `categories.DESC_T` / `DESC_B`, and the full line of category
c is `categories.categories()[c]["description"]`.

**Pre-simulation shape check** (`experiments/laya_cat/check.py`). The rule was fixed in the v1 commit, before the check
first ran.
- 20 samples per category from stream 20700, PCHIP on the 0.05 s grid.
- Normalised RMS distances at three levels: throttle shapes, brake shapes, and the 32 combined categories.
- A pair is near-identical if its centroid RMS is < 0.10, or if its leave-one-out nearest-centroid confusion is > 0.10.
- Every description must hold for every sample.

| version | result | files |
|---|---|---|
| v1 (commit abffce49) | 3 combined pairs flagged (`const_mid/const_high/ramp_down` × brake off vs weak; centroid RMS 0.100–0.108, confusion up to 0.15). Brake factor LOO accuracy 0.93. 7 ramp samples failed the endpoint wording. | `results/laya_cat/check_v1.json`, `check_overlay_v1.png` |
| v2 (commit 62ea38da) | 0 flags. Min centroid RMS: throttle 0.205 (const_mid vs ramp_down), brake 0.209 (off vs weak), combined 0.141. Mean pairwise distance within/between: throttle 0.101/0.420, brake 0.052/0.247, combined 0.087/0.322. LOO accuracy ≥ 0.95. 0 description failures. | `results/laya_cat/check_v2.json`, `check_overlay_v2.png` |

The v1→v2 changes were made for shape reasons only:
- The brake "weak throughout" band went from 20–80 to 40–100.
- The ramp wording changed from 0–30/70–100 to 0–33/67–100. The generator is unchanged; the old wording was false
  because of the ±3 endpoint jitter.
- Nothing was merged.

## 2. Simulation (step 2; PC; only after `results/laya_v20/R2/R2_DONE` and `results/laya_v19/A3/A3_DONE`)

2.1 **Plan** `results/laya_cat/sim_plan.json` (sha256 `7d85b2344f8a5558c2fdd9fdb45603533dca38c5bbe780de6407f346c592cce5`, single-line JSON so CRLF checkout cannot change it,
`experiments/laya_cat/plan.py`), 1,260 inputs:
- ids 0–959: 30 per category, stream 20710, `categories.sample(c, i, 20710)`.
- ids 960–1259: Sobol 300, `qmc.Sobol(10, scramble=True, seed=20720).random_base2(9)[:300]`.

2.2 **Simulation**: `experiments/laya_cat/pc_cat_worker.py` via `pc_cat_launch.py` / `cat_launch.cmd`.
- One simulation per input, on the harness path (`arch.input_table` → `arch_sim_i1`, exactly as `ArchSUT.simulate`).
- The raw solver output (t; speed, rpm, gear) is saved as float64 `results/laya_cat/traces/<id>.npz`, with its sha256
  in `items/<id>.json`.
- Lanes: 4 (at most 5 MATLAB engines in total; free RAM ≥ 4 GB + 2.4 GB before each new engine; no process is ever
  killed). Rendering and recording are not involved. About 5 min of simulation.

2.3 **Offline scoring** (`experiments/laya_cat/offline_score.py score`). Every trace is scored for AT1, AT51, AT54,
AT6b and AT6c with `arch.robustness_from_trace`, the harness formula. Output: `rho_offline.json` plus its sha256.

2.4 **Harness agreement** (`pc_cat_worker --harness`, then `offline_score agree`).
- 24 plan ids (stream 20740: 38, 116, 159, 206, 219, 349, 475, 506, 580, 594, 602, 624, 663, 664, 674, 701, 821, 895,
  959, 968, 1088, 1127, 1240, 1247) are re-simulated through `arch.ArchSUT(spec, eng).simulate(u)` for all 5 specs
  (120 sims).
- Agreement means |Δρ| ≤ 1e-6·max(1, |ρ_harness|) and the same validity for all 120 pairs.
- Reported: n, max |Δρ|, disagreements.
- If agreement fails, every input is re-scored through `ArchSUT.simulate` (`--harness-all`, 6,300 sims), and the
  harness values are used.

2.5 **Blinding.** The step-2 report contains counts, validity and agreement only. Per-category or per-arm CE rates and ρ
summaries are not computed or opened until the step-3 Laya scores are written and hashed. Step-2 outputs never enter a
Laya input.

## 3. Base-Laya scoring (step 3; PC GPU only, after `results/laya_v19/E4/E4_DONE`; no new simulation)

- GPU order: E4 → this scoring (about 5 min) → the 12-pool first-shot analysis. If it would overlap a v21 run, the
  12-pool analysis is the one postponed.
- Checkpoint: base Laya only, `convaiinnovations/laya` `multilingual`, revision
  fd4f9dbcf4fde222fd43174bdd4c3b08b789e4e1, model.safetensors sha256 9d628fd9…aa8f204, re-checked at run time. S1, R3,
  R7 and any other checkpoint trained on AT6 results are not used.
- Code `experiments/laya_cat/laya_score.py` (frozen wording):
  - State = `SPEC_LINES[spec]`, then the MODEL block of `results/laya_v19/E1/states_5C.json` (the AT model summary,
    identical for every AT spec), then `CATEGORY A`, the description of A, `CATEGORY B`, the description of B.
  - AT6b and AT6c use the verbatim SPEC lines of states_5C. The AT1, AT51 and AT54 lines were written now in the same
    style, from the formulas in `arch.SPECS`.
  - Question: choice, "Two categories of test inputs, A and B, are described in the state. Is a test input drawn from
    category A or from category B more likely to make the system violate the requirement (a counterexample)?",
    options A and B.
  - P(A) is read from one `ag.system_one` call per ordered pair. A truncation or option collapse aborts the run.
- All 32·31 = 992 ordered pairs per spec, 4,960 calls in total.
  - A category's score is the mean P(picked) over its 62 calls.
  - Ranking: higher score first; ties go to the lower index, and ties are flagged.
- Token audit, box (`laya_score tokens`): max state 790 tokens, head 71/256, max option 14/48. Fits in 1024.
- Output: `results/laya_cat/laya_scores_base_v1.json` plus sha256, and a raw per-call file.

## 4. Metrics (step 4; `experiments/laya_cat/analysis.py`), per spec

CE = valid simulation with ρ < 0. An invalid simulation counts as no CE and is reported per arm.

- **Main**, each with a 95% interval:
  - (1) Sobol CE rate k/300, Wilson interval.
  - (2) mean of the 32 per-category CE rates, stratified bootstrap (resample 30 within each category, 10,000×,
    `SeedSequence([20730, spec_idx, 0])`).
  - (3) CE rate of Laya's top-1 category, k/30, Wilson interval.
- **Secondary:**
  - Spearman(Laya score, per-category CE rate) and Spearman(Laya score, −median ρ). Stratified bootstrap 95%,
    1,000×, streams [20730, spec_idx, 1] and [20730, spec_idx, 2], Laya scores fixed. A constant vector gives nan.
  - Pooled CE rate of Laya's top 3 (n = 90) and top 6 (n = 180) categories, Wilson interval.
  - Per-category table: CE/30, rate, median ρ, Laya score, Laya rank.
- **AT1** is shown separately, as the check of whether Laya reads the spec (its violation is simple).
- spec_idx: AT1 0, AT51 1, AT54 2, AT6b 3, AT6c 4.

## 5. Output

`research/laya_category_init.md`, headed "탐색적 분석 (exploratory analysis)", numbers only (written by
`analysis.py`). It is committed with `analysis.json`. Traces are not committed if they exceed 50 MB; their sha256 values
are in `items/*.json`.

## 6. Seeds and streams (all new)

20700 shape check · 20710 step-2 category samples · 20720 Sobol-300 scramble seed · 20730 step-4 bootstrap · 20740
harness subset.

Checked 2026-11-30 against `git grep` of the whole repository and all protocols. Streams and seeds already in use:
- 9100+seed (init Sobol, including 19101–19180 for R2 seeds 10001–10080), 9200–9810
- seeds 1–40 and 10001–10080, 10100–10210, 11000–13500, 17100
- 19101–19400, 20100–20530 (v20), 20600/20610 (first-shot)
- 31000/41000/51000 (S1 synthetic), 99001/99002
- 21200/21210, reserved by the v21 draft for the FULL arm

None of 20700, 20710, 20720, 20730 or 20740 appears as a seed or stream. The only matches are training-step counters in a
v13 log and usage numbers in an LLM call log (result/result_7).

## 7. Decisions taken where t605u left room (stated before any result)

- Category phase knots ("early" = knots 0–1, "middle" = 2–4, "late" = 5–6), the level bands and the jitter: §1.
- The harness check uses 24 sims (≥ 20 required), re-simulated through `ArchSUT.simulate`, so it is an independent
  path rather than a re-read of the same trace.
- The step-2 blinding in §2.5.
- The Laya state includes the MODEL block, as the user asked ("사양·모델 요약·카테고리 설명"). The first-shot prereg
  used the SPEC line only.
- Invalid simulations count as no CE.
