# v20 R1x batch 2 — exploratory, added after seeing R1 (user t588u; deviations [18]–[20])

Not part of the R2 decision family. CPU only; no simulation; **no GPU job** (base-Laya table reused, [19]).

## 1. S1 training-label distribution (argmax of gold; exact ties split 1/n)

Source files (box, outside the repo):
- `/workspace/laya-ft-shared/s1/F1_Q1/train.jsonl` sha256 `2545ae6d8609c0a1c4a1bb5ec1cb2d557d2be770586cd1aa79acab2a04ba5467`
- `/workspace/laya-ft-shared/s1/F2_Q2/train.jsonl` sha256 `df64dbad55bac6e56e974e1dee0731d2e2161249653d21f239794b2f7707a587`
- `/workspace/laya-ft-shared/s1/F3_Q345/train.jsonl` sha256 `d69463b613fbfd2cacedd5f8f348ef37579799c4fb0802b12bf90a769ae59e07`
- `/workspace/laya-ft-shared/s1/F4_Q6/train.jsonl` sha256 `dcbcc1ac0bef6f587dc0b8e9d5176f9bec6defc6edd47820935bb920eec14028`
- `/workspace/laya-ft-shared/s1/F5_Q7/train.jsonl` sha256 `ca480f09c5089ba0c92aed070d2d213f73fe25bd8abf8e7bc4e59c31a36fb012`

| family / question | rows | ties | argmax counts | mean gold probability |
|---|---:|---:|---|---|
| F1_Q1/Q1 | 165 | 0 | brake 161, throttle 4 | brake 0.912, throttle 0.088 |
| F2_Q2/Q2 | 310 | 44 | 1 103, 2 60, 4 34, 8 113 | 1 0.243, 2 0.251, 4 0.259, 8 0.246 |
| F3_Q345/Q3 | 330 | 53 | 1 189.5, 2 140.5 | 1 0.512, 2 0.488 |
| F3_Q345/Q4 | 271 | 41 | 1 64.25, 2 78.25, 3 86.25, 4 42.25 | 1 0.248, 2 0.256, 3 0.270, 4 0.226 |
| F3_Q345/Q5 | 209 | 38 | 1 21.75, 2 29.75, 3 21.75, 4 35.75, 5 30.75, 6 27.75, 7 32.75, 8 8.75 | 1 0.117, 2 0.134, 3 0.126, 4 0.134, 5 0.138, 6 0.125, 7 0.124, 8 0.102 |
| F4_Q6/Q6 | 313 | 44 | max 59, mean 197, min 40, slope 17 | max 0.326, mean 0.333, min 0.262, slope 0.079 |
| F5_Q7/Q7 | 1181 | 0 | higher 612, lower 569 | higher 0.518, lower 0.482 |

**F1 confirmed: brake 161 : throttle 4** (165 rows, 0 ties; mean gold P(brake) 0.912).

## 2. Base Laya (no fine-tune) vs S1 table

Base table `results/laya_v6/direct_edit/tables/l0_base_table.jsonl` (sha256 a51f1500ee328019dded3bfc87b8f02826c5cfffa68e8be2d4c2475e36fa63fb), same 938 question cells as S1 (sha 496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43).

| spec | F1 P(brake)/P(throttle) p0, p1: S1 | BASE | support L_F1 throttle / brake: S1 | BASE |
|---|---|---|---|---|
| AT6b | 9.24, 6.97 | 0.054, 0.216 | 0.522 / 1.478 | 1.494 / 0.506 |
| AT6c | 9.82, 7.35 | 0.058, 0.166 | 0.511 / 1.489 | 1.516 / 0.484 |

Per-family mean option probabilities (cell average) are in `basetable_compare.json`. In short: S1 F2/F3 are ≈ uniform, F4 penalises slope (0.056), F5 says 'higher' ≈ 0.99 for both conditions; BASE F2 prefers scale 2 (≈ 0.5), F3 is non-uniform, F4 ≈ flat (slope 0.22–0.24), F5 ≈ 0.5.

## 3. All routers: mean rank, top-3, mean improvement max(0, ρ_parent − ρ_child)

| router | AT6b rank | AT6b top-3 | AT6b impr. | AT6c rank | AT6c top-3 | AT6c impr. | macro rank | macro top-3 | macro impr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| oracle-best (reference) | 1 | 1 | 201.01 | 1 | 1 | 145.50 | | | 173.25 |
| uniform (reference) | 8.428 | .191 | 27.81 | 8.335 | .192 | 21.00 | 8.381 | .191 | 24.40 |
| A | 7.452 | 0.154 | 14.84 | 6.836 | 0.230 | 11.55 | 7.144 | 0.192 | 13.19 |
| B | 8.370 | 0.178 | 24.82 | 8.526 | 0.173 | 18.66 | 8.448 | 0.176 | 21.74 |
| C | 7.128 | 0.154 | 11.01 | 6.955 | 0.210 | 11.99 | 7.041 | 0.182 | 11.50 |
| D | 7.152 | 0.271 | 29.72 | 6.960 | 0.304 | 8.24 | 7.056 | 0.288 | 18.98 |
| E | 7.835 | 0.184 | 26.27 | 7.711 | 0.208 | 21.53 | 7.773 | 0.196 | 23.90 |
| F | 8.351 | 0.080 | 8.77 | 9.682 | 0.211 | 27.96 | 9.016 | 0.146 | 18.37 |
| G | 8.416 | 0.113 | 4.08 | 8.378 | 0.103 | 4.13 | 8.397 | 0.108 | 4.10 |
| U-sim | 8.513 | 0.190 | 28.02 | 8.582 | 0.172 | 21.30 | 8.548 | 0.181 | 24.66 |
| A-flat | 7.833 | 0.196 | 24.02 | 7.672 | 0.211 | 16.21 | 7.752 | 0.204 | 20.12 |
| B-flat | 8.431 | 0.192 | 30.40 | 8.461 | 0.172 | 21.50 | 8.446 | 0.182 | 25.95 |
| C-flat | 7.775 | 0.200 | 24.54 | 7.744 | 0.209 | 18.00 | 7.760 | 0.205 | 21.27 |
| D-flat | 7.545 | 0.226 | 32.82 | 7.786 | 0.248 | 23.47 | 7.666 | 0.237 | 28.14 |
| B-fixed | 8.302 | 0.182 | 25.87 | 7.976 | 0.197 | 20.49 | 8.139 | 0.190 | 23.18 |
| B-noJ | 8.210 | 0.195 | 26.93 | 8.213 | 0.189 | 21.02 | 8.211 | 0.192 | 23.97 |
| E-time-masked | 7.896 | 0.182 | 24.12 | 7.692 | 0.196 | 19.83 | 7.794 | 0.189 | 21.98 |
| SP* | 8.580 | 0.293 | 2.27 | 5.174 | 0.389 | 4.50 | 6.877 | 0.341 | 3.38 |
| logistic (Laya table only) | 5.782 | 0.601 | 188.51 | 7.069 | 0.487 | 124.14 | 6.425 | 0.544 | 156.33 |
| C-SP* | 7.484 | 0.317 | 54.72 | 7.596 | 0.248 | 32.50 | 7.540 | 0.282 | 43.61 |
| C (Laya prior, stream 20400) | 7.208 | 0.153 | 11.13 | 7.003 | 0.206 | 10.37 | 7.106 | 0.180 | 10.75 |
| LR-desc (argmax) | 5.782 | 0.601 | 188.51 | 7.069 | 0.487 | 124.14 | 6.425 | 0.544 | 156.33 |
| LR-desc (stochastic) | 7.514 | 0.348 | 67.03 | 8.014 | 0.276 | 40.14 | 7.764 | 0.312 | 53.59 |
| LR-desc+Laya (argmax) | 8.580 | 0.293 | 2.27 | 7.069 | 0.487 | 124.14 | 7.824 | 0.390 | 63.21 |
| LR-desc+Laya (stochastic) | 7.603 | 0.342 | 52.15 | 8.211 | 0.264 | 36.42 | 7.907 | 0.303 | 44.29 |
| C-baseLaya | 8.293 | 0.295 | 55.33 | 7.767 | 0.248 | 32.20 | 8.030 | 0.272 | 43.76 |

All R1/R1x mean-rank values reproduce the committed numbers exactly (`reproduces_committed`: all True). Improvement is in ρ units (states with ρ_parent in the hundreds dominate the mean).

