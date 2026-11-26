# Laya v11 Results (AT6b / AT6c)

**Status as of 2026-11-25 19:15 PST:**
- **Part A (Offline JOINT edit scoring on v9 OR-BEST parents):** Complete.
- **Part B (Upper bound: best menu start + v9 OR-BEST oracle editing):** Complete.
- **Part C (Start-point experiment: `RAND-1`, `JOINT-1`, `JOINT-3`, `SOBOL-12`):** Complete (60 new campaigns + 20 verified `v6 U` `SOBOL-12` campaigns).
- **v9 Stage 2:** Remains **ON HOLD** (not run).
- **Forbidden specs/models:** Never touched (`AT6a`, `AT6abc`, final-confirmation models untouched).

---

## Part A — Base L0 JOINT Edit Scoring on v9 OR-BEST Parents (No MATLAB)

- **Pre-committed question & rule (`29ecc42`):**
  - State: `L4` model/spec encoding + `\nPARENT (delta=...): T ...; B ...` (1-decimal physical units; **0 `rho`/margins/outcomes**).
  - Question: `"From the current PARENT trajectory above, which candidate edit is most likely to violate the whole SPEC?"`
  - Order-symmetrized pairwise `choice` split-scoring with base `L0` (`convaiinnovations/laya/multilingual`).
  - Pre-committed verdict rule: `pooled mean top1 true rank <= 6.5 AND two-sided sign test p < 0.05 (Laya < uniform) => "JOINT edit routing useful"`, else `"JOINT edit routing not useful"`.
- **Tokenization & truncation audit (PC GPU, `chunk=64`):**
  - `299` parent steps (`172` `AT6b`, `127` `AT6c`; `272` with 16 valid candidates, `27` with 13–15), `70,260` ordered pairs.
  - `max_state=883`, `max_head=77/256`, `max_seq=961/1024`, **`n_truncated=0`**, **`n_option_collapsed=0`**, **`n_option_capped_48=0`**.
  - Scoring time: `1744.2s` GPU (`1817.7s` wall).

### Part A Summary Table

| Subset | Steps | Mean Top-1 True Rank | Median | Uniform Expected Rank | Sign Test `< unif / > unif / =` | Sign Test `p` (2-sided) | Sign Test vs `8.5` (`< / >`, `p`) | Top-1 Best Hits | Top-3 Contains Best | Mean `top1_rho - parent_rho` |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- | ---: | ---: | ---: |
| **Pooled (all)** | 299 | **7.5719** | 8.0 | 8.4130 | 150 / 148 / 1 | **0.953819** | 151 / 148 (`p=0.907945`) | 39 / 299 (13.04%) | 139 / 299 (46.49%) | +18.5949 |
| Pooled (`n_valid=16` only) | 272 | 7.6801 | 8.0 | 8.5000 | 137 / 135 / 0 | 0.951666 | 137 / 135 (`p=0.951666`) | 34 / 272 (12.50%) | 126 / 272 (46.32%) | +15.5224 |
| `AT6b` (all) | 172 | 8.0291 | 10.0 | 8.4244 | 75 / 97 / 0 | 0.109056 | 75 / 97 (`p=0.109056`) | 35 / 172 (20.35%) | 103 / 172 (59.88%) | +21.0247 |
| `AT6c` (all) | 127 | 6.9528 | 5.0 | 8.3976 | 75 / 51 / 1 | 0.040036 | 76 / 51 (`p=0.032790`) | 4 / 127 (3.15%) | 36 / 127 (28.35%) | +15.3043 |

- **Part A Verdict:** **`JOINT edit routing not useful`** (pooled mean `7.5719 > 6.5` and sign test `p = 0.9538 >= 0.05`).

---

## Part B — Upper Bound: Best Menu Candidate Start + v9 OR-BEST Editing (MATLAB)

- **Pre-committed rule (`29ecc42`, `9c3b16d`):**
  - Menus `m1..m5` reused verbatim from `v10` (`10101–10105`, `10201–10205`); `m6..m10` generated via identical `4x4` stratified rule with pre-fixed seeds (`10106–10110`, `10206–10210`) committed before any MATLAB sim.
  - `m6..m10` were scored by `L0` (`4d35c35`) **before** any MATLAB sim ran on `m6..m10`.
  - Start (`eval_idx=1`) = menu candidate with lowest actual `rho` (budget 1; `16` real menu sims per seed reported separately). Then `v9` `OR-BEST` oracle editing (`ROUND=12, N_BASES=4, DELTA=(0.1,0.3), E2.candidates, STREAM_TIE=9810`) up to budget 100.
  - Pre-committed verdict rule: **`median <= 5 => count-competitive (횟수 경쟁 가능)`**, else not.

### Part B Per-Seed Table

| Spec | Seed | Menu | Start CID | Start `rho` | Outcome | TTFF (Budget) | Real Menu Sims | Post-Start Oracle Sims | Total MATLAB Sims |
| --- | ---: | --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| AT6b | 1 | AT6b_m1 | C13 | 1.3585 | falsified | 2 | 16 | 16 | 32 |
| AT6b | 2 | AT6b_m2 | C07 | 1.8550 | falsified | 3 | 16 | 30 | 46 |
| AT6b | 3 | AT6b_m3 | C02 | -1.4730 | falsified | 1 | 16 | 0 | 16 |
| AT6b | 4 | AT6b_m4 | C08 | 3.1142 | falsified | 14 | 16 | 199 | 215 |
| AT6b | 5 | AT6b_m5 | C14 | 10.0341 | falsified | 17 | 16 | 256 | 272 |
| AT6b | 6 | AT6b_m6 | C04 | 7.4836 | falsified | 14 | 16 | 208 | 224 |
| AT6b | 7 | AT6b_m7 | C03 | 10.1145 | falsified | 38 | 16 | 566 | 582 |
| AT6b | 8 | AT6b_m8 | C00 | 8.2250 | falsified | 16 | 16 | 240 | 256 |
| AT6b | 9 | AT6b_m9 | C15 | -0.6090 | falsified | 1 | 16 | 0 | 16 |
| AT6b | 10 | AT6b_m10 | C00 | 0.0735 | falsified | 2 | 16 | 16 | 32 |
| AT6c | 1 | AT6c_m1 | C08 | 2.7433 | falsified | 2 | 16 | 16 | 32 |
| AT6c | 2 | AT6c_m2 | C14 | 20.5140 | falsified | 7 | 16 | 96 | 112 |
| AT6c | 3 | AT6c_m3 | C08 | 2.7044 | falsified | 2 | 16 | 16 | 32 |
| AT6c | 4 | AT6c_m4 | C03 | 28.1595 | falsified | 19 | 16 | 288 | 304 |
| AT6c | 5 | AT6c_m5 | C06 | -2.5741 | falsified | 1 | 16 | 0 | 16 |
| AT6c | 6 | AT6c_m6 | C10 | 12.5465 | falsified | 11 | 16 | 160 | 176 |
| AT6c | 7 | AT6c_m7 | C01 | 18.0994 | falsified | 3 | 16 | 32 | 48 |
| AT6c | 8 | AT6c_m8 | C12 | 4.1571 | falsified | 3 | 16 | 32 | 48 |
| AT6c | 9 | AT6c_m9 | C11 | -1.3225 | falsified | 1 | 16 | 0 | 16 |
| AT6c | 10 | AT6c_m10 | C07 | -12.6220 | falsified | 1 | 16 | 0 | 16 |

### Part B Summary

| Subset | Campaigns | Falsified | Start Falsified (`TTFF=1`) | Median TTFF | Mean TTFF | Min–Max | Real Menu Sims | Post-Start Oracle Sims | Total MATLAB Sims | Oracle Sim Time | Wall Time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Pooled** | 20 | 20 / 20 | 5 / 20 | **3.0** | **7.9** | 1–38 | 320 | 2,171 | 2,491 | 1,256.25s | 1,278.40s |
| `AT6b` | 10 | 10 / 10 | 2 / 10 | 8.5 | 10.8 | 1–38 | 160 | 1,531 | 1,691 | 864.82s | 879.42s |
| `AT6c` | 10 | 10 / 10 | 3 / 10 | 2.5 | 5.0 | 1–19 | 160 | 640 | 800 | 391.43s | 398.98s |

- **Part B Verdict:** **`count-competitive (횟수 경쟁 가능)`** (pooled median TTFF = **`3.0 <= 5`**).

---

## Part C — Start-Point Experiment (`RAND-1`, `JOINT-1`, `JOINT-3`, `SOBOL-12`)

- **Identical editor across all 4 arms:** `v6` GP-free direct-edit uniform router (`UNIFORM` sha `1338df2218637cda199ce4484feab8c66816da83b5a0993eaf434b238d140368`, `ROUND=12, N_BASES=4, DELTA=(0.1,0.3), MAX_TRIES=5, BUDGET=100`, stop at `rho<0`, censor at `101`, CRN `COND=9610, MAG=9620, PAR=9630, FB=9640`).
- **Verified `SOBOL-12` (`v6 U`) reuse:** Exact config match confirmed (`results/laya_v6/direct_edit/lane*/AT6*_U_s*.jsonl`).
- **Pre-MATLAB `m6..m10` `L0` JOINT scoring (`4d35c35`):** `2,400` tasks, `max_state=816`, `max_head=98/256`, `max_seq=915/1024`, **`n_truncated=0`**, **`n_option_collapsed=0`**, **`n_option_capped_48=0`** (`73.3s` PC GPU).
- **Real menu simulation cost in Part C:** `0` unchosen menu candidates are simulated in MATLAB (`L0` ranks `m_s` text-only; `RAND-1` picks `1` text-only). Each campaign's `TTFF` and total MATLAB budget already include its `1` (`RAND-1`, `JOINT-1`), `1–3` (`JOINT-3`), or `1–12` (`SOBOL-12`) start evaluation(s).

### Part C Arm Summary (Pooled & By Spec)

| Arm | Scope | Campaigns | Successes (FR) | Start Falsified | TTFF Censored@101 Mean | TTFF Censored@101 Median | TTFF Success-Only Mean | TTFF Success-Only Median | Total MATLAB Budget Evals | New Edit Sims |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SOBOL-12` (`v6 U`) | **Pooled** | 20 | **11 / 20** (55%) | 2 / 20 | **76.85** | **92.0** | 57.09 | 65.0 | 1,528 (reused) | 0 (reused) |
| `RAND-1` | **Pooled** | 20 | **7 / 20** (35%) | 0 / 20 | **88.40** | **101.0** | 65.00 | 72.0 | 1,755 | 1,735 |
| `JOINT-1` | **Pooled** | 20 | **11 / 20** (55%) | 0 / 20 | **73.90** | **93.0** | 51.73 | 37.0 | 1,469 | 1,449 |
| `JOINT-3` | **Pooled** | 20 | **13 / 20** (65%) | 3 / 20 | **59.80** | **71.0** | 37.62 | 33.0 | 1,189 | 1,131 |
| `SOBOL-12` (`v6 U`) | AT6b | 10 | 5 / 10 | 1 / 10 | 74.00 | 93.5 | 47.00 | 52.0 | 735 | 0 |
| `RAND-1` | AT6b | 10 | 3 / 10 | 0 / 10 | 88.30 | 101.0 | 58.67 | 73.0 | 876 | 866 |
| `JOINT-1` | AT6b | 10 | 5 / 10 | 0 / 10 | 81.00 | 100.0 | 61.00 | 81.0 | 805 | 795 |
| `JOINT-3` | AT6b | 10 | 6 / 10 | 1 / 10 | 67.90 | 83.5 | 45.83 | 48.5 | 675 | 646 |
| `SOBOL-12` (`v6 U`) | AT6c | 10 | 6 / 10 | 1 / 10 | 79.70 | 92.0 | 65.50 | 86.5 | 793 | 0 |
| `RAND-1` | AT6c | 10 | 4 / 10 | 0 / 10 | 88.50 | 101.0 | 69.75 | 67.0 | 879 | 869 |
| `JOINT-1` | AT6c | 10 | 6 / 10 | 0 / 10 | 66.80 | 80.5 | 44.00 | 33.5 | 664 | 654 |
| `JOINT-3` | AT6c | 10 | 7 / 10 | 2 / 10 | 51.70 | 41.0 | 30.57 | 33.0 | 514 | 485 |

### Part C Pre-Committed Paired Comparisons (Pooled `n=20`, Censored@101, Exploratory)

| Comparison | Role | FR (A vs B) | Wins A / Wins B / Ties | Mean TTFF Diff (`A - B`) | Median TTFF Diff | Two-Sided Sign Test `p` | Exploratory Verdict |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| **`JOINT-1` vs `SOBOL-12`** | **Primary** | 11 vs 11 | **9 / 6 / 5** (AT6b 4/4/2; AT6c 5/2/3) | **-2.95** | 0.0 | **0.607239** | No significant difference (`p=0.607`); `JOINT-1` matches `SOBOL-12` (`11/20`) from 1 start point |
| **`JOINT-1` vs `RAND-1`** | **Primary** | 11 vs 7 | **7 / 5 / 8** (AT6b 2/2/6; AT6c 5/3/2) | **-14.50** | 0.0 | **0.774414** | Directionally favors `JOINT-1` (`11/20` vs `7/20`, `-14.5` mean TTFF), not significant (`p=0.774`) |
| **`JOINT-3` vs `JOINT-1`** | **Secondary** | 13 vs 11 | **6 / 8 / 6** (AT6b 3/3/4; AT6c 3/5/2) | **-14.10** | 0.0 | **0.790527** | Not significant (`p=0.791`): `JOINT-3` improves FR (`13` vs `11`) and mean TTFF (`-14.1`) via rank-2/3 CEs, but pays `+2` start evals when rank-2/3 don't immediately falsify |

*(Additional non-primary comparison: `JOINT-3` vs `SOBOL-12` is `11/6/3`, `FR 13 vs 11`, mean diff `-17.05`, median diff `-17.5`, sign test `p=0.332306`; `RAND-1` vs `SOBOL-12` is `5/9/6`, `FR 7 vs 11`, mean diff `+11.55`, `p=0.423950`.)*

### Part C Per-Seed TTFF (Censored@101)

| Spec | Seed | `SOBOL-12` | `RAND-1` | `JOINT-1` | `JOINT-3` |
| --- | ---: | ---: | ---: | ---: | ---: |
| AT6b | 1 | 101 | 101 | 101 | 29 |
| AT6b | 2 | 101 | 101 | 101 | 101 |
| AT6b | 3 | 52 | 99 | 99 | 2 |
| AT6b | 4 | 101 | 73 | 81 | 68 |
| AT6b | 5 | 101 | 101 | 37 | 84 |
| AT6b | 6 | 29 | 101 | 101 | 101 |
| AT6b | 7 | 3 | 101 | 101 | 101 |
| AT6b | 8 | 86 | 101 | 101 | 101 |
| AT6b | 9 | 65 | 101 | 7 | 9 |
| AT6b | 10 | 101 | 4 | 81 | 83 |
| AT6c | 1 | 101 | 101 | 101 | 101 |
| AT6c | 2 | 101 | 101 | 36 | 38 |
| AT6c | 3 | 10 | 101 | 7 | 20 |
| AT6c | 4 | 101 | 101 | 101 | 101 |
| AT6c | 5 | 87 | 101 | 74 | 101 |
| AT6c | 6 | 101 | 62 | 101 | 74 |
| AT6c | 7 | 26 | 60 | 29 | 44 |
| AT6c | 8 | 86 | 101 | 31 | 33 |
| AT6c | 9 | 92 | 85 | 101 | 2 |
| AT6c | 10 | 92 | 72 | 87 | 3 |
