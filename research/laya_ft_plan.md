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

## 2. Label definition (from the user's proposal; mechanical, fixed now)

### 2.1 Specs from templates, reusing trajectories
* Per system: N = 512 random inputs (scrambled Sobol over the system's input box, seed recorded), simulated once
  (Python simulator for synthetic systems, Simulink for real ones); input and output trajectories stored.
* Specs are instantiated afterwards from templates on the stored trajectories (no extra simulation):
  `G[a,b] (y < c)`, `G[a,b] (y > c)`, `F[a,b] (y > c)`, `G[a,b] (y1 < c1) -> G[a2,b2] (y2 < c2)`,
  `G[a,b] (y1 < c1) -> F[a2,b2] (y2 > c2)`; y over the system's outputs; windows from the same 15-cell grid on [0,T];
  thresholds c = output quantiles chosen so that the violation rate over the N runs is in [5 %, 50 %] (specs outside are
  discarded). Up to K = 4 specs per system, drawn with a recorded seed. Spec templates that equal (template hash) an
  AT/confirmation spec template are allowed only with a different number of operands or different operators — exact
  AT template forms `G[0,a](y1<c1) -> G[0,b](y2<c2)` with AT signal roles are blocked (§1.1).

### 2.2 Perspectives and roles (fixes the keep/break flaw)
* One perspective per atomic condition, as in v4 (§3.1 of the v4 brief), plus its **role**: in `A -> B`, atoms of A are
  `keep` (a violation needs A to hold), atoms of B are `break`; in a plain `G`/`F` spec the atom is `break`.
* Perspective target: `z_p(run)` = robustness of the atom's temporal sub-formula (e.g. ρ(G[a,b] y<c)) on that run,
  oriented so that "good for falsification" is LOW: `z_p = ρ_atom` for `break`, `z_p = −ρ_atom` for `keep`.
  Additionally `z_spec` = spec robustness (one extra whole-spec perspective).

### 2.3 Cell statistics → answer probabilities (fixes the independence flaw)
* Cells: input signal s × window w (15-window grid on [0,T]) × filter f ∈ {max, min, mean, slope}, computed on the
  input signals exactly as `v4_features.py` (PCHIP / ZOH as the system defines, 0.1 s grid).
* Relationship per cell and perspective: `r_c = Spearman(feature_c, z_p)` over the N runs; strength `a_c = |r_c|`,
  direction `sign(r_c)` (negative = increasing the feature helps falsify). Reliability: 200 bootstrap resamples;
  cells whose 95 % CI of `a_c` includes 0 get `a_c = 0`.
* Probabilities with a fixed temperature τ = 0.1 (fixed now, not tuned):
  `P(s) ∝ Σ_{w,f} exp(a_{s,w,f}/τ)`, `P(w | s) ∝ Σ_f exp(a_{s,w,f}/τ)`, `P(f | s, w) ∝ exp(a_{s,w,f}/τ)`;
  direction label `P(increase helps | s,w,f)` from sign and strength: `σ(−r_c/τ)`.
  So signal-conditional window/filter questions are trained (not P(sig)·P(win)·P(filt)).
* A perspective whose max `a_c` < 0.2 (no input effect) is labelled with a uniform distribution and flagged
  `uninformative` (kept at a fixed 10 % share of rows, so the model can learn "no preference").
* Question wording/format and how many conditional questions fit in one row = owned by the encoding worker; labels
  are stored per (perspective, s, w, f) so any question layout can be rendered from them.

### 2.4 Splits
* Split by system (never by row): train / calibration / held-out = 80 / 10 / 10 % of systems, seed recorded.
  Held-out systems are excluded from every training round of stage 1.
* Real systems (CC, LMCPS) and synthetic systems are reported separately in the held-out evaluation.

## 3. Open item recorded, not decided: CC vs Track C (see the integration report)
CC2/CC3/CCx are Track-C confirmation candidates and CC1/CC4/CC5 were used in v1/v2 with Laya/hint arms. If the CC
model enters training, every CC spec loses its value as a confirmation spec. User decision pending; until then the CC
model and all CC specs are on the block list by default.
