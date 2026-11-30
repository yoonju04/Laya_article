# Laya v18 part K — time and cost per counterexample from existing logs (logs only)

Committed before any K number is computed. Never edited after this commit; departures go to
`research/laya_v18_deviations.md` with a CST time stamp and the reason. Source: 윤주 님's v18 spec (t566u), §K.
Results only under `results/laya_v18/K/`. Earlier versions' documents and results are not modified.

## 0. Scope and constraints
- **No new simulation, no MATLAB, no GPU, no LLM call.** Only existing logs are read. PC logs are read only
  (copied to the box scratch area `/workspace/v18_pc_snap/`, never written back).
- Forbidden specs are not read for K: AT6a, AT6abc, AT2, AT52, AT53, CC2, CC3, CCx, Track-C, final models.
  AT51/AT54 rows are labelled **4절 사양**.
- Counterexample = the method's logged official ρ < 0 (for LLM-F: LLM-F's own logged ρ, as in v2/v15/v16).
  TTFF censored at 101.

## 1. Sources (method × spec)
| Method | Source | Specs / seeds |
|---|---|---|
| U | v17 A `results/laya_v17/A` (`campaigns.jsonl` + per-eval jsonl); also v13 Stage 3 arm U | AT6b/AT6c s21–40; v13: s11–20 |
| U-D | v17 A | AT6b/AT6c s21–40 |
| GP-ρ | v17 B2 `results/laya_v17/B/b2` arm GP-rho; v13 Stage 3 arm A (same GP loop) for AT6b/AT6c | AT51 s11–50, AT54 s11–30; AT6b/AT6c s11–20 |
| GP-J | v17 B2 arm GP-J | AT51 s11–50, AT54 s11–30 |
| R3-s5 | v13 `results/laya_v13/r3s5_diag/r3s5_stage3_logs` | AT6b/AT6c s11–20 |
| R3-D | v17 A (PC snapshot of `campaigns.jsonl`; per-eval logs where on the box) | AT6b/AT6c s21–40, as far as finished |
| R3 | v17 A | AT6b/AT6c s21–30: **pending** until its campaigns exist; added later as a deviation-logged addendum |
| LLM-F | v2_b3 `results/raw/v2_b3`; v15 A1 `results/laya_v15/A/a1/raw`; v16-A `results/laya_v16/A/llmf/raw` | as logged; a campaign without `.done` is listed as incomplete and excluded |

## 2. Quantities (per method × spec × source)
- n campaigns, successes, mean censored TTFF.
- **Campaign wall-clock** (s): logged `wall_s` (campaigns file or LLM-F `.done`); median and quartiles (Q1, Q3).
- **Time per simulation** (s): median of per-eval `sim_s` (first eval includes engine warm-up and is kept; the
  median is reported). LLM-F logs no per-sim time: reported as missing.
- **Decision time per step** (s): GP `acq_s + feat_s` per GP-selected eval; R3-s5 / R3-D / R3 `r3_score_s` per
  router step (GPU scoring); U / U-D: per-eval `t_wall` increment minus `sim_s`; LLM-F `call_s` per LLM call.
  Median (Q1, Q3). Where only campaign totals exist: (wall_s − sim_s) / non-init evals, marked "campaign-level".
- **Time to one counterexample**: (a) over successful campaigns, wall_s of the campaign (every method stops at
  its first counterexample); median (Q1, Q3). (b) Ratio estimator: total wall_s of all campaigns / successes
  (∞ if 0 successes). (b) is the headline "time per counterexample" because (a) ignores failures.
- **Sims per counterexample**: total attempted sims / successes.
- **Money**: only LLM-F (and v18 G) has a direct money cost: recorded `input_tokens` × $0.25/1M +
  `output_tokens` (reasoning included) × $2.00/1M, gpt-5-mini standard list price (OpenAI pricing page
  developers.openai.com/api/docs/pricing, read 2026-11-29; the same price as `experiments/sf/cost_v2.py`).
  Cost per counterexample = total USD / successes; and median (Q1, Q3) over successful campaigns.
  MATLAB and GPU time are reported **as time, not money** (no explicit hardware/electricity price has been
  stated); money for them is "—".

## 3. R3 training cost (separate rows)
- Training GPU time: `results/laya_v13/r3_train_s1_5_mb2.out` RESULT `wall_s` (R3 checkpoint `r3_ckpt_s1_5`).
- Oracle data: the v9 OR-BEST campaigns of seeds 1–5 (AT6b, AT6c) that `r3_train_s1_5.jsonl` was built from:
  budget sims + out-of-budget oracle sims (rows of `*.oracle.jsonl`) and their summed `sim_s`.
- **Amortised over one spec**: the whole training cost (oracle sim time + training GPU time) is charged to the
  counterexamples of ONE spec: (Σ campaign wall_s of that spec + training cost) / successes. Reported for
  AT6b and for AT6c separately, for R3-s5, R3-D (and R3 when available).

## 4. Report
`results/laya_v18/K/k_table.md` (one table) + `k_table.json`, and a one-line conclusion: which method has the
least time and least money per counterexample, per spec family (AT6b/AT6c; AT51/AT54 4절 사양; CC).
Methods are not compared across specs (different difficulty). Missing values are "—" with the reason.
