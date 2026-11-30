# v20 R1x batch 3 — capture metric (exploratory, added after seeing R1; user t590u; deviation [21])

Seeds 6–10, 100 router RNGs, same streams/row indices as the committed R1/R1x rows (mean rank reproduces exactly). CPU only, no simulation.
capture = max(0, ρ_parent − ρ_chosen) / max(0, ρ_parent − ρ_best), states with zero best improvement excluded; mean per seed → per spec → macro.
median improvement = median of max(0, ρ_parent − ρ_chosen) over all (state, rep) pooled per spec; macro = mean of spec medians.
Eligible states: AT6b 65/65, AT6c 49/55.

| router | AT6b rank | AT6b capture | AT6b median impr. | AT6c rank | AT6c capture | AT6c median impr. | macro rank | macro capture | macro median impr. | macro mean impr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| oracle-best (reference) | 1 | 1.000 | 135.79 | 1 | 1.000 | 4.17 | — | 1.000 | 69.98 | 173.25 |
| uniform (reference) | 8.428 | 0.143 | 0.00 | 8.335 | 0.140 | 0.00 | 8.381 | 0.142 | 0.00 | 24.40 |
| A | 7.452 | 0.114 | 0.48 | 6.836 | 0.152 | 0.00 | 7.144 | 0.133 | 0.24 | 13.19 |
| B | 8.370 | 0.130 | 0.00 | 8.526 | 0.121 | 0.00 | 8.448 | 0.125 | 0.00 | 21.74 |
| C | 7.128 | 0.114 | 0.53 | 6.955 | 0.142 | 0.13 | 7.041 | 0.128 | 0.33 | 11.50 |
| D | 7.152 | 0.220 | 0.59 | 6.960 | 0.156 | 0.00 | 7.056 | 0.188 | 0.30 | 18.98 |
| E | 7.835 | 0.138 | 0.00 | 7.711 | 0.145 | 0.00 | 7.773 | 0.142 | 0.00 | 23.90 |
| F | 8.351 | 0.124 | 0.01 | 9.682 | 0.116 | 0.00 | 9.016 | 0.120 | 0.01 | 18.37 |
| G | 8.416 | 0.106 | 0.48 | 8.378 | 0.070 | 0.35 | 8.397 | 0.088 | 0.42 | 4.10 |
| U-sim | 8.513 | 0.144 | 0.00 | 8.582 | 0.129 | 0.00 | 8.548 | 0.136 | 0.00 | 24.66 |
| A-flat | 7.833 | 0.149 | 0.00 | 7.672 | 0.149 | 0.00 | 7.752 | 0.149 | 0.00 | 20.12 |
| B-flat | 8.431 | 0.148 | 0.00 | 8.461 | 0.134 | 0.00 | 8.446 | 0.141 | 0.00 | 25.95 |
| C-flat | 7.775 | 0.151 | 0.26 | 7.744 | 0.147 | 0.00 | 7.760 | 0.149 | 0.13 | 21.27 |
| D-flat | 7.545 | 0.187 | 0.49 | 7.786 | 0.174 | 0.00 | 7.666 | 0.180 | 0.25 | 28.14 |
| B-fixed | 8.302 | 0.139 | 0.00 | 7.976 | 0.138 | 0.00 | 8.139 | 0.139 | 0.00 | 23.18 |
| B-noJ | 8.210 | 0.145 | 0.00 | 8.213 | 0.137 | 0.00 | 8.211 | 0.141 | 0.00 | 23.97 |
| E-time-masked | 7.896 | 0.136 | 0.00 | 7.692 | 0.141 | 0.00 | 7.794 | 0.139 | 0.00 | 21.98 |
| SP* | 8.580 | 0.183 | 0.00 | 5.174 | 0.331 | 0.73 | 6.877 | 0.257 | 0.36 | 3.38 |
| logistic (Laya table only) | 5.782 | 0.549 | 102.03 | 7.069 | 0.403 | 0.00 | 6.425 | 0.476 | 51.02 | 156.33 |
| C-SP* | 7.484 | 0.249 | 0.46 | 7.596 | 0.197 | 0.00 | 7.540 | 0.223 | 0.23 | 43.61 |
| C (Laya prior, stream 20400) | 7.208 | 0.112 | 0.49 | 7.003 | 0.135 | 0.13 | 7.106 | 0.123 | 0.31 | 10.75 |
| LR-desc (argmax) | 5.782 | 0.549 | 102.03 | 7.069 | 0.403 | 0.00 | 6.425 | 0.476 | 51.02 | 156.33 |
| LR-desc (stochastic) | 7.514 | 0.281 | 0.00 | 8.014 | 0.218 | 0.00 | 7.764 | 0.250 | 0.00 | 53.59 |
| LR-desc+Laya (argmax) | 8.580 | 0.183 | 0.00 | 7.069 | 0.403 | 0.00 | 7.824 | 0.293 | 0.00 | 63.21 |
| LR-desc+Laya (stochastic) | 7.603 | 0.253 | 0.00 | 8.211 | 0.209 | 0.00 | 7.907 | 0.231 | 0.00 | 44.29 |
| C-BASE (= C-baseLaya) | 8.293 | 0.235 | 0.00 | 7.767 | 0.190 | 0.00 | 8.030 | 0.213 | 0.00 | 43.76 |
| FIX-T1 (throttle mean [0,25] lower) | 5.782 | 0.549 | 102.03 | 7.069 | 0.403 | 0.00 | 6.425 | 0.476 | 51.02 | 156.33 |

Notes: most children do not improve their parent, so medians are 0 for most routers (uniform median 0). FIX-T1 coincides with the argmax logistic rows because template 1 is in every seeds 6–10 pool (identical choices). AT6c seeds with 1–2 states weigh 1/5 each.
