# Laya v18 part L — LLM-F directly on AT51 (4절 사양), with and without the gray-box shift table

Committed before any L campaign. Never edited after this commit; departures go to
`research/laya_v18_deviations.md` with a CST time stamp and the reason. Source: 윤주 님's v18 spec, message t567u §L.
Results only under `results/laya_v18/L/`. Earlier versions' documents and results are not modified.
**Deadline:** gpt-5-mini is retired on 2026-12-11 (some notices say 12-10). L must finish by **2026-12-09 CST**.

## 0. Constraints
- Spec **AT51 only** (label **4절 사양** in every table); optional AT54 (§5). Forbidden (code refuses): AT6a, AT6abc,
  AT2, AT52, AT53, CC2, CC3, CCx, Track-C, final confirmation models.
- Seeds **11–30** (20 per arm), never reused. Budget 100 sims per campaign; LLM-F stops at its first own ρ < 0.
  TTFF censored at 101 for the descriptive tables.
- Counterexample = LLM-F's own logged ρ < 0 (same as v2_b3/v15/v16). Every counterexample is **replayed on our SUT**
  (`experiments.sf.import_llmfals --replay falsifying`, one MATLAB engine); disagreements are reported. The primary test
  uses LLM-F's own verdict (as v2_b3); a replay-confirmed count is reported next to it.
- No GPU. MATLAB: at most 5 engines on the PC in total; a new L lane needs free RAM − 2.4 GB ≥ 4 GB.
- **While v17 A runs:** 1–2 lanes, and v17 A must not slow by more than 10 % (§3). After v17 A ends: up to 4 lanes.
- **Cost cap $60** (both arms together, plus optional AT54), code-enforced: a new campaign starts only if
  spent + $1.50 × (running + 1) ≤ $60. Price: gpt-5-mini $0.25 / 1M input, $2.00 / 1M output (reasoning billed as
  output), standard list price, developers.openai.com/api/docs/pricing (read 2026-11-29).
- The key comes from the existing `.env` line into the child environment only; never printed or written.
- LLM logs are committed only after the secret check passes, and with encrypted reasoning fields removed.
- Independence: LLM-F seeing its own ρ and output states is the documented LLM-F exception (as v2_b3). Nothing from GP,
  Laya, v17 results or human answers is added, except the gray-box text of §2 in arm LLM-F-GB.

## 1. Settings (same as v2_b3)
llm-falsifier @8a8ba19 + `experiments/llmfals_sf.patch`; optimizer LLMGB; `-l gpt-5-mini -r high -m 100 --seed s
--output-time-selection 6 --include-critical-time`; default `--llm-history 10`, `--input-descriptions 1`; no
`--has-output-descriptions`, no STL translation. Script `experiments/laya_v18/pc/autotrans_v18_specs.py` = the v16
script `autotrans_thr2_specs.py` (AT51 code path identical to `autotrans_contam_specs.py` / v2_b3) plus one extra
spec key `AT51gb` with the **identical** AT51 formula and column map. The spec key never appears in the prompt
(the prompt shows the formula only); it only keeps the two arms' LLM-F output files apart.

## 2. Arms
- **LLM-F:** spec `AT51`, unchanged.
- **LLM-F-GB:** spec `AT51gb`. The only prompt change: the OUTPUT VARIABLES line `gear` becomes `gear: ` followed by
  the text below (verbatim, fixed now). It contains only the gray-box information that the human J of v17 B
  (`01c80fe51acd`, `experiments/laya_v15b/b_sut.py` UPTH/UPTAB/DOWNTH/DOWNTAB) uses: the per-gear up/down shift
  speeds and their throttle dependence (linear in throttle, clamped). It does not contain J's constants, the dwell
  rule, any strategy hint, or any result.

> gray-box shift logic of this model (Stateflow shift tables). The gear shifts UP from gear g when vehicle speed (mph) rises above the up-shift speed of gear g, and DOWN from gear g when vehicle speed falls below the down-shift speed of gear g. Both shift speeds depend on the current throttle (%): linear interpolation between the throttle breakpoints below, held constant outside them. Up-shift speed (mph) at throttle [0, 25, 35, 50, 90, 100] %: gear 1->2: [10, 10, 15, 23, 40, 40]; gear 2->3: [30, 30, 30, 41, 70, 70]; gear 3->4: [50, 50, 50, 60, 100, 100]; no up-shift from gear 4. Down-shift speed (mph) at throttle [0, 5, 40, 50, 90, 100] %: gear 2->1: [5, 5, 5, 5, 30, 30]; gear 3->2: [20, 20, 25, 30, 50, 50]; gear 4->3: [35, 35, 40, 50, 80, 80]; no down-shift from gear 1.

Job order (fixed): seed 11 LLM-F, seed 11 LLM-F-GB, seed 12 LLM-F, seed 12 LLM-F-GB, … seed 30.

## 3. v17 A slowdown rule (while v17 A runs)
- Rate metric: median wall-clock seconds per non-initial evaluation (eval_idx > 12, t_wall increments) of v17 A R3
  campaigns. Baseline: all such steps in v17 A R3 campaigns finished before the first L launch.
- After the first lane starts, the same median over the latest 40 v17 A steps written after that launch is compared with
  the baseline. A second lane starts only after ≥ 30 such steps with ratio ≤ 1.10.
- If the ratio exceeds 1.10 with 2 lanes: back to 1 lane (no new launch until ≤ 1 running). If it exceeds 1.10 with 1
  lane (≥ 30 steps since the reduction): no new L launch until v17 A ends (pause). Running LLM-F campaigns are not cut.
  Every such event is logged and copied into the deviations file.
- A campaign whose process ends without success (non-zero exit or vanished) is kept as `*.aborted*` and rerun once with
  the same seed (same campaign, not a new seed); its tokens count toward the cap. A second failure is reported, not rerun.

## 4. Verdict
- **Primary (fixed):** successes of v17 B GP-J on AT51 seeds 11–50 (8/40, `results/laya_v17/B/b2`) vs successes of
  LLM-F on AT51 seeds 11–30 (x/20): **Fisher exact test, two-sided, p < 0.05**. The direction is reported.
- **Auxiliary:** GP-J vs LLM-F-GB (same test, no multiplicity correction, descriptive); LLM-F vs LLM-F-GB successes;
  TTFF of successful campaigns (median, quartiles); LLM calls, tokens and USD per arm and per counterexample;
  replay agreement on our SUT; wall-clock.

## 5. Optional (only after L ends and before 2026-12-09, within the cap)
AT54 seeds 11–30, LLM-F only (no GB arm). Descriptive only.
