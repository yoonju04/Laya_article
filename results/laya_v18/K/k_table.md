# Laya v18 K — time and cost per counterexample (CE), from existing logs only

Protocol: `research/laya_v18_K_protocol.md` (commit `a6a2b7a5`). Script: `experiments/laya_v18/k_analyze.py`.
No simulation, MATLAB, GPU or LLM call was made for K.

v17 A numbers in this file are from a read-only copy of the PC's completed `results/laya_v17/A/campaigns.jsonl`
taken 2026-11-30 08:39 PST (America/Los_Angeles), `inputs/v17A_campaigns_pc_snapshot_0839PST.jsonl`.
All 140 v17 A campaigns are finished (U / U-D / R3-D: 20+20 per spec, seeds 21–40; R3: 10+10, seeds 21–30).
The earlier snapshot `inputs/v17A_campaigns_pc_snapshot_1835CST.jsonl` (2026-11-29 18:35 CST), in which
R3-D AT6c and R3 were still pending, is kept. Adding those finished arms is the planned K addendum
(protocol §1); see `research/laya_v18_deviations.md`.

Definitions. *Time per CE* = Σ campaign wall-clock / successes (the headline; it charges failed campaigns).
*Time to CE (successes)* = wall-clock of the successful campaigns only (every method stops at its first CE).
*Decision s/step* = GP: acq_s+feat_s; R3-s5/R3-D/R3: GPU `r3_score_s` per router step; U/U-D: per-step overhead
(t_wall increment − sim_s); LLM-F: gpt-5-mini `call_s` per call. Money: only LLM API calls, at gpt-5-mini
$0.25 / 1M input and $2.00 / 1M output tokens (reasoning billed as output), standard list price from
https://developers.openai.com/api/docs/pricing, read 2026-11-29. MATLAB and GPU time are **not** converted to
money (no hardware price has been stated); they appear as time. Methods are compared only within a spec.

| Method | Spec | Source | n | Succ | Mean TTFF | Campaign wall s, med (IQR) | Sim s, med | Decision s/step, med (IQR) | Time to CE (successes), med (IQR) | **Time per CE** (Σwall/succ) | Sims per CE | **USD per CE** | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GP-ρ | AT51 (4절 사양) | v17 B2 s11–50 | 40 | 0 | 101.0 | 101 (98–103) | 0.96 | 0.18 (0.11–0.24) | — | ∞ (0 succ) | ∞ | — |  |
| GP-J | AT51 (4절 사양) | v17 B2 s11–50 | 40 | 8 | 95.8 | 104 (94–112) | 0.96 | 0.81 (0.47–1.17) | 78 (74–86) | 8.4 min | 475 | — |  |
| GP-ρ | AT54 (4절 사양) | v17 B2 s11–30 | 20 | 3 | 93.7 | 104 (100–106) | 0.97 | 0.58 (0.28–0.79) | 55 (40–69) | 11.1 min | 619 | — |  |
| GP-J | AT54 (4절 사양) | v17 B2 s11–30 | 20 | 2 | 96.6 | 104 (100–108) | 0.96 | 0.70 (0.40–0.97) | 55 (51–60) | 17.1 min | 957 | — |  |
| U | AT6b | v13 Stage 3 s11–20 | 10 | 7 | 61.6 | 56 (42–84) | 0.89 | 0.04 (0.04–0.04) | 52 (35–56) | 1.5 min | 88 | — |  |
| U | AT6b | v17 A s21–40 | 20 | 15 | 57.5 | 34 (24–60) | 0.62 | 0.03 (0.03–0.04) | 27 (22–41) | 1.0 min | 76 | — |  |
| U-D | AT6b | v17 A s21–40 | 20 | 12 | 77.3 | 73 (61–91) | 0.88 | 0.04 (0.04–0.04) | 65 (48–70) | 2.1 min | 128 | — |  |
| GP-ρ | AT6b | v13 Stage 3 s11–20 | 10 | 7 | 69.7 | 71 (55–92) | 0.89 | 0.57 (0.36–0.75) | 56 (46–71) | 1.6 min | 99 | — |  |
| R3-s5 | AT6b | v13 App. A.1 s11–20 | 10 | 5 | 61.7 | 272 (106–428) | 0.84 | 3.55 (2.98–4.91) | 98 (62–129) | 8.8 min; +training on one spec: 1.89 h | 122 | — |  |
| R3-D | AT6b | v17 A s21–40 | 20 | 5 | 86.8 | 1,284 (691–1,375) | 0.88 | 14.50 (12.50–15.00) | 433 (231–506) | 1.18 h; +training on one spec: 2.92 h | 344 | — | per-step R3 score time from 20 per-eval logs on the box |
| R3 | AT6b | v17 A s21–30 | 10 | 6 | 56.6 | 322 (182–604) | 0.64 | 6.49 (5.11–12.82) | 199 (152–262) | 11.3 min; +training on one spec: 1.64 h | 94 | — | per-step R3 score time from 10 per-eval logs on the box |
| LLM-F | AT6b | v2_b3 | 24 | 24 | 4.5 | 281 (204–404) | — | 59.03 (45.60–75.05) | 281 (204–404) | 5.4 min | 4 | $0.053 | LLM-F's own logged ρ; per-sim time not logged |
| LLM-F | AT6b_ren | v15 A1 | 10 | 10 | 23.1 | 1,202 (1,006–1,730) | — | 73.24 (62.19–86.02) | 1,202 (1,006–1,730) | 29.8 min | 23 | $0.369 | LLM-F's own logged ρ; per-sim time not logged |
| LLM-F | AT6b_thr | v15 A1 | 10 | 10 | 4.6 | 262 (191–313) | — | 54.89 (42.66–63.59) | 262 (191–313) | 7.9 min | 5 | $0.046 | LLM-F's own logged ρ; per-sim time not logged |
| LLM-F | AT6b_thr2 | v16-A | 10 | 10 | 5.9 | 365 (256–660) | — | 62.89 (51.98–74.68) | 365 (256–660) | 7.8 min | 6 | $0.078 | LLM-F's own logged ρ; per-sim time not logged |
| U | AT6c | v13 Stage 3 s11–20 | 10 | 9 | 41.5 | 45 (23–59) | 0.88 | 0.04 (0.04–0.05) | 41 (20–54) | 0.8 min | 46 | — |  |
| U | AT6c | v17 A s21–40 | 20 | 13 | 58.8 | 52 (26–71) | 0.87 | 0.04 (0.03–0.04) | 29 (20–42) | 1.3 min | 90 | — |  |
| U-D | AT6c | v17 A s21–40 | 20 | 15 | 66.3 | 64 (44–85) | 0.87 | 0.04 (0.04–0.04) | 55 (33–75) | 1.4 min | 88 | — |  |
| GP-ρ | AT6c | v13 Stage 3 s11–20 | 10 | 9 | 54.5 | 45 (40–68) | 0.88 | 0.42 (0.27–0.68) | 44 (40–49) | 0.9 min | 60 | — |  |
| R3-s5 | AT6c | v13 App. A.1 s11–20 | 10 | 5 | 59.7 | 284 (93–449) | 0.59 | 4.21 (3.58–4.26) | 77 (2–140) | 8.7 min; +training on one spec: 1.89 h | 118 | — |  |
| R3-D | AT6c | v17 A s21–40 | 20 | 9 | 68.3 | 1,177 (362–1,318) | 0.84 | 13.86 (13.38–14.40) | 171 (87–442) | 30.6 min; +training on one spec: 1.48 h | 151 | — | per-step R3 score time from 20 per-eval logs on the box |
| R3 | AT6c | v17 A s21–30 | 10 | 4 | 70.7 | 859 (342–967) | 0.90 | 9.42 (8.31–10.40) | 172 (23–342) | 27.3 min; +training on one spec: 2.64 h | 175 | — | per-step R3 score time from 10 per-eval logs on the box |
| LLM-F | AT6c | v2_b3 | 24 | 24 | 4.6 | 301 (233–377) | — | 54.62 (42.85–65.89) | 301 (233–377) | 5.1 min | 5 | $0.051 | LLM-F's own logged ρ; per-sim time not logged |
| LLM-F | AT6c_ren | v15 A1 | 10 | 10 | 18.2 | 1,394 (795–1,859) | — | 71.61 (61.10–84.80) | 1,394 (795–1,859) | 23.4 min | 18 | $0.279 | LLM-F's own logged ρ; per-sim time not logged |
| LLM-F | AT6c_thr | v15 A1 | 10 | 10 | 4.3 | 301 (268–317) | — | 55.83 (44.41–64.98) | 301 (268–317) | 5.0 min | 4 | $0.049 | LLM-F's own logged ρ; per-sim time not logged |
| LLM-F | AT6c_thr2 | v16-A | 10 | 10 | 4.0 | 282 (241–336) | — | 61.88 (42.39–75.02) | 282 (241–336) | 5.2 min | 4 | $0.047 | LLM-F's own logged ρ; per-sim time not logged |
| LLM-F | CC4 | v2_b3 | 3 | 3 | 74.0 | 6,275 (5,523–6,492) | — | 77.84 (62.83–90.74) | 6,275 (5,523–6,492) | 1.64 h | 74 | $1.122 | LLM-F's own logged ρ; per-sim time not logged; excluded (no .done, incomplete): seeds [4] |
| LLM-F | CC5 | v2_b3 | 6 | 6 | 29.2 | 2,277 (2,034–3,664) | — | 91.52 (78.81–102.94) | 2,277 (2,034–3,664) | 47.1 min | 29 | $0.574 | LLM-F's own logged ρ; per-sim time not logged; excluded (no .done, incomplete): seeds [7] |

## R3 training cost (checkpoint `r3_ckpt_s1_5`, used by R3-s5, R3-D and R3)
| Item | Value |
|---|---|
| Training data | 42,362 pairwise rows from v9 OR-BEST, AT6b + AT6c seeds 1–5 |
| Oracle (out-of-budget) sims | 2,846 sims, 1,655 s summed sim time |
| Budget sims of the same 10 oracle campaigns | 297 sims, 5,703 s summed sim time (of which 5,254 s are two first-eval stalls of ~2,616 s each, AT6b s1 and AT6c s5) |
| Total MATLAB sims | 3,143 |
| GPU training | 24,039.5 s = 6.68 GPU-h on RTX 5070 Laptop 8 GB (peak alloc 6.54 GB) |
| Charged when amortised over one spec (protocol §3) | 31,398 s = 8.72 h |

Amortised over ONE spec (whole training charged to that spec's CEs):
- R3-D AT6b (v17 A s21–40): 2.92 h per CE (2.63 h if the two first-eval stalls are excluded); 973 MATLAB sims per CE (vs 344 without training).
- R3-D AT6c (v17 A s21–40): 1.48 h per CE (1.32 h if the two first-eval stalls are excluded); 500 MATLAB sims per CE (vs 151 without training).
- R3 AT6b (v17 A s21–30): 1.64 h per CE (1.40 h if the two first-eval stalls are excluded); 618 MATLAB sims per CE (vs 94 without training).
- R3 AT6c (v17 A s21–30): 2.64 h per CE (2.27 h if the two first-eval stalls are excluded); 961 MATLAB sims per CE (vs 175 without training).
- R3-s5 AT6b (v13 App. A.1 s11–20): 1.89 h per CE (1.60 h if the two first-eval stalls are excluded); 751 MATLAB sims per CE (vs 122 without training).
- R3-s5 AT6c (v13 App. A.1 s11–20): 1.89 h per CE (1.60 h if the two first-eval stalls are excluded); 747 MATLAB sims per CE (vs 118 without training).

## Conclusion (one line)
On AT6b/AT6c, **U (random edits) has the least time per counterexample (0.8–1.5 min, no API money)**, with GP-ρ
close (0.9–1.6 min); LLM-F needs by far the fewest simulations (4–5 per CE) but costs ~5 min and ~$0.05 per CE;
R3 (11.3 min on AT6b, 27.3 min on AT6c; 1.6–2.6 h with training), R3-s5 (8.7–8.8 min; 1.9 h with training) and
R3-D (30.6 min on AT6c, 1.18 h on AT6b; 1.5–2.9 h with training) are slower. On AT51/AT54
(4절 사양) only the GP arms have logs: GP-J 8.4 min per CE on AT51 (GP-ρ found none); GP-ρ 11.1 min on AT54.

## Notes and limits
- U v17 AT6b sim median 0.62 s vs ~0.88 s elsewhere is as logged (different lane load); nothing is corrected.
- R3-D per-step scoring (~14–15 s with all 20 logs; was ~16 s on the 4 logs available at the 18:35 CST snapshot)
  scores 240 ordered pairs per step in the logged steps (v17 A4: unbatched scoring);
  R3 steps are ~6.5–9.4 s; R3-s5 steps scored fewer pairs (e.g. 110) at ~3.6–4.2 s.
- LLM-F v2_b3 used seeds 1–24, U/U-D/R3-D v17 used 21–40, R3 v17 used 21–30, v13 arms 11–20: same spec, different seeds.
- Per-step R3 / R3-D times now use every finished per-eval log on the box; campaign wall-clock uses all campaigns.
  R3-D AT6b campaign walls were already complete in the 18:35 CST snapshot (time per CE still 1.18 h); only the
  decision-time median changed once the remaining logs were present.
- No v17 A campaign has a mid-run `t_wall` gap ≥ 5 min. The last A campaign ended 2026-11-30 00:06:48 PST,
  before the later overnight sleep, so A wall-clock values are not inflated by that sleep.
- LLM-F logs no per-simulation time; its wall-clock includes its own sims. LLM-F TTFF uses LLM-F's own ρ.
- LLM-F CC4 seed 4 and CC5 seed 7 have no `.done` (incomplete in v2_b3) and are excluded.
- No LLM-F log exists on AT51/AT54 yet (v18 part L, later), so no direct LLM-F vs GP comparison there.
