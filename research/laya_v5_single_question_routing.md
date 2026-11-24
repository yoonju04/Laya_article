# v5 design: one question per Laya call, parallel calls, routing/aggregation (DRAFT for decision, 2026-11-23, user t462u)
Separate v5 doc; existing design docs are unchanged. Nothing here is implemented beyond a read-only check
(`experiments/laya_ft/single_vs_joint_check.py`, output `results/laya_v5/single_vs_joint_check.json`, box CPU, base checkpoint).

## 1. Facts: how questions reach Laya today (laya 0.4.17, multilingual checkpoint, max_len 1024, head_max_len 256)
**Inside Laya, every question is already its own input sequence.**
- `Agent._encode_state` (laya/agent.py:1168) tokenizes the state text once.
- It then calls `build_sequence` (laya/common.py:157) **once per question**, giving
  `[CLS] <type> instructions [SEP] [MASK] opt0 [MASK] opt1 … [SEP] state [SEP]`.
- Each question is one row of the forward batch, with its own attention mask.
- Rows never attend to each other, so a question never sees another question's text or options.
- "Asking 8 questions in one call" means 8 independent sequences sent through the same weights in one batch.

**Empirical check (3 holdout state groups × 8 questions: Q1, Q2/Q3/Q4/Q6 for two signals):**
- `system_one(state, {8 questions})` vs 8 × `system_one(state, {1 question})`: the largest probability difference is
  **0.0** in all 3 groups. Same answers to the bit.
- Time on the box CPU: 3.7–4.6 s joint vs 3.8–4.1 s for 8 single calls. No speed gain from packing on CPU either.
- `usage.input_tokens` = 7,598 for 8 questions with an 840-token state. **The model text is re-encoded in every question's
  sequence** (8 × ~950 tokens).
  - This can't be shared: the question comes before the state and attention is bidirectional, so there is no reusable
    state encoding.
  - Cost ∝ number of questions × (head + state tokens).

**Training rows (fine-tuning):**
- `experiments/laya_ft/build_rows.py` (rows v1 `7f76cd8`, v2 `65550b5`) writes **one Laya row per question**.
- Example (results/laya_ft/rows_batch1_v2, syn_00079 S0 p0):

| question | head tokens | state tokens | room left of 1024 | status |
|---|---|---|---|---|
| Q1 | 76 | 751 | 947 | fit |
| Q2.throttle | 109 | 751 | 914 | fit |
| Q4.throttle.4 | 137 | 751 | 886 | fit |
| Q5.throttle.8 (8 options) | 227 | 751 | 796 | chunk_partial, excluded |

- laya's `items_from_rows` (train.py ~l.329) turns every (row, question) into a separate training item.
- Training micro-batches stack items as independent rows. The loss is per item; items share only the gradient step.

**Evaluation:** `experiments/laya_ft/pc/ft_eval.py` calls `system_one(row.state, row.questions)` with exactly one
question per row.

**Earlier inference pipelines** (base Laya, no fine-tune) pass several questions per `Router.predict` call. Internally
they are still one sequence per question, as above:
- v1 `experiments/sf/laya_hints.py`: 3 questions (Q-viol/Q-modes/Q-guard) per candidate.
- v2 `experiments/sf/laya_v2.py`: all template questions per code section, averaged over sections.
- v4 `experiments/sf/laya_v4.py`: 3 questions (Q-signal/Q-window/Q-filter) per STL condition × option permutations.

**How many questions there really are per condition** (rows v2 generation, 285 conditions):

| type | per condition | notes |
|---|---|---|
| Q1 | 1 | which input signal |
| Q2–Q6 | 1 per input signal each; usually 2 signals → 10 | |
| Q7 | up to 8 cells (capped) | |
| state questions | 3 | braking / post-release / pedal ranking |
| **total** | **median 22 (19–22)** | 10 question types, not 8 |

**Conclusion of (1):** the premise "8 questions in one input lowers performance" doesn't match how Laya works:
- packing doesn't change any probability (verified);
- there is no packed input in training or evaluation.

What does plausibly lower performance:
- (a) **one shared fine-tune for all 10 question types**: priors of frequent types and the state questions interfere
  (plan B learned priors; Q2/Q4/Q5 got worse);
- (b) **the head competes with the state for 1024 tokens**: Q5's 8 options take 227 tokens; 2,241 partial-path chunks
  were excluded;
- (c) **no aggregation**: answers are scored one at a time, never combined into one consistent hint.
v5 targets these three.

## 2. v5 design
### 2.1 Calls
- One sequence per question (as today), sent **batched through one loaded model** (`predict_batch` / one `system_one`
  per state).
- "8 in parallel" = 8 (or 22) rows in one forward batch.
- **Not** 8 OS processes with 8 copies: the checkpoint is 644 MB (model.safetensors). 8 copies take 5.2 GB of weights on an
  8.15 GB RTX 5070 Laptop that already has ~2 GB in use, give identical answers, and compete for the same GPU.
- If question-specific models are chosen (2.2), they are loaded **sequentially or kept as small adapters on one base**,
  and each type's rows are batched.

### 2.2 Which "Laya per question" (decision needed)

| option | what | memory | training cost | tests the interference hypothesis? |
|---|---|---|---|---|
| S0 (current) | one shared fine-tune, all types | 1 × 0.64 GB | 1 run | no (reference) |
| S1 | **one fine-tune per question family**: E1 = Q1, E2 = Q2, E3 = Q3–Q5 (windows), E4 = Q6, E5 = Q7, E6 = state questions | 6 checkpoints on disk; inference loads one at a time | 6 runs, same total rows as S0 | yes |
| S2 | one shared encoder + per-family adapters/heads | ~1 × 0.64 GB + small | needs adapter support; **unknown whether laya 0.4.17 has it** (not checked) | partly |
| S3 | 10 separate fine-tunes, one per type | 10 checkpoints | 10 runs, rare types tiny | yes, but tiny data for Q1 (285 rows) and state types |

Recommendation: S1. Families keep related questions together (Q3/Q4/Q5 share "which window"), and the data per expert
stays usable.

### 2.3 Question-specific input (optional, separate switch)
- Each family gets a state trimmed to what its question needs, using the committed `chunk_path` visibility rule:
  - signal-specific questions (Q2–Q7) keep the path from that input signal to the condition's output;
  - Q1 keeps all inputs.
- This recovers rows now excluded for length (Q5 is the worst).
- Must be pre-registered separately so its effect is not mixed with S1.

### 2.4 Routing / aggregation into a surrogate hint
For a condition p with input signals s, scales n ∈ {1,2,4,8}, window k, statistic f ∈ {max,min,mean,slope}
(exactly the v4 15-window × 4-statistic feature map):
- **Signal:** w(s) = P_Q1(s).
- **Scale:** P_Q2(n | s).
- **Window within scale:** P_n(k | s) from Q3 (n=2), Q4 (n=4), Q5 (n=8); n=1 has a single window.
- **Statistic:** P_Q6(f | s).
- **Importance of cell (s, n, k, f):** u = w(s) · P_Q2(n|s) · P_n(k|s) · P_Q6(f|s), so Σu = 1.
- **Direction:** d(s,n,k,f) = P_Q7(higher) − P_Q7(lower) where Q7 was asked (≤8 cells); elsewhere "unknown" (0 with a
  flag, never imputed).
- **Hint for the falsifier:** rank cells by u. The sign of d gives which way to push the feature to lower the margin (for
  role "violate"; reversed for "preserve").

**Q3/Q4/Q5 consistency** (windows are nested: window k at scale n = windows 2k−1 and 2k at scale 2n):
- **Diagnostic:** TV between P_n(k) and the sum of P_2n over its children, for n = 2, 4. Report it; inconsistency is
  information.
- **Reconciled version (pre-register one):** P*(k8) ∝ P8(k8) · P4(parent(k8)) · P2(grandparent(k8)), normalised. Then u
  uses P* marginals.
- Report raw and reconciled; pick the primary before results.

**State questions as a router:**
- If the model has a brake input, the throttle cells are split by brake phase: the state answers (braking / post-release
  effect, pedal ranking) scale w(throttle) per phase.
- Exact rule: open decision. Simplest: report as a separate gate, not mixed into u.

### 2.5 Training data and evaluation changes
- **Data:** none needed for "one question per call" (already true). S1 only partitions the existing rows v2 by family.
  Same split, same 6 holdout models; the 38 reserved models stay unused.
- **Matched comparison (S0 vs S1):**
  - same base checkpoint, LR, seed, micro-batch, pair-block rule for state pairs;
  - **same total optimizer updates summed over experts**, and also report per-expert epochs;
  - S0 = the plan-B checkpoint (`4427e48`) **only if** its config matches. Otherwise retrain S0 with the same budget.
- **Pre-registered metrics (committed before any S1 result):**
  - (i) per question type, on the holdout: top-1, soft TV/KL to the gold weights; majority/always-X baselines per type;
    state-question metrics as in `c649622` / `8d5f4ff`;
  - (ii) per condition, on the aggregated hint: rank agreement (Spearman) of u with the label-derived importance weights
    over the 60 cells (15 windows × 4 statistics) per signal; hit@k of the gold top cell; Q7 direction accuracy where asked;
  - (iii) Q3/Q4/Q5 consistency TV.
- **Equal weight per model** in the headline numbers.
- **Pass:** S1 beats S0 on (ii), without losing more than a pre-set margin on any type in (i).

### 2.6 Risks
- **The premise is not the mechanism:** packing doesn't hurt (verified). If S1 doesn't beat S0, interference wasn't the
  bottleneck either (plan B's failure looked like label priors and data balance).
- **Small experts:** Q1 has 285 rows and the state types 215–265 in batch 1, so expect prior collapse (plan B already
  showed it).
- **Products amplify errors:** u multiplies 4 heads; one overconfident head dominates. Use calibrated probabilities (per
  expert temperature) and report the TV of each factor.
- **Compute:** 22 sequences × ~950 tokens per condition per candidate setting. Fine per spec, but expensive per candidate
  in a falsification loop. The v2/v4 style (once per spec) is the intended use.
- **Leakage:** unchanged rule; experts and the router never see robustness, sim outputs or labels.
- **PC GPU:** 8.15 GB with ~2 GB used by other apps. Training already hit VRAM spill once (mixed-case run). Experts must
  train one at a time.

## 3. Implementation estimate (after decisions; PC online and at normal speed)
- Aggregator + consistency + metric pre-registration, scored first on existing base and plan-B predictions (box only):
  about 2–3 h.
- S1 expert training: 6 runs. Plan B (3,216 rows, 4 epochs) took 63 min, so the same total budget split ≈ 1–1.5 h GPU,
  plus evaluation ~15 min.
- Optional 2.3 (question-specific state trimming + rebuilding rows + re-checking tokens): about 2 h box.
- S2 (adapters): unknown until laya's adapter support is checked.
