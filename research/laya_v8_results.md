# Laya v8 results: relative margin-reduction reward for F1 (exploratory diagnostic)

Exploratory diagnostic on already-used development specs (`AT6b`, `AT6c`) and 10 seeds (`1–10`), built on v7 commit `b521880`. Protocol, EXP2 pre-run analysis, router/runner/scorer, and unit tests were committed locally in **`76864a5`** before any MATLAB run; PC campaigns stamped `source_commit` **`76864a5`**. Reward formula (`clip(Δρ / ρ_parent, 0, 1)`), constants (`W_PRIOR=2.0`, `EPS_UNIFORM=0.2`), conditions, and scoring were not changed after seeing results. S1 table sha256 `496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43` (F6 off/unused). `AT6a`, `AT6abc`, and reserved final-confirmation models were not run. 0 invalid runs across all 40 new campaigns; 1 Sobol fallback (`AT6b RELU seed 6`).

`ADAPT-U`, `ADAPT-S1`, `FIX-U1` (v7 EXP3), `U`, `L1` (v6), and `A` (v5 seeds 1–10) are reused without re-running (`V8Router` with `reward_mode="count"` replays all 40 v7 `ADAPT-*` logs identically).

---

## 1. Pre-run diagnostic on v7 EXP2 (320 candidates = 20 parents × 16)

### (a) Parents with falsifying candidates (4 / 20)
S1 probabilities are normalised within each parent's 16-candidate set (`results/laya_v8/exp2_analysis.json`).

| Spec · parent | parent ρ | k fals. | falsifying pedal · edit (S1 weight, child ρ) | uniform k/16 | summed S1 prob |
|---------------|----------|---------|----------------------------------------------|--------------|----------------|
| AT6b s3 (init k=9) | 0.9991 | 5 | br s2l1 mean − (0.1864, −2.090); br s4l1 mean − (0.0945, −0.978); br s4l2 mean − (0.0937, −0.080); br s1l1 slope + (0.0677, −0.105); th s4l2 mean − (0.0133, −1.393) | 0.3125 | 0.4556 |
| AT6c s3 (init k=3) | 14.4652 | 1 | th s4l2 mean + (0.0099, −0.944) | 0.0625 | 0.0099 |
| AT6c s7 (init k=2) | 0.6717 | 4 | br s2l1 mean − (0.1876, −1.921); br s4l1 mean − (0.0981, −0.596); br s4l2 mean − (0.0940, −1.051); th s1l1 slope − (0.0089, −0.512) | 0.2500 | 0.3886 |
| AT6c s10 (init k=1) | 45.4793 | 1 | th s2l1 mean + (0.0195, −1.103) | 0.0625 | 0.0195 |

### (b) Improving frequency vs improvement magnitude across all 20 parents
- **Strictly different (`more_freq != largest`, no ties):** **8 / 20** parents (all 8: `brake` improved more often, `throttle` gave the largest `Δρ`).
- **Frequency ties (`throttle` frac == `brake` frac = 0.500):** **7 / 20** parents (in all 7, `throttle` gave the largest `Δρ`: 10.72–46.58 vs `brake` 0.74–2.50).
- **Agree (`more_freq == largest`):** **5 / 20** (4 both `brake`: AT6b s3, AT6c s1/s7/s8; 1 both `throttle`: AT6b s7). **Best-improvement ties:** **0 / 20**.
- Throttle had negative mean `Δρ` on 13/20 parents (large `p0` RPM regressions on bad edits) yet the single largest improvement on 16/20 parents.

---

## 2. Table 1 — Falsification performance, sims, and wall time

TTFF is censored at `101`. Post-init opportunities = `9` per spec (`AT6b s7` falsifies at eval 3 and `AT6c s3` at eval 10 during the common 12-point Sobol init). `wall_s` is sum of campaign wall seconds across runs.

| Spec | Cond | succ/10 | post-init succ/opp | TTFF succ mean / med | TTFF cens. mean / med | sims | wall_s |
|------|------|---------|--------------------|----------------------|-----------------------|------|--------|
| AT6b | RELU (new) | 3/10 | 2/9 | 34.33 / 48.0 | 81.0 / 101.0 | 803 | 559.93 |
| AT6b | ADAPTU (reused) | 4/10 | 3/9 | 46.25 / 50.0 | 79.1 / 101.0 | 785 | 565.11 |
| AT6b | RELS1 (new) | 3/10 | 2/9 | 23.33 / 19.0 | 77.7 / 101.0 | 770 | 390.16 |
| AT6b | ADAPTS1 (reused) | 3/10 | 2/9 | 24.67 / 23.0 | 78.1 / 101.0 | 774 | 520.31 |
| AT6b | FIXU1 (reused) | 4/10 | 3/9 | 41.75 / 35.5 | 77.3 / 101.0 | 767 | 539.17 |
| AT6b | L1 (reused) | 2/10 | 1/9 | 11.0 / 11.0 | 83.0 / 101.0 | 822 | 863.03 |
| AT6b | U (ref, reused) | 5/10 | 4/9 | 47.0 / 52.0 | 74.0 / 93.5 | 735 | 817.93 |
| AT6b | A (ref, reused) | 5/10 | 4/9 | 44.4 / 46.0 | 72.7 / 94.5 | 722 | 4337.99 |
| AT6c | RELU (new) | 5/10 | 4/9 | 48.0 / 48.0 | 74.5 / 97.5 | 740 | 447.51 |
| AT6c | ADAPTU (reused) | 5/10 | 4/9 | 40.4 / 48.0 | 70.7 / 78.5 | 702 | 535.74 |
| AT6c | RELS1 (new) | 5/10 | 4/9 | 44.0 / 35.0 | 72.5 / 99.0 | 720 | 332.66 |
| AT6c | ADAPTS1 (reused) | 4/10 | 3/9 | 45.0 / 36.5 | 78.6 / 101.0 | 780 | 563.68 |
| AT6c | FIXU1 (reused) | 5/10 | 4/9 | 45.4 / 48.0 | 73.2 / 91.0 | 727 | 517.22 |
| AT6c | L1 (reused) | 2/10 | 1/9 | 17.5 / 17.5 | 84.3 / 101.0 | 835 | 708.64 |
| AT6c | U (ref, reused) | 6/10 | 5/9 | 65.5 / 86.5 | 79.7 / 92.0 | 793 | 721.97 |
| AT6c | A (ref, reused) | 9/10 | 8/9 | 52.89 / 51.0 | 57.7 / 53.5 | 576 | 10332.56 |
| pooled | RELU | 8/20 | 6/18 | 42.88 / 48.0 | 77.75 / 101.0 | 1543 | 1007.44 |
| pooled | ADAPTU | 9/20 | 7/18 | 43.0 / 48.0 | 74.9 / 101.0 | 1487 | 1100.85 |
| pooled | RELS1 | 8/20 | 6/18 | 36.25 / 32.5 | 75.1 / 101.0 | 1490 | 722.82 |
| pooled | ADAPTS1 | 7/20 | 5/18 | 36.29 / 25.0 | 78.35 / 101.0 | 1554 | 1083.99 |
| pooled | FIXU1 | 9/20 | 7/18 | 43.78 / 48.0 | 75.25 / 101.0 | 1494 | 1056.38 |
| pooled | L1 | 4/20 | 2/18 | 14.25 / 14.5 | 83.65 / 101.0 | 1657 | 1571.67 |
| pooled | U (ref) | 11/20 | 9/18 | 57.09 / 65.0 | 76.85 / 92.0 | 1528 | 1539.90 |
| pooled | A (ref) | 14/20 | 12/18 | 49.86 / 48.5 | 65.2 / 65.5 | 1298 | 14670.55 |

Same-seed TTFF comparisons (`faster / slower / tie`, exact two-sided sign-test `p`, ties excluded, exploratory):

| Comparison | AT6b | AT6c | pooled |
|------------|------|------|--------|
| **RELU vs ADAPTU (main)** | 0 / 1 / 9, p=1.0 | 0 / 1 / 9, p=1.0 | **0 / 2 / 18, p=0.50** |
| **RELS1 vs ADAPTS1 (sec.)** | 1 / 0 / 9, p=1.0 | 1 / 1 / 8, p=1.0 | **2 / 1 / 17, p=1.0** |
| **RELS1 vs RELU (sec.)** | 1 / 0 / 9, p=1.0 | 3 / 2 / 5, p=1.0 | **4 / 2 / 14, p=0.6875** |
| ADAPTS1 vs ADAPTU (ref) | 1 / 1 / 8, p=1.0 | 2 / 2 / 6, p=1.0 | 3 / 3 / 14, p=1.0 |

Per-seed TTFF (`101` = censored; init falsifications in italics):
- **AT6b:** `ADAPTU` 48,101,52,101,101,101,*3*,101,101,82 · `RELU` 48,101,52,101,101,101,*3*,101,101,101 · `ADAPTS1` 48,101,23,101,101,101,*3*,101,101,101 · `RELS1` 48,101,19,101,101,101,*3*,101,101,101
- **AT6c:** `ADAPTU` 48,56,*10*,101,101,101,33,101,101,55 · `RELU` 48,94,*10*,101,101,101,33,101,101,55 · `ADAPTS1` 48,101,*10*,101,101,101,25,101,97,101 · `RELS1` 48,101,*10*,101,35,101,30,101,97,101

---

## 3. Table 2 — Did the reward change actual pedal choices?

Divergence is measured across shared post-init evaluations (`eval_idx = 13 .. min(N_X, N_Y)`). Throttle share is reported at three stages: `F1 prop.` (mean F1 proposal probability across executed edits), `proposed` (all sampled edit attempts), and `executed` (simulated edits).

| Comparison | Spec | first div. eval (mean / med [min–max]) | never diverged | diff. edit evals | F1 prop. throttle (X vs Y) | proposed throttle (X vs Y) | executed throttle (X vs Y) |
|------------|------|----------------------------------------|----------------|------------------|----------------------------|----------------------------|----------------------------|
| **RELU vs ADAPTU** | AT6b | 25.0 / 27.0 [17–36] | 1/10 (s7 init) | 143 / 673 (21.2%) | 0.553 vs 0.362 | 0.545 vs 0.341 | 0.556 vs 0.358 |
| **RELU vs ADAPTU** | AT6c | 25.8 / 25.5 [17–42] | 2/10 (s1, s3) | 108 / 584 (18.5%) | 0.537 vs 0.394 | 0.524 vs 0.382 | 0.534 vs 0.401 |
| **RELU vs ADAPTU** | **pooled** | **25.4 / 27.0 [17–42]** | **3/20** | **251 / 1257 (20.0%)** | **0.546 vs 0.377** | **0.535 vs 0.360** | **0.545 vs 0.378** |
| **RELS1 vs ADAPTS1** | AT6b | 33.0 / 30.0 [19–65] | 1/10 (s7 init) | 72 / 659 (10.9%) | 0.258 vs 0.175 | 0.275 vs 0.173 | 0.281 vs 0.183 |
| **RELS1 vs ADAPTS1** | AT6c | 34.9 / 30.0 [22–66] | 1/10 (s3 init) | 54 / 597 (9.0%) | 0.237 vs 0.197 | 0.249 vs 0.195 | 0.254 vs 0.205 |
| **RELS1 vs ADAPTS1** | **pooled** | **33.9 / 30.0 [19–66]** | **2/20** | **126 / 1256 (10.0%)** | **0.248 vs 0.186** | **0.263 vs 0.184** | **0.268 vs 0.194** |
| RELS1 vs RELU | pooled | 13.6 / 13.5 [13–15] | 2/20 (s7, s3) | 352 / 1209 (29.1%) | 0.248 vs 0.546 | 0.263 vs 0.535 | 0.268 vs 0.545 |

**Diagnosis ("choices changed, no gain"):** The ratio reward **did** substantially alter pedal choices — it is *not* a case of "reward barely changed choices." Every non-init campaign under `RELS1 vs ADAPTS1` (18/18) and 17/18 under `RELU vs ADAPTU` diverged (only `AT6c s1`, which falsified at eval 48, stayed identical), shifting executed throttle share up by **+16.8 percentage points** (`37.8% → 54.5%`) from uniform start and **+7.4 pp** (`19.4% → 26.8%`) from S1 start. Yet falsification did not improve (`0/2/18` for `RELU vs ADAPTU`, `2/1/17` for `RELS1 vs ADAPTS1`).

---

## 4. Separate judgment: reward effect vs Laya's contribution

- **Reward effect (`RELU` vs `ADAPTU`, `RELS1` vs `ADAPTS1`):** Ratio reward succeeded in doing what count reward could not — it stopped rewarding tiny `Δρ/ρ` brake nudges (~0.01) and rewarded large `Δρ/ρ` throttle jumps (0.2–0.9), pushing `RELU` throttle share above 50%. However, under S1's `F2–F5` edit parameters, executed throttle edits improve overall `ρ` only **12.8%** (`92/716` in `RELU`) vs **42.0%** (`251/597`) for brake, pulling step-2 (intended atom margin move) and step-3 (`Δρ > 0`) funnel rates down (`ADAPTU` 44.2%/32.7% → `RELU` 35.3%/26.1%; `ADAPTS1` 54.7%/36.8% → `RELS1` 49.6%/33.5%). Raising throttle frequency alone without better `F2–F5` selection did not yield more counterexamples.
- **Laya's contribution (`RELS1` vs `RELU`, `RELS1` vs `U`/`A`):** Under the same ratio reward, starting from S1 (`RELS1`) matched `RELU` in total successes (**8/20** vs **8/20**, post-init **6/18** vs **6/18**; same-seed `4 faster / 2 slower / 14 ties, p=0.6875`) with slightly shorter TTFF (`36.25` vs `42.88` on successes; higher step-2/3 funnel `49.6%/33.5%` vs `35.3%/26.1%` because S1's strong brake prior cushioned the throttle shift). However, both `RELU` and `RELS1` (`8/20`) still trailed plain uniform `U` (`11/20`) and GP `A` (`14/20`) on these 10 dev seeds — so S1's `F1` prior and `F2–F5` edit policy still do not beat uniform search.

---

## 5. Real diverging case: `AT6b` seed 10 (`REL-U` censored at 101 vs `ADAPT-U` falsified at 82)

- **Setup (shared evals 1–21):** Both start with identical Sobol 12 init and identical edits up to eval 21.
- **Reward divergence on `p1` (evals 15–21) and `p0` (evals 19–24):**
  - On `p1`: three small brake improvements (`eval 15`: `340.07 → 337.57`, `Δρ=2.50`; `eval 16`: `582.92 → 575.37`, `Δρ=7.55`; `eval 18`: `35.17 → 34.91`, `Δρ=0.26`) earned ratio rewards `0.0074`, `0.0129`, `0.0073` (sum `0.028`) under `REL-U` vs `1.0` each (sum `3.0`) under `ADAPT-U`; two large throttle improvements (`eval 17`: `221.63 → 42.44`, `Δρ=179.19`, ratio `0.8085`; `eval 21`: `221.63 → 77.19`, `Δρ=144.43`, ratio `0.6517`) pushed `REL-U`'s `p1` `P(throttle)` to **0.664** vs `ADAPT-U`'s **0.443**. At **eval 22** (parent `eval 2`, `ρ=35.17`, `p1`), `REL-U` switched to `throttle` (`ρ=35.17`, `reward=0`) while `ADAPT-U` stayed on `brake` (`ρ=35.27`).
  - Crucially on `p0`: `eval 19` (`brake`, `340.07 → 336.33`, ratio `0.0110`) and two tiny `throttle` improvements (`eval 20` and `eval 24`, both `582.92 → 582.83`, `Δρ=0.09`) earned `1.0` each under `ADAPT-U` (lifting `p0` `P(throttle)` to **0.580**) but only `0.00015` each under `REL-U` (leaving `p0` `P(throttle)` at **0.498**).
- **Decisive split and outcome (eval 25 → 82):** At **eval 25** (parent `eval 18`, `ρ=34.91`, `p0`), `ADAPT-U` selected **`throttle`** and dropped `ρ` to **11.90**, opening the low-`ρ` branch that falsified at **eval 82** (`parent 69`, `ρ=5.556`, `p0 throttle s4l1 max +`, `δ=0.174` → **`ρ = −1.181`**). `REL-U` instead selected **`brake`** (`ρ=36.27`), missed that branch, and exhausted the 100-eval budget (best `ρ=1.071` at eval 93).
*(Note: under S1 start on `AT6c seed 5`, the opposite happened at eval 35: `RELS1`'s higher `p1` throttle mass triggered a retry onto `p0 throttle` and falsified at eval 35 (`ρ=−1.687`) where `ADAPTS1` ran to budget 100.)*

---

## 6. Three one-sentence answers (`t502u`)

1. **Ratio vs count reward:** No — replacing count reward with relative margin-reduction reward shifted pedal choices substantially toward throttle (`+16.8 pp` from uniform start, `+7.4 pp` from S1 start) but yielded no gain in counterexamples (`REL-U` 8/20 vs `ADAPT-U` 9/20, `0/2/18`, `p=0.50`; `REL-S1` 8/20 vs `ADAPT-S1` 7/20, `2/1/17`, `p=1.0`).
2. **S1 vs uniform under ratio reward:** Starting from S1 matched uniform in total counterexamples (`REL-S1` 8/20 vs `REL-U` 8/20, post-init 6/18 each) with slightly faster TTFF (`4 faster / 2 slower / 14 ties`, `p=0.6875`, success mean `36.25` vs `42.88`), which is inconclusive on 10 dev seeds and leaves both below uniform `U` (`11/20`) and GP `A` (`14/20`).
3. **Real case:** On `AT6b` seed 10, tiny `0.09`-margin `p0` throttle improvements (`582.92 → 582.83`) earned count reward `1.0` each in `ADAPT-U` vs `0.00015` in `REL-U` (`P(throttle)=0.580` vs `0.498`), causing `ADAPT-U` at eval 25 (`parent 18`, `ρ=34.91`) to pick `p0 throttle` (`ρ → 11.90`, falsifying at eval 82 with `ρ=−1.181`) while `REL-U` picked `p0 brake` (`ρ=36.27`) and timed out at budget 100 (`best ρ=1.071`).

---

## 7. Cost, wall time, caveats, commit hashes & paths

- **New MATLAB simulations:** **3,033** across 40 campaigns (`REL-U`: 1,543; `REL-S1`: 1,490; cap 4,000), `0` invalid, `1` Sobol fallback (`AT6b RELU s6`).
- **Reused simulations (not re-run):** `ADAPTU` 1,487 + `ADAPTS1` 1,554 + `FIXU1` 1,494 + `L1` 1,657 + `U` 1,528 + `A` 1,298 = **9,018**.
- **PC MATLAB wall time (PST, 3 lanes):** `12:09:13–12:20:31` (**11.3 min** calendar; sum of campaign `wall_s` = **1,730.3 s**, `sim_s` = **1,703.1 s**).
- **Exploratory caveats:** Only 2 already-used dev specs (`AT6b`, `AT6c`) and 10 seeds (`1–10`); all sign-test `p ≥ 0.50` with 14–18/20 ties; `W_PRIOR=2.0` and `EPS_UNIFORM=0.2` fixed; results apply only to this direct-edit router with `F2–F5` held at `S1`.
- **Commits & paths:**
  - Protocol, EXP2 analysis, code, tests (pre-MATLAB): commit **`76864a5`** (`research/laya_v8_protocol.md`, `experiments/laya_v8/`, `tests/test_laya_v8.py`, `results/laya_v8/exp2_analysis.json`).
  - Raw logs (40 campaigns): `results/laya_v8/lane{1,2,3}/` (`*.jsonl`, `*.edits.jsonl`, `*.f1traj.jsonl`, `*.traces.npz`, `*.done`, `campaigns.jsonl`, `lane.log`).
  - Summary tables & traces: `results/laya_v8/scores.json`, `results/laya_v8/trace_cases.json`.
  - Report: `research/laya_v8_results.md`.
