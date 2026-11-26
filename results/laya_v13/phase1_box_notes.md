# v13 Phase 1 box analysis notes (2026-11-26, ~2:05 PM CST)

Interim. Not the results report (`research/laya_v13_results.md` comes after R3).
Numbers: `phase1_box_analysis.json`. Script: `experiments/laya_v13/analyze_phase1_box.py`.

- Stage 1 (seeds 6-10, 120 steps, 9 campaigns with steps): R1 and R2 both FAIL (mean rank > 4.0; campaign p = 1.0 / 0.508).
  Deviation to flag: protocol section 1 lists Stage 1 on all 299 steps (N=20); R1/R2 were scored on seeds 6-10 only.
- R4 offline FAIL (from earlier run). R3 pending (training at the time of writing).
- Stage 3 (U, A, R4-online; 20 campaigns each; 3,477 sims of the 6,000 cap):
  R4-online vs U 7 faster / 8 slower / 5 ties, p_holm = 1.0; R4-online vs A 9 / 6 / 5, p_holm = 1.0;
  successes U 16, A 16, R4-online 13. Both ridge verdicts not supported.
- CRN: first 12 Sobol initial points identical across arms in all 20 campaigns. ttff 1-2 hits
  (AT6b s20, AT6c s14, AT6c s20) are Sobol initial points shared by all arms -> ties, dropped by the sign test.
- `.err` files contain only scipy "Sobol balance properties require n to be a power of 2" warnings.
