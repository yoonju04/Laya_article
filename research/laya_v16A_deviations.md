# Laya v16-A deviations log (append only, timestamped)

[A] = procedure / infra. [B] = anything touching selection, data or analysis. Protocol
`research/laya_v16A_protocol.md` is never edited after its commit; departures go here.

## 2026-11-28 23:38 CST — [B] post-hoc: orig vs `_thr2` scoring of logged proposals ("예전 답 재사용 시도")
(Authorised by 윤주 님, 2026-11-28 23:37 CST, t559u. Protocol docs untouched; v16-A verdict rules unchanged. This is a descriptive post-hoc analysis, not a new verdict.)
- **Why:** 궤적 미저장으로 재생 필요. LLM-F `_thr2` campaigns logged only the 10-d input and the scalar ρ under `_thr2`; intermediate trajectories were not saved. Counting proposals that falsify the original AT6b/AT6c but not `_thr2` (예전 답 재사용 시도), with first-appearance position and exact copies of the 48 v2_b3 counterexamples, therefore requires a deterministic MATLAB replay of those logged LLM-F inputs that have no atom margins (inputs exactly as logged; no LLM calls; the same trace is scored under both the original spec and `_thr2`).
- U `_thr2` rows already log atom margins p0/p1. If the identity ρ = max(−p0, p1) holds, they are rescored from those margins by the threshold shift (no extra simulation). Only U rows missing margins, or failing the identity, would be replayed.
- This file is created with this first entry: the protocol named `research/laya_v16A_deviations.md` as the append-only log, but no deviations file had been committed before this post-hoc replay.
