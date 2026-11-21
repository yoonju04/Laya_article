# Experiment protocol — LLM-guided surrogate falsification on ARCH-COMP (Instance 1)

Status: **v1 FROZEN 2026-11-21 (PST), after the pilot (Phase 5) and before any main run.** The pilot was used only to check the
implementation (budget counting, replay, determinism, hint pipeline); nothing below was chosen to favour a method
after looking at pilot outcomes. Every later change must be added to §9 with date and reason, and results produced
under a changed protocol are labelled "post-hoc".

## 1. Hypothesis and claim unit
H: pre-simulation Laya hints computed from a mechanical digest of the model's source (Stateflow, lookup tables) +
the requirement + the candidate input, used as extra features of a lightweight surrogate (Bayesian ridge or GP),
reach a violation with fewer simulations than the same surrogate without hints and than established falsifiers,
under identical SUTs, input bounds, violation definition (ρ < 0), horizons, budgets and seed protocol.
Primary contrasts (decided now): O2 vs B1 (hint effect, GP), O1 vs B2 (hint effect, ridge), A2 vs A3 (real vs
permuted hints, same feature dimension), O1/O2 vs B3a/B3b/B4 (vs strong baselines). Losses are reported as losses.

## 2. SUTs
AT1, AT51, AT54, CC1, CC4; ARCH-COMP 2025 Table 2 formulas; Instance-1 parameterisation of Ψ-TaLiRo / LLM-Falsifier
(AT: throttle 7 cp [0,100], brake 3 cp [0,325], 50 s; CC: throttle 10, brake 10 cp [0,1], 100 s; evenly spaced
control points incl. end points; pchip; input table on the 0.05 s grid; model Inports untouched). Models:
Autotrans_shift.mdl / cars.mdl (sha256 = LLM-Falsifier's and Ψ-TaLiRo 2024's copies), imperial
sldemo_autotrans_data.mat (sha256 a6bc4b03…). Robustness: discrete-time STL on the 0.01 s grid (stl_arch.py);
falsified iff ρ < 0. B4 uses its own RTAMT dense monitor; its verdicts are replayed in our SUT (§6).

## 3. Methods (ids as in experiments/sf/runner.py)
B0 random over pool · B1 GP-LCB over pool (= A0) · B2 Bayesian ridge [x, x²] + Thompson over pool (= A4) ·
B3a TuRBO-1 (reference code, continuous) · B3b CMA-ES (pycma, popsize 12, σ0 0.3) · B4 LLM-Falsifier (LLMGB/MP4,
gpt-5-mini, reasoning high, history 10, outputs at control-point times, critical time) ·
O1 ridge + Laya (= A5) · O2 GP + Laya · A1 GP + deterministic code features · A2 GP + code features + Laya ·
A3 GP + code features + permuted Laya (fixed permutation per seed).
Shared: 12-point initial design = pool rows from np.random.default_rng(seed) (B3a/B3b start from the same 12
points), batch 12, LCB β = 2, features z-scored on the pool. Laya hints: 3 questions (QUESTIONS in laya_hints.py),
laya 0.4.17, laya-rl-agent, router 'multilingual', computed once per pool row before any simulation.

## 4. Budget and seeds (main)
Nested budget **192 simulations per campaign with checkpoints 24 / 48 / 96 / 192** (brief's suggestion; compared
with the literature: LLM-Falsifier 100, Ramezani et al. 1000, ARCH-COMP 1500 — our budgets are deliberately small,
the claim is small-budget efficiency). One campaign of 192 yields all four checkpoints (FR@B = first ρ < 0 at
index ≤ B). Stop at the first ρ < 0. Seeds 1–10 for all methods including B4. Every attempted simulation counts
(invalid ones and duplicates included); LLM calls/tokens and wall time are recorded, not converted into simulations.

### 4.1 Candidate domain (decided from the pool oracle, before any main run)
The post-hoc oracle pass over the fixed 1024-row Sobol pools (results/oracle/) found **0 falsifying rows for AT1
(pool min ρ = 4.48), AT51 (all 1024 rows ρ = 0.5), AT54 (1016 rows 0.5, 8 rows 1.5) and CC4 (0 rows)**; CC1 has 48.
Consequence, stated before the main run: on AT1/AT51/AT54/CC4 every pool-restricted method (B0, B1, B2, O1, O2,
A1–A5) has FR = 0 at every budget by construction, whatever its features. v1 keeps the brief's design (fixed pool
for all pool methods; continuous domain for B3a/B3b/B4) and reports this upper bound next to every pool result.
A continuous-candidate variant of O1/O2 (per-round local candidates around the incumbent, Laya hints computed for
them before simulation) would change the method and is **not** part of v1; it needs approval as protocol v2
(see report, Phase 6 options).
## 5. Metrics
Per (spec, method): FR (falsified/10, Wilson 95% CI); TTFF (simulations to first ρ < 0; non-falsified campaigns
censored at budget+1; median and mean over falsified); best ρ; invalid / duplicate counts; wall, sim and
acquisition seconds; LLM calls and tokens (B4) and one-time Laya calls/tokens/seconds (O*, A2, A3).
Paired per seed vs B1 and vs B2: wins/ties/losses on censored TTFF, mean difference with 95% percentile bootstrap CI
(10 000 resamples). With 10 seeds the CIs are wide; no p-value is used as a decision rule.
Laya hint accuracy (reported regardless of downstream outcome): Spearman ρ between each hint and true robustness
over the whole pool (oracle pass, §6), AUROC of h_violate for ρ < 0 where the pool contains violations.

## 6. Oracle and replay (never visible to any method)
- Pool oracle: every pool row simulated once per spec (results/oracle/). Used only to report whether the pool
  contains a falsifying row (upper bound for pool methods) and for hint accuracy.
- B4 replay: every B4 falsifying input re-simulated in our SUT; disagreements reported.

## 7. What is not claimed
FR at budget 100 is not compared with ARCH-COMP tools' FR at 1500 except as a labelled reference. AT51/AT54 are
not hard for the best ARCH tools (FReaK ≤ 9 mean sims). One code-digest format and one question set; no claim
that Laya "understands" the model.

## 8. Outputs
results/raw/<run>/<spec>/<method>_s<seed>.jsonl, results/raw/<run>/campaigns*.jsonl, results/summary.csv (+ paired),
results/figures/, research/final_experiment_report.md.

## 9. Changes after freezing
(none. §4 nested budgets and §4.1 were written before freezing, using the pool oracle only, not method outcomes.)
