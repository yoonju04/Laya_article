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
