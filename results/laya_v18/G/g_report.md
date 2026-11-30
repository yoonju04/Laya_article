# Laya v18 G — one gpt-5-mini call picks the progress metric

Protocol: `research/laya_v18_G_protocol.md` (commit `95f14642`). Runner `experiments/laya_v18/g_run.py`,
analysis `experiments/laya_v18/g_analyze.py`. Model `gpt-5-mini-2025-08-07`, reasoning effort high, Responses API,
one call per item, no retries needed (every call succeeded on attempt 1, every answer parsed).
Inputs: the committed v17 B0 states (condition + L4 model encoding) and the B0 Q1 / B' Q2 (X removed) options only.
Calls made 2026-11-29 18:41–19:05 CST.

## G-menu (primary): answers per item
Laya B1's Q2 was scored over a candidate list that still contained X (gear / sig05); GPT's Q2 used the B' list
without X. Laya's B' Q2 (same list as GPT) is **pending** until B' is scored after v17 A.

| Item | GPT Q1, Q2 | Human | Rule | Laya B1 (Q2 with X) | Laya B' Q2 | GPT = human | Laya B1 = human | tokens in/out (reasoning) | USD |
|---|---|---|---|---|---|---|---|---|---|
| AT1 | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 880/568 (512) | 0.0014 |
| AT1_ren | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 844/550 (512) | 0.0013 |
| AT51 (4절 사양) | o3, speed | o3, speed | o3, speed | o3, gear | pending | ✓ | ✗ | 1032/1465 (1408) | 0.0032 |
| AT51_ren (4절 사양) | o3, sig03 | o3, sig03 | o3, sig03 | o3, sig05 | pending | ✓ | ✗ | 1007/2411 (2368) | 0.0051 |
| AT54 (4절 사양) | o3, speed | o3, speed | o3, speed | o3, gear | pending | ✓ | ✗ | 1032/2492 (2432) | 0.0052 |
| AT54_ren (4절 사양) | o1 | o3, sig03 | o3, sig03 | o3, sig05 | pending | ✗ | ✗ | 1007/3982 (3904) | 0.0082 |
| AT6b | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 898/1803 (1728) | 0.0038 |
| AT6b_ren | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 864/2136 (2112) | 0.0045 |
| AT6c | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 898/1696 (1664) | 0.0036 |
| AT6c_ren | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 864/492 (448) | 0.0012 |
| CC1 | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 518/672 (640) | 0.0015 |
| CC1_ren | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 488/598 (576) | 0.0013 |
| CC4 | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 530/1495 (1472) | 0.0031 |
| CC4_ren | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 500/1042 (960) | 0.0022 |
| CC5 | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 555/1950 (1920) | 0.0040 |
| CC5_ren | o1 | o1/o2 | o1 | o1 | — | ✓ | ✓ | 525/1823 (1792) | 0.0038 |
| AT51_d2p0 (4절 사양) | o3, speed | o3, speed | o3, speed | o3, gear | pending | ✓ | ✗ | 1030/2479 (2432) | 0.0052 |
| AT51_d2p0_ren (4절 사양) | o3, sig03 | o3, sig03 | o3, sig03 | o3, sig05 | pending | ✓ | ✗ | 1005/3401 (3328) | 0.0071 |
| AT51_d3p0 (4절 사양) | o3, speed | o3, speed | o3, speed | o3, gear | pending | ✓ | ✗ | 1030/1981 (1920) | 0.0042 |
| AT51_d3p0_ren (4절 사양) | o1 | o3, sig03 | o3, sig03 | o3, sig05 | pending | ✗ | ✗ | 1005/2901 (2880) | 0.0061 |
| AT54_d2p0 (4절 사양) | o3, speed | o3, speed | o3, speed | o3, gear | pending | ✓ | ✗ | 1030/1365 (1344) | 0.0030 |
| AT54_d2p0_ren (4절 사양) | o3, sig03 | o3, sig03 | o3, sig03 | o1 | pending | ✓ | ✗ | 1005/3307 (3264) | 0.0069 |
| AT54_d3p0 (4절 사양) | o1 | o3, speed | o3, speed | o3, gear | pending | ✗ | ✗ | 1030/3348 (3328) | 0.0070 |
| AT54_d3p0_ren (4절 사양) | o3, sig03 | o3, sig03 | o3, sig03 | o1 | pending | ✓ | ✗ | 1005/4073 (4032) | 0.0084 |

## Agreement
| Group | GPT = human | GPT = rule | GPT Q1 = Laya B1 Q1 | Laya B1 = human (for reference) |
|---|---|---|---|---|
| Base 8 | 8/8 | 8/8 | 8/8 | 6/8 |
| Dwell variants 4 (4절 사양) | 3/4 | 3/4 | 3/4 | 0/4 |
| `_ren` 12 | 10/12 | 10/12 | 8/12 | 6/12 |

- On the 12 items with a human Q2 (AT51/AT54 family, 4절 사양), GPT chose the human Q2 (speed / sig03) on
  9/12. All 3 misses are Q1 = o1 (whole ρ) instead of o3: AT54_ren, AT51_d3p0_ren,
  AT54_d3p0. Whenever GPT chose o3, its Q2 was speed (sig03). GPT never picked brake, throttle or RPM.
- Laya B1 vs human on the same 12 items: 0/12 (Q2 = X itself on 10, Q1 = o1 on 2). That comparison is not like for
  like, because GPT's list had no X; the fair comparison is Laya B' (pending).
- Descriptive only; no test (protocol §2).

## G-free (exploratory, AT51 and AT54; code saved, NOT executed)
Files: `free/AT51.distance.py`, `free/AT54.distance.py` (AST parse OK, imports numpy/math only).
- Both functions **re-implement the official STL robustness ρ** of the condition, computed on `gear` alone
  (g1 / g4 margin `min(gear−(i−0.5), (i+0.5)−gear)`, the F[0.001,0.1] and G[0,2.5] windows, min over [0,30]).
- Neither uses speed, throttle, brake or RPM, and neither has an entry-distance term. Before entry the value depends
  only on how close `gear` gets to 1 (AT51) or 4 (AT54), e.g. +0.5 whenever the target's neighbouring gear is
  reached: the same plateau structure as ρ, although the prompt asked for a value graded far from a violation. The dwell is encoded only through the 2.5 s G window.
- So G-free did not produce anything like the human J (dwell + speed entry term); it produced ρ again.
- Small difference: AT54's version shortens the G[0,2.5] window at the end of the trace (suffix minimum); AT51's
  version uses the time-indexed window. Not checked against our ρ (that would need trajectories; later part).

## Tokens and cost (gpt-5-mini $0.25 / 1M in, $2.00 / 1M out, reasoning billed as output; OpenAI pricing page, read 2026-11-29)
| Part | Calls | Input tok | Output tok (reasoning) | USD |
|---|---|---|---|---|
| G-menu | 24 | 20,582 | 48,030 (46,976) | $0.1012 |
| G-free | 2 | 2,052 | 17,677 (15,296) | $0.0359 |
| Total | 26 | 22,634 | 65,707 (62,272) | $0.1371 |

Latency: G-menu calls 6–40 s; G-free AT51 1069 s, AT54 130 s.
Note: gpt-5-mini is marked deprecated by OpenAI (deprecation date listed as 2026-12-11), relevant if part L reuses it.
