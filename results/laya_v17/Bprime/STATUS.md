# Laya v17 B' status

Protocol: `research/laya_v17_Bprime_protocol.md`. Menu: `results/laya_v17/Bprime/menu.json` (Q2 candidates exclude discrete X). Scorer: `experiments/laya_v17/bprime_score.py`.
Model: untrained base Laya (`convaiinnovations/laya/multilingual`), same as B1. Q1 was not rescored (frozen v17 B1 choices).

**Scored** on the PC, 2026-11-30. Launch ~08:49 PST; model load 4265.33 s (R3 score server was left loaded on port 50613); pairwise Q2 scoring 2.84 s; outputs written 10:00:49 PST. `bprime_run.err` is empty. The scorer was not rerun after that.

Results: `bprime_scores.json`, `bprime_table.md`. 24/24 items. Q2 asked on 10 items (frozen B1 Q1 in {o3, o4, o6}). Human-Q2 agreement 6/10 = 0.6 among items where Q2 was asked (2/2 on the base AT51 and AT54). Max state tokens 849, max seq tokens 886, none over 1024.

**Verdict (protocol §2).** Laya's B' Q2 on base AT51 and on base AT54 is **speed**. LJ' is the human J of v17 B (`01c80fe51acd`, o3+speed). **No online GP-LJ' or GP-RJ run is performed.** (The dwell and `_ren` rows are not inputs to this rule.)
