# Laya v18 deviations log (shared by all v18 parts; append only, timestamped CST)

[A] = procedure / infra. [B] = anything touching selection, data, analysis or a frozen constant.
v18 protocols (`research/laya_v18_*_protocol.md`) are never edited after their commits; departures go here.

Created together with the part K protocol commit, with no departures yet.

[A] 2026-11-30 00:00 CST (new standing rules, 윤주 님 t567u). LLM logs are committed only after the secret check passes,
with encrypted reasoning fields (e.g. `encrypted_content`) removed. Note: the G raw `*.response.json` files committed
in `37aaa299` (before this rule) still contain the API's `encrypted_content` blobs (no key; verified); they are left as
committed and the rule applies from now on.

[A] 2026-11-30 00:10 CST (disclosure). The PC's LLM-F output folder already has AT51/AT54 LLMGB runs for seeds 1–3
(older, not v18). v18 L uses seeds 11–30 only; nothing from those files is used.

[B] 2026-11-30 00:20 CST, before any L launch. L protocol §3 rate metric changed. Reason: a pre-launch check of the
finished v17 A R3 campaigns showed the raw step time (t_wall increment) varies 5.8–14.5 s per campaign with the number
of scored pairs (90–240), so a 40-step median could move >10 % with no slowdown. New metric: median of
(t_wall increment / r3_n_pairs) on R3 router steps (seconds per scored pair; 55–63 ms per pair within s21–s24,
37–42 ms within s25–s26, i.e. stable within a regime). Baseline = the latest 60 such steps written before the first
L launch (current regime), not all finished campaigns. Window (latest 40 after launch), the ≥ 30-step minimum and the
1.10 threshold are unchanged.

[A] 2026-11-30 00:21 CST (timestamp correction). The three entries above stamped 00:00, 00:10 and 00:20 CST were
actually written between 2026-11-29 23:59 and 2026-11-30 00:01 CST, before the first L launch (00:02:14 CST). Their
content is unchanged.

[A] 2026-11-30 00:02–00:20 CST. L started with 1 lane at 00:02:14 CST (LLM-F seed 11; free RAM 9.95 GB before,
MATLAB 1 → 2). v17 A rate baseline (latest 60 R3 steps before launch, 23:47–00:02 CST): 42.1 ms per scored pair.
At 00:07:17 CST the rule measured 64.6 ms per pair over 54 post-launch steps (ratio 1.536 > 1.10) and **paused new L
launches until v17 A ends** (protocol §3 as amended; seed 11 keeps running, not cut). Ratio at 00:19 CST: 1.554
(99 steps). Context recorded, not used to override the rule: (i) the slower level equals v17 A's own earlier level
(AT6b R3 s21–s24: 55–63 ms per pair, before L existed); the 42 ms level was only s25–s26; (ii) from 00:04:08 CST an
unknown `cmd.exe` (pid 26772, parent svchost pid 5672 with no registered service, owner omen, command line not readable)
has used ~79 % of the 32 logical CPUs; it is not ours and was not killed (standing rule: report, do not kill);
(iii) the L lane's MATLAB (pid 62324) used ~0.2 % CPU and no GPU while waiting for API calls. The slowdown is in
the GPU scoring step (r3_score_s per pair 37–39 → 59–64 ms).

[A] 2026-11-30 00:22 CST. Cost-cap reserve raised from $1.50 to $2.20 per running/new campaign (code gate G5).
Reason: seed 11 cost $0.213 for its first 11 calls (~$0.019 per call, rising with history length), so a 100-call
campaign costs about $1.9–2.0 and a $1.50 reserve could let the $60 cap be overshot. The cap itself is unchanged.
Consequence (projection, not a result): about 28–31 of the 40 campaigns fit under $60 if most AT51 campaigns use all
100 calls; with the interleaved job order both arms stay balanced up to the seed where the cap stops new launches.

[A] 2026-11-30 00:27 CST (clarification of the entry above). The updated file is on the PC, but the orchestrator
already running (pid 50556, started 00:02 CST) still holds the $1.50 reserve in memory. It is not restarted now: the
orchestrator, its LLM-F child and the v17 watchdog all run inside Task Scheduler job objects, and ending the task
instance could take the running LLM-F campaign down with it. The $2.20 reserve takes effect at the next orchestrator
start. Until then the cap can be overshot only once spending is within about $0.70 × running campaigns of $60
(far off: $0.21 spent now).

[A] 2026-11-30 00:49 CST, user decision (t571u): L cost cap raised from $60 to $85. Reason (user, close to verbatim):
"호출당 실제 비용이 약 $0.019로 처음 추정($0.011)보다 높아서, $60 상한이면 LLM-F 팔이 약 14개에서 멈추고, 그 경우
LLM-F가 0/14여도 Fisher p ≈ 0.07이라 사전등록한 주 판정이 성립하지 않음." Seeds 11–30, the arms, the budget and the
verdict rule (protocol §2) are unchanged. The optional AT54 LLM-F run is not started. Code gate G5 is now
spent + $2.20 × (running + 1) ≤ $85 (`CAP_USD = 85.0`), in effect from the orchestrator start at 00:50:37 CST.

[A] 2026-11-30 00:50 CST, rate gate re-evaluated at the user's request (t568u/t569u: "다시 해봐"; the high-CPU
`cmd.exe` pid 26772 noted at 00:20 CST is, per the user, probably her own earlier job, not malware; it was never killed
and had exited by 00:48:46 CST). Measurements (seconds per scored R3 pair, baseline 42.1 ms, n=60):
- AT6c R3 s21 (00:17–00:33 CST, while pid 26772 was running): median 69.9 ms (×1.66).
- AT6c R3 s22 lines 1–63: ~66–69 ms; from line 64 on (t_wall 862.98 s, about 00:47:47 CST) a step change to a median of
  about 31 ms (×0.74, 19 steps to 00:50 CST), so the slowdown ended when the user's process ended, while the L lane kept
  running. This supports attributing the slowdown to the user's process, not to L.
Action: the orchestrator's rate state was reset (rate_paused false, rate_lanes 2, measurement window `since` = from
AT6c R3 s22 line 64), so the §3 rule keeps monitoring from the fast regime with 2 lanes (above 1.10 it goes back to 1 lane,
then pause). Free RAM 9.41 GB before (7.74 GB with 2 lanes, MATLAB 3 of 5). The second lane (LLM-F-GB seed 11) started
at 00:50:38 CST. The event line written to `results/laya_v18/L/events.jsonl` carries the stamp 00:52:00; it was
actually written at about 00:50:30 CST.
Also observed: the first orchestrator (pid 50556) exited on its own at about 00:48 CST (Task Scheduler last result
0xC000013A, console Ctrl+C/close), at about the time the user's process ended; it was not stopped by us. Its child LLM-F
seed 11 (pid 72984) kept running and was adopted by the new orchestrator (pid 32892) at 00:50:37 CST; nothing was killed.

[K] 2026-11-30 08:42 PST / 10:42 CST (America/Los_Angeles; the box and PC clocks are now PST). After v17 part A finished, `k_analyze.py` was rerun on a complete read-only snapshot of the PC `campaigns.jsonl` (`results/laya_v18/K/inputs/v17A_campaigns_pc_snapshot_0839PST.jsonl`). AT6c R3-D (20/20, seeds 21–40) and R3 on AT6b and AT6c (10/10 each, seeds 21–30) are added to `k_table.md`. This is the planned addendum in protocol §1 (R3 was "pending until its campaigns exist; added later as a deviation-logged addendum"). No K quantity or comparison rule was changed. The 2026-11-29 18:35 CST snapshot is kept. R3-D AT6b campaign walls were already complete in that snapshot (time per CE still 1.18 h); its per-step decision time is now from all 20 per-eval logs (it was from 4).

[S] 2026-11-30 11:02 PST / 13:02 CST. User decision t578u ("S는 하지마", received shortly after 10:07 PST / 12:07 CST):
part S is cancelled and will not run. Nothing of S had been computed (no Laya start-point ranking, no simulation);
`research/laya_v18_S_protocol.md` stays as committed, unexecuted. Its GPU slot is unused (also noted in v19 deviation [0]).

[L] 2026-11-30 11:02 PST / 13:02 CST, user instruction t585u: **L temporarily drained** so that v19 E2 finishes
earlier. Reason (user): "v19 E2를 앞당겨 GPU 학습을 일찍 시작하기 위함".
- Mechanism (sanctioned, already in the orchestrator, read and confirmed in code before use; PC file sha256 identical to
  the committed `l_orchestrator.py`): `results/laya_v18/L/control.json` set to `{"max_lanes": 4, "pause": true}` at
  **10:59:57 PST (12:59:57 CST)** (backup `control.json.bak_20261130_t585u`). Gate G0 only blocks new launches; running
  campaigns are polled and finished normally; the loop never exits while jobs remain under G0. The orchestrator
  (pid 32892) logged `waiting: G0 PAUSE` at 13:00:19 CST. Nothing was killed.
- Running at pause time (all continue to their normal end): LLM-F s12 (67/100 evals), LLM-F s13 (39), LLM-F-GB s12 (33),
  LLM-F-GB s13 (7). Jobs not yet started: 34.
- Freed MATLAB slots go to v19 E2 (its control.json max_lanes 1 → 5; its own gates keep ≤ 5 MATLAB engines and
  available RAM − 2.4 GB ≥ 4 GB).
- **Resume:** automatic, by the scheduled task `sil_bench_laya_v19_L_drain_watcher` (`experiments/laya_v19/pc_l_drain_watcher.py`):
  when `results/laya_v19/E2/E2_DONE` exists, or at the latest at 2026-12-01 12:00 PST, it writes
  `{"max_lanes": 4, "pause": false}` and the time to `results/laya_v19/E2/L_resume.json`. L's job order (`jobs()`:
  seeds 11–30, LLM-F / LLM-F-GB alternation) is deterministic and unchanged. The resume time is appended here when it
  happens. Seeds, arms, budget, cost cap and the verdict rule are unchanged. Deadline: L must end by 2026-12-08 CST.

[L2] 2026-11-30 12:46 PST / 14:46 CST. PC suspended about 11:30–12:44 PST (13:30–14:44 CST). L orchestrator pid 32892
and the 4 draining campaigns (LLM-F s12, s13; LLM-F-GB s12, s13) resumed by themselves with no lost process; no
campaign ended or was aborted; L stays paused (G0) per t585u. Each of these campaigns' wall_s will include the
~74-minute suspension (relevant for K-style time-per-CE numbers).

[L3] 2026-11-30 15:40 PST / 17:40 CST. **L resumed** at 15:22:09 PST (17:22:09 CST) by the drain watcher after v19 E2
finished (E2_DONE 15:21:30 PST): `control.json` → `{"max_lanes": 4, "pause": false}`. Paused 10:59:57–15:22:09 PST
(4 h 22 min, of which ~74 min the PC was suspended). The 4 drained campaigns had finished normally (failed: none).
The orchestrator (pid 32892) started LLM-F s14 (17:22:28 CST), LLM-F-GB s14, LLM-F s15 and LLM-F-GB s15 (17:28:01 CST),
the original alternation; 30 jobs left, $10.87 spent at 15:34 PST; eval counts advancing (7/7/5/3 at 15:34 PST).

[L4] 2026-11-30 18:16 PST — L stopped by user instruction t595u ("돌리지마 그냥").
- 18:13:10 PST: `results/laya_v18/L/control.json` backed up to `control.json.bak_20261130_t595u` and rewritten
  (UTF-8, no BOM) as `{"max_lanes": 4, "pause": true}`. The orchestrator (pid 32892) logged `waiting: G0 PAUSE` at
  18:13:10 PST (its log is stamped 20:13:10, CST). No new campaign will start. Nothing was killed: the orchestrator, the 4
  running campaign workers and their MATLAB engines keep running and finish normally.
- Running at the stop (started 15:22–15:28 PST after [L3]): LLM-F s14 (83/100 evals), LLM-F s15 (79), LLM-F-GB s14
  (67), LLM-F-GB s15 (66) at 18:14 PST; no counterexample so far in any of them (min ρ 0.5). Spend so far $15.16 of
  the $85 cap; 30 jobs not started (AT51 seeds 16–30 × 2 arms) stay unrun. Completed so far: LLM-F s11–s13,
  LLM-F-GB s11–s13, plus the 4 above once they end, i.e. seeds 11–15 for both arms.
- Auto-resume closed off: the drain watcher (`sil_bench_laya_v19_L_drain_watcher`, pid 46676) had already exited after
  its one resume at 15:22:09 PST (last result 0, no next run, process gone); the task is now also Disabled so its
  Dec 1 12:00 fallback cannot ever flip pause back. The v17 watchdog does not touch L's control.json.
- Consequence for the L protocol: L ends with seeds 11–15 only (n = 5 per arm, not 20). Any L analysis must be
  reported as partial.

[L4 addendum] 2026-11-30 18:32 PST — correction of the [L4] framing and the plan for seeds 16–30.
- User t596u (18:16 PST): L is "일시 정지", not stopped; the 4 running campaigns finish naturally; resume seeds 16–30 in the
  original alternation after v20 R2 so each arm reaches 20, done by Dec 8 CST.
- User t599u (18:22 PST), superseding t596u's after-R2 plan: **remaining seeds 16–30 on hold by user (t599u); resume only on
  explicit instruction.** No automatic resume is scheduled anywhere: the v19 drain watcher task is Disabled, and the v20 R2
  watcher never writes L's control.json.
- So the "L ends with seeds 11–15 only … partial" sentence in [L4] is withdrawn: L is paused with seeds 11–15 done per arm
  (after the 4 running campaigns end) and 16–30 pending; the target of 20 per arm is unchanged.
- The 4 campaigns' results are checked after they end (`results/laya_v20/R2/L_campaigns_check.json` on the PC) and committed.

[L4 correction] 2026-11-30 18:28 PST — the "[L4 addendum]" entry carries "18:32 PST" but was written at about 18:25 PST.

[L4 finish] 2026-11-30 19:40 PST — the 4 campaigns running at the t595u pause finished naturally (L events log, CST stamps
converted to PST): LLM-F s14 18:43:28, LLM-F s15 18:50:29, LLM-F-GB s14 19:29:54, LLM-F-GB s15 19:33:27 PST; all n = 100,
no counterexample (TTFF censored 101); costs $1.5256, $1.5622, $1.8973, $1.9079; L total spend $17.36 of the $85 cap.
Their result files (`.done`, `.evals.jsonl`, `.log`), the 4 end events (`events_end_s14_s15.jsonl`) and the read-only check
`L_campaigns_check.json` (written by the v20 R2 watcher at 19:34:27 PST: end event + 100 evals lines + 3 files each)
are committed under `results/laya_v18/L/` (sha256 verified against the PC; no `encrypted_content` fields present).
L control.json stays {"max_lanes": 4, "pause": true}: **30 jobs (seeds 16–30 × 2 arms) remain on hold by user (t599u);
resume only on explicit instruction.**
