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
