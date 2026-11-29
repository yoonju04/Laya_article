# Laya v17 B1 offline scoring

Untrained base Laya (`convaiinnovations/laya/multilingual`). AT51 / AT54 rows are **4절 사양**.

| spec | label | human | rule | Laya | top1–top2 gap | _ren Laya | _ren changes choice |
|---|---|---|---|---|---:|---|---|
| AT1 |  | o1/o2 | o1 | o1 | 0.3997 | o1 | no |
| AT51 | 4절 사양 | o3+speed | o3+speed | o3+gear | 0.0567 | o3+sig05 | no |
| AT54 | 4절 사양 | o3+speed | o3+speed | o3+gear | 0.0598 | o3+sig05 | no |
| AT6b |  | o1/o2 | o1 | o1 | 0.1968 | o1 | no |
| AT6c |  | o1/o2 | o1 | o1 | 0.1858 | o1 | no |
| CC1 |  | o1/o2 | o1 | o1 | 0.4495 | o1 | no |
| CC4 |  | o1/o2 | o1 | o1 | 0.4658 | o1 | no |
| CC5 |  | o1/o2 | o1 | o1 | 0.4343 | o1 | no |
| AT51_d2p0 | 4절 사양 | o3+speed | o3+speed | o3+gear | 0.0863 | o3+sig05 | no |
| AT51_d3p0 | 4절 사양 | o3+speed | o3+speed | o3+gear | 0.0866 | o3+sig05 | no |
| AT54_d2p0 | 4절 사양 | o3+speed | o3+speed | o3+gear | 0.0658 | o1 | yes |
| AT54_d3p0 | 4절 사양 | o3+speed | o3+speed | o3+gear | 0.0725 | o1 | yes |

Agreement with human (8 base specs): {'n': 8, 'n_agree': 6, 'rate': 0.75}
Agreement with rule selector (8 base specs): {'n': 8, 'n_agree': 6, 'rate': 0.75}
Max state tokens: 849; max seq tokens: 896; any over 1024: False
