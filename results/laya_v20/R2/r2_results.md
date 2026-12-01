# v20 R2 results (960 campaigns, R2_DONE 2026-12-01 01:48:51 PST)

Analysis: `experiments/laya_v20/r2_analysis.py` implements protocol §5 + Addenda 1–2 as committed (written after R2_DONE; reads `campaigns/*.camp.json` only).
Raw per-step logs: `campaigns_jsonl.zip` (960 .jsonl). Claim files not copied. Inputs/plan hashes unchanged (d398f5b2…, 2e9d35f7…). 0 invalid, 0 fallback, 0 duplicate.

## Per arm (TTFF censored at 101, budget 100, seeds 10001–10080)

| spec | arm | family | successes/80 | censored (101) | init ρ<0 | median TTFF | mean TTFF | sims |
|---|---|---|---|---|---|---|---|---|
| AT6b | U | decision | 54 | 26 | 3 | 69.5 | 66.94 | 5329 |
| AT6b | C | decision (P) | 42 | 38 | 3 | 93.5 | 73.00 | 5802 |
| AT6b | C-flat | decision (P-flat) | 44 | 36 | 3 | 89.0 | 73.80 | 5868 |
| AT6b | E | decision (exploratory) | 53 | 27 | 3 | 67.0 | 67.56 | 5378 |
| AT6b | LOGIT | exploratory | 50 | 30 | 3 | 52.0 | 60.44 | 4805 |
| AT6b | C-BASE | exploratory | 52 | 28 | 3 | 46.0 | 59.05 | 4696 |
| AT6c | U | decision | 64 | 16 | 8 | 52.0 | 55.08 | 4390 |
| AT6c | C | decision (P) | 54 | 26 | 8 | 50.5 | 59.39 | 4725 |
| AT6c | C-flat | decision (P-flat) | 51 | 29 | 8 | 62.5 | 61.27 | 4873 |
| AT6c | E | decision (exploratory) | 57 | 23 | 8 | 56.0 | 58.41 | 4650 |
| AT6c | LOGIT | exploratory | 69 | 11 | 8 | 41.0 | 47.29 | 3772 |
| AT6c | C-BASE | exploratory | 53 | 27 | 8 | 50.5 | 58.85 | 4681 |

## Confirmatory (one Holm family of 4, α=.05; D = TTFF_comp − TTFF_P, W = P faster)

| spec | test | W | L | T | median D | mean D | p (one-sided) | Holm p | reject |
|---|---|---|---|---|---|---|---|---|---|
| AT6b | C vs U | 22 | 34 | 24 | 0.0 | -6.06 | 0.9593 | 1.0000 | no |
| AT6b | C vs C-flat | 23 | 26 | 31 | 0.0 | 0.80 | 0.7159 | 1.0000 | no |
| AT6c | C vs U | 27 | 32 | 21 | 0.0 | -4.31 | 0.7825 | 1.0000 | no |
| AT6c | C vs C-flat | 26 | 17 | 37 | 0.0 | 1.89 | 0.1110 | 0.4441 | no |

**판정 (report 판정 문구):** 모두 비유의하므로 이 설계·표본에서 우월성을 확인하지 못했다. E도 U보다 빠르지 않다(탐색적).

## Exploratory (unadjusted one-sided sign test, not in the Holm family, no verdict sentence)

| spec | test | W | L | T | median D | mean D | p |
|---|---|---|---|---|---|---|---|
| AT6b | E vs U | 28 | 33 | 19 | 0.0 | -0.62 | 0.7787 |
| AT6b | LOGIT vs U | 37 | 22 | 21 | 0.0 | 6.50 | 0.0337 |
| AT6b | LOGIT vs C | 36 | 14 | 30 | 0.0 | 12.56 | 0.0013 |
| AT6b | C-BASE vs U | 38 | 24 | 18 | 0.0 | 7.89 | 0.0490 |
| AT6b | C-BASE vs C-flat | 42 | 17 | 21 | 4.5 | 14.75 | 0.0008 |
| AT6c | E vs U | 26 | 35 | 19 | 0.0 | -3.34 | 0.9000 |
| AT6c | LOGIT vs U | 43 | 23 | 14 | 4.5 | 7.79 | 0.0093 |
| AT6c | LOGIT vs C | 39 | 24 | 17 | 0.0 | 12.10 | 0.0385 |
| AT6c | C-BASE vs U | 26 | 35 | 19 | 0.0 | -3.77 | 0.9000 |
| AT6c | C-BASE vs C-flat | 31 | 22 | 27 | 0.0 | 2.42 | 0.1358 |
