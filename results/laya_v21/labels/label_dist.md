# v21 step 2 — family label distribution (E2 training states only)

States: 379 ({'v9_oracle': 179, 'R3-s5': 127, 'R3-D': 73}); labels per state (mean): 13.67. Rule: rank-softmax, tau_lab 0.1, tie 0.001. 'Argmax share' = share of labelled states whose best value is v; '> 80%' triggers re-weighting.

| Question type | Labels | Argmax share | Mean soft mass | > 80%? |
|---|---|---|---|---|
| F1 signal (Q1) | 375 | throttle 65.3%, brake 34.7% | throttle 0.55, brake 0.45 | no |
| F2 size (Q2) | 757 | 2 37.1%, 4 32.9%, 1 30.0% | 1 0.33, 2 0.28, 4 0.39 | no |
| F3 position, quarters (Q4) | 758 | 2 62.0%, 1 38.0% | 1 0.38, 2 0.62 | no |
| F4 statistic (Q6) | 757 | mean 70.0%, slope 30.0% | mean 0.65, slope 0.35 | no |
| F5 direction (Q7) | 2533 | higher 63.2%, lower 36.8% | lower 0.38, higher 0.62 | no |

## By signal (argmax share)

| Type / signal | n | share |
|---|---|---|
| F2 size (Q2) | brake | 378 | 2 58.7%, 1 27.2%, 4 14.0% |
| F2 size (Q2) | throttle | 379 | 4 51.7%, 1 32.7%, 2 15.6% |
| F3 position, quarters (Q4) | brake | 379 | 1 51.5%, 2 48.5% |
| F3 position, quarters (Q4) | throttle | 379 | 2 75.5%, 1 24.5% |
| F4 statistic (Q6) | brake | 378 | mean 72.8%, slope 27.2% |
| F4 statistic (Q6) | throttle | 379 | mean 67.3%, slope 32.7% |
| F5 direction (Q7) | brake | 1106 | higher 52.8%, lower 47.2% |
| F5 direction (Q7) | throttle | 1427 | higher 71.3%, lower 28.7% |

## By spec (argmax share)

| Type / spec | n | share |
|---|---|---|
| F1 signal (Q1) | AT6b | 212 | throttle 63.7%, brake 36.3% |
| F1 signal (Q1) | AT6c | 163 | throttle 67.5%, brake 32.5% |
| F2 size (Q2) | AT6b | 431 | 2 39.2%, 4 37.4%, 1 23.4% |
| F2 size (Q2) | AT6c | 326 | 1 38.7%, 2 34.4%, 4 27.0% |
| F3 position, quarters (Q4) | AT6b | 432 | 2 66.4%, 1 33.6% |
| F3 position, quarters (Q4) | AT6c | 326 | 2 56.1%, 1 43.9% |
| F4 statistic (Q6) | AT6b | 431 | mean 76.6%, slope 23.4% |
| F4 statistic (Q6) | AT6c | 326 | mean 61.3%, slope 38.7% |
| F5 direction (Q7) | AT6b | 1440 | higher 64.7%, lower 35.3% |
| F5 direction (Q7) | AT6c | 1093 | higher 61.2%, lower 38.8% |
