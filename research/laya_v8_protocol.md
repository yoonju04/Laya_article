# Laya v8: relative margin-reduction reward for F1 — protocol (pre-registered)

Written and committed **before any v8 MATLAB simulation**. Builds on v7 (`research/laya_v7_results.md`, commit b521880).
After results are seen, the reward formula, constants, conditions, scoring and report rules do not change.
v5/v6/v7 documents and results are untouched; v8 writes only `research/laya_v8_*.md`, `experiments/laya_v8/`, `results/laya_v8/`.

Questions (`t502u`):
1. Does rewarding the *relative reduction of remaining margin* (`clip(Δρ / ρ_parent, 0, 1)`) find ARCH counterexamples more often or earlier than rewarding *improvement frequency* (`1` if `Δρ > 0` else `0`)?
2. Under the same new reward, is starting F1 from S1 (`REL-S1`) better than starting uniform (`REL-U`)?

## 1. Pre-run diagnostic on v7 EXP2 (320 candidates = 20 parents × 16)
Diagnostic only (`experiments/laya_v8/exp2_analysis.py`, `results/laya_v8/exp2_analysis.json`). Nothing from EXP2 feeds `REL-U` or `REL-S1`.

### 1(a) Parents with falsifying candidates (4 of 20)
S1 weights are normalised over the 16-candidate set per parent.

| Spec · parent | parent ρ | k falsifying | falsifying pedal · edit (S1 weight, child ρ) | uniform k/16 | summed S1 prob |
|---------------|----------|--------------|----------------------------------------------|--------------|----------------|
| AT6b s3 (init k=9) | 0.9991 | 5 | br s2l1 mean − (0.1864, −2.090); br s4l1 mean − (0.0945, −0.978); br s4l2 mean − (0.0937, −0.080); br s1l1 slope + (0.0677, −0.105); th s4l2 mean − (0.0133, −1.393) | 0.3125 | 0.4556 |
| AT6c s3 (init k=3) | 14.4652 | 1 | th s4l2 mean + (0.0099, −0.944) | 0.0625 | 0.0099 |
| AT6c s7 (init k=2) | 0.6717 | 4 | br s2l1 mean − (0.1876, −1.921); br s4l1 mean − (0.0981, −0.596); br s4l2 mean − (0.0940, −1.051); th s1l1 slope − (0.0089, −0.512) | 0.2500 | 0.3886 |
| AT6c s10 (init k=1) | 45.4793 | 1 | th s2l1 mean + (0.0195, −1.103) | 0.0625 | 0.0195 |

### 1(b) Per-parent pedal comparison across all 20 parents (8 throttle, 8 brake per parent)
Across the 20 parents:
- **Strictly different (`more_freq != largest`, no ties):** **8 / 20** (all 8 had `brake` more frequent, `throttle` largest).
- **Frequency tie (`throttle` frac == `brake` frac = 0.500):** **7 / 20** (in all 7, `throttle` had the largest best improvement: 10.72–46.58 vs `brake` 0.74–2.50).
- **Strictly agree (`more_freq == largest`):** **5 / 20** (4 both `brake`: AT6b s3, AT6c s1, s7, s8; 1 both `throttle`: AT6b s7).
- **Best-improvement ties:** **0 / 20**.
See `results/laya_v8/exp2_analysis.json` for all 20 per-parent rows (improving fraction, mean improvement including worsening, best improvement per pedal).

## 2. Verification of v7 code and fixed v8 reward
Verified in `experiments/laya_v7/router_v7.py`:
- The parent reference is `info["parent_robustness"] = ev.y[pidx - 1]`, the actual edit parent (`parent_eval_idx`).
- Reward in v7 is `1` if `rc is not None and rc < info["parent_robustness"]` (i.e., `Δρ = ρ_parent - ρ_child > 0`), else `0`.
- `V8Router` with `reward_mode="count"` replays all 40 logged v7 `ADAPTU` / `ADAPTS1` campaigns identically (`tests/test_laya_v8.py::test_v8_count_replays_all_v7_adapt_campaigns`).

New relative margin-reduction reward (`compute_reward` in `experiments/laya_v8/router_v8.py`):
- Let `Δρ = ρ_parent - ρ_child` for valid simulations (`ρ_child` finite).
- If `ρ_child is None` (invalid run): reward = `0.0`.
- If `ρ_parent > 0`: reward = `clip(Δρ / ρ_parent, 0.0, 1.0)`.
- If `ρ_parent == 0`: reward = `1.0` if child falsifies (`violation` or `ρ_child < 0`), else `0.0`.
- Accumulated per campaign, per atom (`p0`, `p1`), per pedal `s ∈ {throttle, brake}`, reset each seed:
  `w_a(s) = 2 * p0_a(s) + sum_reward_a(s)`, `P_a(s) = 0.8 * w_a(s) / sum(w_a) + 0.2 * 0.5` (`W_PRIOR=2.0`, `EPS_UNIFORM=0.2` fixed).

### Interpretation / implementation edge cases fixed before running
1. **First non-zero vs zero observation trigger (`n_obs`):** In v7, `n_obs[pred]` increments on *every* simulated edit for `pred`, including `reward == 0`. For `REL-S1` (as in `ADAPT-S1`), after the first zero-reward edit on `pred`, `n_obs[pred] == 1` triggers `0.8 * p0 + 0.2 * uniform`, shifting 20% toward uniform; for `REL-U` (`p0` uniform) it remains `0.5`. Kept identical to v7 so ONLY the reward value (`1/0` vs ratio) varies.
2. **Terminal falsifying reward:** When an edit falsifies (`ρ_child < 0`), the campaign stops immediately (`M1.Falsified`). We still compute and log the terminal reward (`1.0`) in `.f1traj.jsonl`, though no subsequent edit occurs in that campaign. No edit parent can have `ρ_parent < 0`.
3. **Fallback & init points:** Neither the 12 initial points nor Sobol fallbacks update F1 (identical to v7).
4. **F6:** Off / unused (never sampled or updated; S1 table F6 rows are ignored as in v6/v7).
5. **Precision:** `f1()` uses exact `float64` probabilities for `_icdf`; `.f1traj.jsonl` logs `f1_before`/`f1_after` rounded to 6 decimals alongside exact `parent_rho`, `child_rho`, `drho`, `reward`, `violation`, and `scores`.

## 3. Conditions, common settings, and comparisons
- **New conditions (40 campaigns, max 4,000 sims):**
  - `RELU`: F1 starts uniform, F2–F5 from S1 table (`496c225c...`), F1 updated with `rel` reward.
  - `RELS1`: F1 starts from S1 table, F2–F5 from S1 table, F1 updated with `rel` reward.
- **Reused conditions:** `ADAPTU`, `ADAPTS1`, `FIXU1` (v7 EXP3), `U`, `L1` (v6), `A` (v5 seeds 1–10).
- **Specs & seeds:** `AT6b`, `AT6c` only; seeds 1–10. **AT6a, AT6abc and final-validation models are never run.**
- **Fixed mechanics:** Sobol 12 init (9100+seed), budget 100, stop at first `ρ < 0`, parent selection, `δ ~ U(0.1, 0.3)`, PCHIP, check/dedup/retry/fallback, RNG streams (9610/9620/9630/9640) identical to v7.
- **Comparisons:**
  - Main: `RELU vs ADAPTU`
  - Secondary: `RELS1 vs ADAPT-S1` and `RELS1 vs RELU`
  - Reference: `ADAPTS1 vs ADAPTU`, plus `U`, `A` (and `L1`, `FIXU1` in Table 1).

## 4. Scoring and report rules (`research/laya_v8_results.md`)
- **Table 1:** per spec (`AT6b`, `AT6c`, `pooled`), per condition: `succ/10`, `post-init succ/opp`, success-only TTFF mean/median, censored-at-101 TTFF mean/median, same-seed `faster/slower/tie` + exact two-sided sign-test `p` (ties excluded, exploratory), total sims and wall time.
- **Table 2 (reward divergence):** for `RELU vs ADAPTU`, `RELS1 vs ADAPTS1` (and `RELS1 vs RELU`), over shared post-init evaluations `13..min(N_x, N_y)`:
  - first `eval_idx` where executed pedals differed on the same seed (mean/median/min/max over diverging campaigns);
  - number of campaigns that never diverged;
  - fraction of shared post-init edit evals where pedals differed;
  - proposed (`a_f1_prob`, `b_attempts`) vs executed (`d_executed`) throttle share per condition.
  Explicitly distinguish "reward barely changed choices" vs "choices changed without gain".
- **Case study:** one real campaign pair where the two rewards diverged (preferring a pair with different outcome or TTFF; otherwise earliest diverging seed), traced as `parent → edit → reward → next pedal choice → outcome`.
- **Three one-sentence answers** to the 3 questions in `t502u`. Separate reward effect vs Laya contribution; label exploratory (2 dev specs, 10 seeds).

## 5. PC lane plan
3 MATLAB lanes (≤4 max, 7.3 GB free RAM):
- Lane 1: `AT6b` seeds `1..7` (`RELU`, `RELS1` per seed = 14 campaigns)
- Lane 2: `AT6b` seeds `8..10` + `AT6c` seeds `1..4` (14 campaigns)
- Lane 3: `AT6c` seeds `5..10` (12 campaigns)
