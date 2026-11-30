# Laya v19 deviations (append-only)

Each entry: time stamp (PST, UTC−8), what differs from `research/laya_v19_protocol.md` or from the spec (t580u), why.

[0] 2026-11-30 10:55 PST. Spec "실행 순서 2" says the GPU is used for B' scoring and for the v18 S Laya start-point
ranking while E2 runs. v18 S was cancelled by the user (t578u, "S는 하지마"), so the S start-point ranking slot is not
used. B' scoring had already finished (handled outside v19).
