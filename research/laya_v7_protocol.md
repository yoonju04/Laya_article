# Laya v7: three follow-up diagnostics of why S1 direct-edit failed: protocol (pre-registered)

Written and committed **before any v7 simulation**. Builds on v6 (commit 227a206, `research/laya_v6_direct_edit_results.md`).
After results are seen, none of the following change: the mix ratio, the candidate sets, the update rule, the parent rule,
the classification thresholds, the report rules. All three experiments are run regardless of earlier results.
v5/v6 documents and results are untouched; v7 writes only `research/laya_v7_*.md`, `experiments/laya_v7/`, `results/laya_v7/`.

Questions: (1) pedal-selection bias, (2) ability to make/choose good edits, (3) ability to change strategy from outcomes.

## Common settings
- Specs AT6b, AT6c only; seeds 1–10. **AT6a, AT6abc and final-confirmation models are never run** (runners refuse them).
- 12 initial points (methods_v2.init_design, Sobol 9100+seed, common to every condition), budget 100, stop at first ρ<0.
- Parent selection, edit size δ~U(0.1,0.3), PCHIP input encoding, effectiveness check (≥1 % of range, intended
  direction), duplicate rejection, ≤5 attempts then Sobol fallback (9640+seed), and every RNG stream (9610/9620/9630/9640)
  are exactly v6 (`experiments/laya_v6/direct_edit.py`). Same u6 uniforms ⇒ common random numbers across conditions.
- Slots are built sequentially right before each simulation (bases still refreshed once per round of 12, as v6). For a
  non-adaptive F1 this is identical to v6; verified: the v7 loop with F1=S1 reproduces all 20 logged v6 L1 campaigns
  exactly (`tests/test_laya_v7.py::test_v7_s1_replays_every_v6_l1_campaign`).
- "Laya probabilities" = the existing S1 table `results/laya_v6/direct_edit/tables/s1_arch_table.jsonl`
  (sha256 496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43). F6 off. No new training, no new Laya inference.
- Reused, not re-run: U, L0, L1 (v6 logs), A (v5 seeds 1–10 logs).
- Independence: no robustness/simulation result enters Laya, an LLM, or any table. Single stated exception: in EXP3 the
  within-campaign improvement indicator updates **F1 only** (never Laya prompts, never F2–F5).
- Max new sims: 8,000 for EXP1+EXP3 (80 campaigns × 100), EXP2 counted separately (≤320 candidate sims + the initial points
  v6 never simulated for AT6b s7 [9] and AT6c s3 [2] = 11 parent-identification sims, reported separately).
- PC: ≤3 MATLAB lanes (RAM), `.venv-bench` interpreter read-only, skip-on-`.done` resume.

## EXP1 MIX-F1 (20 new campaigns)
- Condition MIXF1 = L1 with only F1 replaced: P_F1 = 0.5·P_S1 + 0.5·uniform (per atom). F2–F5 and the condition/atom
  draw as L1. Mix ratio 0.5 only.
- Main comparison MIXF1 vs L1; secondary MIXF1 vs U.
- Pedal-ratio funnel (throttle share), per spec and pooled: (a) F1 proposal probability (mean over conditions);
  (b) all sampled edit attempts; (c) attempts passing the effectiveness check; (d) attempts passing check + dedup = executed
  edits; plus fallback count. The stage where throttle share first moves by >5 points from the previous stage is reported
  as the divergence stage, with rejection reasons by pedal.

## EXP2 same-parent candidate diagnostic (not an upper bound, not an answer table)
- Parent rule: per spec/seed, among the 12 initial points the valid, non-falsified (ρ≥0) one with the lowest overall ρ;
  ties → earliest. 10 parents per spec. Initial-point results reused from the v6 U logs (`results/laya_v7/exp2_init_rows.json`);
  missing ones (AT6b s7, AT6c s3, where v6 stopped early) are simulated first in-run.
- Candidate set (16 per parent): signals {throttle, brake} × directions {+1 raise, −1 lower} × cells
  C1 (scale 2, loc 1, [0,25] s, mean), C2 (scale 4, loc 1, [0,12.5], mean), C3 (scale 4, loc 2, [12.5,25], mean),
  C4 (scale 1, [0,50], slope). Each candidate is identified by signal, scale, location, window, statistic, direction and,
  for both atoms (p0 preserve, p1 violate), its S1 weight contribution and its atom-margin change.
  One δ per parent (SeedSequence([9720, seed]) U(0.1,0.3)) shared by all 16; v5/v6 apply_edit/check_edit.
  - uneditable (check fails, incl. saturation): recorded, not simulated, no replacement;
  - duplicate input of an earlier candidate: not simulated, merged (its S1 weight added to the earlier one);
  - fewer than 16 distinct valid: no refill.
- Before any candidate of a parent is simulated, `{spec}_s{seed}.plan.json` is written with candidates, S1 weights and one
  real probabilistic S1 draw (SeedSequence([9730, spec_idx, seed]), not argmax). Plans for the 18 parents determinable now are
  committed in `results/laya_v7/exp2_plans_precommitted.json`.
- S1 weight(e) = Σ_atoms 0.5·P(sig)·P(scale|sig)·P(loc|sig,scale)·P(stat|sig)·P(dir) (dir by role as v5/v6), normalised
  over distinct valid candidates. Uniform expectation = plain mean over distinct valid candidates.
- Per candidate: parent ρ, candidate ρ, improvement = ρ(parent)−ρ(candidate), atom margins, off-window input change
  (max/mean |Δ| of the edited signal outside the window on the PCHIP table), falsified.
- Per parent: any improving (improvement>0), any falsifying, best improvement, S1-weighted expected improvement, uniform
  expected improvement, the S1 draw's improvement. Classification:
  - **A** improving candidate exists and S1 mass on improving candidates < n_improving/n_valid ("a good candidate existed but S1 gave it low probability");
  - **B** improving exists and S1 mass ≥ that uniform share;
  - **C** no improving candidate.
- EXP2 cost is counted separately; EXP2 outputs are never read by EXP3 code (tested).

## EXP3 adaptive router (60 new campaigns)
- ADAPTU: F1 starts uniform, F2–F5 S1, F1 updated. ADAPTS1: F1 starts S1, F2–F5 S1, F1 updated. FIXU1: F1 uniform,
  F2–F5 S1, no update. L1 (reused) is the fixed control for ADAPTS1.
- Update: counts per campaign, per atom (p0/p1), per pedal; reset each seed. After each simulated edit, improvement=1 iff
  ρ_child < ρ_parent (invalid run → 0), credited to the edited pedal of the edited atom only.
  w(s) = 2·p0(s) + count(s); P(s) = 0.8·w/Σw + 0.2·uniform. Until an atom has its first observation its F1 = p0 (the initial
  F1); afterwards the formula applies. Fallback and initial points never update. 2 and 0.2 are fixed constants.
  Higher/lower role mapping unchanged.
- Logged per simulated edit (`.f1traj.jsonl`): atom, pedal, improved, improvement magnitude, cumulative best ρ, F1 before
  and after, counts, per-atom observation counts.
- Comparisons: ADAPTS1 vs ADAPTU; ADAPTS1 vs L1; ADAPTU vs FIXU1.

## Scoring and report (`research/laya_v7_results.md`)
- First table, per condition per spec: successes/10; successes after the 12 common initial points / opportunities (seeds not
  falsified during init); success-only TTFF mean/median; TTFF censored at 101 mean/median; same-seed faster/slower/tie vs the
  stated comparator with exact two-sided sign test p (ties excluded; exploratory, no multiplicity correction). Conditions:
  U, L0, L1, A (reused), MIXF1, ADAPTU, ADAPTS1, FIXU1.
- One sentence each for the three questions.
- Traces: success = v7 post-init falsification with the smallest TTFF (ties: AT6b, lower seed, order MIXF1, ADAPTU,
  ADAPTS1, FIXU1); failure = lowest-seed censored campaign of the same condition and spec, traced through its
  largest-improvement edit. Each: parent → edit → atom margins → overall ρ.
- Limits of 10 dev seeds stated; actual vs reused sim counts and wall time (EXP2 separate); commit hashes and paths.

## Lanes (PC)
EXP1: L1 AT6b s1–7 | L2 AT6b s8–10 + AT6c s1–4 | L3 AT6c s5–10. EXP2: AT6b and AT6c on two lanes. EXP3: same seed split,
all three conditions per seed. EXP1 finishes before EXP2 starts; EXP2 before EXP3.
