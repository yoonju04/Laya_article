# v16-A progress notes (CST)
- 19:0x protocol committed 21bd6a49 (before any selection compute); selection code 73e78cc1; run code 8d63f2d8.
- 19:05–19:23 selection sims on PC (cx 48 replays + Sobol 2000, 3 engines) — all after the protocol commit; no [B] deviation.
- 19:25 selection committed 8899329f: AT6b_thr2 rpm<2825, speed<47 (T_own 0.083, T_all 0.062, N 6/N0 9 = 0.67);
  AT6c_thr2 rpm<2825, speed<61 (T_own 0.083, T_all 0.062, N 5/9 = 0.56). Table: select/selection_table.md.
- 19:25:41 orchestrator started on PC (cmd 66656 → python 2648/19580), lanes 3, cap $15. U CRN check passed; U done 19:46:40 (20/20).
- 19:50 LLM-F: 7 done, 3 running (AT6c s15, AT6b s15, AT6b s16 at 19:50:42), 10 queued; spent $0.44. No duplicates; nothing killed.
- 20:22:29 last LLM-F campaign ended; 20:22:49–20:24:09 replay (import_llmfals --replay falsifying) rc=0: 20/20 counterexamples confirmed, 0 disagreements; ORCH DONE 20:24:09.
- Verdict (protocol §4, v15 A rules): r_LLM = 4/5 = 0.80, r_U = 47.5/54.5 = 0.87, sign test 7 slower / 10 faster / 3 ties, p = 0.63 → no signal → pre-written reading "이름 뜻으로 추론".
  Cost $1.25 (99 calls, 0 random fallbacks) of the $15 cap. Analysis: analysis/a_analyze.json. No deviations recorded.

- 23:38–23:44 (t559u): post-hoc orig-vs-`_thr2` scoring. Deviations file created (`research/laya_v16A_deviations.md`) with a [B] entry (궤적 미저장으로 재생 필요) *before* any replay. 79 unique LLM-F inputs replayed (20 final CX traces rescored from report CSVs; no LLM calls); U (1,155) rescored from logged margins (identity 0 failures). LLM-F orig_not_thr2 14/99 (14.1%), first-eval median 3; U 32/1,155 (2.8%), median 34. Exact copies of the 48 v2_b3 CXs: LLM-F 1, U 0. Write-up: `analysis/posthoc_orig_not_thr2.md`. Verdict rules unchanged.
