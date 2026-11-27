# Laya v15 deviations log (shared by parts A and B; append only, timestamped)

## 2026-11-27 11:50 CST — [B] pre-start eval-spec check (df89e44)
- Check: `research/eval_spec_selection.md` at commit `df89e44` lists `AT51` and `AT54` **only in §4 "Excluded Specs &
  Benchmarks"** (reason given there: flat 0.5 robustness, redundant with AT52/AT53 for external comparison). They are not in
  §1 dev, §2 final confirmation/held-out, or §3 external comparison. `AT6b_thr`, `AT6c_thr`, `AT6b_ren`, `AT6c_ren` do not
  appear in that file.
- The B executor stopped and asked, because the literal stop rule ("if AT51/AT54 ... appears there") was met.
- Decision by 윤주 님, 2026-11-27 11:47 CST: "제외 목록에 있는 건 괜찮으니 B 진행해줘. 이 판단은 deviations에 적어줘" —
  appearing only in the Excluded list does not trigger the stop rule; part B proceeds.
- Also noted: an earlier draft brief (step-1-only feasibility doc `research/laya_at5x_explore.md`) was superseded by the v15
  spec before anything was written; that file was never created or committed, and no AT5x simulation had been run.
