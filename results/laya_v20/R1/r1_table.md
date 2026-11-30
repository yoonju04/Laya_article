# v20 R1 offline replay — results (seeds 6–10, 100 router RNGs, CPU only, no simulation)

Protocol `research/laya_v20_R_protocol.md` (commit af22c24a). Averages RNG → state → seed → spec (macro over AT6b, AT6c).
Lower mean rank is better; uniform expectation 8.5 for K = 16 (exact uniform on these states below). Latency = route+update incl. advice/feature build, PC `.venv-bench` (Python 3.11.9, NumPy 2.4.6), 100 warm-up + 10,000 timed; pass p95 ≤ 100 ms.

| router | mean rank (macro) | AT6b | AT6c | top-1 | top-3 | latency median / p95 ms | key repeat | input dup | new best |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 7.144 | 7.452 | 6.836 | 0.054 | 0.192 | 0.030 / 0.039 | 0.158 | 0.002 | 0.242 |
| B | 8.448 | 8.370 | 8.526 | 0.056 | 0.176 | 0.056 / 0.073 | 0.059 | 0.002 | 0.189 |
| C | 7.041 | 7.128 | 6.955 | 0.048 | 0.182 | 0.022 / 0.029 | 0.190 | 0.004 | 0.236 |
| D | 7.056 | 7.152 | 6.960 | 0.070 | 0.288 | 0.021 / 0.027 | 0.158 | 0.005 | 0.272 |
| E | 7.773 | 7.835 | 7.711 | 0.059 | 0.196 | 0.190 / 0.326 | 0.064 | 0.003 | 0.219 |
| F | 9.016 | 8.351 | 9.682 | 0.026 | 0.146 | 0.121 / 0.166 | 0.147 | 0.031 | 0.182 |
| G | 8.397 | 8.416 | 8.378 | 0.025 | 0.108 | 0.136 / 0.190 | 0.602 | 0.001 | 0.159 |

Auxiliary / references (not decisive):

| router | mean rank (macro) | AT6b | AT6c | top-1 | top-3 | latency median / p95 ms | key repeat | input dup | new best |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| U (exact) | 8.381 | 8.428 | 8.335 | 0.064 | 0.191 | — | — | — | — |
| U-sim | 8.548 | 8.513 | 8.582 | 0.059 | 0.181 | — | 0.061 | 0.002 | 0.193 |
| C-flat | 7.760 | 7.775 | 7.744 | 0.066 | 0.205 | 0.037 / 0.054 | 0.226 | 0.004 | 0.220 |
| A-flat | 7.752 | 7.833 | 7.672 | 0.065 | 0.204 | — | 0.130 | 0.002 | 0.221 |
| B-flat | 8.446 | 8.431 | 8.461 | 0.069 | 0.182 | — | 0.066 | 0.002 | 0.197 |
| D-flat | 7.666 | 7.545 | 7.786 | 0.081 | 0.237 | — | 0.148 | 0.010 | 0.207 |
| B-fixed | 8.139 | 8.302 | 7.976 | 0.061 | 0.190 | — | 0.059 | 0.002 | 0.210 |
| B-noJ | 8.211 | 8.210 | 8.213 | 0.067 | 0.192 | — | 0.064 | 0.002 | 0.208 |
| E-time-masked | 7.794 | 7.896 | 7.692 | 0.061 | 0.189 | — | 0.059 | 0.003 | 0.215 |
| SP* | 6.877 | 8.580 | 5.174 | 0.222 | 0.341 | — | 0.983 | 0.000 | 0.333 |
| logistic | 6.425 | 5.782 | 7.069 | 0.202 | 0.544 | — | 1.000 | 0.027 | 0.257 |

## EXP4 η (leave-one-seed-out, seeds 1–5)

| η | fold seed 1 | 2 | 3 | 4 | 5 | CV mean rank |
|---|---:|---:|---:|---:|---:|---:|
| 0.005 | 8.077 | 8.334 | 8.597 | 8.606 | 8.359 | 8.395 |
| 0.02 | 8.089 | 8.262 | 8.173 | 8.487 | 8.325 | 8.267 |
| 0.05 | 8.086 | 8.360 | 8.320 | 8.329 | 8.304 | 8.280 |
| 0.1 | 8.041 | 8.241 | 7.973 | 8.313 | 8.248 | 8.163 |

η* = 0.1 (minimum CV). B on seeds 6–10 uses η*.

## Selection (report §1.4)
Pure candidates by macro mean rank: C (7.041) < D (7.056) < A (7.144) < B (8.448).
**P = C** (adaptive pursuit basic form). P-flat = C with F1–F5 tables uniform (prior m_g = .5 for every group) ≠ U, so R2 keeps four arms U, P, P-flat, E and a Holm family of 4.
**E** frozen = gate trained on seeds 1–5 (`r1_models.json` → `gate`; L-BFGS-B converged in 13 iterations, loss 0.6723 → 0.6269).

## Notes (descriptive)
- Condition-averaged F5 is ≈ 1 for every candidate: p0 (preserve) and p1 (violate) both say "raise → margin higher"
  (~0.99), so the role mapping makes the two conditions' direction advice cancel. Most of the table's signal is F1
  (brake ≫ throttle, L ≈ 1.48 vs 0.52) and F4 (slope penalised, 0.49).
- C beats its flat twin (7.04 vs 7.76) and U (8.38): with flat tables C's only Laya input is the group prior m_g, so the
  0.72 gap is what the brake-favouring prior buys in replay. E (7.77) is no better than the flat pure routers.
- SP* and the logistic router always pick the same template (key repeat ≈ 1); they are fixed-routing ceilings, not arms.
- Replay measures choice quality on recorded oracle states, not online TTFF (report §1.2).
