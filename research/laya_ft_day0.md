# Laya fine-tuning — Day-0 findings (laya 0.4.17; box; written by the integration worker, branch exp-laya-ft)
Status: complete (2026-11-22 ~15:30 PST).

## API (read from the installed package, laya/train.py, common.py, agent.py)
* `laya.train.finetune(data, model_dir, output_dir, config: TrainConfig, device)`; CLI in `laya/train_cli.py`.
* Base checkpoint for us: the Router "multilingual" folder of the HF bundle `convaiinnovations/laya` (snapshot
  `.../multilingual/`: encoder = jhu-clsp/mmBERT-base, 2-layer head, **max_len 1024, head_max_len 256**, amp bf16).
* What it trains: **full model by default** (`freeze_encoder=False`: encoder lr 2.5e-5, head lr 1e-4). Head-only with
  `freeze_encoder=True` (encoder = fixed feature extractor, dropout off). Package defaults: epochs 4, micro_batch 8,
  grad_accum 8, loss "rlcd" (GRPO-style + soft-CE; soft-CE alone measured no worse per package note), shuffle_options
  off (opt-in, e.g. ("choice",) — RECOMMENDED for us: removes position prior), calib_frac 0.1, seed 0. Writes
  temperature calibration + abstention thresholds + train_report.json; warns on "collapse to class prior".
* Data format (JSONL rows): `{"state": str|dict|list, "questions": {qid: {"type":"choice","instructions":..,
  "criteria":{label: text}}}, "gold": {qid: {"probabilities": {label: p}}}}` (soft targets, renormalised) or
  `"expected": {qid: label}`. Questions are normalised exactly as inference does (`Agent._to_internal`), so the
  question dicts we already send to `Router.predict` can be reused verbatim. Optional `eval_data` (held-out file).

## >1024-token states
* **Training:** state tokenised once, capped at max_len, then in `build_sequence` **right-truncated silently** to the
  room left after the question head: room = 1024 − len(head) − 1 (head ≤ 256 tokens ⇒ ≥ ~767 state tokens).
  No error, no skip, no count (our tiny test had 8/24 states > 1024 tokens: `skipped {}`). Only questions whose
  OPTIONS do not fit are skipped (`options_beyond_max_len`, `options_collapsed`).
* **Predict (`Router.predict` / `system_one`):** same right-truncation (list states: left), but reported in `usage`
  (`truncated`, `state_tokens_dropped`, `truncated_questions`) — laya_v2 re-splits on these.
  `predict_long` exists: overlapping token windows; choice answer = the single **most-confident window** (not the
  mean), probabilities not calibrated for the whole document.
* ⇒ Training rows MUST be built so state + longest question head fit 1024 tokens; check with the package's own
  tokenizer/`build_sequence(..., return_truncation_stats=True)` and reject (not truncate) rows that do not fit.
  Default per user = compressed encoding inside the limit; chunking = fallback (then train per chunk with the chunk's
  label, and predict with the SAME aggregation we choose — note v2 used mean over sections, predict_long uses max-conf).

## Speed / memory (box: 8 CPU, no GPU, 15 GB RAM, shared)
* Tiny run: 24 rows × 6 questions (v4 question set) → 116 train / 28 calib items, state lengths 595–1648 tokens (8 of 24 > 1024),
  1 epoch, micro_batch 4, soft-CE, shuffle_options choice.
* **Head-only:** 29 optimizer steps; total wall 241.8 s incl. model load + calibration/eval of 56 items ⇒
  ≈ 6–7 s per step of 4 items (≈ 1.7 s/item; the frozen encoder still runs a full 1024-token forward). Peak RSS 3.8 GB.
* **Full (encoder + head):** micro_batch 4 → **OOM-killed on the box (> 10 GB RSS)**. micro_batch 1 × grad_accum 4 +
  `gradient_checkpointing=True`: 29 train items (8 updates) + 14 calib/eval items in 96.4 s total incl. load
  ⇒ ≈ 2–2.5 s per train item; peak RSS 7.3 GB. Rough figures (tiny runs, shared box); head-only ≈ 1.5 s/item.
* Timing rows used AT code text only to get realistic token lengths; those rows and both checkpoints were deleted
  immediately (never usable for training; AT is on the block list).
* Inference reference: ~1–3 s per call (6 questions) on the box.

## PC (read-only check, nothing installed)
* GPU: **NVIDIA GeForce RTX 5070 Laptop, 8 GB** (driver 592.82; ~2.2 GB already in use by other processes at check time).
* `.venv-bench` torch is CPU-only (2.15.0+cpu). An existing conda env (`anaconda3/envs/yoonju04`) has torch
  2.12.0.dev+cu126 with `cuda.is_available() = True` (not ours to modify; laya not installed there).
* RAM 31 GB total, ~8.7 GB free at check time (MATLAB lanes ≈ 2.1 GB each).

## ARCH real systems on the PC (read-only check)
* **CC: available now.** `cars.mdl` (+ harness `arch_sim_i1.m`, runner) — v2 ran 1,080+ CC campaigns on this PC.
* **NN: not available.** No NN model files anywhere searched; MATLAB R2026b toolboxes installed = Simulink, Stateflow,
  Simulink Coder, Simulink Test only — **no Deep Learning Toolbox** (needed by the ARCH NN controller).
* **SC (steam condenser): not available.** No model files on the PC. [guess] the ARCH SC model also uses a neural
  controller (Deep Learning Toolbox) — unverified.
* Also found: a MathWorks automatic-transmission example under Documents\MATLAB\Examples\R2026b\simulink_automotive —
  an AT-family model, must stay on the block list.
