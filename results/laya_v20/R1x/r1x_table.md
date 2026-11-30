# v20 R1x — exploratory analyses added after seeing R1 (user t586u; deviations [12]–[15])

Not part of the R2 decision family. Replay seeds 6–10, 100 router RNGs. R1 rows: stream 20100 (copied from `results/laya_v20/R1/r1_results.json`); new rows: stream 20400.

State counts, seeds 6–10: **AT6b 65 states** (seeds [6, 8, 9, 10]; s7 falsified in init), **AT6c 55 states** (seeds [6, 7, 8, 9, 10]; s7 = 1, s9 = 2, s10 = 2 states). Training seeds 1–5: AT6b 107, AT6c 72. Averaging is RNG → state → seed → spec, so each AT6c seed weighs 1/5 regardless of its state count.

## 1d. Full R1 table by spec

| router | AT6b rank | AT6b top-1 | AT6b top-3 | AT6c rank | AT6c top-1 | AT6c top-3 | macro rank |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 7.452 | 0.039 | 0.154 | 6.836 | 0.069 | 0.230 | 7.144 |
| B | 8.370 | 0.056 | 0.178 | 8.526 | 0.057 | 0.173 | 8.448 |
| C | 7.128 | 0.031 | 0.154 | 6.955 | 0.066 | 0.210 | 7.041 |
| D | 7.152 | 0.104 | 0.271 | 6.960 | 0.037 | 0.304 | 7.056 |
| E | 7.835 | 0.057 | 0.184 | 7.711 | 0.060 | 0.208 | 7.773 |
| F | 8.351 | 0.021 | 0.080 | 9.682 | 0.032 | 0.211 | 9.016 |
| G | 8.416 | 0.034 | 0.113 | 8.378 | 0.017 | 0.103 | 8.397 |
| *aux / reference* | | | | | | | |
| U (exact) | 8.428 | 0.063 | 0.189 | 8.335 | 0.064 | 0.192 | 8.381 |
| U-sim | 8.513 | 0.063 | 0.190 | 8.582 | 0.055 | 0.172 | 8.548 |
| C-flat | 7.775 | 0.064 | 0.200 | 7.744 | 0.068 | 0.209 | 7.760 |
| A-flat | 7.833 | 0.061 | 0.196 | 7.672 | 0.069 | 0.211 | 7.752 |
| B-flat | 8.431 | 0.067 | 0.192 | 8.461 | 0.070 | 0.172 | 8.446 |
| D-flat | 7.545 | 0.079 | 0.226 | 7.786 | 0.083 | 0.248 | 7.666 |
| B-fixed | 8.302 | 0.060 | 0.182 | 7.976 | 0.063 | 0.197 | 8.139 |
| B-noJ | 8.210 | 0.063 | 0.195 | 8.213 | 0.071 | 0.189 | 8.211 |
| E-time-masked | 7.896 | 0.057 | 0.182 | 7.692 | 0.065 | 0.196 | 7.794 |
| SP* | 8.580 | 0.154 | 0.293 | 5.174 | 0.290 | 0.389 | 6.877 |
| logistic (Laya table only) | 5.782 | 0.327 | 0.601 | 7.069 | 0.078 | 0.487 | 6.425 |
| *new (R1x)* | | | | | | | |
| C-SP* | 7.484 | 0.131 | 0.317 | 7.596 | 0.093 | 0.248 | 7.540 |
| C (Laya prior, new stream) | 7.208 | 0.032 | 0.153 | 7.003 | 0.060 | 0.206 | 7.106 |
| LR-desc (argmax) | 5.782 | 0.327 | 0.601 | 7.069 | 0.078 | 0.487 | 6.425 |
| LR-desc (stochastic 0.9softmax+0.1U) | 7.514 | 0.162 | 0.348 | 8.014 | 0.105 | 0.276 | 7.764 |
| LR-desc+Laya (argmax) | 8.580 | 0.154 | 0.293 | 7.069 | 0.078 | 0.487 | 7.824 |
| LR-desc+Laya (stochastic 0.9softmax+0.1U) | 7.603 | 0.143 | 0.342 | 8.211 | 0.106 | 0.264 | 7.907 |

Uniform reference (exact): top-1 = 1/K, top-3 = 3/K (K ≤ 16; 6.25 % / 18.75 % at K = 16).

## 1a. C-SP* (C with SP* group prior instead of the Laya prior)

| router | AT6b rank | AT6b top-1 | AT6b top-3 | AT6c rank | AT6c top-1 | AT6c top-3 | macro rank |
|---|---:|---:|---:|---:|---:|---:|---:|
| C (R1, stream 20100) | 7.128 | 0.031 | 0.154 | 6.955 | 0.066 | 0.210 | 7.041 |
| C (Laya prior, stream 20400) | 7.208 | 0.032 | 0.153 | 7.003 | 0.060 | 0.206 | 7.106 |
| C-SP* | 7.484 | 0.131 | 0.317 | 7.596 | 0.093 | 0.248 | 7.540 |
| C-flat (R1) | 7.775 | 0.064 | 0.200 | 7.744 | 0.068 | 0.209 | 7.760 |

Group prior m_g (groups: brake|back|+1, brake|back|-1, brake|front|+1, brake|front|-1, throttle|back|+1, throttle|back|-1, throttle|front|+1, throttle|front|-1):
- Laya (R1): brake groups .536–.750, throttle groups .250–.464 (same for both specs).
- SP* AT6b: brake|back|+1 0.429, brake|back|-1 0.429, brake|front|+1 0.250, brake|front|-1 0.607, throttle|back|+1 0.536, throttle|back|-1 0.679, throttle|front|+1 0.321, throttle|front|-1 0.750
- SP* AT6c: brake|back|+1 0.357, brake|back|-1 0.536, brake|front|+1 0.250, brake|front|-1 0.679, throttle|back|+1 0.464, throttle|back|-1 0.357, throttle|front|+1 0.607, throttle|front|-1 0.750

## 1b. Logistic routers (per spec, seeds 1–5)

| router | AT6b rank | AT6b top-1 | AT6b top-3 | AT6c rank | AT6c top-1 | AT6c top-3 | macro rank |
|---|---:|---:|---:|---:|---:|---:|---:|
| LR-desc (argmax) | 5.782 | 0.327 | 0.601 | 7.069 | 0.078 | 0.487 | 6.425 |
| LR-desc (stochastic 0.9softmax+0.1U) | 7.514 | 0.162 | 0.348 | 8.014 | 0.105 | 0.276 | 7.764 |
| LR-desc+Laya (argmax) | 8.580 | 0.154 | 0.293 | 7.069 | 0.078 | 0.487 | 7.824 |
| LR-desc+Laya (stochastic 0.9softmax+0.1U) | 7.603 | 0.143 | 0.342 | 8.211 | 0.106 | 0.264 | 7.907 |
| R1 logistic, Laya table only (argmax) | 5.782 | 0.327 | 0.601 | 7.069 | 0.078 | 0.487 | 6.425 |

## 1c. Signal share of oracle-best edits (exact ties split 1/n)

| seeds | spec | states | throttle | brake |
|---|---|---:|---:|---:|
| seeds 1-5 | AT6b | 107 | 79.4% | 20.6% |
| seeds 1-5 | AT6c | 72 | 65.3% | 34.7% |
| seeds 1-5 | pooled | 179 | 73.7% | 26.3% |
| seeds 6-10 | AT6b | 65 | 86.2% | 13.8% |
| seeds 6-10 | AT6c | 55 | 58.2% | 41.8% |
| seeds 6-10 | pooled | 120 | 73.3% | 26.7% |

Laya S1 F1 for comparison: P(brake) ≈ 0.87–0.91 for both conditions and both specs (support L_F1 brake 1.48 vs throttle 0.52).

## Note on argmax rows
Argmax rows always pick one fixed template when it is in the pool (key repeat ≈ 1), so rows that share the top template have identical numbers:
- AT6b SP*: argmax template 7:throttle slope [0,50] -
- AT6b R1 logistic (Laya only): argmax template 1:throttle mean [0,25] -
- AT6b LR-desc: argmax template 1:throttle mean [0,25] -
- AT6b LR-desc+Laya: argmax template 7:throttle slope [0,50] -
- AT6c SP*: argmax template 9:brake mean [0,25] -
- AT6c R1 logistic (Laya only): argmax template 1:throttle mean [0,25] -
- AT6c LR-desc: argmax template 1:throttle mean [0,25] -
- AT6c LR-desc+Laya: argmax template 1:throttle mean [0,25] -
The stochastic rows (0.9·softmax + 0.1/K) are the form the R2 LOGIT arm uses. The C rows on two streams (7.041 vs 7.106) show RNG noise of ≈ 0.07 in the macro rank, larger than the R1 C–D gap (0.015).
