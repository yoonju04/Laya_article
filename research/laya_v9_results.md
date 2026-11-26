# Laya v9 results: Stage-1 oracle upper-bound (`OR-BEST`) vs GP (`A`) and uniform (`U`)

Exploratory upper-bound diagnostic on development specs `AT6b` and `AT6c`, seeds `1–10` (`20` campaigns), built on `1bb0c16`. Protocol (`research/laya_v9_protocol.md`), `OR-BEST` runner (`experiments/laya_v9/oracle_v9.py`), scorer (`experiments/laya_v9/score_v9.py`), and unit tests (`tests/test_laya_v9.py`) were committed locally in **`677c501`** before any MATLAB run; PC campaigns stamped `source_commit` **`677c501`**. `AT6a`, `AT6abc`, and reserved final-confirmation models were not run. `A` (v5) and `U` (v6) logs are reused. Stage 2 (`OR-PEDAL`, `OR-WITHIN`) was **not** run (`t504u`); only its re-estimated cost is reported below.

---

## 1. Stage-1 performance table (`OR-BEST` vs reused `A` and `U`)

Budget = `100` evaluations (`12` common Sobol init + up to `88` edit steps), stopping at first `ρ < 0`, `TTFF = 101` if censored. Post-init opportunities = `9` per spec (`AT6b s7` falsifies at eval `3` and `AT6c s3` at eval `10` during init). Sign tests are exact two-sided, ties excluded, exploratory.

| Spec | Cond | succ/10 | post-init succ/opp | TTFF succ mean / med | TTFF cens. mean / med | budget sims | oracle sims |
|------|------|---------|--------------------|----------------------|-----------------------|-------------|-------------|
| AT6b | **OR-BEST** | **10/10** | **9/9** | **28.3 / 27.0** | **28.3 / 27.0** | 283 | 2,726 |
| AT6b | A (GP, reused) | 5/10 | 4/9 | 44.4 / 46.0 | 72.7 / 94.5 | 722 | — |
| AT6b | U (uniform, reused) | 5/10 | 4/9 | 47.0 / 52.0 | 74.0 / 93.5 | 735 | — |
| AT6c | **OR-BEST** | **10/10** | **9/9** | **24.5 / 26.0** | **24.5 / 26.0** | 245 | 2,006 |
| AT6c | A (GP, reused) | 9/10 | 8/9 | 52.89 / 51.0 | 57.7 / 53.5 | 576 | — |
| AT6c | U (uniform, reused) | 6/10 | 5/9 | 65.5 / 86.5 | 79.7 / 92.0 | 793 | — |
| **pooled** | **OR-BEST** | **20/20** | **18/18** | **26.4 / 27.0** | **26.4 / 27.0** | **528** | **4,732** |
| pooled | A (GP, reused) | 14/20 | 12/18 | 49.86 / 48.5 | 65.2 / 65.5 | 1,298 | — |
| pooled | U (uniform, reused) | 11/20 | 9/18 | 57.09 / 65.0 | 76.85 / 92.0 | 1,528 | — |

Same-seed paired TTFF comparisons (`faster / slower / tie`, two-sided sign-test `p`):

| Comparison | AT6b | AT6c | pooled |
|------------|------|------|--------|
| **OR-BEST vs A (GP)** | 8 / 0 / 2, **p = 0.0078** | 8 / 1 / 1, **p = 0.0391** | **16 / 1 / 3, p = 0.0003** |
| **OR-BEST vs U (uniform)** | 9 / 0 / 1, **p = 0.0039** | 9 / 0 / 1, **p = 0.0039** | **18 / 0 / 2, p < 0.0001** (0.0000) |

Per-seed TTFF (`OR-BEST` / `A` / `U`):
- **AT6b:** `OR-BEST` 50,37,15,27,38,25,3,37,24,27 · `A` 70,88,15,101,101,46,3,101,101,101 · `U` 101,101,52,101,101,29,3,86,65,101
- **AT6c:** `OR-BEST` 31,33,10,29,27,49,13,25,14,14 · `A` 45,101,10,86,93,43,31,51,61,56 · `U` 101,101,10,101,87,101,26,86,92,92

(Only `AT6c seed 6` was slower than `A`: `49` vs `43`; init seeds `AT6b s7` (`3`) and `AT6c s3` (`10`) and `AT6b s3` (`15` vs `A`'s `15`) tied.)

---

## 2. Mechanical Section-6 verdict

Applying Section 6 of `research/laya_v9_protocol.md` mechanically (`score_v9.py::stage1_verdict`):
- Same-seed sign test `OR-BEST` vs `A`: **16 faster / 1 slower / 3 ties**, **`p = 0.0003 < 0.05`**.
- Successes: `succ(OR-BEST) = 20/20 ≥ succ(A) + 3 = 17/20` (`20 ≥ 17`).
- **Verdict: `"upper_bound_gt_gp"` (`상한 > GP`).**

**Interpretation (protocol Section 1 & 8):** Single-edit routing within this exact 16-candidate menu and v6 parent rule *is* structurally strong enough to beat GP alone on both dev specs (`20/20` vs `14/20`). Thus the failure of v6–v8 routers (`4–9/20`, below `U`'s `11/20`) is a **routing/selection failure**, not a hard ceiling of the single-edit operator or 16-candidate menu. Because these are 10 dev seeds on `AT6b`/`AT6c`, this remains exploratory and requires held-out models for any confirmation claim.

---

## 3. Oracle cost, MATLAB time, and Stage-2 cost re-estimate (Stage 2 not run)

- **Oracle simulations (out-of-budget):** **4,732** (`AT6b`: 2,726; `AT6c`: 2,006; max per campaign `590` on `AT6b s1`, well under the `1,500` cap; `0` cap-exceeded; `0` invalid budget runs; `0` Sobol fallbacks).
- **In-budget init simulations:** `229` (`AT6b`: 111; `AT6c`: 118). **Total MATLAB simulations:** `4,732 + 229 = 4,961`.
- **MATLAB time (PST, 3 lanes):**
  - `oracle_sim_s` sum: **3,115.66 s** (`51.9 min`; `AT6b` `1,633.71 s`, `AT6c` `1,481.95 s`, `0.658 s/oracle-sim`).
  - Calendar span on PC (`lane.log`): `13:09:28–14:18:03` (`68.6 min`), which includes an approximately **44-min PC sleep/disconnect gap** (`~13:16–14:00`) inflated into `init_sim_s` / `wall_s` of the three in-flight campaigns (`AT6b s1`, `AT6b s8`, `AT6c s5`, sum of all campaign `wall_s` = `11,730.79 s`). Across the **17 non-sleep campaigns** (`3,697` MATLAB sims), active wall time was `3,161.4 s` = **`0.855 s/sim`**.

### Re-estimated Stage-2 cost (`OR-PEDAL` + `OR-WITHIN`, NOT run)
- **Step structure:** `OR-PEDAL` simulates `16` oracle candidates per edit step (same menu cost as `OR-BEST`, then picks uniformly within the winning pedal's `8` candidates); `OR-WITHIN` picks pedal `0.5/0.5` first, then simulates only that pedal's `8` candidates (`8` oracle sims/step).
- **Simulation bounds (20 campaigns each):**
  - If `OR-PEDAL` and `OR-WITHIN` needed as few steps as `OR-BEST` (`299` edit steps): `4,784 + 2,392 = 7,176` oracle sims (`+ ~480` init sims = `7,656` MATLAB sims).
  - Realistic mid-range (between `OR-BEST`'s `299` steps and `U`'s `1,299` steps, say `~500–900` edit steps each): **~12,000–21,600 oracle sims** (`8,000–14,400` for `OR-PEDAL` + `4,000–7,200` for `OR-WITHIN`).
  - Hard worst-case (all `18` post-init campaigns exhaust budget `88` steps; `AT6b s7` and `AT6c s3` stop in init): `18 × 88 × (16 + 8) = 38,016` oracle sims (`42,240` under protocol's `20 × 88 × 24` formula).
- **Wall-time estimate on 3 MATLAB lanes:**
  - At active non-sleep rate (`0.855 s/sim`): `OR-BEST`-step lower bound **0.61 h**, realistic mid-range **~1.0–1.8 h**, hard 18-campaign worst-case **3.0 h** (`3.4 h` at `20 × 88`).
  - (If scaled mechanically by the sleep-inflated `wall_s/sim = 2.365 s/sim` in `scores.json`: `1.68 h` min to `9.35 h` worst-case.)

---

## 4. Diagnostics (`OR-BEST` across 299 chosen edit steps)

| Scope | edit steps | selected pedal = throttle | best cand. = throttle | `Δρ` mean / med (overall) | `Δρ > 0` frac | mean `Δρ` throttle / brake |
|-------|------------|---------------------------|------------------------|---------------------------|---------------|----------------------------|
| AT6b | 172 | **82.0%** (141 / 172) | 82.0% | 160.76 / 5.92 | 100.0% | 195.73 / 1.75 |
| AT6c | 127 | **62.2%** (79 / 127) | 62.2% | 169.02 / 12.46 | 94.5% | 270.42 / 2.14 |
| **pooled** | **299** | **73.6%** (220 / 299) | **73.6%** | **164.27 / 10.45** | **97.7%** | **222.55 / 1.98** |

Note: In `OR-BEST`, selected pedal and best-candidate pedal are identical by definition (`73.6%` throttle overall, vs `S1`'s ~10–13% throttle). On the rare brake-best steps (`26.4%`), mean `Δρ` is tiny (`1.98`), typically finishing off a low-`ρ` parent (`ρ < 5`) or nudging `p1` speed downward when `p0` is safe; throttle edits drive the large reductions (`mean Δρ = 222.55`) on high-`ρ` parents.

---

## 5. Traced cases

- **Traced success — `AT6c` seed 7 (earliest post-init falsification, `TTFF = 13`, 1 edit step):**
  - Parent = init `eval 3`, `ρ = 0.672` (`p0 = 158.74`, `p1 = 0.672`).
  - Step `eval 13` (`δ = 0.219`, `16/16` valid menu; menu range `−5.058` to `855.68`): `OR-BEST` chose candidate `9` (`brake`, `scale 2`, `loc 1`, `[0, 25] s`, `mean`, `−1`), beating throttle's best (`2.184`).
  - Child: `p0 = 33.53` (preserve intact), `p1 = −5.058` (violated), **`ρ = −5.058`** (falsified; `Δρ = 5.730`).
- **Traced failure — 0/20 campaign failures:** Every one of the `20` campaigns falsified within `50` evaluations (`AT6b s1` max `TTFF = 50`; `AT6c s6` max `TTFF = 49`). To show where even the 16-menu oracle struggles locally:
  - In **`AT6c` seed 6 (`TTFF = 49`, the only campaign with `Δρ ≤ 0` steps, 6 of them)**, at `eval 25` from parent `eval 14` (`p0 = −1.170`, `p1 = 2.447`, `ρ = 2.447`, `δ = 0.254`, `16/16` valid), *all 16* menu candidates worsened `ρ`. `OR-BEST` picked the least-bad candidate (`cand 11`, `brake s4l1 mean −1`) giving `p0 = −11.167`, `p1 = 1.680`, **`ρ = 11.167`** (`Δρ = −8.720`; throttle's best was `11.257`). The campaign still recovered via another branch (`eval 12 → 16 → 28 → 37 → 49`) and falsified at `eval 49` (`throttle s1l1 slope −1`, `0.794 → −0.528`).
  - (The longest campaign overall, **`AT6b` seed 1 (`TTFF = 50`)**, also falsified in 4 ancestor hops: `eval 1` `ρ=571.95` → `eval 14` (`throttle s2l1 mean −1`, `5.06`) → `eval 30` (`brake s2l1 mean −1`, `3.43`) → `eval 43` (`throttle s1l1 slope −1`, `0.265`) → `eval 50` (`brake s2l1 mean −1`, **`−0.172`**).)

---

## 6. Commits & paths (local only, no push)

- Pre-MATLAB protocol, runner, scorer, tests: commit **`677c501`** (`research/laya_v9_protocol.md`, `experiments/laya_v9/`, `tests/test_laya_v9.py`).
- Raw logs (`20` campaigns): `results/laya_v9/lane{1,2,3}/` (`*.jsonl`, `*.oracle.jsonl`, `*.traces.npz`, `*.done`, `campaigns.jsonl`, `lane.log`).
- Summary tables & traces: `results/laya_v9/scores.json`, `results/laya_v9/trace_cases.json`.
- Report: `research/laya_v9_results.md`.
