# Laya v19 deviations (append-only)

Each entry: time stamp (PST, UTC−8), what differs from `research/laya_v19_protocol.md` or from the spec (t580u), why.

[0] 2026-11-30 10:55 PST. Spec "실행 순서 2" says the GPU is used for B' scoring and for the v18 S Laya start-point
ranking while E2 runs. v18 S was cancelled by the user (t578u, "S는 하지마"), so the S start-point ranking slot is not
used. B' scoring had already finished (handled outside v19).

[1] 2026-11-30 10:52 PST. Correction of entry [0]: its time stamp "10:55 PST" is wrong; it was written at 10:28 PST
(commit ddb8f8c3). Content unchanged.

[2] 2026-11-30 10:41 PST. Correction of entry [1]: its time stamp "10:52 PST" is also wrong; it was written at
10:36 PST (commit b19f626e). From now on every stamp is read from the clock before writing.

[3] 2026-11-30 10:41 PST. E2 lanes: the spec says 3–4 E2 lanes in parallel with L. At launch (10:37 PST) v18 L ran 4
campaigns (4 MATLAB engines; user rule ≤ 5) with about 7.9 GB available RAM, so only **1** E2 lane fits
(5th engine; RAM − 2.4 GB ≥ 4 GB). L is not reduced (L has priority; parent instruction). The E2 orchestrator
(`sil_bench_laya_v19_E2` scheduled task, `control.json` max_lanes 1) adds lanes only through the §0 gates; raising
max_lanes is possible once L finishes. Label definitions, plan and seeds are unchanged; only wall time is affected.

[4] 2026-11-30 10:58 PST. User t584u: one auxiliary, non-decisive E4 metric is added — R3 scored with the 5C model
summary and without the SEARCH STATE block ("R3-5C"), compared with R3 (L4) on seeds 6–10 mean rank, to separate the
summary-shortening effect from the R7 results. Added to the protocol's E4 section as a marked addendum (the protocol
text is otherwise unchanged; no existing rule altered; not used for model choice, scoring method, or any verdict).
Also from t584u: the earlier "hold v19 GPU training" note (v20 prompt) is cancelled; E3 proceeds after E2 as planned.
MATLAB order per user: v18 L > v19 E2 > v20 R2 online > v19 E5 online.

[5] 2026-11-30 11:02 PST. User t585u: v18 L drained from 10:59:57 PST so E2 can use the freed MATLAB slots
(see `research/laya_v18_deviations.md` entry [L], same time). E2 `control.json` max_lanes 1 → 5; the E2 orchestrator
reads it live (heartbeat showed max_lanes 5 at 11:00:23 PST) and adds a lane per freed slot through its gates.
L resumes automatically when E2_DONE exists (watcher task `sil_bench_laya_v19_L_drain_watcher`, latest 2026-12-01
12:00 PST). E2 labels, plan and rules unchanged.

[6] 2026-11-30 12:46 PST. PC suspended (no reboot; last boot 2026-11-14) from about 11:30 to 12:44 PST: the E2 lane's
state 88 (AT6b_s5_e20) shows wall 4,466 s, and every heartbeat (E2, L, watcher) has a 74-minute gap. All processes
resumed by themselves (E2 orchestrator pid 9052, worker pid 67008, watcher pid 46676); nothing restarted, nothing
rerun. State 88 is a normal completed state (the suspension only lengthened its wall time; labels unaffected).
Power plan (read-only): sleep on AC = never, on battery = 180 s, hibernate never; the PC has a battery (on AC at
12:45 PST). Settings not changed.

[7] 2026-11-30 15:40 PST. E2 finished at 15:21:30 PST (499/499 states, 32,439 sims). No deviation in the labels; the
121 fewer simulations than planned are within-lane cache hits of identical inputs as the protocol allows
(`results/laya_v19/E2/verification.md`). For the E3 training JSONL the R3 trainer `experiments/laya_v13/pc_stage2_train.py`
is used unchanged (`--micro-batch 2`, as R3), so the config is identical by construction.

[8] 2026-11-30 15:48 PST. E3 started: scheduled task `sil_bench_laya_v19_E3` (chain pid 38984; build → R7a → R7b,
`experiments/laya_v19/pc_e3_chain.py`). PC-built JSONLs match the box build: R7a 77,444 rows (38,722 pairs, 379 states,
sha256 e9cf454e…), R7b 77,376 rows (38,688 pairs, sha256 9da87a44…). R7a training (pid 33296) started 15:39:23 PST,
steps advancing (~4.6 steps/s at 15:46–15:48 PST); GPU memory 7.8 / 8.15 GB (2.4 GB of it held by desktop apps; no
other GPU job; R3 server not running). Correction: entries [7] here and [L3] in v18 carry "15:40 PST" but were
written at 15:37 PST.
