# Pilot report (Phase 5): LLM-guided surrogate falsification on ARCH-COMP Instance 1

Status 2026-11-21 (PST): Phases 1–5 done; protocol v1 frozen (research/experiment_protocol.md). **Phase 6 (main)
has not been run.** Every number below is measured in this pilot (budget 48 = 12 initial + 3 × 12, seeds 1–3)
unless it is marked "reference" (published) or "exploratory" (not pre-declared). The pilot has 3 seeds, so it
checks the implementation. It is not evidence for or against the hypothesis.

## 1. Hypothesis
Laya hints (pre-simulation, computed from a mechanical code digest + requirement + candidate) added to a
Ridge or GP surrogate find violations with fewer simulations than established falsifiers under identical budgets.

## 2. What was built (experiments/)
- `sf/arch.py`, `matlab/arch_sim_i1.m`: ARCH-COMP Instance-1 SUT, parameterised like Ψ-TaLiRo / LLM-Falsifier.
  `simulate(u) -> {robustness, violation, status, sim_s, error}`. A failed simulation is marked invalid and never counts as a falsification.
- `sf/methods.py`, `sf/runner.py`: B0 random, B1 GP-LCB, B2 Bayesian ridge [x,x²] with Thompson sampling, B3a TuRBO-1
  (reference code), B3b CMA-ES, O1 ridge+Laya, O2 GP+Laya, A1 GP+code features, A2 GP+code features+Laya,
  A3 = A2 with permuted Laya. All methods share the evaluator, the budget accounting, the 12-point initial design and the seeds.
- B4 = original LLM-Falsifier code (@8a8ba19) + `llmfals_sf.patch` (reads the key from the env and logs each evaluation),
  paper main setting (LLMGB/MP4, gpt-5-mini, reasoning high). `sf/import_llmfals.py` replays every B4 input in our SUT.
- `sf/laya_hints.py` (Laya 0.4.17, laya-rl-agent), `sf/code_digest.py`, `sf/code_features.py`, `sf/pool.py`,
  `sf/pool_oracle.py`, `sf/hint_accuracy.py`, `sf/summarize.py`, `sf/figures.py`, `tests/check_arch_sut.py`.

## 3. Correctness tests (Phase 4), all passed
| check | result |
|---|---|
| determinism (same input twice, 5 specs) | identical ρ |
| Instance-1 vs verified Instance-2 harness, constant inputs (15 cases) | max abs Δρ = 0.0 |
| AT physics | throttle 0 → 5.3 mph max; throttle 100 → gears 1–4, 120 mph at 19.91 s |
| our SUT vs LLM-Falsifier's own sim + RTAMT dense | AT1 full throttle −0.21327149261522038 in both, bit-identical |
| replay of all 196 B4 evaluations (10 finished campaigns) in our SUT | 0 verdict disagreements; AT/CC1 max abs Δρ 0.0, CC4 0.042 (dense vs discrete time) |
| deterministic replay of the harness (synthetic SUT, labelled SYNTHETIC) | B0–B3b re-runs identical |
| budget counting | every attempted sim counted; duplicates flagged (B4: 2–6 per hard campaign); 0 invalid sims in the pilot |

## 4. Pilot results (measured; FR = falsified/campaigns, TTFF median, '>48' = censored)
| spec | B0 | B1 GP | B2 ridge | B3a TuRBO | B3b CMA-ES | B4 LLM-Falsifier | O1 ridge+Laya | O2 GP+Laya | A1 | A2 | A3 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| AT1 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | **3/3, TTFF 1** | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| AT51 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/2 (s3 running) | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| AT54 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/1 (s1, s3 running) | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| CC1 | 3/3, 17 | 3/3, 13 | 3/3, 14 | 3/3, 13 | 3/3, 15 | **3/3, TTFF 1** | (hints pending) | | 3/3, 13 | | |
| CC4 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/1 (s1, s3 running) | 0/3 | 0/3 | 0/3 | (running) | (running) |

Best ρ (median over seeds): AT1 ranges 4.14 (TuRBO) to 12.15 (random); the pool methods B1/O2/A1/A2/A3 all reach 4.481,
which is the pool minimum, and O1 reaches 6.50. AT51/AT54: every method stays at 0.5. CC4: B4 0.186 (one seed);
the other methods 1.71–1.80. O1 seed 1 reached the CC4 pool minimum, 1.664; O1/O2 medians are 1.709/1.730
(not in summary.csv yet). CC1 seed 1: every method that uses the shared initial design falsifies at index 2
(a falsifying row is in the initial design).
Exploratory (not pre-declared): simulations needed to reach the AT1 pool minimum 4.481. O2 needed 17/27/25,
B1 29/25/25, A1 26/25/25, A2 26/25/25, A3 29/25/37. O1 reached it in only 1 of 3 seeds (35), B2 in 2 of 3 (39, 32).
Cost per campaign: non-LLM methods 11–62 s wall time, acquisition < 1.3 s. B4 on the hard specs took 4012–4633 s
wall time per 48-sim campaign (≈ 85 s per LLM call) and ≈ $0.75–0.90 (≈ 540k tokens). On easy specs B4 took 1 call and
< $0.004. Laya hints are a one-time cost per spec: 1024 rows × 3 questions, 21–53 min on the box.

## 5. Key findings that change Phase 6 (all measured)
1. **The fixed 1024-row Sobol pool has no falsifying row** for AT1 (minimum ρ 4.48), AT51 (all 1024 rows at ρ 0.5),
   AT54 (1016 rows at 0.5, 8 at 1.5) and CC4 (minimum 1.66). Only CC1 has falsifying rows (48). So on 4 of 5 specs every
   pool-restricted method, ours included, has FR = 0 at every budget by construction.
2. **Laya hints carry almost no information.** Spearman correlation between hint and true ρ over the pool:
   AT1 −0.010 / −0.007 / −0.088 (h_violate / h_switch / h_guard), AT54 −0.007 / −0.018 / −0.051, CC4 +0.071 / +0.028 / +0.027
   (the sign for CC4 is the wrong one). AT51 is undefined because ρ is constant. Hint std is 0.0003–0.016 on a [0,1] scale.
   AT51 and AT54 hints correlate 0.98–1.00 row by row, so Laya does not react to the requirement. Correlation with any
   single input is |r| ≤ 0.14. By contrast, the deterministic code features (A1) correlate −0.51 to −0.55 with AT1 ρ.
   On AT the state hits the 1024-token limit (1319–1372 tokens) and the digest tail is cut; the candidate text is kept.
   On CC nothing is truncated.
3. **AT5x robustness is a plateau at 0.5**, so robustness-guided search gets no gradient. This matches the LLM-Falsifier
   paper's explanation of its 0/10. B4 also stays at 0.5 in every AT5x evaluation so far.
4. B4 solves AT1 and CC1 in its first call (it proposes constant extreme inputs). The best non-LLM methods do not
   solve AT1 within 48.

## 6. Phase 6 compute estimate (protocol v1: budget 192 with checkpoints 24/48/96/192, seeds 1–10)
- Non-LLM methods (10 methods × 5 specs × 10 seeds = 500 campaigns, at most 192 sims each, ≈ 0.8–1.3 s per sim with
  5 parallel MATLAB lanes): ≈ 27 h serial, **≈ 5.5–7 h on 5 lanes**. No API cost.
- B4 at 192: the hard specs cost ≈ 192 × 85 s ≈ 4.5 h per campaign. 30 campaigns ≈ 136 h serial, **≈ 34 h on 4 lanes, ≈ $105**
  (gpt-5-mini high, ≈ $0.0185 per call). B4 at 96 would take ≈ 17 h and ≈ $53.
- Laya: already computed for all 5 pools (CC1 finishing). A v2 continuous-candidate variant would need new Laya calls per
  round: ≈ 3 s per candidate on the box.

## 7. Limitations
3 seeds; budget 48; the pool covers only part of the space (finding 1); one digest format and one question set;
B4 uses RTAMT dense time while we use discrete time (no verdict differed in replay); GLLMPro (Paper B) was not run.
