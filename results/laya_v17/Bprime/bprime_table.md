# Laya v17 B' — Q2 rescore with discrete X excluded

Untrained base Laya (`convaiinnovations/laya/multilingual`). Q1 is the frozen v17 B1 choice (not rescored).
Q2 is asked only when that Q1 is o3, o4 or o6. AT51 / AT54 rows are **4절 사양**.

| spec | label | frozen B1 Q1 | Q2 asked | human Q2 | rule Q2 | Laya Q2 | Q2 gap | agrees human Q2 |
|---|---|---|---|---|---|---|---:|---|
| AT1 |  | o1 | no | — | — | — | — | — |
| AT1_ren |  | o1 | no | — | — | — | — | — |
| AT51 | 4절 사양 | o3 | yes | speed | speed | speed | 0.023933333333333362 | yes |
| AT51_ren | 4절 사양 | o3 | yes | sig03 | sig03 | sig02 | 0.03541666666666671 | no |
| AT54 | 4절 사양 | o3 | yes | speed | speed | speed | 0.022599999999999953 | yes |
| AT54_ren | 4절 사양 | o3 | yes | sig03 | sig03 | sig02 | 0.031066666666666687 | no |
| AT6b |  | o1 | no | — | — | — | — | — |
| AT6b_ren |  | o1 | no | — | — | — | — | — |
| AT6c |  | o1 | no | — | — | — | — | — |
| AT6c_ren |  | o1 | no | — | — | — | — | — |
| CC1 |  | o1 | no | — | — | — | — | — |
| CC1_ren |  | o1 | no | — | — | — | — | — |
| CC4 |  | o1 | no | — | — | — | — | — |
| CC4_ren |  | o1 | no | — | — | — | — | — |
| CC5 |  | o1 | no | — | — | — | — | — |
| CC5_ren |  | o1 | no | — | — | — | — | — |
| AT51_d2p0 | 4절 사양 | o3 | yes | speed | speed | speed | 0.045666666666666744 | yes |
| AT51_d2p0_ren | 4절 사양 | o3 | yes | sig03 | sig03 | sig02 | 0.015466666666666518 | no |
| AT51_d3p0 | 4절 사양 | o3 | yes | speed | speed | speed | 0.038316666666666666 | yes |
| AT51_d3p0_ren | 4절 사양 | o3 | yes | sig03 | sig03 | sig02 | 0.012466666666666626 | no |
| AT54_d2p0 | 4절 사양 | o3 | yes | speed | speed | speed | 0.04153333333333331 | yes |
| AT54_d2p0_ren | 4절 사양 | o1 | no | sig03 | sig03 | — | — | — |
| AT54_d3p0 | 4절 사양 | o3 | yes | speed | speed | speed | 0.03894999999999993 | yes |
| AT54_d3p0_ren | 4절 사양 | o1 | no | sig03 | sig03 | — | — | — |

Q2 asked on 10 of 24 items.
Agreement with human Q2 (items where Q2 is asked): 6/10 = 0.6

## Decision rule (protocol §2; no online run in B')

{
  "rule": "if Laya B' Q2 on base AT51 and AT54 is speed, LJ' = human J (01c80fe51acd, o3+speed); no online run",
  "at51_q2": "speed",
  "at54_q2": "speed",
  "lj_prime": "human J 01c80fe51acd (o3+speed)",
  "online": "none",
  "next_step": "none (LJ' equals human J; no GP-LJ' or GP-RJ)"
}

Max state tokens: 849; max seq tokens: 886; any over 1024: False
