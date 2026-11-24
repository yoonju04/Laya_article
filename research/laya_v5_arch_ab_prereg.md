# S1 hints in GP candidate generation: first counterexample, A vs B. PRE-REGISTRATION (user t473u)

Written and committed on 2026-11-23, **before any ARCH A/B campaign has run** and before any S1 table exists for
ARCH questions. Boundary estimation is a separate, later experiment. Nothing here runs or opens AT6a / AT6abc
(refused in code: `arch_questions.conditions`, `runner_ab`).

## 0. Question
At the same simulation budget, does a GP whose candidate pool partly comes from S1 hints (families F1–F5) find a
FIRST counterexample more often and with fewer simulations than the same GP alone?

## 1. Input/output of the six S1 families
Question code. Training rows: `experiments/laya_ft/questions.py` (`goal`, `render_question`, `render_state_question`),
which questions and options exist: `laya_labels.py` (Q7 training cells = top-8 by simulation gold, `q7_cells`),
state: `build_rows.py` (`compact_header` + `encode.encode(rename="keep")`), family split: `laya_v5/s1_prepare.py`.
ARCH rows: `experiments/laya_v5/arch_questions.py` (same renderers, same header and encoder, ALL Q7 cells).

Inference output (`ft_eval.py`): one line per input row, same order:
`{"qid", "probabilities": {option: p}, "choice", "truncated"}`.

Probability-table row key: `(spec, predicate, qid)`. The qid alone (`p0.Q1` …) is not unique, because `p0` repeats
across specs and models. So spec/predicate are joined from the row's meta by row order (synthetic val:
`val_index.json` + `s1_merge`; ARCH: `ProbTable.from_predictions` asserts the qid matches row by row).

Where each piece of information appears ("state" = the model encoding with its `SPEC:` header line; "Q" = question text):

| Family | qid | model ID | spec | atomic condition | role | signal | window | statistic | options |
|---|---|---|---|---|---|---|---|---|---|
| F1 Q1 | `p.Q1` | no (encoding only) | state header | Q goal prefix | Q goal prefix ("needs it to hold/fail") | none (options) | none | none | input port names |
| F2 Q2 | `p.Q2.<sig>` | no | state | Q | Q | Q | none (scale = answer) | none | 1, 2, 4, 8 |
| F3 Q3/Q4/Q5 | `p.Q{3,4,5}.<sig>.<n>` | no | state | Q | Q | Q | scale n in Q; window = answer | none | window k = [a, b] s |
| F4 Q6 | `p.Q6.<sig>` | no | state | Q | Q | Q | **none (per signal only)** | answer | max, min, mean, slope |
| F5 Q7 | `p.Q7.<sig>.<n>.<loc>.<stat>` | no | state | Q | Q | Q | Q [a, b] s | Q | lower, higher |
| F6 state | `p.state_{braking,post_release,rank_braking}` | no | state | Q | Q | implicit ("driver throttle", "brake pedal") | none (brake state) | none | effect size / which pedal |

Robustness, margins, simulation results and gold never appear in state or Q. The model ID is never rendered: the
model is only "seen" through its encoding.

ARCH rows built: 938 (AT6b 268, AT6c 268, CC4 134, CC5 268). **0 truncated.** AT fits at encoding level 2 (state
≤ 945 tokens incl. header), CC at level 0 (≤ 869). Two port-name mappings are applied mechanically: STL names are
rewritten to the model's port names, as in training (AT rpm→RPM; CC y_i→Out_i), and the CC inputs are In1 = throttle,
In2 = brake (`results/laya_v5/arch_ab/arch_questions_build.json`, sha256 manifest).

Out of training distribution (flagged): CC has 10 + 10 control points over 100 s in [0,1], whereas training used
7 + 3 over 50 s. CC4/CC5 conditions are nested (relative intervals inside G/F). Port names In1/In2 carry no
throttle/brake meaning.

## 2. Where the v2 base-Laya hints enter the GP (compared separately, not part of A/B)
v2 arm O3_gp_laya = `("gp", "tpl", "laya")` (`runner_v2.build_arm`). Laya fills 10 generic templates. The filled
features are appended to the GP input (z-scored on a Sobol reference set). Laya importance over the hint list sets
an **ARD log-lengthscale prior** on those hint dimensions: N(log(1/√v_k), 1²), where v_k is the importance
normalised to mean 1 and clipped to [0.05, 20]. So the hints act at two stages: **features plus the GP kernel
prior**. They are not in the candidate generator and not in a ridge stage (the ridge arms use prior variances
instead). The B arm below is the opposite: S1 acts only in candidate generation, and the GP prior and features are
unchanged.

## 3. Q7 direction and the role of the condition (checked against the label code)
The label (`laya_labels._compute`, direction_target = atomic margin) is the sign of the rank correlation between the
feature and the **original atomic margin**. Larger margin means the condition is better met. The label is NOT
re-oriented by role (`specs.py`). "lower" = when the feature increases, the condition becomes less well met.
The role is only in the goal prefix: preserve = "a violation needs it to hold", violate = "needs it to fail".
A counterexample therefore wants: **violate → margin down; preserve → margin up.**
Rule: P(increase the feature) = P(lower) for violate conditions, P(higher) for preserve conditions. The direction is
sampled with that probability.
ARCH roles: AT6b/AT6c p0 `G[0,30](RPM<3000)` preserve, p1 `G[0,8|20](speed<50|65)` violate. CC4 p0 (whole formula)
violate. CC5 p0 `G[0,5](Out2-Out1>=9)` preserve, p1 `G[5,20](Out5-Out4>=9)` violate.

## 4. Router (`experiments/laya_v5/router_arch.py`; no training)
Per candidate: condition ~ uniform over the spec's conditions; a candidate only ever uses that condition's rows.
- Signal ~ F1 weights; scale ~ that signal's F2 weights (weights, never argmax).
- Scale 1 = full window, location 1, no position question. Scale 2/4/8 → that signal's Q3/Q4/Q5 table only.
- Statistic ~ that signal's F4 (Q6) weights. Q6 is per signal, so the same table is reused for every window and is
  logged as "per-signal (Q6)", not as a per-window prediction.
- Direction from that cell's F5 Q7 probabilities (§3). The Q7 question is constructed with `render_eval_q7`
  (identical text to training) and cached. All 120 Q7 cells per condition are in the table; the training-time
  top-8 selection is not used.
- F6: switch `use_f6`, **OFF** (on raises NotImplementedError). F6 probabilities are copied into the candidate log
  only and never enter any score. Later version, if switched on: apply only to throttle edits where the base
  trajectory's brake is actually in that state, and separate "brake zero from start" from "after press and release".

## 5. Editor: candidate → control points (real simulator inputs)
- **Base inputs:** the 4 best valid evaluated points (lowest robustness) at the start of the round, used
  round-robin.
- **Edit size:** δ ~ U(0.1, 0.3) per edit, in unit coordinates (= 10–30 % of the signal's physical range).
- **Edit rule:** one signal block only. "Influence knots" = control points whose time lies in the window, or the two
  knots bracketing it if none does.
  - mean: all influence knots ± δ.
  - max: up = raise the highest influence knot by δ; down = lower all of them by δ.
  - min: down = lower the lowest by δ; up = raise all of them by δ.
  - slope: knot nearest the window end ± δ/2, knot nearest the start ∓ δ/2.
  - Then clip to [0, 1].
- **Check:** the target statistic must move in the intended direction by ≥ 1 % of the signal's range (slope: per
  window length). It is measured on the FINAL simulator input (`arch.input_table`: clip → PCHIP → 0.05 s).
  Otherwise the edit is logged as "no_effective_change". An exact duplicate is logged as "duplicate".
- **Resample:** up to 5 attempts per slot. If all fail, the slot is filled with the next set-aside regular
  candidate.
- **Check on real ARCH inputs** (`edit_direction_check.json`): bases = the 36 v2 initial-design points (seeds 1–3)
  plus 4 corners; 40 bases × 2 signals × 15 windows × 4 statistics × 2 directions = 9,600 edits per spec at δ = 0.2.
  - On Sobol bases, 98.3–99.7 % of edits are effective for AT; for CC, 93.5–93.8 % (max/min) and 99.6–100 %
    (mean/slope).
  - Failures are saturation at the bounds (expected at corners), plus 5 AT slope edits that moved the wrong way. The
    check catches all of them.
  - The sign from `input_table` agrees with the label feature extractor (`v4_features`) in 9,600 / 9,600 cases per
    spec.
  - Example: AT first-half mean throttle 46.73 → 66.95 (up) / 26.52 (down).

## 6. Arms (matched)
- **A = B1_gp:** `methods_v2.run_v2(model="gp", identity features, no prior)`, the unchanged v2-final code path.
- **B = B1_gp_s1edit:** `experiments/sf/methods_s1.run_s1arm`. The regular pool of size N (`methods_v2.candidates`)
  is built exactly as in A. Then round(0.25·N) regular candidates chosen uniformly at random
  (rng 9500 + 1000·seed + round) are set aside as the fill reserve and replaced by S1 edit candidates. The pool size
  stays N, and the same `select_gp` picks (Matern-5/2 ARD, LCB β = 2, Kriging-believer batch of 12). S1 is not in
  the GP prior or features. F6 off.
- **Matched:** specs, input representation (`arch` control points, PCHIP), per-seed initial design
  (`init_design`, 12 Sobol), the regular candidate RNG streams, total pool size, budget, batch, the stopping rule
  (stop at the first ρ < 0; every attempt and duplicate counts), and the evaluator. B never reviews more candidates
  than A.
- **Test:** with MIX = 0, B reproduces A exactly (`tests/test_laya_v5_router_arch.py::test_mix0_identical_to_arm_A`).

## 7. Pre-registered settings
| item | value |
|---|---|
| mix ratio | 0.25 of the pool (≈ 122–125 of ≈ 490–500 candidates per round) |
| base inputs | 4 best valid points so far, round-robin |
| edit size | δ ~ U(0.1, 0.3) unit (per edit, from the round rng) |
| effective-change threshold | 1 % of physical range (slope: per window length), on the final input table |
| resample | ≤ 5 attempts per slot, then regular fill |
| condition choice | uniform over the spec's atomic conditions |
| F6 | off (logged only) |
| specs (main) | AT6b, AT6c, CC4, CC5 (= v2-final main specs; no AT6a/AT6abc, no Track-C/confirmation specs) |
| seeds / repetitions | 1–30 per spec and arm (240 campaigns) |
| budget | 100 simulations (12 initial + 12 per round); stop at first falsification |
| table | S1 checkpoints (`ckpt_F1`…`ckpt_F5`, plus F6 logged) on the 938 ARCH rows above; table source must be "S1" (`runner_ab` refuses others except `--dev` into `dev_*`) |
| pilot | AT6b and CC5, seeds 31–33 (outside the main seeds), arms A and B. Plus a determinism check: arm A seed 1 on AT6b and CC5 must reproduce v2_main B1_gp (same x sequence and outcome). |

**Pilot targets:**
- Plumbing runs without error.
- In B, fewer than 20 % of S1 slots are filled with regular candidates.
- Edit time is under 1 s per round.
- The A replay is identical.

The pilot may only lead to bug fixes, which are logged. Any change of a setting above needs a new
pre-registration commit before the main run. Pilot campaigns are not part of the main analysis.

## 8. Metrics and decision (first counterexample only)
Per spec and arm:
- falsification rate FR = falsified / 30 (Wilson 95 % CI);
- sims to first falsification TTFF per seed (right-censored at 101);
- paired by seed: B < A, B > A, ties.

**Primary:**
- pooled over the 4 specs, the two-sided sign test on seed pairs (ties dropped) for TTFF;
- per-spec FR difference.

**"S1 helps"** is claimed only if both hold:
- the pooled sign test has p < 0.05 with B better;
- no spec has FR(B) below FR(A) by ≥ 3/30.

Exploratory (not used to decide):
- the source of the falsifying point (S1 edit or regular);
- the share of GP picks taken from S1 edits;
- the edit failure log;
- per condition and role.

The existing v2 O3_gp_laya (`results/raw/v2_main`, same specs, seeds 1–30, budget 100) is reported side by side but
is **not** part of the A/B test: it was run earlier and its hints act through features plus the GP prior.

## 9. Cost and runtime estimate (no measurement of A/B yet)
- **S1 inference on the 938 ARCH rows:** 6 checkpoint loads plus about 0.1 s per row on the PC GPU, about 5 min in
  total. Local GPU only, no API cost. The tables are computed once per spec, so there is no per-candidate Laya call.
- **Router and editor:** about 0.1 s per round (measured with placeholder tables).
- **Simulations:** ≤ 240 × 100 = 24,000 sims. From the v2_main B1_gp per-campaign wall times (AT6b 70 s, AT6c 58 s,
  CC4 117 s, CC5 27 s, mean over 30 seeds), arm A ≈ 30 × 272 s ≈ 2.3 h of lane time, and B about the same, so about
  4.5 h of lane time in total, ≈ 1.2–1.5 h wall on ≤ 4 PC MATLAB lanes.
- **Pilot:** about 12 campaigns plus 2 replays, about 15 min.

## 10. Not done / not allowed here
- No ARCH A/B campaign has run.
- No S1 inference on ARCH rows has run yet. It is a separate PC GPU step: inference only, ~5 min.
- Development used PLACEHOLDER tables only (labelled in code).
- Robustness and simulation results never enter Laya.
