# Batch 1 → Laya training rows (`experiments/laya_ft/build_rows.py`, 2026-11-22 PST)

Laya 0.4.17 multilingual checkpoint, real tokenizer, max_len 1024, head_max_len 256. One Laya row per question
(state + one question + gold weights), because the state room depends on each question's head
(room = 1024 − head − 1). State = compact spec header (encode.compact_header) + compressed model encoding
(encode.py, lowest drop level L0..L5 that fits that question's room; numbers rounded to 4 significant digits by
`encode.round_numbers`; MinMax `Function` added to the essential parameters: without it L4/L5 printed
`MinMax (in=2)` and the max(driver, cmd) masking was unreadable). The same encoding must be used at evaluation.

Checks per question with the package's own functions: `build_head` kept the whole instruction and every option
(no per-option cap, no 48-token cut; Q5's 8-window heads are 239–259 tokens and are cut → rejected); options distinct;
`build_sequence(..., return_truncation_stats=True)` → not truncated; `make_item` accepts; state phrase
("while braking" / "after brake release") present in the decoded head. Rows failing any check are rejected (not
truncated): `results/laya_ft/rows_batch1/rejected.jsonl.gz`. Finally `laya.train.items_from_rows` over all kept rows:
2,183 items, 0 skipped.

Kept / total: Q1 144/285, Q2 219/570, Q3 233/570, Q4 168/570, Q5 37/570, Q6 228/570, Q7 862/2280,
state_braking 100/265, state_post_release 87/215, state_rank_braking 105/265. 30 of 50 models have ≥1 kept row
(25 with state rows); the 20 others are too large even at L5 (synthetic models 60–130 blocks; L5 + rounding median
≈ 810 tokens vs ≈ 760–900 room). Coverage is therefore biased toward smaller models. Not done (needs a decision):
chunking (the sanctioned fallback) or a shorter question prefix (the "Goal: …" sentence repeats the spec that the
state header already contains, ≈ 60–90 tokens).

## v2 (2026-11-23 PST): short Goal prefix + chunking with an input-path rule (rule committed before aggregation)

**Goal prefix.** v1 instructions started with "Goal: find inputs that violate the requirement <full STL>. Focus on its
condition <atom>. A violation needs this condition to hold/fail." The full STL is already in the state header
(`SPEC: …`), so it was paid for twice (in the head, which is capped at 256 tokens, and in the state). v2
(`questions.GOAL_STYLE = short-v2`): "Condition <atom> of the SPEC: a violation needs it to hold/fail." State questions
say "…the margin of this condition?" (the literal "While braking" / "After brake release" stays). Same renderer
(`questions.py`) for training rows and evaluation prompts (`render_eval_q7`, `render_state_question`).

**Size buckets** (block count of the generated model, fixed): S ≤ 55, M 56–65, L 66–75, XL ≥ 76.

**Chunking + path rule** (`chunk_path.py`, docstring is normative): io-repeat chunks (legend + all IN + all OUT lines
in every chunk; internal lines split in encoding order, header + chunk ≤ the question's room). Required path R =
shortest directed path from each asked input (Q1: all inputs; Q2–Q7: the context signal; state questions: throttle,
ranking: throttle and brake) to the predicate's output, plus for state questions the interlock RelOp + gate and the
cruise max(driver, cmd) + command block when present. Visibility per chunk: full / partial / none (/ no_path). Only the
first chunk with **full** visibility becomes a training row with the question's label; partial / none / no_path are
excluded and recorded in `gen.jsonl.gz` (not trained as if answerable). The same rule applies at evaluation.
