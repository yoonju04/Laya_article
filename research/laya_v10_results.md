# laya v10 — Zero-Init Starting-Point Selection Results (`AT6b`, `AT6c` Dev Specs)

**Date:** 2026-11-25 15:20 PST (`America/Los_Angeles`)
**Protocol:** `research/laya_v10_protocol.md` (`t506u` verbatim + pre-registered Implementation Notes)
**Scope:** Dev specs **`AT6b`** and **`AT6c`** only (`AT6a`, `AT6abc`, and reserved confirmation models untouched; `v5`–`v9` including `v9` Stage 2 completely preserved).
**Pre-MATLAB commits:**
- `8cabca7` — protocol, `4 x 4` stratified menu generator, tokenization/split-scoring pipeline, unit tests, and `10` pre-registered menus (`results/laya_v10/menus.json`).
- `1b3d2ba` — original base `L0` (`convaiinnovations/laya/multilingual`) tokenization audit, all `9,600` pairwise probabilities (`results/laya_v10/l0_predictions.json`), and all pre-MATLAB per-candidate scores & full rankings (`results/laya_v10/pre_matlab_rankings.json`).

---

## 1. Executive Summary

- **Can original base Laya (`L0`, no fine-tune) pick a better-than-uniform first input when 12 Sobol init points are removed?**
  **Yes — with the single whole-spec question (`LAYA-JOINT`).** Across `10` independent `16`-candidate menus (`5` `AT6b`, `5` `AT6c`), `LAYA-JOINT` beats `UNIFORM` on rank-1 $\rho$ in **9 / 10 paired menus** (`4/5` `AT6b`, `5/5` `AT6c`; two-sided sign test $p = 0.0215$). Mean rank-1 $\rho$ drops from `1041.35` (`UNIFORM`, expected true rank `8.5 / 16`) to **`196.36`** (`LAYA-JOINT`, mean true rank **`3.2 / 16`**; **`1.6 / 16`** on `AT6c`, where `LAYA-JOINT` picked the `#1` lowest-$\rho$ candidate outright on `3/5` menus).
- **Does multi-perspective parallel questioning (`LAYA-MULTI`) beat `LAYA-JOINT`?**
  **No — it degrades performance back to `UNIFORM` level.** Although the 3 perspectives produce **different answers** (`2.7 / 3` distinct top-1 candidates per menu on average; `0/10` unanimous), they do **not** produce **better answers**: `LAYA-MULTI` loses to `LAYA-JOINT` on **7 / 10 paired menus** (`1` win, `7` losses, `2` ties; sign test $p = 0.0703$), raising mean rank-1 $\rho$ from `196.36` to **`1055.84`** (mean true rank `7.8 / 16`).
  - **Root cause:** Under original `L0`, `V2_violate` ("break consequent `speed < 50/65`") aligns strongly with `LAYA-JOINT` ($r_s = +0.776$) and performs well alone (`mean rho = 367.27`, mean true rank `4.5 / 16`). However, `V1_preserve` ("keep antecedent `RPM < 3000` holding", $r_s = -0.016$ vs `JOINT`) and `V3_both` ("achieve both", $r_s = -0.520$ vs `JOINT`) frequently prefer high-throttle trajectories that violate `RPM < 3000` and make the implication trivially true (`rho ≈ 1468–1768`). Equal `1/3` rank averaging lets `V1` and `V3` drown out `V2`.
- **Counterexample rates in the pre-registered `16`-candidate menus:** Only **2 / 10 menus** (`AT6b_m3`, `rho = -1.473`; `AT6c_m5`, `rho = -2.574`) contain an immediate counterexample (`1` each). Neither `LAYA-JOINT` nor `LAYA-MULTI` hits either counterexample on try #1 (`0/2`), though `LAYA-JOINT` finds `AT6b_m3`'s counterexample at rank **2** (`top-3` & `top-5` hit) vs `LAYA-MULTI` at rank **5** (`shift = -3`), and both rank `AT6c_m5`'s counterexample at **15** (`shift = 0`).

---

## 2. Start Menu, Tokenization Check, and Split-Scoring Verification

- **Menu rule:** `4` throttle temporal regimes (`T_early`, `T_late`, `T_sustained`, `T_gentle`) $\times$ `4` brake timing regimes (`B_none`, `B_early`, `B_mid`, `B_late`), integer knots (`7` throttle in `[0,100]`, `3` brake in `[0,325]`), shuffled per menu (`AT6b` seeds `10101–10105`, `AT6c` seeds `10201–10205`), `K = 5` independent menus per spec (`160` menu slots total).
- **Post-interpolation uniqueness & trace reuse:** `16 / 16` distinct PCHIP trajectories (`arch.input_table`, `1002` samples at `0.05 s`) within every menu; `160 / 160` globally unique trajectories across all `10` menus (`0` cross-menu duplicates, so `160` unique MATLAB calls; within each menu all `4` methods share the same `16` simulations).
- **Actual `L0` tokenization outcome (`convaiinnovations/laya/multilingual`, `max_len=1024`, `head_max_len=256`):**
  - Single-pass fit check: `L5` model encoding (`738` tok) + `16` super-compact trajectories (`623` tok) = `1,361 > 1,024`, and `16`-option `choice` head caps options at `15` tokens (`tokens_per_option=15`), truncating trajectories.
  - Pre-registered common split-scoring scheme (**order-symmetrized pairwise `choice`** with `L4` model encoding + `T v0..v6; B b0 b1 b2` format): verified across all **`9,600`** prompts (`10` menus $\times$ `4` views $\times$ `240` ordered pairs):
    - `n_truncated = 0`, `state_tokens_dropped = 0` (`max_state_tokens = 816`, `max_head_tokens = 133 / 256`, `max_seq_tokens = 949 / 1024`)
    - `n_option_collapsed = 0` (`options = options_distinct = 2`, `tokens_per_option = None`)
    - `n_option_capped_48 = 0` (worst-case option length `< 48` tokens).
  - Pre-registered rank combination (`LAYA-MULTI`): mean of per-view average ranks `(r_V1 + r_V2 + r_V3)/3`, ties broken by mean per-view probability score, then `V3_both` score, then deterministic seeded tie key.

---

## 3. Overall and Per-Spec Summary Metrics

| Scope | Metric | `UNIFORM` (Exact Exp.) | `LAYA-JOINT` | `LAYA-MULTI` | `ORACLE-START` (Real cost = 16/menu) |
|---|---|---:|---:|---:|---:|
| **Overall (10 menus, 2 w/ CE)** | Mean rank-1 $\rho$ (lower better) | `1041.351` | **`196.362`** | `1055.843` | `6.644` |
| | Mean true rank of rank-1 (1–16) | `8.50` | **`3.20`** | `7.80` | `1.00` |
| | Top-1 CE found (would-be 1 sim) | `0.125` (sum) | `0 / 2` | `0 / 2` | `2 / 2` (`160` sims real; `2` if known) |
| | Top-3 CE found / mean sims spent | `0.375` / `2.962` | **`1 / 2`** / `2.90` | `0 / 2` / `3.00` | — |
| | Top-5 CE found / mean sims spent | `0.625` / `4.875` | **`1 / 2`** / `4.70` | `1 / 2` / `5.00` | — |
| | Mean 1st CE index (2 CE menus) | `8.50` | **`8.50`** | `10.00` | `1.00` (inside 16-sim search) |
| **`AT6b` (5 menus, 1 w/ CE)** | Mean rank-1 $\rho$ | `1087.169` | **`374.554`** | `1340.269` | `2.978` |
| | Mean true rank of rank-1 | `8.50` | **`4.80`** | `8.60` | `1.00` |
| | Top-1 / Top-3 / Top-5 CE | `0.0625` / `0.1875` / `0.3125` | `0` / **`1`** / **`1`** | `0` / `0` / **`1`** | `1/1` (`80` sims real) |
| **`AT6c` (5 menus, 1 w/ CE)** | Mean rank-1 $\rho$ | `995.534` | **`18.169`** | `771.418` | `10.309` |
| | Mean true rank of rank-1 | `8.50` | **`1.60`** | `7.00` | `1.00` |
| | Top-1 / Top-3 / Top-5 CE | `0.0625` / `0.1875` / `0.3125` | `0` / `0` / `0` | `0` / `0` / `0` | `1/1` (`80` sims real) |

### Paired Per-Menu Comparisons
- `LAYA-JOINT` vs `UNIFORM` (rank-1 $\rho$ vs menu mean): **9 wins, 1 loss, 0 ties** (`AT6b`: `4–1–0`, `AT6c`: `5–0–0`; $p = 0.0215$).
- `LAYA-MULTI` vs `UNIFORM` (rank-1 $\rho$ vs menu mean): **4 wins, 6 losses, 0 ties** (`AT6b`: `1–4–0`, `AT6c`: `3–2–0`).
- `LAYA-MULTI` vs `LAYA-JOINT` (both rank-1 $\rho$ and true rank): **1 win, 7 losses, 2 ties** (`AT6b`: `0–4–1`, `AT6c`: `1–3–1`; $p = 0.0703$).
- **Parallel-question rank shift (`rank_JOINT - rank_MULTI`, positive = `MULTI` ranked earlier):**
  - Counterexample rank shift on CE menus: `AT6b_m3`: `2 -> 5` (**`-3`**); `AT6c_m5`: `15 -> 15` (**`0`**); mean = **`-1.50`**.
  - Lowest-$\rho$ candidate rank shift across all 10 menus: mean = **`-0.60`** (`AT6b`: `+0.80`, `AT6c`: `-2.00`).

---

## 4. Per-Menu Results Table (All 10 Paired Menus)

*(In menus with `CE = 0`, the `Low-rho Rk` column reports the rank of the menu's lowest-$\rho$ candidate in `JOINT -> MULTI` and is NOT counted as falsification.)*

| Menu (`dev`) | Menu Quality (`CE`, `min ρ`, `mean ρ`) | `UNIFORM` (`p1`/`p3`/`p5`, `E[idx]`) | `LAYA-JOINT` (`ρ`, `true rk`, `CE idx`, `top3/5`) | `LAYA-MULTI` (`ρ`, `true rk`, `CE idx`, `top3/5`) | `ORACLE` (`min ρ`, `real=16`, `1-sim CE?`) | Low-$\rho$ Rk `J -> M` (`shift`) | Distinct Multi Top-1 |
|---|---|---:|---:|---:|---:|---:|---:|
| `AT6b_m1` | `0`, `1.359`, `1169.05` | `0/0/0`, `—` | `1749.44`, `12`, `—`, `F/F` | `1749.44`, `12`, `—`, `F/F` | `1.359`, `16`, `No` | `2 -> 3` (`-1`) | `3` (`M=J`) |
| `AT6b_m2` | `0`, `1.855`, `1091.40` | `0/0/0`, `—` | **`6.54`**, **`2`**, `—`, `F/F` | `751.57`, `5`, `—`, `F/F` | `1.855`, `16`, `No` | `13 -> 5` (`+8`) | `3` |
| `AT6b_m3` | **`1`**, **`-1.473`**, `1040.98` | `.063/.188/.313`, `8.5` | **`22.01`**, **`3`**, **`2`**, **`T/T`** | `1445.08`, `10`, `5`, `F/T` | `-1.473`, `16`, **`Yes`** | `2 -> 5` (**`-3` CE**) | `3` |
| `AT6b_m4` | `0`, `3.114`, `977.69` | `0/0/0`, `—` | **`4.59`**, **`3`**, `—`, `F/F` | `1192.06`, `8`, `—`, `F/F` | `3.114`, `16`, `No` | `16 -> 5` (`+11`) | `3` |
| `AT6b_m5` | `0`, `10.034`, `1156.73` | `0/0/0`, `—` | **`90.19`**, **`4`**, `—`, `F/F` | `1563.19`, `8`, `—`, `F/F` | `10.034`, `16`, `No` | `3 -> 14` (`-11`) | `2` |
| `AT6c_m1` | `0`, `2.743`, `1003.18` | `0/0/0`, `—` | `27.29`, `3`, `—`, `F/F` | **`8.82`**, **`2`**, `—`, `F/F` | `2.743`, `16`, `No` | `4 -> 9` (`-5`) | `2` |
| `AT6c_m2` | `0`, `20.514`, `982.02` | `0/0/0`, `—` | **`20.51`**, **`1`**, `—`, `F/F` | `1223.04`, `10`, `—`, `F/F` | `20.514`, `16`, `No` | `1 -> 4` (`-3`) | `3` |
| `AT6c_m3` | `0`, `2.704`, `1028.41` | `0/0/0`, `—` | **`2.70`**, **`1`**, `—`, `F/F` | **`2.70`**, **`1`**, `—`, `F/F` | `2.704`, `16`, `No` | `1 -> 1` (`0`) | `3` (`M=J`) |
| `AT6c_m4` | `0`, `28.160`, `1010.02` | `0/0/0`, `—` | **`28.16`**, **`1`**, `—`, `F/F` | `923.70`, `7`, `—`, `F/F` | `28.160`, `16`, `No` | `1 -> 3` (`-2`) | `3` |
| `AT6c_m5` | **`1`**, **`-2.574`**, `954.04` | `.063/.188/.313`, `8.5` | **`12.18`**, **`2`**, `15`, `F/F` | `1698.83`, `15`, `15`, `F/F` | `-2.574`, `16`, **`Yes`** | `15 -> 15` (**`0` CE**) | `2` |

---

## 5. View Agreement ("Different Answers") vs View Quality ("Better Answers")

- **Answer diversity (`V1_preserve`, `V2_violate`, `V3_both`):**
  - Mean distinct top-1 choices among the 3 views: **`2.70 / 3`** (`7/10` menus had 3 completely distinct top-1 candidates; `3/10` had 2 distinct; `0/10` had all 3 agree).
  - `MULTI` matched `JOINT` top-1 on only **`2 / 10`** menus (`AT6b_m1`, `AT6c_m3`).
- **Mean Spearman rank correlation across the 10 menus:**
  - `joint` vs `v2_violate`: **`+0.776`** (min `+0.665`, max `+0.888`)
  - `joint` vs `v1_preserve`: **`-0.016`** (min `-0.653`, max `+0.609`)
  - `joint` vs `v3_both`: **`-0.520`** (min `-0.697`, max `-0.024`)
  - `v1_preserve` vs `v2_violate`: `+0.105`; `v1_preserve` vs `v3_both`: `+0.234`; `v2_violate` vs `v3_both`: `-0.370`
  - `multi` vs `v1_preserve`: `+0.776`; `multi` vs `v2_violate`: `+0.403`; `multi` vs `v3_both`: `+0.469`; `multi` vs `joint`: `+0.126`.
- **Standalone quality per perspective (across all 10 menus):**
  - `LAYA-JOINT`: mean rank-1 $\rho = 196.36$, mean true rank = `3.20`, top-3/5 CE = `1/2` / `1/2`
  - `v2_violate`: mean rank-1 $\rho = 367.27$, mean true rank = `4.50`, top-3/5 CE = `1/2` / `1/2`
  - `v3_both`: mean rank-1 $\rho = 1223.88$, mean true rank = `10.20`, top-3/5 CE = `0/2` / `0/2`
  - `v1_preserve`: mean rank-1 $\rho = 1357.66$, mean true rank = `10.70`, top-3/5 CE = `0/2` / `0/2`

**Why `LAYA-JOINT` succeeded while `LAYA-MULTI` failed:** Every `ORACLE-START` candidate (`10/10` menus) and both counterexamples lie in the `T_gentle` regime (throttle in `[5, 55]`), which keeps `RPM < 3000` holding so the implication is not vacuously satisfied (`rho < 100` vs `~700–1760` when `RPM >= 3000`). `LAYA-JOINT` picked `T_gentle` on `8/10` menus (`V2_violate` also on `8/10`). By contrast, `L0`'s `V1_preserve` and `V3_both` scored high-throttle trajectories (`T_sustained`/`T_late`/`T_early`) highest, dragging `LAYA-MULTI` into high-`rho` saturation regions (`rho > 750` on `7/10` menus).

---

## 6. Simulation Cost and Runtime

- **PC GPU (`L0` offline inference, RTX 5070 Laptop GPU, `HF_HUB_OFFLINE=1`):** `9,600` pairwise prompts verified & scored in **`234.1 s`** (`~3.9 min`).
- **PC MATLAB (`Autotrans_shift`, `.venv-bench`):** `160` unique trajectories simulated (`0` cross-menu trace-cache hits; `160/160` valid runs; `4` methods shared the same `160` results with zero re-simulation); total MATLAB simulation time **`112.6 s`**, total wall time **`120.2 s`**.

---

## 7. Section-6 Interpretation (`pt506u` Item 6) and Caveats

1. **Menu coverage vs first-input bottleneck:** Across `10` independent `4 x 4` menus, `8 / 10` (`4/5` `AT6b`, `4/5` `AT6c`) contained **no immediate counterexample at all** (`min_rho` in `[1.36, 28.16]`), so first-try falsification is impossible on those `8` menus for *any* selector. On the `2` menus that *did* contain a counterexample (`AT6b_m3`, `AT6c_m5`), neither `LAYA-JOINT` nor `LAYA-MULTI` put it at rank `1` (`0/2` first-try falsification; `LAYA-JOINT` ranked `AT6b_m3`'s CE `#2` and `AT6c_m5`'s CE `#15`). Thus, pure 1-shot falsification is limited both by the sparsity of unedited menu counterexamples (`20%` of menus) and by fine-grained discrimination among near-boundary `T_gentle` candidates.
2. **Multi-perspective vs single-question decision:** `LAYA-MULTI` produced distinct choices (`2.7/3` views) but was **consistently worse** than `LAYA-JOINT` (`1–7–2` paired loss, rank shifts `-3` and `0` on CE menus, `-0.6` mean shift on lowest-$\rho$ candidates). Therefore, the condition to freeze `LAYA-MULTI`'s start for a follow-up `12`-init comparison is **not** met. Instead, the actionable signal is that **original `L0` `LAYA-JOINT` alone already provides a strong zero-init selector** (`9/10` paired wins over `UNIFORM`, mean true rank `3.2/16`, `1.6/16` on `AT6c`). Per protocol, the follow-up experiment (comparing iterative editing from `LAYA-JOINT`'s fixed start against `12`-init Sobol with the same editor) is **not** started here and remains a clean next-step candidate if pursued.
3. **Reporting caveats:**
   - **`ORACLE-START` real cost is `16` simulations, not `1`:** Running all `16` candidates to find the minimum-$\rho$ input costs `16` sims per menu (`160` total). The `would-have-been 1 sim` figure (`2/10` menus) reflects only hindsight selection within the menu and is reported separately from the `16`-sim cost.
   - **Per-step lowest-$\rho$ oracles are not global limits:** Both `v9`'s per-step `OR-BEST` (`27` evals) and `v10`'s `ORACLE-START` evaluate single-step greedy minimum-$\rho$ selection inside a fixed `16`-candidate menu; neither guarantees the shortest multi-step trajectory to falsification, and neither is an absolute upper bound for all possible routers or editors.
