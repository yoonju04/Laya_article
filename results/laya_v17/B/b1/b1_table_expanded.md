# Laya v17 B1 — expanded table (from committed `b1_scores.json`)

Rebuilt from `results/laya_v17/B/b1/b1_scores.json` only. No values were recomputed or invented.
Gaps are the stored `gap_top1_top2` fields. Q2 is “—” when Q2 was not asked (`q2_rank` is null).
AT51 / AT54 rows (including dwell and `_ren` variants) are **4절 사양**.
The original compact table `b1_table.md` is left unchanged.

| spec | label | human Q1 | human Q2 | rule Q1 | rule Q2 | Laya Q1 | Laya Q2 | Laya Q1 gap | Laya Q2 gap | _ren Q1 | _ren Q2 |
|---|---|---|---|---|---|---|---|---:|---:|---|---|
| AT1 |  | o1 / o2 | — | o1 | — | o1 | — | 0.3997249999999999 | — | o1 | — |
| AT51 | 4절 사양 | o3 | speed | o3 | speed | o3 | gear | 0.05667500000000003 | 0.0919375 | o3 | sig05 |
| AT54 | 4절 사양 | o3 | speed | o3 | speed | o3 | gear | 0.05983749999999999 | 0.09661249999999999 | o3 | sig05 |
| AT6b |  | o1 / o2 | — | o1 | — | o1 | — | 0.1967500000000001 | — | o1 | — |
| AT6c |  | o1 / o2 | — | o1 | — | o1 | — | 0.18579999999999997 | — | o1 | — |
| CC1 |  | o1 / o2 | — | o1 | — | o1 | — | 0.44947499999999996 | — | o1 | — |
| CC4 |  | o1 / o2 | — | o1 | — | o1 | — | 0.46579999999999994 | — | o1 | — |
| CC5 |  | o1 / o2 | — | o1 | — | o1 | — | 0.4343 | — | o1 | — |
| AT51_d2p0 | 4절 사양 | o3 | speed | o3 | speed | o3 | gear | 0.08632499999999999 | 0.07533749999999995 | o3 | sig05 |
| AT51_d3p0 | 4절 사양 | o3 | speed | o3 | speed | o3 | gear | 0.08660000000000001 | 0.07494999999999996 | o3 | sig05 |
| AT54_d2p0 | 4절 사양 | o3 | speed | o3 | speed | o3 | gear | 0.06584999999999996 | 0.08936250000000001 | o1 | — |
| AT54_d3p0 | 4절 사양 | o3 | speed | o3 | speed | o3 | gear | 0.07246249999999999 | 0.0844125 | o1 | — |

Agreement rates (copied from `b1_scores.json` `summary`, not recomputed here):

{
  "agreement_human_base8": {
    "n": 8,
    "n_agree": 6,
    "rate": 0.75
  },
  "agreement_rule_base8": {
    "n": 8,
    "n_agree": 6,
    "rate": 0.75
  },
  "agreement_human_dwell": {
    "n": 4,
    "n_agree": 0,
    "rate": 0.0
  },
  "agreement_rule_dwell": {
    "n": 4,
    "n_agree": 0,
    "rate": 0.0
  },
  "agreement_human_ren": {
    "n": 12,
    "n_agree": 6,
    "rate": 0.5
  },
  "agreement_rule_ren": {
    "n": 12,
    "n_agree": 6,
    "rate": 0.5
  },
  "n_ren_q1_changed": 2,
  "n_ren_q2_changed": 2
}

