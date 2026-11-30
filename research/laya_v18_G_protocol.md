# Laya v18 part G — one gpt-5-mini call picks the progress metric (API only)

Committed before any G API call. Never edited after this commit; departures go to
`research/laya_v18_deviations.md` with a CST time stamp and the reason. Source: 윤주 님's v18 spec (t566u), §G.
Results only under `results/laya_v18/G/`. Earlier versions' documents and results are not modified.
Purpose: compare Laya's D1 (metric choice, v17 B1 / B') with ONE call of a large model.

## 0. Constraints
- API only: no MATLAB, no GPU, no simulation. G-free code is saved and statically checked (AST parse only); it is
  **not executed** on any trajectory or simulation here (online use is a later part).
- Independence: the prompt contains only the committed v17 B0 state text (condition + L4 model encoding,
  `results/laya_v17/B/b0/states.json`, unchanged) and the committed questions/options. No robustness, margin,
  outcome, TTFF, simulation result, human/rule/Laya answer enters any prompt.
- Forbidden specs are never sent. AT51/AT54 (and their dwell variants) are labelled **4절 사양** in every table.
- Key: `OPENAI_API_KEY` from the process environment only; never printed or written. Raw responses are saved
  without headers.

## 1. Model and settings (same as LLM-F)
`gpt-5-mini`, reasoning effort **high**, OpenAI Responses API (as `experiments/sf/hint_functions_gen.py`; LLM-F
runs used `-l gpt-5-mini -r high`). No temperature / top-p (not settable for this model). One call per item.
A call that fails at the transport level (HTTP error / timeout, no answer) may be retried up to 2 times with the
identical prompt; every attempt is logged. A call that returns but cannot be parsed is **not** retried; it is
recorded as "unparseable" (counts as disagreement).

## 2. G-menu (primary): 24 items, one call each
- Items: exactly the 24 v17 B1 items (AT1, AT51, AT54, AT6b, AT6c, CC1, CC4, CC5; AT51/AT54 × dwell 2.0 s / 3.0 s;
  and the `_ren` of each), in `results/laya_v17/Bprime/menu.json` order.
- Q1 = that item's `q1` (instructions + options, unavailable options already omitted). Q2 = that item's B' `q2`
  (X removed), present only for items with a discrete atom.
- Prompt = state text + Q1 (+ Q2 if present). Q2 is to be answered only if the model's Q1 is o3, o4 or o6
  (the B1/B' gate), else null. Required output: one JSON object `{"q1": "<option id>", "q2": "<option id or null>"}`.
- Parse: the last JSON object in the output text; ids must be in the offered sets, else "unparseable".
  If Q1 ∉ {o3, o4, o6}, any q2 is ignored (reported as not applicable).

### Scoring (agreement coding = v17 B0.4 / B0.5, unchanged)
- Human Q1: o1 or o2 for AT1, AT6b, AT6c, CC1, CC4, CC5 (either counts); o3 for AT51/AT54 and dwell variants.
  Human Q2 (when asked): speed (`sig03` on `_ren`). Rule: o1 / o3, Q2 speed.
- A spec item "agrees with human" if Q1 agrees and, when the human answer has a Q2, Q2 also agrees (an item whose
  GPT Q1 is not o3/o4/o6 has no Q2 and therefore disagrees on a discrete spec).
- Report per item: GPT Q1/Q2, human, rule, Laya B1 (Q1, Q2-with-X), Laya B' Q2 (**pending** until B' is scored
  after v17 A). Agreement rates (GPT vs human, GPT vs rule, GPT vs Laya B1 Q1) over: base 8, dwell 4, `_ren` 12.
  Descriptive only; no significance test.

## 3. G-free (exploratory): AT51 and AT54 only (2 calls)
- Prompt = the same state text + a task: write one Python function `distance(sig)` that, from trajectory signals,
  measures how far the trajectory is from violating the condition (≤ 0 = violated, smaller = closer).
  `sig` is a dict of numpy arrays `t`, `throttle`, `brake`, `speed`, `RPM`, `gear` (uniform grid over [0, 50] s).
  numpy and math only.
- Saved: prompt, raw response, extracted code (`.py`), AST check result. Not executed.
- Summary: what signals each function uses, whether it encodes the dwell, and whether it uses speed / throttle to
  measure distance before gear-1 (AT51) or gear-4 (AT54) entry.

## 4. Cost log
Per call: input / output / reasoning tokens, latency, USD at $0.25 / 1M input and $2.00 / 1M output
(gpt-5-mini standard list price, developers.openai.com/api/docs/pricing, read 2026-11-29). Totals per part.
