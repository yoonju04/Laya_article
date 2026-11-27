# Laya v14 Results (protocol `research/laya_v14_protocol.md`, commit `e015ed4`, unchanged)

Written 2026-11-26, ~11:00 PM CST. Dev specs AT6b and AT6c only; AT6a and AT6abc were never used.
- Analyzer: `experiments/laya_v14/analyze_v14.py`, run unchanged. Output: `results/laya_v14/analysis_v14.json`.
- Cases: `experiments/laya_v14/r6_cases.py`, output `results/laya_v14/r6_cases.json`.
- Scores:
  - `results/laya_v14/{r2short,r6}_scores_{s6_10,s1_5,all}.json`. The `_all` files merge the two seed ranges with `merge_scores.py`; 299 steps each, no duplicates.
  - GPU chain logs: `results/gpu_chain_nov26/` (the `.out` files are UTF-16LE from PowerShell redirection).

## 현재 위치
- All v14 scoring is complete:
  - R5 (CPU, done earlier).
  - R2-short and R6 on all 299 steps (GPU chain, 9:12–10:15 PM CST).
- Stage 2 (campaigns) is designed below but **NOT RUN**. It awaits 윤주 님's confirmation.

## 판정 (pre-committed rules, seeds 6–10 primary)
- **Pass (mean rank ≤ 4.0 on both step and campaign means AND campaign sign test vs U p < 0.05, router better):**
  - R1, R2, R4, R5, R2-short, R6, L0: **FAIL**.
  - **R3: PASS** (from v13).
  - R5 is the closest v14 router: mean rank 4.704, campaign mean 4.703, campaign 7/1/1 vs U, p = 0.0703.
  - R6: mean 6.967, campaign 6/2/1, p = 0.289.
  - R2-short: mean 6.417, campaign 7/2/0, p = 0.180.
- **"위기 시각 문장이 Laya 선택을 개선한다" (R6 vs R2-short): NOT supported.** R6 was better in 3 campaigns and worse in 6, p = 0.508. Step level: 37/44/39, p = 0.505.
- **"위기 시각 특징이 릿지 선택을 개선한다" (R5 vs R4): SUPPORTED.** R5 was better in 8 of 9 campaigns (worse in 1), p = 0.0391. Step level: 88/30/2, p < 1e-6.
- **A router passes (R3), so per section 6 the Stage 2 design and cost come first** (below). It runs only after confirmation.

## 표 — seeds 6–10 (120 steps, 9 campaigns with steps)

| Router | Mean rank | Median | Top-1 | Top-3 | Median regret | Campaign p vs U (better/worse/tie) | Pass |
|---|---|---|---|---|---|---|---|
| U | 8.358 | 8.5 | 0.065 | 0.195 | 227.0 | – | – |
| L0 | 7.692 | 8.0 | 0.117 | 0.425 | 54.96 | 0.508 (6/3/0) | no |
| GP-ref | 5.763 | 5.0 | 0.225 | 0.583 | 11.65 | 0.180 (7/2/0) | (ref) |
| R1 | 7.433 | 8.0 | 0.125 | 0.467 | 131.6 | 1.0 (5/4/0) | no |
| R2 | 6.417 | 5.0 | 0.292 | 0.517 | 22.83 | 0.508 (6/3/0) | no |
| R3 | **3.275** | **2.0** | **0.408** | **0.692** | **1.245** | **0.0039 (9/0/0)** | **YES** |
| R4 | 7.783 | 7.0 | 0.042 | 0.175 | 130.4 | 1.0 (5/4/0) | no |
| R5 | 4.704 | 2.0 | 0.375 | 0.692 | 1.309 | 0.070 (7/1/1) | no |
| R2-short | 6.417 | 4.0 | 0.183 | 0.525 | 24.17 | 0.180 (7/2/0) | no |
| R6 | 6.967 | 7.0 | 0.083 | 0.183 | 127.3 | 0.289 (6/2/1) | no |
| Oracle | 1 | 1 | 1 | 1 | 0 | – | – |

- Campaign-mean ranks: U 8.376, L0 7.471, GP 6.205, R1 8.376, R2 7.096, R3 2.473, R4 7.440, R5 4.703, R2-short 7.451, R6 7.640.
- Near/far mean rank (ρ<1, 3 steps / ρ≥10, 70 steps): R5 5.67 / 3.62; R6 6.67 / 7.94; R2-short 7.67 / 7.50; R3 1.67 / 2.73.
- By deciding condition (p0, 63 steps / p1, 57 steps): R5 4.62 / 4.80; R6 7.84 / 6.00; R2-short 8.05 / 4.61; R3 2.48 / 4.16; R4 7.94 / 7.61.
- R5 vs R4 model fit (seed 6–10 evaluation R²):
  - Δp0: 0.403 vs 0.184.
  - Δp1: 0.912 vs 0.178.

### Secondary — all 299 steps (18 campaigns with steps)

| Router | Mean rank | Median | Top-1 | Top-3 | Median regret | Campaign p vs U | Pass |
|---|---|---|---|---|---|---|---|
| U | 8.413 | 8.5 | 0.064 | 0.192 | 165.3 | – | – |
| L0 | 7.572 | 8.0 | 0.130 | 0.465 | 29.20 | 0.096 (13/5/0) | no |
| R1 | 7.950 | 9.0 | 0.144 | 0.452 | 124.3 | 0.481 (11/7/0) | no |
| R2 | 6.891 | 6.0 | 0.244 | 0.545 | 19.13 | 0.031 (14/4/0) | no (mean > 4) |
| R2-short | 7.274 | 8.0 | 0.184 | 0.542 | 28.77 | 0.238 (12/6/0) | no |
| R6 | 7.067 | 7.0 | 0.077 | 0.224 | 38.04 | 0.0127 (14/3/1) | no (mean > 4) |

- Auxiliary comparisons:
  - R6 vs R2-short on all 299 steps: 10/8, p = 0.815.
  - R2-short vs R2 (s6–10): 3/4/2, p = 1.0.
  - R6 vs R2 (s6–10): 3/6, p = 0.508.
  - R5 vs R3 (s6–10): 0/8/1, p = 0.0078 (R3 better).
- Truncation, all R2-short and R6 files (299 steps, 70,260 ordered pairs each, ≤ 240 per step): 0 truncated, 0 collapsed options, 0 options capped at 48 tokens. Encoder level L5 for both.
  - R6: max sequence 1014/1024, max head 115/256.
  - R2-short: max sequence 953/1024.

## 해석
- **Crisis-time numbers help the ridge router a lot.** R5's Δp1 R² went from 0.18 to 0.91 and its mean rank from 7.78 to 4.70. It still narrowly misses the pass rule.
- **The same information as sentences did not help Laya L0.** R6 is not better than R2-short, and its top-1/top-3 rates dropped (0.08 / 0.18).
- **The shorter model summary alone (R2-short vs R2) changed little.**
- **Anomaly: R6 and R2-short collapse to near-constant choices.** Across the 120 seed 6–10 steps:
  - R6's top-1 pick was always one of two edits: "decrease brake slope over [0,50]s" (74) or "decrease throttle slope over [0,50]s" (46).
  - R2-short picked "decrease throttle slope over [0,50]s" 104 times.
  - For comparison, R2's top choice was spread across many edits (top pick 50/120), as was R3's (top pick 56/120).
  - So L0 at encoder level L5 appears to respond mostly to option-text priors, not to the state.
- **R3 (fine-tuned) remains the only passing router.**

## 사례 (R6, seeds 6–10; raw sentence inputs)
Instruction for both: "From this PARENT, which edit lowers the overall margin (rho) the most?" The spec line is R2's English sentence.

- **Oracle match — `AT6b_s8_e15`.** Parent ρ = 7.29, 16 candidates.
  ```
  PARENT (delta=0.153): T 45.8 29.3 19.8 56.8 21.4 37.0 92.0; B 118.7 52.4 127.1
  The speed check is closest to failing at 8.0 s (margin +7, gear 3). The RPM check is closest at 26.2 s (margin +368, gear 4). The speed check currently decides rho.
  ```
  - R6 pick = oracle best: "decrease throttle slope over [0,50]s (delta=0.153) Change 0-50 s: spans speed crisis, spans RPM crisis." (ρ = 4.39, regret 0).
  - This is one of R6's two habitual picks, so the match is probably not evidence of reasoning.
- **Big miss — `AT6b_s9_e23`.** Parent ρ = 680.8, 16 candidates.
  ```
  PARENT (delta=0.270): T 73.6 45.4 7.0 54.9 4.0 75.5 62.1; B 98.1 63.2 198.2
  The speed check is closest to failing at 8.0 s (margin -12, gear 4). The RPM check is closest at 2.1 s (margin -681, gear 2). The RPM check currently decides rho.
  ```
  - R6 pick: "decrease throttle slope over [0,50]s (delta=0.270) Change 0-50 s: spans speed crisis, spans RPM crisis." It ranked 14 of 16 (ρ = 1042.7).
  - Oracle best: "decrease throttle mean over [0,25]s (delta=0.270) Change 0-32.4 s: spans speed crisis, spans RPM crisis." (ρ = 12.07). Regret was 1030.7.
  - The sentence correctly says the RPM check decides at 2.1 s, but R6 still chose the habitual slope edit. Lowering throttle slope raises late throttle relative to early throttle, so it did not cut the early RPM peak.

## 비용
- Laya scoring was R2-short and R6, 70,260 ordered pairs each. GPU time: R2-short 686.7 + 1,046.5 s, R6 750.9 + 1,140.4 s, about 1.0 h total.
- MATLAB: 121 parent re-simulations, done earlier.
- LLM API: 0.

## Deviations / notes
- **R2-short and R6 were scored in two seed ranges** (6–10 first, then 1–5) and merged, instead of one all-299 run through `pc_run_gpu.ps1`. They used the same scorer, inputs, tags and tie-break seeds, so the result is identical by construction.
- **`analysis_v14.json` was regenerated** by the unchanged analyzer now that the R2-short, R6, R3 and R1/R2 seed 1–5 files exist.

## Stage 2 design — NOT RUN, awaiting 윤주 님's confirmation
See `research/laya_v14_stage2_design.md`.
