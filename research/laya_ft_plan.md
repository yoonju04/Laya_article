# Laya fine-tuning, stage 1 — plan (integration branch `exp-laya-ft`)

**Status: COMMITTED BEFORE ANY GENERATION.** No synthetic system, label or training row exists at this commit.
Owner split (user t439u, parent dispatch 2026-11-22 15:13 PST): this file (integration worker) fixes §1 leakage-hash
schema and §2 label definition. The powertrain structure list + AT-similarity metric/threshold (`exp-laya-ft-struct`),
the synthetic generator + Python simulator (`exp-laya-ft-sim`) and the compressed encoding (`exp-laya-ft-enc`) are
owned by other workers and are merged into this branch from their own commits; they are referenced here, not defined.
Day-0 facts: `/workspace/laya-ft-shared/day0.md` (copied into §4 at merge).

Fixed user decisions (t439u): synthetic systems = Python generator emitting a .mdl and a Python simulator of the same
graph, labels in Python, 50 systems cross-checked in Simulink; structure list + similarity threshold committed first;
compressed encoding inside 1024 tokens by default, chunking only as fallback; minimal checkpoint selection (fixed
default hyper-parameters); AT6b/AT6c offline accuracy = pass/fail only, never for choosing a checkpoint; stage-1 real
systems = ARCH CC/NN/SC where an environment exists, 2–3 easy LMCPS in parallel, SLNET decided after stage 1;
leakage block list (model, spec, trajectory hashes) recorded per system per training round.

## 1. Leakage block list and hash schema

### 1.1 Blocked from every training round (code-enforced)
| class | members | why |
|---|---|---|
| AT model family | `Autotrans_shift.mdl` + `sldemo_autotrans_data.mat` (this repo, llm-falsifier copy, tools/bench copy); MathWorks example "Modeling an Automatic Transmission Controller" and any `sldemo_autotrans*` / `Autotrans*` file (a copy exists under the PC's Documents\MATLAB\Examples\R2026b\simulink_automotive) | evaluation system |
| AT variants | every text the hint pipeline produced for AT: `code_context` output, `contam` renamed output (AT6b_ren/AT6c_ren), v1 `code_digest` | same system, other encodings |
| AT specs | AT1, AT2, AT51–AT54, AT6a, AT6b, AT6c, AT6abc and `_thr`/`_ren` variants (exact STL and number-masked template forms) | dev + confirmation specs |
| Confirmation set | AT6a, AT6abc, every Track-C candidate (currently AT2, AT52, AT53, CC2, CC3, CCx — see §3 conflict) | confirmation |
| Near-duplicates | any synthetic/real model whose AT-similarity (metric + threshold owned by `exp-laya-ft-struct`) exceeds the threshold | structural leakage |

### 1.2 Hashes (sha256, hex; one JSON record per system per training round)
* `model_file_sha256`: raw model file bytes.
* `model_text_sha256`: canonical text = the exact encoder output fed to Laya (compressed encoding or code_context),
  UTF-8, `\n` line ends, trailing spaces stripped.
* `model_struct_hash`: Weisfeiler–Lehman (3 iterations) hash of the block graph with node label = BlockType (+ "SF"
  for Stateflow charts, + lookup-table dimensionality) and edge = (src port, dst port) — names and numbers removed,
  so renaming / re-parameterisation does not change it. Computed with `networkx.weisfeiler_lehman_graph_hash`
  (pinned version recorded).
* `spec_sha256`: canonical STL string (whitespace-normalised, numbers printed with `%.6g`).
* `spec_template_sha256`: same with every number replaced by `<c>` and signal names by `<s1>`, `<s2>` in order of
  first appearance.
* `traj_sha256` per simulated run: sha256 of `float32` arrays rounded to 1e-6 of (input control points, output
  trajectories on the label grid), concatenated in fixed order; `traj_set_root`: sha256 of the sorted per-run hashes.
* `label_sha256`: sha256 of the canonical JSON of the system's label rows.

Record (`results/laya_ft/leakage/<round_id>/<system_id>.json`):
```
{round_id, system_id, source: synthetic|arch|lmcps|slnet, model_file_sha256, model_text_sha256,
 model_struct_hash, at_similarity, at_similarity_threshold, specs: [{spec_sha256, spec_template_sha256}],
 traj_set_root, n_traj, label_sha256, generator_commit, encoder_commit, blocked: bool, block_reason}
```
plus `results/laya_ft/leakage/<round_id>/manifest.json` = list of system records + the block list hashes used.

### 1.3 Enforcement
* The block list (`experiments/laya_ft/blocklist.json`) holds the §1.1 hashes (file, text, struct, spec, template,
  and the AT / dev-campaign trajectory set roots). It is built mechanically from the files and STL strings listed in
  §1.1 and committed before generation.
* The row builder refuses (raises) any system whose `model_file`, `model_text`, `model_struct_hash`, any
  `spec_sha256`, any `spec_template_sha256` of an AT/confirmation spec, or any `traj_sha256` matches the block list,
  or whose `at_similarity` ≥ threshold. A unit test (`tests/test_laya_ft_leakage.py`) runs before every training
  round and must pass; the training script refuses to start without the round's manifest.
* Trajectory hashes of every campaign already run on AT/CC (results/raw, v3, v4) are added to the block list so no
  simulated dev/confirmation trajectory can enter labels.
* Nothing from simulations of AT ever reaches training rows; AT6b/AT6c are used only in the offline pass/fail test.

## 2. Label definition

> **Change log, 2026-11-22 21:50 PST (before any label was generated).** The earlier §2.2–§2.3 definition
> (Spearman per cell, 200-bootstrap CI zeroing, temperature τ = 0.1 softmax `exp(a/τ)`, `σ(−r/τ)` direction label,
> `max a < 0.2` → uniform + "uninformative" 10 % share, keep/break re-orientation of the target, extra whole-spec
> perspective, N = 512 runs) is **superseded**. Reason: the user supplied their own label calculator
> (`laya_labels.py`, sha256 `cbce2824…bae2`) and asked for it to be THE label definition, with three changes
> (below). No label, training row or checkpoint had been produced under the old definition (only the stage-1
> plan and Day-0 timing existed), so nothing has to be regenerated. Code: `experiments/laya_ft/laya_labels.py`;
> tests: `experiments/tests/test_laya_labels.py`.

### 2.1 Specs from templates, reusing trajectories (`experiments/laya_ft/specs.py`)
* Per system: **N = 300** scrambled-Sobol inputs over the system's input box (seed recorded), simulated once (Python
  simulator for synthetic systems, Simulink for real ones); input control points and output trajectories stored.
* Specs are instantiated afterwards from templates on the stored trajectories (no extra simulation):
  `G[a,b] (y < c)`, `G[a,b] (y > c)`, `F[a,b] (y > c)`, `G[a,b] (y1 < c1) -> G[a2,b2] (y2 < c2)`,
  `G[a,b] (y1 < c1) -> F[a2,b2] (y2 > c2)`; y over the system's outputs; windows from the 15-cell grid on [0,T];
  thresholds c = output quantiles (3 significant digits) chosen so that the violation rate (ρ < 0) over the N runs is in
  [5 %, 50 %] (specs outside are discarded). Up to K = 4 distinct specs per system, drawn with a recorded seed.
* AT template block, operationalised by **output role** (speed / rpm / gear), not name: `G[0,b](speed < c)` (AT1),
  `G[0,b](rpm < c)` (AT2) and `G[0,b](rpm < c1) -> G[0,b2](speed < c2)` (AT6a/b/c and the AT6abc conjuncts) are refused.

### 2.2 Predicates and roles
* One label target per atomic predicate. Role (`laya_labels.py`): implication antecedent atoms = `preserve`,
  consequent atoms and the atom of a plain `G`/`F` spec = `violate`. Assigned upstream from the parsed spec.
* Target: the **temporal atomic margin** of the predicate (robustness of its temporal sub-formula at t = 0,
  e.g. `min_[a,b](c − y)`), **larger = condition better met, not re-oriented by role**. No whole-spec perspective.
* Margins and robustness are label targets only; they never enter a Laya input (`questions.py` renders spec text,
  signal names and windows only).

### 2.3 Cell scores → questions (user's `laya_labels.py`)
* Cells: input signal × window (whole, halves, quarters, eighths = 15) × statistic (max, min, mean, slope) from the
  existing PCHIP feature extractor (`v4_features.map_features`, 0.1 s grid) → features `[300, signals, 15, 4]`.
* Rank correlation (Spearman via unit-norm centred ranks) of each cell with the margin; null = 200 permutations of the
  margin ranks; per-cell cutoff = 95 % quantile of |null|; weight = max(0, |r| − cutoff). BLAS limited to 1 thread.
* Q1 P(signal) ∝ Σ weights over windows and statistics. Q3/Q4/Q5 P(location | signal, scale 2/4/8) ∝ per-location
  score (weights summed over statistics). Q6 P(statistic | signal) ∝ Σ over windows. All-zero vector → uniform.
* **[change 1] Q2** P(scale | signal): per scale n ∈ {1,2,4,8} the **mean** of the n per-location scores, then
  normalised across the four scales (original file: raw sum, which favours fine scales by construction).
* **[change 2] Q7** (direction): asked **only for cells whose weight > 0**; options exactly `['lower', 'higher']` =
  direction of change of the original atomic margin when the cell feature increases (sign of r), one-hot.
  No 'no effect' option. Training rows and evaluation prompts use the same renderer (`questions.render_question`,
  `render_eval_q7`).
* **[change 3]** All weights 0 for a predicate: Q1–Q6 keep uniform labels, Q7 is omitted entirely.
* **[change 4, user decision 2026-11-22 22:22 PST, after labels batch 1]** Q7 cap: per atomic predicate at most
  **8** Q7 cells, the ones with the highest positive weights (`laya_labels.q7_cells`, `Q7_CAP = 8`). Deterministic
  tie-break: equal weights ordered by feature-axis position (signal, window index 0..14, statistic max/min/mean/slope),
  lowest first; kept cells are emitted in feature-axis order. Q1–Q6 still use all weights. Reason: batch 1 had
  median 60 Q7 cells per predicate (85.5 % of all questions). Batch 1 is kept as recorded; the capped recomputation
  is `results/laya_ft/labels_batch1_cap8` (Q7 2 246 of 5 337 questions = 42.1 %).
* **Evaluation targets** (same date/decision): `experiments/laya_ft/laya_labels_eval.py` (`eval_labels`, own CLI),
  same definition, refuses `split == 'train'` and any confirmation spec/system (§1.1: AT6a, AT6abc, Track-C
  candidates, incl. `_thr`/`_ren`) before computing; output marked `purpose = 'eval'`, written only below an `eval*`
  directory and never below a training-data directory. `laya_labels.labels` keeps its train-only guard.
* Guards kept: 300 aligned unique run IDs, finite values, `split == 'train'` only, role ∈ {preserve, violate}.

### 2.4 Splits
* Split by system (never by row): train / calibration / held-out = 80 / 10 / 10 % of systems, seed recorded
  (synthetic: `label_batch.SPLIT_SEED` = 20261122 over the accepted corpus). Training targets: train split only
  (`laya_labels.labels`); calibration / held-out targets: `laya_labels_eval.eval_labels` (separate path, §2.3).
  Held-out systems are excluded from every training round of stage 1.
* Real systems (CC, LMCPS) and synthetic systems are reported separately in the held-out evaluation.

## 3. Open item recorded, not decided: CC vs Track C (see the integration report)
CC2/CC3/CCx are Track-C confirmation candidates and CC1/CC4/CC5 were used in v1/v2 with Laya/hint arms. If the CC
model enters training, every CC spec loses its value as a confirmation spec. User decision pending; until then the CC
model and all CC specs are on the block list by default.

## 5. Synthetic generator + input distribution — FROZEN (v2)

> **Change note, 2026-11-22 ~23:45 PST (user decisions 22:57 PST, after labels batch 1 and the brake-off diagnostic).**
> Generator v1 (exp-laya-ft-sim 642c988) → **v2**. Frozen from here; `experiments/tests/test_laya_ft_frozen.py`
> fails on any edit of the files below unless `FROZEN_GENERATOR.json` and `GENERATOR_VERSION` are bumped on purpose.
> 1. **PI cruise controller, two variants, both kept.** `masked` = the v1 plain integrator (winds up; the driver
>    throttle is truly overridden by `max(driver, command)`), kept as legitimate training cases. `antiwindup` =
>    back-calculation `dI/dt = ki·e + kb·(sat(u) − u)`, `kb = min(ki/kp, 10)` (Tt = Ti), built from Sum/Gain blocks
>    with fixed names. **Proportion: 50/50 by hash** — `crc32("pi_aw|<seed>")` even → antiwindup, odd → masked;
>    independent of every other draw, so masked and non-PI models are byte-identical to v1 and an antiwindup model
>    differs from its masked twin only by 3 added blocks. Decided as the neutral equal share (user: "produce both";
>    no proportion given). Realised: 79 / 168 PI candidates of seeds 0–499 (47 %); accepted corpus 69 antiwindup / 78 masked of 147 PI models; batch 1: 13 / 9 of 22.
> 2. **Brake sampling.** Exactly half of the 300 runs have the brake identically 0: **run indices 0–149**; runs
>    150–299 are sampled as before (brake 3 cp on [0,100] from the same Sobol design). The same for every model.
>    An odd/even assignment was tried first and rejected: Sobol index parity is tied to one coordinate
>    (|Spearman| 0.86 with a throttle feature), which would have leaked a fake throttle effect into the labels; the
>    first-half block has max |ρ| ≤ 0.08 over the 60 throttle features (20 design seeds checked; test added).
> 3. Corpus rebuilt with v2: `laya-ft-shared/sim_corpus500_v2` — same 382 / 500 accepted as v1, same system split.
> 4. Synthetic training specs re-drawn / thresholds re-tuned on the v2 trajectories with the unchanged §2.1 procedure
>    (5–50 % violation). AT / CC / confirmation specs untouched (none is used). Labels regenerated:
>    `results/laya_ft/labels_batch1_v2` (Q7 cap 8, train-only guard).

Frozen record `experiments/laya_ft/FROZEN_GENERATOR.json` — generator_version **v2**, combined sha256
`250b5330253767fb1ba7d6fabd5902cdaf9cfff5ade4c964de97af4902ef44ac`:
  `experiments/laya_ft/generator.py` sha256 `639db53b8ea858cea7be4e12e757e64c278777706aeb55930c1a24ce711f915e`
  `experiments/laya_ft/blocks.py` sha256 `1a300d2680350ce518ca373e0527d9f5a20977648d735e789e43250ac363ca10`
  `experiments/laya_ft/graph.py` sha256 `c79d23c147229a02abf68a24124c724eef95242c41f59dc7f5508184902b6c89`
  `experiments/laya_ft/structures.yaml` sha256 `0126a8d29fd0580ae6607933c93558d53ebb250478abe8b936c4344a54ed395d`
Input distribution: generator.design: 300 scrambled-Sobol runs (seed 31000+model seed), throttle 7 cp + brake 3 cp on [0,100], PCHIP, 50 s; brake identically 0 on run indices 0..149 (exactly 150/300), brake sampled as before on 150..299.

### 5.1 Change note 2026-11-22 23:30 PST — v2.1 (Simulink exporter fix only)

Python–Simulink parity on v2 failed on all 3 starter models. Root cause: the `.mdl` blocks did not declare
`Ports`; R2026b creates a MinMax with its default single input before applying `Inputs "2"`, so the line into port 2
was dropped (load warning "invalid Destination … DstPort") and `max(a,b)` silently became `max(a)`. That also gave
`e_safe = 0` → `speed_ratio = 0/0 = NaN`. Separately, `OutDataTypeStr "double"` is invalid for RelationalOperator in R2026b.
Fix (blocks.py / graph.py): every block emits `Ports [nin, nout]`; RelationalOperator drops `OutDataTypeStr`; the
Model sets `BooleanDataType off` (logical outputs are double, as in Python). Python `simulate`, rng draws and the input
design are unchanged: corpus `sim_corpus500_v2_1` scores identical to v2 (same 382 accepted), labels
`results/laya_ft/labels_batch1_v2_1/labels.jsonl.gz` byte-identical to `labels_batch1_v2`, NPZ identical; only
`model_file_sha256` in the leakage records changes. New frozen record: generator_version **v2.1**, combined sha256
`ae433889736c14eba6527800db6b9372cfe8355ae69fe135091d384bfac5caf1`
(generator.py `d76973738bcbc51fa99d5aae6eba28c003aebb5ffd32236cd562cab88e3bb25a`,
blocks.py `d02b9792c058f7cadb91a8131d91fe4b4dff6572e5071197981d7723539fcfcd`,
graph.py `08040a9b2077ccae70de76259cb33b57433e295de431dc11c4d1824b75017e48`, structures.yaml unchanged).
Parity v2.1: 72/72 PASS (first3 3/3; set = stratified 50 + 22 remaining batch models; all 50 batch-1 models covered),
worst max abs error 6.4e-12, tolerance 1e-6·max(1, max|y|) per output. Exclusions: none
(`results/laya_ft/parity_v2_1/label_exclusions.json`).
