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
