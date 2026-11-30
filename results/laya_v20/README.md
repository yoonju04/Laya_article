# Laya v20 results (router experiment R; external design report)

- Protocol: `research/laya_v20_R_protocol.md` (R0/R1/R2 + Addendum 1 LOGIT, Addendum 2 C-BASE); deviations:
  `research/laya_v20_deviations.md`.
- `R0/` — generator check (PASS) and seeds 10001–10080 unused check.
- `R1/` — offline replay of routers A–G (decisive selection: P = C, η* = 0.1, E frozen); `R1/r1_table.md`.
- `R1x/` — exploratory analyses added after seeing R1 (not in the decision family): `r1x_table.md`, `r1x2_table.md`,
  `r1x3_capture.md`, label distribution, base-vs-S1 table comparison.
- `R2/` — frozen parameters of exploratory arms (`logit_frozen.json`, `cbase_frozen.json`); R2 has not run yet.
- **Finding (offline, exploratory):** [`findings_f1_label_skew.md`](findings_f1_label_skew.md) — the S1 F1 label skew
  (brake 161 : throttle 4) flipped base Laya's throttle preference to brake.
